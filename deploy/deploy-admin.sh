#!/usr/bin/env bash
set -euo pipefail

APP=/opt/modu-reader
PY=$APP/venv/bin/python

echo "===== 1. 重启后端（会自动建表 + 创建管理员） ====="
systemctl restart modu-reader
sleep 4
systemctl is-active modu-reader

echo "===== 2. 抓管理员账号（首次启动时打印在日志里） ====="
grep -A2 "已创建后台管理员" /var/log/modu-reader.log | tail -5 || echo "（已存在，跳过）"

echo "===== 3. 数据库表 ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("  tables:", tables)
for t in ('admins','cards','user_unlocks','ai_logs'):
    if t in tables:
        n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        print(f"    {t}: {n} rows")
PYEOF

echo "===== 4. 接口自检 ====="
curl -s -o /dev/null -w "  /admin/           = %{http_code}\n" http://127.0.0.1:8700/admin/
curl -s -o /dev/null -w "  /admin/admin.css  = %{http_code}\n" http://127.0.0.1:8700/admin/admin.css
curl -s -o /dev/null -w "  /admin/admin.js   = %{http_code}\n" http://127.0.0.1:8700/admin/admin.js
curl -s http://127.0.0.1:8700/api/unlock/status | head -c 200; echo
