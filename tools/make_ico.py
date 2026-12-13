"""生成 exe 图标（.ico，多尺寸）。"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reader-web" / "icons" / "icon-512.png"
OUT = ROOT / "desktop" / "app.ico"

img = Image.open(SRC).convert("RGBA")
# Windows 图标需要 16/24/32/48/64/128/256
sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
img.save(OUT, format="ICO", sizes=sizes)
print("wrote", OUT, OUT.stat().st_size, "bytes")
