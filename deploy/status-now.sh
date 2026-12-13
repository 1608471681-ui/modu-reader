#!/usr/bin/env bash
set -u
PY=/opt/modu-reader/venv/bin/python
B=http://127.0.0.1:8700

echo "===== 1. 服务 ====="
for s in modu-reader modu-ai nginx; do
  printf "  %-14s %s\n" "$s" "$(systemctl is-active $s 2>/dev/null)"
done
echo "  端口:"
ss -lntp | grep -E ":8700|:8701|:8880|:80 |:443 " | awk '{print "   ", $4, $6}' | sort -u

echo
echo "===== 2. 数据 ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
def one(q, *a):
    return c.execute(q, a).fetchone()[0]

print(f"  书籍 {one('select count(*) from books')} 本（成人区 {one(\"select count(*) from books where age_rating='18+'\")} 本）")
print(f"  章节 {one('select count(*) from chapters')}")
print(f"  总字数 {one('select coalesce(sum(word_count),0) from books')}")
print(f"  用户 {one('select count(*) from users')}")
print(f"  已解锁 {one('select count(*) from user_unlocks')} 人")
print(f"  卡密 {one('select count(*) from cards')} 个（未用 {one(\"select count(*) from cards where status='active'\")}）")
print(f"  AI 调用 {one('select count(*) from ai_logs')} 次")
print()
print("  书单：")
for r in c.execute("select id,title,author,category,age_rating,word_count from books order by id"):
    print(f"    {r[0]:>3}  {r[1]:<12} {r[2]:<8} {r[3]:<10} {r[4]:<4} {r[5]:>6}字")
PYEOF

echo
echo "===== 3. 磁盘 / 内存 ====="
df -h / | tail -1
free -m | sed -n 2p

echo
echo "===== 4. 最近错误 ====="
tail -20 /var/log/modu-reader.log | grep -iE "error|traceback|exception" | tail -5 || echo "  无"

echo
echo "===== 5. 公网自检 ====="
curl -s -o /dev/null -w "  https /          = %{http_code}\n" https://modu.42.121.17.239.sslip.io/
curl -s -o /dev/null -w "  https /admin/    = %{http_code}\n" https://modu.42.121.17.239.sslip.io/admin/
curl -s -o /dev/null -w "  https /api/health= %{http_code}\n" https://modu.42.121.17.239.sslip.io/api/health
