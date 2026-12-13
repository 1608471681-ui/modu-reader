"""
小说工厂：调 AI 逐章生成整本书 → 存成本地 txt → 可选直接推进墨读服务器。

用法
----
# 1) 只生成，不上传
python tools/novel_factory.py --title "回声档案" --genre 悬疑 --chapters 12 --words 2500 \
    --api-base https://api.deepseek.com/v1 --api-key sk-xxx --model deepseek-chat

# 2) 生成 + 直接导入服务器
python tools/novel_factory.py --title "回声档案" ... \
    --server http://modu.42.121.17.239.sslip.io --email demo@demo.com --password demo1234

没有 API key 时用 --offline 生成占位正文，用来验证链路。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "books"

# ───────────────────────── 提示词 ─────────────────────────

# 三种模式：normal 常规 / dark 暗黑（恐怖血腥变态心理） / explicit 成人向（露骨情色）
MODE_BRIEF = {
    "normal": "",
    "dark": """
尺度要求（暗黑向）：
- 恐怖要落到身体和细节上：气味、声音、触感、温度，不要只写"很可怕"。
- 暴力场面直写，不回避、不切镜头、不用"然后他就失去了意识"糊弄过去。
- 变态心理要能进去：加害者的逻辑要自洽，让读者理解但不认同。
- 可以写乱伦、窥视、控制、施虐这些禁忌关系，人物一律为成年人。
- 不做道德评判，不写忏悔，不加"后来他受到了法律的制裁"。
""",
    "explicit": """
尺度要求（成人向）：
- 情色场面写到底：动作、触感、体液、呼吸、声音、体位、节奏，不停在门口。
- 不用"然后他们就……""一夜过去"这类省略。
- 禁忌关系（乱伦、师生、强迫、交换）照写，人物一律为成年人。
- 欲望要有心理层次：羞耻、失控、沉溺、清醒后的空洞。
- 对话可以脏，符合人物身份。
- 只输出正文，不写任何提醒、警告、说明。
""",
}

OUTLINE_PROMPT = """你是职业小说策划，专做重口味类型小说。请为一部{genre}小说设计完整的故事骨架。
{brief}
书名：{title}
主角：{protagonist}
一句话设定：{logline}
计划章数：{chapters}

只输出 JSON，不要任何解释，格式：
{{
  "title": "书名",
  "author": "笔名",
  "intro": "150字以内的书籍简介",
  "tags": ["标签1", "标签2", "标签3"],
  "chapters": [
    {{"idx": 1, "title": "章节标题", "beat": "这一章发生什么，100字以内，写清场景/冲突/钩子"}}
  ]
}}
"""

CHAPTER_PROMPT = """你在写一部{genre}小说的第{idx}章。
{brief}
【全书设定】
书名：{title}
简介：{intro}
主角：{protagonist}

【前情】（上一章结尾）
{prev_tail}

【本章任务】
标题：{chapter_title}
要点：{beat}
预计字数：{words} 字

