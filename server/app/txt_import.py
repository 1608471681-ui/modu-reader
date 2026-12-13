import re

# 章节标题识别：第X章 / 第X回 / Chapter N / 序章 / 楔子 / 尾声
CHAPTER_RE = re.compile(
    r"^[ \t\u3000]*("
    r"第[0-9０-９零〇一二三四五六七八九十百千万两]{1,8}[章节回卷集部篇幕话]"
    r"|Chapter\s+\d{1,4}"
    r"|序章|楔子|引子|尾声|后记|番外"
    r")[^\n]{0,40}$",
    re.MULTILINE,
)

# 太短的「章」不算（防目录页、防误判）
MIN_CHAPTER_CHARS = 30


def clean_text(raw: str) -> str:
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    raw = raw.replace("\u3000", " ")
    # 干掉 BOM、零宽字符
    raw = re.sub(r"[\ufeff\u200b-\u200f\u202a-\u202e]", "", raw)
    # 压缩连续空行
    raw = re.sub(r"\n{3,}", "\n\n", raw)
    return raw.strip()


def split_chapters(raw: str) -> list[dict]:
    """TXT → [{title, content}]，自动识别章节标题。"""
    text = clean_text(raw)
    marks = list(CHAPTER_RE.finditer(text))

    if not marks:
        # 无章节标记：按 3000 字硬切
        chunks, step = [], 3000
        for i in range(0, len(text), step):
            chunks.append({
                "title": f"第{len(chunks) + 1}节",
                "content": text[i:i + step].strip(),
            })
        return [c for c in chunks if len(c["content"]) >= MIN_CHAPTER_CHARS]

    chapters = []
    # 第一个标记之前的内容算「前言」
    head = text[:marks[0].start()].strip()
    if len(head) >= MIN_CHAPTER_CHARS:
        chapters.append({"title": "前言", "content": head})

    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[start:end].strip()
        title = m.group(0).strip()
        if len(body) < MIN_CHAPTER_CHARS:
            continue  # 目录页里的「第一章 xxx」没有正文，跳过
        chapters.append({"title": title, "content": body})
    return chapters


def gen_chapter_content(seed_title: str, n: int = 900) -> str:
    """演示用占位正文（无版权），按种子生成可读段落。"""
    pool = [
        "雨从午后就没停过，檐角的水连成一条线，把窗纸砸出细碎的响。",
        "他把灯芯挑高了些，火苗抖了一下，屋子里才亮出一点暖色。",
        "桌上的茶早凉了，杯底沉着一层褐色的渣，像谁没说出口的话。",
        "外头有人敲门，三下，不急不缓，正是她惯用的节奏。",
        "他站起来的时候膝盖响了，这才想起自己在这张椅子上坐了一整天。",
        "门开了一条缝，风先挤了进来，把案上的纸掀得哗啦响。",
        "她没打伞，头发湿透了，贴在脸侧，眼睛却亮得反常。",
        "「你等了多久？」她问，声音比平时低。",
        "他没答，侧身让开门。有些话不必说，说了反倒生分。",
        "炉子上还温着水，他倒了一杯推过去，她双手捧着，指尖在发抖。",
        "窗外的巷子空得厉害，只有一盏灯笼在风里晃，晃得人心也跟着浮。",
        "「出事了。」她终于开口，「城西那间铺子，昨夜被人翻了底朝天。」",
        "他抬眼，目光在她脸上停了两秒，「翻的是铺子，找的是你。」",
        "她笑了一下，那笑意没到眼睛里，「所以我来找你。」",
        "雨声忽然大了，像是有人在屋顶上倒了一整盆水。",
        "他从架子上取下一个匣子，木头的，边角磨得发亮，锁上生了锈。",
        "「钥匙呢？」她问。",
        "「在我脑子里。」他说。",
    ]
    paras = [f"{seed_title}。" if n == 900 else ""]
    for i in range(max(6, n // 60)):
        paras.append(pool[i % len(pool)])
        if i % 4 == 3:
            paras.append("")
    return "\n\n".join(p for p in paras if p).strip()
