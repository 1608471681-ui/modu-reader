"""本地 mock Ollama：用于在没有 GPU / 没装真模型时验证网关的流式链路。

启动：
    python mock_ollama.py            # 监听 127.0.0.1:11434

它只实现 /api/chat，按 Ollama 的 NDJSON 流格式吐字。
"""
import asyncio
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI()


class ChatIn(BaseModel):
    model: str = "mock"
    messages: list = []
    stream: bool = True
    options: dict = {}


DUMMY = (
    "（mock 后端）雨还在下。她把伞收起来，靠在门边，水顺着伞尖滴在青石板上，"
    "一滴，两滴。屋里没点灯，只有灶膛里的余火。\n\n"
    "「进来吧。」他说。\n\n"
    "她没动，只抬了下眼：「你早就知道我会来。」\n\n"
    "「我知道你会来。」他顿了顿，「只是没想到是今天。」\n\n"
    "风从门缝里钻进来，把火苗压得低了一截，屋子里暗下去，又亮起来。"
)


@app.post("/api/chat")
async def chat(body: ChatIn):
    # 把最后一条 user 消息回显一下，方便确认链路
    last = ""
    for m in reversed(body.messages):
        if m.get("role") == "user":
            last = m.get("content", "")[:60]
            break
    text = f"[echo] {last}\n\n" + DUMMY

    async def gen():
        for i in range(0, len(text), 6):
            chunk = {
                "model": body.model,
                "message": {"role": "assistant", "content": text[i:i + 6]},
                "done": False,
            }
            yield json.dumps(chunk, ensure_ascii=False) + "\n"
            await asyncio.sleep(0.008)
        yield json.dumps({"model": body.model, "message": {"role": "assistant",
                                                           "content": ""},
                          "done": True}, ensure_ascii=False) + "\n"

    if body.stream:
        return StreamingResponse(gen(), media_type="application/x-ndjson")

    return {"model": body.model,
            "message": {"role": "assistant", "content": text},
            "done": True}


@app.get("/api/tags")
async def tags():
    return {"models": [{"name": "mock:latest", "size": 0}]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=11434)
