"""端到端冒烟测试：账号 → 书城 → 章节 → 进度 → 书架 → 导入。"""
import io
import json
import sys

import httpx

BASE = "http://127.0.0.1:8000"
ok = 0
fail = 0


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  [ok]   {name}")
    else:
        fail += 1
        print(f"  [FAIL] {name} {extra}")


c = httpx.Client(base_url=BASE, timeout=30)

print("== health ==")
r = c.get("/api/health")
check("health 200", r.status_code == 200, r.text[:100])

print("== auth ==")
r = c.post("/api/auth/login", json={"email": "demo@demo.com", "password": "demo1234"})
check("login 200", r.status_code == 200, r.text[:120])
token = r.json().get("token", "")
H = {"Authorization": f"Bearer {token}"}
r = c.get("/api/auth/me", headers=H)
check("me ok", r.status_code == 200 and r.json()["email"] == "demo@demo.com")

print("== store ==")
r = c.get("/api/books/home")
d = r.json()
check("home has ranking", len(d.get("ranking", [])) >= 6,
      str(len(d.get("ranking", []))))
check("home has categories", len(d.get("categories", [])) >= 4)
r = c.get("/api/books", params={"q": "雨巷"})
check("search hit", r.json()["total"] >= 1)
r = c.get("/api/books", params={"category": "悬疑"})
check("category filter", r.json()["total"] >= 1)

print("== book / chapters ==")
r = c.get("/api/books/1")
b = r.json()
check("book detail", b["id"] == 1 and b["chapter_count"] > 0)
r = c.get("/api/books/1/chapters")
toc = r.json()
check("toc length", len(toc) == b["chapter_count"], f"{len(toc)} vs {b['chapter_count']}")
r = c.get("/api/books/1/chapters/1")
ch = r.json()
check("chapter content", len(ch["content"]) > 200, str(len(ch.get("content", ""))))
check("chapter next", ch["next"] == 2)

print("== progress ==")
body = {"book_id": 1, "chapter_id": ch["id"], "chapter_idx": 1, "offset": 120,
        "percent": 3.3}
r = c.post("/api/progress", json=body, headers=H)
check("save progress", r.status_code == 200, r.text[:120])
r = c.get("/api/progress/1", headers=H)
check("read progress", r.json()["offset"] == 120, str(r.json()))
# 回退应该被拒绝
r = c.post("/api/progress", json={**body, "offset": 10}, headers=H)
r = c.get("/api/progress/1", headers=H)
check("progress never goes backward", r.json()["offset"] == 120, str(r.json()["offset"]))

print("== shelf ==")
r = c.post("/api/shelf/2", headers=H)
check("shelf add", r.status_code == 200)
r = c.get("/api/shelf", headers=H)
check("shelf list", any(x["book_id"] == 2 for x in r.json()), str(r.json())[:150])
r = c.delete("/api/shelf/2", headers=H)
check("shelf remove", r.status_code == 200)

print("== import txt ==")
sample = "\n\n".join(
    f"第{i}章 测试\n\n" + ("这是一段用于测试自动分章的正文内容。" * 8)
    for i in range(1, 4)
).encode("utf-8")
r = c.post("/api/import/txt",
           files={"file": ("test.txt", sample, "text/plain")},
           data={"title": "导入测试", "author": "测试员", "category": "其他"},
           headers=H)
check("import 200", r.status_code == 200, r.text[:200])
if r.status_code == 200:
    imp = r.json()
    check("import chapters == 3", imp["chapters"] == 3, str(imp))

print("== bookmarks ==")
r = c.post("/api/bookmarks", json={"book_id": 1, "chapter_id": ch["id"],
                                   "chapter_title": ch["title"], "offset": 120,
                                   "note": "测试"}, headers=H)
check("bookmark add", r.status_code == 200, r.text[:100])

print(f"\n结果: {ok} passed, {fail} failed")
sys.exit(0 if fail == 0 else 1)
