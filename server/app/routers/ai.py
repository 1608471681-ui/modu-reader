"""AI 代理：把书籍上下文拼进去，再转发给 ai-gateway。"""
import os
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import SessionLocal, get_db
from ..models import AiLog, Book, Chapter, User
from ..security import current_user

router = APIRouter(prefix="/api/ai", tags=["ai"])

GATEWAY = os.getenv("AI_GATEWAY_URL", "http://127.0.0.1:8001")
GATEWAY_TOKEN = os.getenv("GATEWAY_TOKEN", "dev-token")


class AskIn(BaseModel):
    book_id: int
    chapter_idx: int
    persona: str = "novel-writer"
    question: str
    include_prev: int = 2      # 带上前 N 章做上下文
    stream: bool = True


def log_ai(user_id: int, book_id: int, persona: str,
           q_chars: int, a_chars: int, ms: int):
    """AI 调用留痕（后台监控用）。独立 session，失败不影响主流程。"""
    try:
        db = SessionLocal()
        db.add(AiLog(user_id=user_id, book_id=book_id, persona=persona,
                     q_chars=q_chars, a_chars=a_chars, ms=ms))
        db.commit()
        db.close()
    except Exception:
        pass


def build_context(db: Session, book_id: int, chapter_idx: int, prev: int) -> str:
    rows = db.scalars(
        select(Chapter).where(Chapter.book_id == book_id,
                              Chapter.idx <= chapter_idx)
        .order_by(Chapter.idx.desc()).limit(prev + 1)
    ).all()
    rows = list(reversed(rows))
    parts = []
    for ch in rows:
        body = ch.content
        if len(body) > 3000:
            body = body[:3000] + "……"
        parts.append(f"【{ch.title}】\n{body}")
    text = "\n\n".join(parts)
    return text[-12000:]


@router.post("/ask")
async def ask(body: AskIn, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    ctx = build_context(db, body.book_id, body.chapter_idx, body.include_prev)
    payload = {
        "model": "auto",
        "stream": body.stream,
        "context": ctx,
        "messages": [{"role": "user", "content": body.question}],
    }
    headers = {
        "Authorization": f"Bearer {GATEWAY_TOKEN}",
        "X-Persona": body.persona,
        "Content-Type": "application/json",
    }
    if not body.stream:
        t0 = time.time()
        async with httpx.AsyncClient(timeout=180) as c:
            r = await c.post(f"{GATEWAY}/v1/chat/completions",
                             json=payload, headers=headers)
            if r.status_code != 200:
                raise HTTPException(502, r.text[:300])
            data = r.json()
        try:
            ans = data["choices"][0]["message"]["content"]
            log_ai(user.id, body.book_id, body.persona, len(body.question),
                   len(ans), int((time.time() - t0) * 1000))
        except Exception:
            pass
        return data

    async def gen():
        t0 = time.time()
        got = 0
        async with httpx.AsyncClient(timeout=180) as c:
            async with c.stream("POST", f"{GATEWAY}/v1/chat/completions",
                                json=payload, headers=headers) as r:
                if r.status_code != 200:
                    yield 'data: {"error":"gateway error"}\n\n'
                    return
                async for line in r.aiter_lines():
                    if line:
                        if line.startswith("data:") and "[DONE]" not in line:
                            try:
                                import json as _json
                                obj = _json.loads(line[5:].strip())
                                got += len(obj["choices"][0]["delta"]
                                           .get("content", ""))
                            except Exception:
                                pass
                        yield line + "\n\n"
        log_ai(user.id, body.book_id, body.persona, len(body.question),
               got, int((time.time() - t0) * 1000))

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"X-Accel-Buffering": "no"})


@router.get("/personas")
async def personas():
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{GATEWAY}/v1/personas")
            return r.json()
    except Exception:
        return {"default": "novel-writer",
                "personas": ["novel-writer", "roleplay", "critic", "rewrite", "nsfw"]}
