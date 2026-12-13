from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    nickname: str = ""


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    nickname: str
    is_vip: bool

    class Config:
        from_attributes = True


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if len(body.password) < 6:
        raise HTTPException(400, "password too short")
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(400, "email exists")
    u = User(
        email=body.email,
        nickname=body.nickname or body.email.split("@")[0],
        pw_hash=hash_password(body.password),
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return {"token": create_token(u.id), "user": UserOut.model_validate(u)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email))
    if not u or not verify_password(body.password, u.pw_hash):
        raise HTTPException(401, "bad credentials")
    return {"token": create_token(u.id), "user": UserOut.model_validate(u)}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return UserOut.model_validate(user)
