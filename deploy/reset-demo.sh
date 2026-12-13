#!/usr/bin/env bash
# 重置 demo 用户的解锁状态，并生成一个新卡密用于演示
#
# 用法：
#   ADMIN_PASS='你的后台密码' bash reset-demo.sh
# 或者密码已经在 /etc/modu-reader.env 里时：
#   ADMIN_PASS=$(grep '^ADMIN_PASS=' /etc/modu-reader.env | cut -d= -f2) bash reset-demo.sh
set -u

ADMIN_USER="${ADMIN_USER:-admin}"
ADMIN_PASS="${ADMIN_PASS:-}"

if [ -z "$ADMIN_PASS" ]; then
  echo "缺少 ADMIN_PASS。用法：ADMIN_PASS='密码' bash $0" >&2
  exit 1
fi

PY=/opt/modu-reader/venv/bin/python
B=http://127.0.0.1:8700

$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
c.execute("DELETE FROM user_unlocks")
c.commit()
print("已清空所有解锁记录")
PYEOF

TOK=$(curl -s -X POST "$B/api/admin/login" -H 'Content-Type: application/json' \
  --data-binary "$(printf '{"username":"%s","password":"%s"}' "$ADMIN_USER" "$ADMIN_PASS")" \
  | $PY -c "import sys,json;print(json.load(sys.stdin).get('token',''))")

if [ -z "$TOK" ]; then
  echo "登录失败，检查 ADMIN_USER / ADMIN_PASS" >&2
  exit 1
fi

echo "生成 1 个演示卡密："
curl -s -X POST "$B/api/admin/cards" -H "Authorization: Bearer $TOK" \
  -H 'Content-Type: application/json' \
  -d '{"count":1,"kind":"month","max_uses":1,"note":"演示"}' | $PY -c "
import sys,json
d=json.load(sys.stdin)
print('  CODE=' + d['codes'][0])
"
