"""后台管理：监控统计 + 卡密管理 + 用户管理。"""
import csv
import io
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import SessionLocal, get_db, utcnow
from ..models import (Admin, AiLog, Book, Card, Chapter, Progress, Shelf,
                      User, UserUnlock)
from ..security import (create_admin_token, current_admin, hash_password,
                        verify_password)
from .unlock import gen_code

router = APIRouter(prefix="/api/admin", tags=["admin"])

KINDS = {
    "trial": ("trial", 3),
    "week": ("week", 7),
    "month": ("month", 30),
    "quarter": ("quarter", 90),
    "year": ("year", 365),
    "forever": ("forever", 0),
}


# ───────────────────────── 登录 ─────────────────────────
class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    a = db.scalar(select(Admin).where(Admin.username == body.username))
    if not a or not verify_password(body.password, a.pw_hash):
        raise HTTPException(401, "账号或密码错误")
    a.last_login = utcnow()
    db.commit()
    return {"token": create_admin_token(a.id), "username": a.username}


@router.get("/me")
def me(admin: Admin = Depends(current_admin)):
    return {"id": admin.id, "username": admin.username,
            "last_login": admin.last_login}


# ───────────────────────── 监控统计 ─────────────────────────
@router.get("/stats")
def stats(admin: Admin = Depends(current_admin), db: Session = Depends(get_db)):
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = today - timedelta(days=7)

    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    new_users_today = db.scalar(
        select(func.count()).where(User.created_at >= today)) or 0
    active_today = db.scalar(
        select(func.count(func.distinct(Progress.user_id)))
        .where(Progress.updated_at >= today)) or 0

    total_books = db.scalar(select(func.count()).select_from(Book)) or 0
    adult_books = db.scalar(
        select(func.count()).where(Book.age_rating == "18+")) or 0
    total_chapters = db.scalar(select(func.count()).select_from(Chapter)) or 0
    total_words = db.scalar(select(func.coalesce(func.sum(Book.word_count), 0))) or 0
    total_shelf = db.scalar(select(func.count()).select_from(Shelf)) or 0

    ai_total = db.scalar(select(func.count()).select_from(AiLog)) or 0
    ai_today = db.scalar(
        select(func.count()).where(AiLog.created_at >= today)) or 0

    card_total = db.scalar(select(func.count()).select_from(Card)) or 0
    card_unused = db.scalar(
        select(func.count()).where(Card.status == "active")) or 0
    card_used = card_total - card_unused

    unlocked = db.scalar(select(func.count()).select_from(UserUnlock)) or 0

    # 最近 7 天趋势
    trend = []
    for i in range(6, -1, -1):
        d0 = today - timedelta(days=i)
        d1 = d0 + timedelta(days=1)
        n_read = db.scalar(
            select(func.count()).where(Progress.updated_at >= d0,
                                       Progress.updated_at < d1)) or 0
        n_user = db.scalar(
            select(func.count()).where(User.created_at >= d0,
                                       User.created_at < d1)) or 0
        trend.append({"date": d0.strftime("%m-%d"), "reads": n_read,
                      "users": n_user})

    return {
        "users": {"total": total_users, "new_today": new_users_today,
                  "active_today": active_today},
        "books": {"total": total_books, "adult": adult_books,
                  "chapters": total_chapters, "words": total_words},
        "shelf": total_shelf,
        "ai": {"total": ai_total, "today": ai_today},
        "cards": {"total": card_total, "unused": card_unused, "used": card_used},
        "unlocked_users": unlocked,
        "trend": trend,
    }


# ───────────────────────── 卡密管理 ─────────────────────────
class CardGenIn(BaseModel):
    count: int = 10
    kind: str = "month"
    max_uses: int = 1
    note: str = ""
    prefix: str = ""


