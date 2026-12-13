from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Book, Bookmark, Chapter, Progress, Shelf, User
from ..security import current_user

router = APIRouter(prefix="/api", tags=["user-data"])


# ───────────────────────── 书架 ─────────────────────────
@router.get("/shelf")
def shelf_list(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Shelf, Book).join(Book, Book.id == Shelf.book_id)
        .where(Shelf.user_id == user.id)
        .order_by(Shelf.pinned.desc(), Shelf.created_at.desc())
    ).all()
    out = []
    for s, b in rows:
        p = db.scalar(select(Progress).where(
            Progress.user_id == user.id, Progress.book_id == b.id))
        out.append({
            "book_id": b.id, "title": b.title, "author": b.author, "cover": b.cover,
            "pinned": s.pinned, "added_at": s.created_at,
            "chapter_idx": p.chapter_idx if p else 1,
            "percent": p.percent if p else 0.0,
        })
    return out


@router.post("/shelf/{book_id}")
def shelf_add(book_id: int, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    if not db.get(Book, book_id):
        raise HTTPException(404, "book not found")
    exists = db.scalar(select(Shelf).where(
        Shelf.user_id == user.id, Shelf.book_id == book_id))
    if not exists:
        db.add(Shelf(user_id=user.id, book_id=book_id))
        db.commit()
    return {"ok": True}


@router.delete("/shelf/{book_id}")
def shelf_remove(book_id: int, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    s = db.scalar(select(Shelf).where(
        Shelf.user_id == user.id, Shelf.book_id == book_id))
    if s:
        db.delete(s)
        db.commit()
    return {"ok": True}


# ───────────────────────── 阅读进度 ─────────────────────────
class ProgressIn(BaseModel):
    book_id: int
    chapter_id: int
    chapter_idx: int
    offset: int = 0
    percent: float = 0.0
    client_time: datetime | None = None


@router.post("/progress")
def save_progress(body: ProgressIn, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    p = db.scalar(select(Progress).where(
        Progress.user_id == user.id, Progress.book_id == body.book_id))
    now = utcnow()
    if p is None:
        p = Progress(user_id=user.id, book_id=body.book_id, chapter_id=body.chapter_id,
                     chapter_idx=body.chapter_idx, offset=body.offset,
                     percent=body.percent, updated_at=now)
        db.add(p)
    else:
        # 合并规则：章节序号更大的胜；同章节取 offset 更大的
        newer_chapter = body.chapter_idx > p.chapter_idx
        same_chapter = body.chapter_idx == p.chapter_idx
        forward = same_chapter and body.offset >= p.offset
        if newer_chapter or forward:
            p.chapter_id = body.chapter_id
            p.chapter_idx = body.chapter_idx
            p.offset = body.offset
            p.percent = body.percent
            p.updated_at = now
    db.commit()
    return {"ok": True, "chapter_idx": p.chapter_idx, "offset": p.offset}


@router.get("/progress/{book_id}")
def get_progress(book_id: int, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    p = db.scalar(select(Progress).where(
        Progress.user_id == user.id, Progress.book_id == book_id))
    if not p:
        # 没进度就给第一章
        ch = db.scalar(select(Chapter).where(Chapter.book_id == book_id)
                       .order_by(Chapter.idx).limit(1))
        return {"chapter_idx": 1, "offset": 0, "percent": 0.0,
                "chapter_id": ch.id if ch else None, "fresh": True}
    return {"chapter_idx": p.chapter_idx, "offset": p.offset, "percent": p.percent,
            "chapter_id": p.chapter_id, "fresh": False,
            "updated_at": p.updated_at}


# ───────────────────────── 书签 ─────────────────────────
class BookmarkIn(BaseModel):
    book_id: int
    chapter_id: int
    chapter_title: str = ""
    offset: int = 0
    note: str = ""


@router.get("/bookmarks")
def bookmark_list(book_id: int | None = None, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    stmt = select(Bookmark).where(Bookmark.user_id == user.id)
    if book_id:
        stmt = stmt.where(Bookmark.book_id == book_id)
    rows = db.scalars(stmt.order_by(Bookmark.created_at.desc())).all()
    return [{"id": b.id, "book_id": b.book_id, "chapter_id": b.chapter_id,
             "chapter_title": b.chapter_title, "offset": b.offset,
             "note": b.note, "created_at": b.created_at} for b in rows]


@router.post("/bookmarks")
def bookmark_add(body: BookmarkIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    b = Bookmark(user_id=user.id, **body.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id}


@router.delete("/bookmarks/{bid}")
def bookmark_del(bid: int, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    b = db.get(Bookmark, bid)
    if b and b.user_id == user.id:
        db.delete(b)
        db.commit()
    return {"ok": True}
