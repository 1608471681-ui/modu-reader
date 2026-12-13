#!/usr/bin/env bash
set -u
PY=/opt/modu-reader/venv/bin/python
B=http://127.0.0.1:8700

echo "===== 1. 书库总览（含分级） ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
for r in c.execute("SELECT id,title,category,age_rating,word_count FROM books ORDER BY id"):
    print(f"  {r[0]:>3}  {r[1]:<12} {r[2]:<10} {r[3]:<5} {r[4]}字")
PYEOF

echo
echo "===== 2. adult=0（默认，普通用户） ====="
curl -s "$B/api/books?adult=0&size=50" | $PY -c "
import sys,json
d=json.load(sys.stdin); print(' 可见书籍:', d['total'])
for b in d['items']: print('   ', b['title'], b['age_rating'])
"
echo
echo "===== 3. adult=2（已开启成人区） ====="
curl -s "$B/api/books?adult=2&size=50" | $PY -c "
import sys,json
d=json.load(sys.stdin); print(' 可见书籍:', d['total'])
for b in d['items']: print('   ', b['title'], b['age_rating'])
"
echo
echo "===== 4. 18+ 书能否直接打开 ====="
curl -s -o /dev/null -w "  book12 detail = %{http_code}\n" "$B/api/books/12"
curl -s -o /dev/null -w "  book12 ch1    = %{http_code}\n" "$B/api/books/12/chapters/1"
echo
echo "===== 5. 分类（adult=0 时不应出现成人暗黑） ====="
curl -s "$B/api/books/categories?adult=0" | $PY -c "import sys,json;print('  ', [c['name'] for c in json.load(sys.stdin)])"
curl -s "$B/api/books/categories?adult=2" | $PY -c "import sys,json;print('  ', [c['name'] for c in json.load(sys.stdin)])"

echo
echo "===== 6. 服务状态 ====="
systemctl is-active modu-reader modu-ai | tr '\n' ' '; echo
