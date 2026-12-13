from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Book, Chapter, User, UserUnlock
from ..security import optional_user

router = APIRouter(prefix="/api/books", tags=["books"])


def adult_unlocked(db: Session, user: User | None) -> bool:
    """服务端判定：这个用户有没有解锁成人区。客户端传什么参数都不算数。"""
    if not user:
        return False
    u = db.scalar(select(UserUnlock).where(UserUnlock.user_id == user.id))
    if not u:
        return False
    return u.expire_at is None or u.expire_at > utcnow()


def _book_brief(b: Book) -> dict:
    return {
        "id": b.id, "title": b.title, "author": b.author, "cover": b.cover,
        "intro": b.intro, "category": b.category, "tags": b.tags.split(","),
        "status": b.status, "word_count": b.word_count, "free": b.free,
        "heat": b.heat, "age_rating": getattr(b, "age_rating", "all"),
    }


def _guard_book(book: Book, unlocked: bool):
    if getattr(book, "age_rating", "all") == "18+" and not unlocked:
        raise HTTPException(403, "该书籍属于成人区，需要卡密解锁")


@router.get("")
def list_books(
    category: str | None = None,
    q: str | None = None,
    sort: str = Query("heat", pattern="^(heat|new|words)$"),
    page: int = 1,
    size: int = 20,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
):
    unlocked = adult_unlocked(db, user)
    stmt = select(Book)
    if not unlocked:
        stmt = stmt.where(Book.age_rating != "18+")
    if category and category != "全部":
        stmt = stmt.where(Book.category == category)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Book.title.like(like), Book.author.like(like),
                              Book.intro.like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order = {"heat": Book.heat.desc(), "new": Book.id.desc(),
             "words": Book.word_count.desc()}[sort]
    rows = db.scalars(stmt.order_by(order)
                      .offset((page - 1) * size).limit(size)).all()
    return {"total": total, "page": page, "unlocked": unlocked,
            "items": [_book_brief(b) for b in rows]}


@router.get("/categories")
def categories(db: Session = Depends(get_db),
               user: User | None = Depends(optional_user)):
    unlocked = adult_unlocked(db, user)
    stmt = select(Book.category, func.count())
    if not unlocked:
        stmt = stmt.where(Book.age_rating != "18+")
    rows = db.execute(stmt.group_by(Book.category)).all()
    return [{"name": c, "count": n} for c, n in rows]


@router.get("/home")
def home(db: Session = Depends(get_db),
         user: User | None = Depends(optional_user)):
    unlocked = adult_unlocked(db, user)

    def base():
        s = select(Book)
        if not unlocked:
            s = s.where(Book.age_rating != "18+")
        return s

    hot = db.scalars(base().order_by(Book.heat.desc()).limit(10)).all()
    new = db.scalars(base().order_by(Book.id.desc()).limit(10)).all()
    cats = db.execute(select(Book.category, func.count())
                      .select_from(base().subquery())
                      .group_by(Book.category)).all()
    return {
        "unlocked": unlocked,
        "banners": [_book_brief(b) for b in hot[:3]],
        "ranking": [_book_brief(b) for b in hot],
        "newest": [_book_brief(b) for b in new],
        "categories": [{"name": c, "count": n} for c, n in cats],
    }


@router.get("/{book_id}")
def book_detail(book_id: int, db: Session = Depends(get_db),
                user: User | None = Depends(optional_user)):
    unlocked = adult_unlocked(db, user)
    b = db.get(Book, book_id)
    if not b:
        raise HTTPException(404, "book not found")
    _guard_book(b, unlocked)
    n = db.scalar(select(func.count()).where(Chapter.book_id == book_id))
    d = _book_brief(b)
    d["chapter_count"] = n
    return d


@router.get("/{book_id}/chapters")
def chapter_list(book_id: int, db: Session = Depends(get_db),
                 user: User | None = Depends(optional_user)):
    unlocked = adult_unlocked(db, user)
    b = db.get(Book, book_id)
    if not b:
        raise HTTPException(404, "book not found")
    _guard_book(b, unlocked)
    rows = db.execute(
        select(Chapter.id, Chapter.idx, Chapter.title, Chapter.word_count,
               Chapter.free)
        .where(Chapter.book_id == book_id).order_by(Chapter.idx)
    ).all()
    return [{"id": r[0], "idx": r[1], "title": r[2], "word_count": r[3],
             "free": r[4]} for r in rows]


@router.get("/{book_id}/chapters/{idx}")
def chapter_by_idx(book_id: int, idx: int, db: Session = Depends(get_db),
                   user: User | None = Depends(optional_user)):
    """按序号取正文；客户端预加载就靠它。"""
    unlocked = adult_unlocked(db, user)
    b = db.get(Book, book_id)
    if not b:
        raise HTTPException(404, "book not found")
    _guard_book(b, unlocked)
    ch = db.scalar(select(Chapter).where(Chapter.book_id == book_id,
                                         Chapter.idx == idx))
    if not ch:
        raise HTTPException(404, "chapter not found")
    total = db.scalar(select(func.count()).where(Chapter.book_id == book_id))
    return {
        "id": ch.id, "book_id": ch.book_id, "idx": ch.idx, "title": ch.title,
        "content": ch.content, "word_count": ch.word_count,
        "total_chapters": total,
        "prev": ch.idx - 1 if ch.idx > 1 else None,
        "next": ch.idx + 1 if ch.idx < total else None,
    }


@router.get("/chapter/{chapter_id}")
def chapter_by_id(chapter_id: int, db: Session = Depends(get_db),
                  user: User | None = Depends(optional_user)):
    unlocked = adult_unlocked(db, user)
    ch = db.get(Chapter, chapter_id)
    if not ch:
        raise HTTPException(404, "chapter not found")
    b = db.get(Book, ch.book_id)
    if b:
        _guard_book(b, unlocked)
    return {"id": ch.id, "book_id": ch.book_id, "idx": ch.idx, "title": ch.title,
            "content": ch.content, "word_count": ch.word_count}
