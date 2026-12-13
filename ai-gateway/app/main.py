"""破甲 AI 网关 —— OpenAI 兼容接口。"""
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from . import guard
from .config import settings
from .prompts import DEFAULT_PERSONA, PERSONAS, build_messages
from .providers import ProviderError, stream_with_fallback

app = FastAPI(title="Novel AI Gateway", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

LOG_DIR = Path(settings.log_dir)
LOG_DIR.mkdir(parents=True, exist_ok=True)


# ─────────────────────────── 模型 ───────────────────────────
class Message(BaseModel):
    role: str = "user"
    content: str = ""


class ChatRequest(BaseModel):
    model: str = "auto"
    messages: list[Message]
    stream: bool = True
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    # 扩展字段：书籍上下文（最多 12000 字）
    context: str = ""
    # 指定 provider（一般不用）
    provider: str | None = None


def _auth(authorization: str | None):
    token = (authorization or "").removeprefix("Bearer ").strip()
    if settings.gateway_token and token != settings.gateway_token:
        raise HTTPException(401, "bad token")


def _log(req_id: str, persona: str, req: ChatRequest, out_chars: int, ms: int):
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "id": req_id,
        "persona": persona,
        "msgs": [m.model_dump() for m in req.messages],
        "context_chars": len(req.context or ""),
        "out_chars": out_chars,
        "ms": ms,
    }
    with (LOG_DIR / f"{datetime.now():%Y-%m-%d}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ─────────────────────────── 路由 ───────────────────────────
@app.get("/health")
async def health():
    return {"ok": True, "providers": settings.providers}


@app.get("/v1/models")
async def models():
    return {
        "object": "list",
        "data": [{"id": "auto", "object": "model", "owned_by": "novel-gateway"}],
    }


@app.get("/v1/personas")
async def personas():
    return {"default": DEFAULT_PERSONA, "personas": list(PERSONAS.keys())}


@app.post("/v1/chat/completions")
async def chat(
    req: ChatRequest,
    authorization: str | None = Header(default=None),
    x_persona: str | None = Header(default=None),
):
    _auth(authorization)
    persona = x_persona or DEFAULT_PERSONA
    if persona not in PERSONAS:
        persona = DEFAULT_PERSONA

    ctx = guard.clamp(guard.clean(req.context or ""), 12000)
    msgs = build_messages(persona, [m.model_dump() for m in req.messages], ctx)

    p = PERSONAS[persona]
    kw = {
        "temperature": req.temperature if req.temperature is not None else p["temperature"],
        "top_p": req.top_p if req.top_p is not None else p["top_p"],
        "max_tokens": req.max_tokens or p["max_tokens"],
    }
    rid = uuid.uuid4().hex[:12]
    t0 = time.time()
    model = None if req.model in ("auto", "", None) else req.model

    if not req.stream:
        buf = []
        try:
            async for piece in stream_with_fallback(msgs, model, req.provider, **kw):
                buf.append(piece)
        except ProviderError as e:
            raise HTTPException(502, str(e))
        text = "".join(buf)
        _log(rid, persona, req, len(text), int((time.time() - t0) * 1000))
        return {
            "id": f"chatcmpl-{rid}",
            "object": "chat.completion",
            "created": int(t0),
            "model": model or "auto",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 0, "completion_tokens": len(text), "total_tokens": len(text)},
        }

    async def gen():
        out_chars = 0
        try:
            async for piece in stream_with_fallback(msgs, model, req.provider, **kw):
                out_chars += len(piece)
                chunk = {
                    "id": f"chatcmpl-{rid}",
                    "object": "chat.completion.chunk",
                    "created": int(t0),
                    "model": model or "auto",
                    "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
                }
                yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
        except ProviderError as e:
            err = {"error": {"message": str(e), "type": "provider_error"}}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"
        finally:
            yield "data: [DONE]\n\n"
            _log(rid, persona, req, out_chars, int((time.time() - t0) * 1000))

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/v1/persona/{name}")
async def chat_persona(
    name: str,
    req: ChatRequest,
    authorization: str | None = Header(default=None),
):
    """便捷入口：人格写在路径里。"""
    return await chat(req, authorization=authorization, x_persona=name)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
