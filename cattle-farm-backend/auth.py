import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from database import get_db
from models import AuthSession, User

SESSION_COOKIE = "gau_session"
SESSION_TTL = timedelta(days=14)
PASSWORD_ITERATIONS = 310_000
_DUMMY_SALT = "7f4a1f95db3c714e20898be26511b126"
_DUMMY_HASH = hashlib.pbkdf2_hmac(
    "sha256", b"not-a-real-password", bytes.fromhex(_DUMMY_SALT), PASSWORD_ITERATIONS
).hex()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _session_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt_hex, expected = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256" or int(iterations) != PASSWORD_ITERATIONS:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def create_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(
        token_hash=_session_digest(token),
        user_id=user.id,
        expires_at=_utcnow() + SESSION_TTL,
    ))
    return token


def get_user_for_session(db: Session, token: Optional[str]) -> Optional[User]:
    if not token:
        return None
    auth_session = (
        db.query(AuthSession)
        .filter(
            AuthSession.token_hash == _session_digest(token),
            AuthSession.expires_at > _utcnow(),
        )
        .first()
    )
    return db.query(User).filter(User.id == auth_session.user_id).first() if auth_session else None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = get_user_for_session(db, request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to access this farm.",
        )
    return user
