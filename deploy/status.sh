#!/usr/bin/env bash
echo "===== service ====="
systemctl is-active modu-reader
systemctl is-enabled modu-reader
echo "===== listening ====="
ss -lntp | grep 8700 || echo "not listening"
echo "===== other services (must stay active) ====="
for s in blank-public xiaojuzi fish-panel; do
  printf "%-16s %s\n" "$s" "$(systemctl is-active $s 2>/dev/null)"
done
echo "===== nginx sites ====="
ls /etc/nginx/sites-enabled/
echo "===== books in db ====="
cd /opt/modu-reader/server
../venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect('novel.db')
print('books   :', c.execute('select count(*) from books').fetchone()[0])
print('chapters:', c.execute('select count(*) from chapters').fetchone()[0])
print('users   :', c.execute('select count(*) from users').fetchone()[0])
for row in c.execute('select id,title,author from books order by id desc limit 3'):
    print('  ', row)
PY
echo "===== disk / mem ====="
df -h / | tail -1
free -m | head -2
echo "===== recent errors ====="
tail -5 /var/log/modu-reader.log 2>/dev/null || echo "no log"
