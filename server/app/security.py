import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .db import get_db
from .models import User

SECRET = os.getenv("JWT_SECRET", "change-me-in-production")
ALGO = "HS256"
TTL = timedelta(days=30)
ITER = 120_000


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER)
    return f"pbkdf2${ITER}${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, it, salt_hex, dk_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), int(it))
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + TTL},
                      SECRET, algorithm=ALGO)


def current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "missing token")
    try:
        payload = jwt.decode(token, SECRET, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "user not found")
    return user


def optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    try:
        return current_user(authorization, db)
    except HTTPException:
        return None


# ───────────────────────── 后台管理员 ─────────────────────────
ADMIN_ROLE = "admin"


def create_admin_token(admin_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(admin_id), "role": ADMIN_ROLE,
                       "iat": now, "exp": now + timedelta(days=7)},
                      SECRET, algorithm=ALGO)


def current_admin(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    from .models import Admin

    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "missing token")
    try:
        payload = jwt.decode(token, SECRET, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    if payload.get("role") != ADMIN_ROLE:
        raise HTTPException(403, "not admin")
    admin = db.get(Admin, int(payload["sub"]))
    if not admin:
        raise HTTPException(401, "admin not found")
    return admin
