"""把一本书（txt 或目录）推到墨读服务器。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="txt 文件，或包含 chapter_*.txt 的目录")
    ap.add_argument("--server", required=True, help="http://host 或 https://host")
    ap.add_argument("--email", default="demo@demo.com")
    ap.add_argument("--password", default="demo1234")
    ap.add_argument("--title", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--category", default="其他")
    args = ap.parse_args()

    p = Path(args.path)
    if not p.exists():
        print("路径不存在:", p, file=sys.stderr)
        sys.exit(1)

    if p.is_dir():
        files = sorted(p.glob("chapter_*.txt"))
        if not files:
            print("目录里没有 chapter_*.txt", file=sys.stderr)
            sys.exit(1)
        chunks = []
        for i, f in enumerate(files, 1):
            chunks.append(f"第{i}章 {f.stem.split('_')[-1]}\n\n{f.read_text(encoding='utf-8')}")
        text = "\n\n\n".join(chunks)
        title = args.title or p.name
        data = text.encode("utf-8")
    else:
        data = p.read_bytes()
        title = args.title or p.stem

    base = args.server.rstrip("/")
    with httpx.Client(base_url=base, timeout=180) as c:
        r = c.post("/api/auth/login",
                   json={"email": args.email, "password": args.password})
        if r.status_code != 200:
            print("登录失败:", r.status_code, r.text[:200], file=sys.stderr)
            sys.exit(1)
        tok = r.json()["token"]
        H = {"Authorization": f"Bearer {tok}"}

        r = c.post("/api/import/txt",
                   files={"file": (f"{title}.txt", data, "text/plain")},
                   data={"title": title, "author": args.author,
                         "category": args.category},
                   headers=H)
        if r.status_code != 200:
            print("导入失败:", r.status_code, r.text[:300], file=sys.stderr)
            sys.exit(1)
        print("导入成功:", r.json())


if __name__ == "__main__":
    main()
