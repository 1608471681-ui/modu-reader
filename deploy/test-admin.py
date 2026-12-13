"""端到端测试：管理员登录 → 生成卡密 → 用户兑换 → 验证成人区可见性。"""
import sys

import httpx

BASE = "http://127.0.0.1:8700"
ADMIN_USER = "admin"
ADMIN_PASS = sys.argv[1] if len(sys.argv) > 1 else ""

ok = fail = 0


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  [ok]   {name}")
    else:
        fail += 1
        print(f"  [FAIL] {name} {extra}")


c = httpx.Client(base_url=BASE, timeout=60)

print("== 1. 管理员登录 ==")
r = c.post("/api/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
check("admin login", r.status_code == 200, r.text[:150])
AH = {"Authorization": "Bearer " + r.json()["token"]}

print("== 2. 生成卡密 ==")
r = c.post("/api/admin/cards", headers=AH,
           json={"count": 5, "kind": "month", "max_uses": 1, "note": "测试批次"})
check("gen cards", r.status_code == 200, r.text[:200])
codes = r.json()["codes"]
print("       ", codes)

r = c.get("/api/admin/cards", headers=AH)
check("list cards", r.json()["total"] >= 5, str(r.json().get("total")))

print("== 3. 未解锁时看不到 18+ ==")
r = c.post("/api/auth/login", json={"email": "demo@demo.com", "password": "demo1234"})
UH = {"Authorization": "Bearer " + r.json()["token"]}
r = c.get("/api/books/home", headers=UH)
titles = [b["title"] for b in r.json()["ranking"]]
check("18+ hidden before unlock", "茧" not in titles, str(titles))
check("unlock flag false", r.json()["unlocked"] is False)

r = c.get("/api/books/12", headers=UH)
check("18+ detail blocked (403)", r.status_code == 403, str(r.status_code))
r = c.get("/api/books/12/chapters/1", headers=UH)
check("18+ chapter blocked (403)", r.status_code == 403, str(r.status_code))

print("== 4. 兑换卡密 ==")
r = c.post("/api/unlock", headers=UH, json={"code": codes[0]})
check("redeem ok", r.status_code == 200, r.text[:200])
print("       ", r.json())

r = c.post("/api/unlock", headers=UH, json={"code": codes[0]})
check("reuse blocked", r.status_code == 400, str(r.status_code))

r = c.post("/api/unlock", headers=UH, json={"code": "AAAA-BBBB-CCCC-DDDD"})
check("bogus code rejected", r.status_code == 404, str(r.status_code))

print("== 5. 解锁后可见 ==")
r = c.get("/api/books/home", headers=UH)
titles = [b["title"] for b in r.json()["ranking"]]
check("18+ visible after unlock", "茧" in titles, str(titles))
check("unlock flag true", r.json()["unlocked"] is True)

r = c.get("/api/books/12", headers=UH)
check("18+ detail ok", r.status_code == 200 and r.json()["age_rating"] == "18+")
r = c.get("/api/books/12/chapters/2", headers=UH)
check("18+ chapter ok", r.status_code == 200 and len(r.json()["content"]) > 100)

print("== 6. 未登录用户 ==")
r = c.get("/api/books/home")
check("anon no 18+", "茧" not in [b["title"] for b in r.json()["ranking"]])
r = c.get("/api/books/12")
check("anon 18+ blocked", r.status_code == 403, str(r.status_code))

print("== 7. 监控数据 ==")
r = c.get("/api/admin/stats", headers=AH)
s = r.json()
check("stats ok", r.status_code == 200)
print(f"        users={s['users']}  books={s['books']}")
print(f"        cards={s['cards']}  unlocked={s['unlocked_users']}")

r = c.get("/api/admin/users", headers=AH)
u = [x for x in r.json()["items"] if x["email"] == "demo@demo.com"]
check("user marked unlocked", u and u[0]["unlocked"], str(u[:1]))

print("== 8. 后台作废卡密 ==")
r = c.get("/api/admin/cards", headers=AH)
cid = r.json()["items"][0]["id"]
r = c.post(f"/api/admin/cards/{cid}/status?status=disabled", headers=AH)
check("disable card", r.status_code == 200 and r.json()["status"] == "disabled")

print(f"\n结果: {ok} passed, {fail} failed")
sys.exit(0 if fail == 0 else 1)