@router.get("/cards")
def list_cards(status: str = "", q: str = "", page: int = 1, size: int = 50,
               admin: Admin = Depends(current_admin),
               db: Session = Depends(get_db)):
    stmt = select(Card)
    if status:
        stmt = stmt.where(Card.status == status)
    if q:
        stmt = stmt.where(or_(Card.code.like(f"%{q.upper()}%"),
                              Card.note.like(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Card.id.desc())
                      .offset((page - 1) * size).limit(size)).all()
    return {"total": total, "items": [{
        "id": c.id, "code": c.code, "kind": c.kind, "days": c.days,
        "max_uses": c.max_uses, "used_count": c.used_count,
        "status": c.status, "batch": c.batch, "note": c.note,
        "created_at": c.created_at.isoformat(),
    } for c in rows]}


@router.post("/cards")
def gen_cards(body: CardGenIn, admin: Admin = Depends(current_admin),
              db: Session = Depends(get_db)):
    if not (1 <= body.count <= 500):
        raise HTTPException(400, "count 需在 1-500 之间")
    kind, days = KINDS.get(body.kind, ("month", 30))
    batch = datetime.now().strftime("%m%d%H%M")

    codes = []
    for _ in range(body.count):
        for _try in range(8):
            code = gen_code(body.prefix.upper())
            if not db.scalar(select(Card).where(Card.code == code)):
                break
        else:
            raise HTTPException(500, "生成冲突，重试")
        db.add(Card(code=code, kind=kind, days=days,
                    max_uses=max(1, body.max_uses), batch=batch,
                    note=body.note))
        codes.append(code)
    db.commit()
    return {"ok": True, "batch": batch, "kind": kind, "days": days,
            "count": len(codes), "codes": codes}


@router.post("/cards/{cid}/status")
def set_card_status(cid: int, status: str,
                    admin: Admin = Depends(current_admin),
                    db: Session = Depends(get_db)):
    c = db.get(Card, cid)
    if not c:
        raise HTTPException(404, "卡密不存在")
    if status not in ("active", "disabled"):
        raise HTTPException(400, "status 只能是 active/disabled")
    c.status = status
    db.commit()
    return {"ok": True, "id": c.id, "status": c.status}


@router.delete("/cards/{cid}")
def del_card(cid: int, admin: Admin = Depends(current_admin),
             db: Session = Depends(get_db)):
    c = db.get(Card, cid)
    if c:
        db.delete(c)
        db.commit()
    return {"ok": True}


@router.get("/cards/export")
def export_cards(batch: str = "", admin: Admin = Depends(current_admin),
                 db: Session = Depends(get_db)):
    stmt = select(Card).where(Card.status == "active")
    if batch:
        stmt = stmt.where(Card.batch == batch)
    rows = db.scalars(stmt.order_by(Card.id)).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["卡密", "类型", "天数", "批次", "备注"])
    for c in rows:
        w.writerow([c.code, c.kind, c.days, c.batch, c.note])
    data = buf.getvalue().encode("utf-8-sig")
    return StreamingResponse(
        io.BytesIO(data), media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="cards.csv"'})


# ───────────────────────── 用户管理 ─────────────────────────
@router.get("/users")
def list_users(q: str = "", page: int = 1, size: int = 50,
               admin: Admin = Depends(current_admin),
               db: Session = Depends(get_db)):
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.email.like(like), User.nickname.like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(User.id.desc())
                      .offset((page - 1) * size).limit(size)).all()

    out = []
    for u in rows:
        un = db.scalar(select(UserUnlock).where(UserUnlock.user_id == u.id))
        unlocked = bool(un) and (un.expire_at is None or un.expire_at > utcnow())
        prog = db.scalar(select(func.count()).where(Progress.user_id == u.id)) or 0
        ai = db.scalar(select(func.count()).where(AiLog.user_id == u.id)) or 0
        out.append({
            "id": u.id, "email": u.email, "nickname": u.nickname,
            "created_at": u.created_at.isoformat(),
            "unlocked": unlocked,
            "expire_at": un.expire_at.isoformat() if (un and un.expire_at) else None,
            "permanent": bool(un) and un.expire_at is None,
            "books_read": prog, "ai_calls": ai,
        })
    return {"total": total, "items": out}


class ManualUnlockIn(BaseModel):
    days: int = 30      # 0 = 永久
    note: str = ""


@router.post("/users/{uid}/unlock")
def manual_unlock(uid: int, body: ManualUnlockIn,
                  admin: Admin = Depends(current_admin),
                  db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "用户不存在")
    exp = None if body.days == 0 else utcnow() + timedelta(days=body.days)
    row = db.scalar(select(UserUnlock).where(UserUnlock.user_id == uid))
    if row:
        row.expire_at = exp
        row.code = f"MANUAL-{admin.username}"
    else:
        db.add(UserUnlock(user_id=uid, card_id=0,
                          code=f"MANUAL-{admin.username}", expire_at=exp))
    db.commit()
    return {"ok": True, "uid": uid, "expire_at": exp.isoformat() if exp else None}


@router.delete("/users/{uid}/unlock")
def manual_lock(uid: int, admin: Admin = Depends(current_admin),
                db: Session = Depends(get_db)):
    row = db.scalar(select(UserUnlock).where(UserUnlock.user_id == uid))
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}


# ───────────────────────── 阅读记录 / AI 日志 ─────────────────────────
@router.get("/reads")
def reads(limit: int = 100, admin: Admin = Depends(current_admin),
          db: Session = Depends(get_db)):
    rows = db.execute(
        select(Progress, User, Book)
        .join(User, User.id == Progress.user_id)
        .join(Book, Book.id == Progress.book_id)
        .order_by(Progress.updated_at.desc()).limit(limit)
    ).all()
    return [{
        "user": u.email, "book": b.title, "chapter_idx": p.chapter_idx,
        "percent": round(p.percent, 1),
        "updated_at": p.updated_at.isoformat(),
    } for p, u, b in rows]


@router.get("/ai-logs")
def ai_logs(limit: int = 100, admin: Admin = Depends(current_admin),
            db: Session = Depends(get_db)):
    rows = db.execute(
        select(AiLog, User).join(User, User.id == AiLog.user_id, isouter=True)
        .order_by(AiLog.id.desc()).limit(limit)
    ).all()
    return [{
        "user": u.email if u else "-", "persona": a.persona,
        "q_chars": a.q_chars, "a_chars": a.a_chars, "ms": a.ms,
        "created_at": a.created_at.isoformat(),
    } for a, u in rows]
