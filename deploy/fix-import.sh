#!/usr/bin/env bash
set -u
DB=/opt/modu-reader/server/novel.db
PY=/opt/modu-reader/venv/bin/python

echo "===== 删除之前分错章的 book 11 ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
c.execute('DELETE FROM chapters WHERE book_id=11')
c.execute('DELETE FROM books WHERE id=11')
c.commit()
print('books:', c.execute('SELECT count(*) FROM books').fetchone()[0])
for r in c.execute('SELECT id,title FROM books ORDER BY id'):
    print('   ', r)
PYEOF

echo "===== 重新导入《长夜将尽》 ====="
$PY /opt/modu-reader/deploy/server_import.py /tmp/book_changye

echo "===== 校验章节数 ====="
$PY - <<'PYEOF'
import sqlite3
c = sqlite3.connect('/opt/modu-reader/server/novel.db')
for bid, title in c.execute("SELECT id,title FROM books WHERE title LIKE '%长夜%'"):
    n = c.execute("SELECT count(*) FROM chapters WHERE book_id=?", (bid,)).fetchone()[0]
    print(f'book {bid} {title}: {n} chapters')
    for r in c.execute("SELECT idx,title FROM chapters WHERE book_id=? ORDER BY idx LIMIT 3", (bid,)):
        print('   ', r)
PYEOF
