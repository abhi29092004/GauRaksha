import os
import hmac
import re
from http.cookies import SimpleCookie

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import socketio

from auth import SESSION_COOKIE, get_user_for_session
from database import Base, SessionLocal, engine, migrate_tenant_schema
from routers import auth, health, vet, milk, finance, demo

Base.metadata.create_all(bind=engine)
migrate_tenant_schema(engine)

# ── FastAPI app ───────────────────────────────────────────────
app = FastAPI(
    title="GauRaksha Farm Management API",
    description="Animal records, veterinary consultation, milk screening, and farm finance APIs.",
    version="1.0.0",
)

DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
] or DEFAULT_ALLOWED_ORIGINS

@app.middleware("http")
async def enforce_csrf(request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        csrf_cookie = request.cookies.get(auth.CSRF_COOKIE)
        csrf_header = request.headers.get("x-csrf-token")
        if origin not in ALLOWED_ORIGINS:
            return JSONResponse(status_code=403, content={"detail": "Request origin is not allowed."})
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            return JSONResponse(status_code=403, content={"detail": "A valid CSRF token is required."})
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(auth.router,    prefix="/api/auth",    tags=["Authentication"])
app.include_router(health.router,  prefix="/api/health",  tags=["Module 1 — Health"])
app.include_router(vet.router,     prefix="/api/vet",     tags=["Module 2 — Vet"])
app.include_router(milk.router,    prefix="/api/milk",    tags=["Module 3 — Milk"])
app.include_router(finance.router, prefix="/api/finance", tags=["Module 4 — Finance"])
app.include_router(demo.router,    prefix="/api/demo",    tags=["Sample data"])

# ── Socket.IO ─────────────────────────────────────────────────
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=ALLOWED_ORIGINS,
    logger=True,
    engineio_logger=False,
)
app.state.sio = sio
socket_app = socketio.ASGIApp(sio, app, socketio_path="/socket.io")

@sio.event
async def connect(sid, environ, auth=None):
    if environ.get("HTTP_ORIGIN") not in ALLOWED_ORIGINS:
        return False
    cookie = SimpleCookie()
    cookie.load(environ.get("HTTP_COOKIE", ""))
    session_cookie = cookie.get(SESSION_COOKIE)
    if session_cookie is None:
        return False
    db = SessionLocal()
    try:
        user = get_user_for_session(db, session_cookie.value)
        if user is None:
            return False
        await sio.save_session(sid, {
            "farm_id": user.farm_id,
            "full_name": user.full_name,
        })
        await sio.enter_room(sid, f"farm:{user.farm_id}:vet_updates")
        return True
    finally:
        db.close()

@sio.event
async def disconnect(sid):
    return None

@sio.event
async def join_room(sid, data):
    session = await sio.get_session(sid)
    room = data.get("room") if isinstance(data, dict) else None
    if not isinstance(room, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", room):
        return
    scoped_room = f"farm:{session['farm_id']}:{room}"
    await sio.enter_room(sid, scoped_room)
    await sio.emit("system_message", {"text": "Connected."}, room=scoped_room)

@sio.event
async def chat_message(sid, data):
    session = await sio.get_session(sid)
    if not isinstance(data, dict):
        return
    room = data.get("room")
    text = data.get("text")
    if (
        not isinstance(room, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", room)
        or not isinstance(text, str)
        or not text.strip()
        or len(text) > 2000
    ):
        return
    await sio.emit("chat_message", {
        "sender":    session["full_name"],
        "text":      text.strip(),
        "timestamp": data.get("timestamp", ""),
    }, room=f"farm:{session['farm_id']}:{room}")

@app.get("/")
def root():
    return {"status": "running", "docs": "/docs"}

@app.get("/health-check")
def health_check():
    return {"status": "ok", "socket_io": "mounted"}
# Run: uvicorn main:socket_app --reload --port 8000