"""服务器端本地导入（避免跨境上传超时）。

用法（在服务器上）：
    /opt/modu-reader/venv/bin/python /opt/modu-reader/deploy/server_import.py /tmp/bookdir

bookdir 里需要：
    book_meta.json  {"title","author","category","tags",...}
    book_text.txt   带「第N章」标记的全文
"""
import json
import sys
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8700"
EMAIL = "demo@demo.com"
PASSWORD = "demo1234"


def main():
    if len(sys.argv) < 2:
        print("usage: server_import.py <dir>")
        sys.exit(1)

    d = Path(sys.argv[1])
    # PowerShell 写的文件可能带 BOM，统一用 utf-8-sig 读
    meta = json.loads((d / "book_meta.json").read_text(encoding="utf-8-sig"))
    text = (d / "book_text.txt").read_bytes()
    if text.startswith(b"\xef\xbb\xbf"):
        text = text[3:]

    with httpx.Client(base_url=BASE, timeout=300) as c:
        r = c.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
        r.raise_for_status()
        tok = r.json()["token"]
        H = {"Authorization": f"Bearer {tok}"}

        files = {"file": ("book.txt", text, "text/plain")}
        data = {
            "title": meta.get("title", "未命名"),
            "author": meta.get("author", "佚名"),
            "category": meta.get("category", "其他"),
            "age_rating": meta.get("age_rating", "all"),
        }
        r = c.post("/api/import/txt", files=files, data=data, headers=H)
        if r.status_code != 200:
            print("FAIL", r.status_code, r.text[:300])
            sys.exit(1)
        print(json.dumps(r.json(), ensure_ascii=False))


if __name__ == "__main__":
    main()