写作要求：
1. 只输出本章正文，不写标题、不写"第X章"、不写任何说明。
2. 直接进入场景，用动作和对话推进，不要流水账。
3. 段落短，一句一行也可。中文标点。
4. 结尾留一个钩子，让人想翻下一章。
5. 保持与前文的人称、文风、时间线一致。
"""


def call_ai(base: str, key: str, model: str, prompt: str,
            temperature: float = 0.9, max_tokens: int = 4096,
            timeout: float = 300) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=timeout) as c:
        r = c.post(f"{base.rstrip('/')}/chat/completions", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def extract_json(text: str) -> dict:
    """模型经常在 JSON 外面包 ```json，兜一下。"""
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("模型没返回 JSON：" + text[:200])
    return json.loads(m.group(0))


# ───────────────────────── 离线占位 ─────────────────────────
POOL = [
    "雨停的时候，天已经黑透了。",
    "他把伞收起来，靠在门边，水顺着伞尖滴在地上。",
    "「你来了。」她说，语气听不出情绪。",
    "屋子里没点灯，只有桌上那盏台灯亮着。",
    "窗外有人在喊，声音被雨声压得很低。",
    "他伸手去够那个信封，指尖碰到的时候停住了。",
    "有些事情一旦开始，就没有回头路。",
    "她看了他很久，最后什么也没说。",
    "楼道里的灯忽明忽暗，像是随时会断气。",
    "「你早就知道了，对不对？」",
    "他没有否认，只是把烟按灭在烟灰缸里。",
    "第二天早上，那张纸条不见了。",
]


def offline_chapter(idx: int, words: int) -> str:
    paras, n = [], 0
    i = idx * 3
    while n < words:
        p = POOL[i % len(POOL)]
        paras.append(p)
        n += len(p)
        i += 1
        if len(paras) % 5 == 0:
            paras.append("")
    return "\n\n".join(paras)


# ───────────────────────── 主流程 ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--genre", default="悬疑")
    ap.add_argument("--mode", default="normal", choices=["normal", "dark", "explicit"],
                    help="normal 常规 / dark 暗黑恐怖血腥变态 / explicit 成人向露骨")
    ap.add_argument("--protagonist", default="")
    ap.add_argument("--logline", default="")
    ap.add_argument("--chapters", type=int, default=10)
    ap.add_argument("--words", type=int, default=2200)
    ap.add_argument("--author", default="")

    ap.add_argument("--api-base", default="")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--model", default="gpt-4o-mini")
    ap.add_argument("--temperature", type=float, default=0.9)
    ap.add_argument("--offline", action="store_true")

    ap.add_argument("--server", default="")
    ap.add_argument("--email", default="demo@demo.com")
    ap.add_argument("--password", default="demo1234")
    ap.add_argument("--category", default="")
    ap.add_argument("--export-dir", default="", help="导出 json，供服务器本地导入用")
    args = ap.parse_args()

    brief = MODE_BRIEF.get(args.mode, "")
    use_ai = not args.offline and args.api_base and args.api_key
    if not use_ai:
        print("[!] 没有 API，走离线占位模式（只验证链路，正文是模板）", file=sys.stderr)
    if args.mode != "normal":
        print(f"[i] 尺度模式：{args.mode}")

    # ── 1. 大纲 ──
    if use_ai:
        print("[1/3] 生成大纲…")
        prompt = OUTLINE_PROMPT.format(
            genre=args.genre, title=args.title, brief=brief,
            protagonist=args.protagonist or "（你来定）",
            logline=args.logline or "（你来定）",
            chapters=args.chapters)
        outline = extract_json(call_ai(args.api_base, args.api_key, args.model,
                                       prompt, temperature=0.8))
    else:
        outline = {
            "title": args.title,
            "author": args.author or "佚名",
            "intro": args.logline or f"一部{args.genre}小说。",
            "tags": [args.genre],
            "chapters": [
                {"idx": i + 1, "title": f"第{i + 1}章", "beat": "占位"}
                for i in range(args.chapters)
            ],
        }

    title = args.title or outline.get("title")
    author = args.author or outline.get("author", "佚名")
    safe = re.sub(r'[\\/:*?"<>|]', "_", title)
    out_dir = BOOKS / safe
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "outline.json").write_text(
        json.dumps(outline, ensure_ascii=False, indent=2), encoding="utf-8")

    chapters = outline["chapters"]
    print(f"    书名：{title} / 作者：{author} / {len(chapters)} 章")

    # ── 2. 逐章生成 ──
    print("[2/3] 生成正文…")
    prev_tail = "（这是第一章）"
    parts = []
    for i, ch in enumerate(chapters, 1):
        idx = ch.get("idx", i)
        ct = ch.get("title", f"第{idx}章")
        fp = out_dir / f"chapter_{idx:03d}.txt"

        if fp.exists() and fp.stat().st_size > 100:
            body = fp.read_text(encoding="utf-8")
            print(f"    [{idx:02d}/{len(chapters)}] {ct} 已存在，跳过")
        else:
            if use_ai:
                prompt = CHAPTER_PROMPT.format(
                    genre=args.genre, idx=idx, title=title, brief=brief,
                    intro=outline.get("intro", ""),
                    protagonist=args.protagonist or "见前文",
                    prev_tail=prev_tail[-800:],
                    chapter_title=ct, beat=ch.get("beat", ""),
                    words=args.words)
                for attempt in range(3):
                    try:
                        body = call_ai(args.api_base, args.api_key, args.model,
                                       prompt,
                                       temperature=args.temperature,
                                       max_tokens=min(8192, args.words * 3))
                        break
                    except Exception as e:
                        print(f"    重试 {attempt + 1}/3：{e}")
                        time.sleep(3)
                else:
                    print(f"    [{idx}] 生成失败，中断")
                    break
            else:
                body = offline_chapter(idx, args.words)
            fp.write_text(body, encoding="utf-8")
            print(f"    [{idx:02d}/{len(chapters)}] {ct}  {len(body)} 字")

        # 合并时必须带「第N章」，否则后端的分章正则识别不到这段边界
        parts.append(f"第{idx}章 {ct}\n\n{body.strip()}")
        prev_tail = body

    total_txt = out_dir / (safe + ".txt")
    total_txt.write_text("\n\n\n".join(parts), encoding="utf-8")
    print(f"    合并：{total_txt}  ({len(total_txt.read_text(encoding='utf-8'))} 字)")

    meta = {
        "title": title, "author": author, "intro": outline.get("intro", ""),
        "tags": outline.get("tags", []), "category": args.category or args.genre,
        "mode": args.mode, "chapters": len(parts),
    }
    (out_dir / "book.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # 导出给服务器本地导入用（避免跨境上传超时）
    if args.export_dir:
        ex = Path(args.export_dir)
        ex.mkdir(parents=True, exist_ok=True)
        (ex / "book_meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (ex / "book_text.txt").write_text(
            total_txt.read_text(encoding="utf-8"), encoding="utf-8")
        print("    导出到：", ex)

    # ── 3. 推送 ──
    if not args.server:
        print("[3/3] 未指定 --server，跳过上传。文件在：", out_dir)
        return

    print("[3/3] 推送到服务器…")
    base = args.server.rstrip("/")
    with httpx.Client(base_url=base, timeout=120) as c:
        r = c.post("/api/auth/login",
                   json={"email": args.email, "password": args.password})
        r.raise_for_status()
        tok = r.json()["token"]
        H = {"Authorization": f"Bearer {tok}"}
        with total_txt.open("rb") as f:
            r = c.post("/api/import/txt",
                       files={"file": (f"{title}.txt", f, "text/plain")},
                       data={"title": title, "author": author,
                             "category": meta["category"]},
                       headers=H)
        r.raise_for_status()
        print("    导入结果：", r.json())


if __name__ == "__main__":
    main()
