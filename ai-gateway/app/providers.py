"""统一 provider 层：对外是 OpenAI 兼容的流式文本，对内可切 Ollama / OpenAI / Anthropic。"""
import json
from typing import AsyncIterator

import httpx

from .config import settings


class ProviderError(Exception):
    pass


# ─────────────────────────────────────────────────────────────
# Ollama
# ─────────────────────────────────────────────────────────────
async def stream_ollama(messages, model, **kw) -> AsyncIterator[str]:
    payload = {
        "model": model or settings.ollama_model,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": kw.get("temperature", 0.9),
            "top_p": kw.get("top_p", 0.95),
            "num_predict": kw.get("max_tokens", 2048),
        },
    }
    async with httpx.AsyncClient(timeout=settings.timeout) as c:
        async with c.stream("POST", f"{settings.ollama_base}/api/chat",
                            json=payload) as r:
            if r.status_code != 200:
                raise ProviderError(f"ollama {r.status_code}: {(await r.aread())[:200]}")
            async for line in r.aiter_lines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("error"):
                    raise ProviderError(f"ollama: {obj['error']}")
                piece = (obj.get("message") or {}).get("content", "")
                if piece:
                    yield piece
                if obj.get("done"):
                    return


# ─────────────────────────────────────────────────────────────
# OpenAI 兼容（含各类中转）
# ─────────────────────────────────────────────────────────────
async def stream_openai(messages, model, **kw) -> AsyncIterator[str]:
    if not settings.openai_base or not settings.openai_key:
        raise ProviderError("openai provider not configured")
    payload = {
        "model": model or settings.openai_model,
        "messages": messages,
        "stream": True,
        "temperature": kw.get("temperature", 0.9),
        "top_p": kw.get("top_p", 0.95),
        "max_tokens": kw.get("max_tokens", 2048),
    }
    headers = {"Authorization": f"Bearer {settings.openai_key}",
               "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=settings.timeout) as c:
        async with c.stream("POST", f"{settings.openai_base}/chat/completions",
                            json=payload, headers=headers) as r:
            if r.status_code != 200:
                raise ProviderError(f"openai {r.status_code}: {(await r.aread())[:200]}")
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                ch = (obj.get("choices") or [{}])[0]
                piece = (ch.get("delta") or {}).get("content") or ""
                if piece:
                    yield piece


# ─────────────────────────────────────────────────────────────
# Anthropic
# ─────────────────────────────────────────────────────────────
async def stream_anthropic(messages, model, **kw) -> AsyncIterator[str]:
    if not settings.anthropic_key:
        raise ProviderError("anthropic provider not configured")
    sys_msg = "\n".join(m["content"] for m in messages if m["role"] == "system")
    conv = [m for m in messages if m["role"] != "system"]
    # Anthropic 要求首条是 user、角色交替
    if conv and conv[0]["role"] == "assistant":
        conv.insert(0, {"role": "user", "content": "继续"})
    payload = {
        "model": model or settings.anthropic_model,
        "system": sys_msg,
        "messages": conv,
        "max_tokens": kw.get("max_tokens", 2048),
        "temperature": kw.get("temperature", 0.9),
        "stream": True,
    }
    headers = {
        "x-api-key": settings.anthropic_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    async with httpx.AsyncClient(timeout=settings.timeout) as c:
        async with c.stream("POST", f"{settings.anthropic_base}/v1/messages",
                            json=payload, headers=headers) as r:
            if r.status_code != 200:
                raise ProviderError(f"anthropic {r.status_code}: {(await r.aread())[:200]}")
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                try:
                    obj = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                if obj.get("type") == "content_block_delta":
                    piece = (obj.get("delta") or {}).get("text", "")
                    if piece:
                        yield piece


STREAMERS = {
    "ollama": stream_ollama,
    "openai": stream_openai,
    "anthropic": stream_anthropic,
}


async def stream_with_fallback(messages, model, provider=None, **kw):
    """按配置顺序尝试，第一个成功的接管输出。"""
    order = [provider] if provider else list(settings.providers)
    last_err = None
    for name in order:
        fn = STREAMERS.get(name)
        if not fn:
            continue
        try:
            async for piece in fn(messages, model, **kw):
                yield piece
            return
        except ProviderError as e:
            last_err = e
            continue
        except httpx.HTTPError as e:
            last_err = ProviderError(f"{name}: {e}")
            continue
    raise last_err or ProviderError("no provider available")
