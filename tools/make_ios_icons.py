"""生成 iOS AppIcon 全套尺寸 + Contents.json，供 Xcode 工程直接使用。"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "mobile" / "resources" / "AppIcon.appiconset"
OUT.mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]

BG_TOP = (43, 33, 28)
BG_BOTTOM = (122, 72, 48)
FG = (247, 240, 230)


def font(size):
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def render(size: int) -> Image.Image:
    """iOS 图标不要圆角、不要透明，系统自己裁。"""
    s = size * 4
    img = Image.new("RGB", (s, s), BG_TOP)
    d = ImageDraw.Draw(img)

    for y in range(s):
        k = y / max(1, s - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * k) for i in range(3))
        d.line([(0, y), (s, y)], fill=c)

    pad = int(s * 0.22)
    d.rounded_rectangle(
        [pad, int(s * 0.15), s - pad, s - int(s * 0.15)],
        radius=int(s * 0.03), outline=(255, 255, 255), width=max(2, int(s * 0.007)))
    d.line([(s // 2, int(s * 0.17)), (s // 2, s - int(s * 0.17))],
           fill=(255, 255, 255), width=max(1, int(s * 0.005)))

    f = font(int(s * 0.44))
    txt = "墨"
    box = d.textbbox((0, 0), txt, font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.text(((s - tw) / 2 - box[0], (s - th) / 2 - box[1] - s * 0.02),
           txt, font=f, fill=FG)

    return img.resize((size, size), Image.LANCZOS)


# iOS 需要的全部尺寸（iPhone / iPad / App Store）
SPECS = [
    # (size_px, scale, idiom)
    (40, "2x", "iphone"),
    (60, "3x", "iphone"),
    (29, "2x", "iphone"),
    (29, "3x", "iphone"),
    (40, "3x", "iphone"),
    (120, "2x", "iphone"),
    (120, "3x", "iphone"),
    (76, "2x", "ipad"),
    (76, "1x", "ipad"),
    (167, "2x", "ipad"),
    (152, "2x", "ipad"),
    (20, "1x", "ipad"),
    (20, "2x", "ipad"),
    (29, "1x", "ipad"),
    (40, "1x", "ipad"),
    (1024, "1x", "ios-marketing"),
]

cache = {}
images = []
for px, scale, idiom in SPECS:
    real = px
    if real not in cache:
        cache[real] = render(real)
    name = f"icon-{real}@{scale}.png"
    cache[real].save(OUT / name)
    images.append({
        "filename": name,
        "idiom": idiom,
        "scale": scale,
        "size": f"{px}x{px}",
    })
    print("wrote", name)

contents = {"images": images, "info": {"author": "xcode", "version": 1}}
(OUT / "Contents.json").write_text(
    json.dumps(contents, indent=2), encoding="utf-8")
print("wrote Contents.json")
print("total:", len(images), "files in", OUT)
