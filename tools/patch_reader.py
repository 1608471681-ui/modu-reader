"""把 reader.js 里客户端的 adult 参数去掉，改为服务端按 token 判断。"""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "reader-web" / "reader.js"
s = p.read_text(encoding="utf-8")
orig = s

# 1) home / list / categories 不再带 adult 参数
s = s.replace("/api/books/home?adult=${adultFlag()}", "/api/books/home")
s = s.replace("&adult=${adultFlag()}", "")
s = s.replace("/api/books?adult=${adultFlag()}", "/api/books")

# 2) 搜索也去掉
s = s.replace("&size=30&adult=${adultFlag()}", "&size=30")

# 3) boot 里同步一次解锁状态
if "await refreshUnlock();" not in s:
    s = s.replace("  await ensureLogin();", "  await ensureLogin();\n  await refreshUnlock();", 1)

# 4) 导出表里换掉 toggleAdult
s = s.replace("saveServer, toggleAdult,", "saveServer, redeem, refreshUnlock,")

p.write_text(s, encoding="utf-8")

checks = {
    "adultFlag()": s.count("adultFlag()"),
    "toggleAdult": s.count("toggleAdult"),
    "&adult=": s.count("&adult="),
    "refreshUnlock()": s.count("refreshUnlock()"),
    "redeem": s.count("redeem"),
}
print("changed:", s != orig)
for k, v in checks.items():
    print(f"  {k:20s} {v}")
