#!/usr/bin/env bash
set -euo pipefail

DB=/opt/modu-reader/server/novel.db
PY=/opt/modu-reader/venv/bin/python

echo "===== 1. 数据库迁移：加 age_rating 列 ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
cols = [r[1] for r in c.execute("PRAGMA table_info(books)")]
if 'age_rating' not in cols:
    c.execute("ALTER TABLE books ADD COLUMN age_rating VARCHAR(10) DEFAULT 'all'")
    c.execute("UPDATE books SET age_rating='all' WHERE age_rating IS NULL")
    c.commit()
    print("已添加 age_rating 列")
else:
    print("age_rating 已存在")

# 清掉测试脏数据
c.execute("DELETE FROM chapters WHERE book_id IN (SELECT id FROM books WHERE title IN ('T','导入测试'))")
c.execute("DELETE FROM books WHERE title IN ('T','导入测试')")
c.commit()

print("\n当前书库：")
for r in c.execute("SELECT id,title,category,age_rating FROM books ORDER BY id"):
    print("  ", r)
PYEOF

echo "===== 2. 重启后端 ====="
systemctl restart modu-reader
sleep 3
systemctl is-active modu-reader

echo "===== 3. 接口验证 ====="
curl -s http://127.0.0.1:8700/api/books/categories | head -c 400; echo
echo "--- adult=0 ---"
curl -s "http://127.0.0.1:8700/api/books?adult=0&size=50" | $PY -c "import sys,json;d=json.load(sys.stdin);print('total',d['total']);[print('  ',b['title'],b['age_rating']) for b in d['items'][:20]]"
echo "--- adult=2 ---"
curl -s "http://127.0.0.1:8700/api/books?adult=2&size=50" | $PY -c "import sys,json;d=json.load(sys.stdin);print('total',d['total']);[print('  ',b['title'],b['age_rating']) for b in d['items'][:20]]"
