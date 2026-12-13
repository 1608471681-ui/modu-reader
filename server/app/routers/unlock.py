"""卡密兑换与成人区解锁状态。"""
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Card, User, UserUnlock
from ..security import current_user, optional_user

router = APIRouter(prefix="/api/unlock", tags=["unlock"])

# 去掉 0 O 1 I L，避免手抄错
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def gen_code(prefix: str = "") -> str:
    body = "-".join("".join(secrets.choice(ALPHABET) for _ in range(4))
                    for _ in range(4))
    return f"{prefix}{body}" if prefix else body


def is_unlocked(db: Session, user: User | None) -> tuple[bool, datetime | None]:
    if not user:
        return False, None
    u = db.scalar(select(UserUnlock).where(UserUnlock.user_id == user.id))
    if not u:
        return False, None
    if u.expire_at is None:
        return True, None
    return (u.expire_at > utcnow()), u.expire_at


class RedeemIn(BaseModel):
    code: str


@router.get("/status")
def status(user: User | None = Depends(optional_user),
           db: Session = Depends(get_db)):
    ok, exp = is_unlocked(db, user)
    return {
        "logged_in": user is not None,
        "unlocked": ok,
        "expire_at": exp.isoformat() if exp else None,
    }


@router.post("")
def redeem(body: RedeemIn, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    code = body.code.strip().upper().replace(" ", "")
    card = db.scalar(select(Card).where(Card.code == code))

    if not card:
        raise HTTPException(404, "卡密不存在")
    if card.status != "active":
        raise HTTPException(400, "卡密已作废")
    if card.used_count >= card.max_uses:
        raise HTTPException(400, "卡密已被使用")

    # 事务：占卡 + 解锁
    card.used_count += 1
    if card.used_count >= card.max_uses:
        card.status = "used"

    expire = None
    if card.days > 0:
        expire = utcnow() + timedelta(days=card.days)

    row = db.scalar(select(UserUnlock).where(UserUnlock.user_id == user.id))
    if row:
        # 已解锁过：叠加时长（永久则保持永久）
        if row.expire_at is None:
            pass
        elif expire is None:
            row.expire_at = None
        else:
            base = max(row.expire_at, utcnow())
            row.expire_at = base + timedelta(days=card.days)
        row.card_id = card.id
        row.code = code
    else:
        db.add(UserUnlock(user_id=user.id, card_id=card.id, code=code,
                          expire_at=expire))
    db.commit()

    cur = db.scalar(select(UserUnlock).where(UserUnlock.user_id == user.id))
    return {
        "ok": True,
        "kind": card.kind,
        "days": card.days,
        "expire_at": cur.expire_at.isoformat() if cur and cur.expire_at else None,
        "permanent": cur is not None and cur.expire_at is None,
    }
