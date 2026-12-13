from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Book, Chapter, User
from ..security import current_user
from ..txt_import import split_chapters

router = APIRouter(prefix="/api/import", tags=["import"])

MAX_BYTES = 30 * 1024 * 1024  # 30MB


@router.post("/txt")
async def import_txt(
    file: UploadFile = File(...),
    title: str = Form(""),
    author: str = Form(""),
    category: str = Form("其他"),
    age_rating: str = Form("all"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """上传 TXT，自动分章入库。"""
    raw = await file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "file too large (30MB max)")

    for enc in ("utf-8", "gb18030", "utf-16", "big5"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(400, "unsupported encoding")

    chapters = split_chapters(text)
    if not chapters:
        raise HTTPException(400, "no chapter found")

    name = title.strip() or (file.filename or "未命名").rsplit(".", 1)[0]
    rating = "18+" if age_rating in ("18+", "18", "adult", "nsfw", "true", "1") else "all"
    book = Book(title=name, author=author or "佚名", category=category,
                intro=f"导入书籍，共 {len(chapters)} 章。",
                age_rating=rating,
                word_count=sum(len(c["content"]) for c in chapters))
    db.add(book)
    db.flush()
    for i, c in enumerate(chapters, 1):
        db.add(Chapter(book_id=book.id, idx=i, title=c["title"],
                       content=c["content"], word_count=len(c["content"])))
    db.commit()
    return {"book_id": book.id, "title": book.title,
            "chapters": len(chapters), "words": book.word_count}
