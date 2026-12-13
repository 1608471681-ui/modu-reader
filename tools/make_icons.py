"""生成 App 图标（PWA / iOS）。"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "reader-web" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]

BG_TOP = (43, 33, 28)
BG_BOTTOM = (122, 72, 48)
FG = (247, 240, 230)


def font(size: int):
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def make(size: int, maskable: bool = False) -> Image.Image:
    s = size * 4  # 超采样
    img = Image.new("RGB", (s, s), BG_TOP)
    d = ImageDraw.Draw(img)

    # 竖向渐变
    for y in range(s):
        k = y / max(1, s - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * k) for i in range(3))
        d.line([(0, y), (s, y)], fill=c)

    # 书页装饰
    pad = int(s * 0.20)
    d.rounded_rectangle(
        [pad, int(s * 0.16), s - pad, s - int(s * 0.16)],
        radius=int(s * 0.03), outline=(255, 255, 255, 40), width=max(1, int(s * 0.006)),
    )
    # 中缝
    d.line([(s // 2, int(s * 0.18)), (s // 2, s - int(s * 0.18))],
           fill=(255, 255, 255, 30), width=max(1, int(s * 0.004)))

    # 「墨」字
    f = font(int(s * 0.42))
    txt = "墨"
    box = d.textbbox((0, 0), txt, font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.text(((s - tw) / 2 - box[0], (s - th) / 2 - box[1] - s * 0.02),
           txt, font=f, fill=FG)

    img = img.resize((size, size), Image.LANCZOS)

    if maskable:
        # maskable：内容收进 80% 安全区
        canvas = Image.new("RGB", (size, size), BG_BOTTOM)
        inner = img.resize((int(size * 0.82), int(size * 0.82)), Image.LANCZOS)
        off = (size - inner.width) // 2
        canvas.paste(inner, (off, off))
        return canvas

    # 圆角（iOS 会自动裁，但 PWA 需要自己圆）
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


for sz in (180, 192, 512):
    p = OUT / f"icon-{sz}.png"
    make(sz).save(p)
    print("wrote", p)

make(512, maskable=True).save(OUT / "icon-maskable-512.png")
print("wrote", OUT / "icon-maskable-512.png")

# 启动图（iOS 启动占位）
splash = Image.new("RGB", (1170, 2532), (245, 241, 232))
ds = ImageDraw.Draw(splash)
f = font(120)
box = ds.textbbox((0, 0), "墨读", font=f)
ds.text(((1170 - (box[2] - box[0])) / 2, 2532 / 2 - 160), "墨读", font=f, fill=(43, 33, 28))
splash.save(OUT / "splash.png")
print("wrote splash")
