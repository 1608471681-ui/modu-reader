import os
import secrets
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import Base, SessionLocal, engine
from .routers import admin, ai, auth, books, importer, unlock, user_data

Base.metadata.create_all(engine)


def _ensure_admin():
    """首次启动时创建一个管理员账号；密码从环境变量读，没有就随机并写日志。"""
    from .models import Admin
    from .security import hash_password

    db = SessionLocal()
    try:
        if db.query(Admin).count() > 0:
            return
        user = os.getenv("ADMIN_USER", "admin")
        pwd = os.getenv("ADMIN_PASS") or secrets.token_urlsafe(9)
        db.add(Admin(username=user, pw_hash=hash_password(pwd)))
        db.commit()
        print("=" * 56)
        print(f"  已创建后台管理员: {user} / {pwd}")
        print(f"  后台地址: /admin")
        print("=" * 56)
    finally:
        db.close()


_ensure_admin()

app = FastAPI(title="Novel Reader API", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(books.router)
app.include_router(user_data.router)
app.include_router(ai.router)
app.include_router(importer.router)
app.include_router(unlock.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"ok": True}


# 静态资源：书封
STATIC = Path(__file__).resolve().parent.parent / "static"
STATIC.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# 阅读器前端（同源，省掉跨域）
WEB = Path(__file__).resolve().parent.parent.parent / "reader-web"
if WEB.exists():
    app.mount("/reader", StaticFiles(directory=WEB, html=True), name="reader")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")

    # Service Worker 必须挂在根路径，才能接管 /api/ 下的请求
    @app.get("/sw.js")
    def service_worker():
        return FileResponse(
            WEB / "sw.js",
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
        )

    @app.get("/manifest.webmanifest")
    def manifest():
        return FileResponse(WEB / "manifest.webmanifest",
                            media_type="application/manifest+json")


# 后台管理界面
ADMIN_WEB = Path(__file__).resolve().parent.parent.parent / "admin"
if ADMIN_WEB.exists():
    app.mount("/admin", StaticFiles(directory=ADMIN_WEB, html=True), name="admin")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
