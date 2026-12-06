import os
import re
import secrets
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import (
    SESSION_COOKIE,
    SESSION_TTL,
    _DUMMY_HASH,
    _session_digest,
    create_session,
    get_current_user,
    hash_password,
    verify_password,
)
from database import get_db
from models import AuthSession, Farm, User

router = APIRouter()

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"}
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()
if COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    raise RuntimeError("COOKIE_SAMESITE must be lax, strict, or none.")
if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("COOKIE_SECURE must be true when COOKIE_SAMESITE=none.")
CSRF_COOKIE = "gau_csrf"


class SignupInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    phone: str = Field(min_length=5, max_length=40)
    farm_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("full_name", "phone", "farm_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class SigninInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    phone: Optional[str] = Field(default=None, min_length=5, max_length=40)
    farm_name: Optional[str] = Field(default=None, min_length=2, max_length=120)

    @field_validator("full_name", "phone", "farm_name", mode="before")
    @classmethod
    def strip_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            raise ValueError("This field cannot be blank.")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )


def _profile(user: User, farm: Farm) -> dict:
    return {
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "farm_name": farm.name,
    }


@router.get("/csrf", summary="Issue a CSRF token for browser requests")
def issue_csrf_token(response: Response):
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"csrf_token": token}


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupInput, response: Response, db: Session = Depends(get_db)):
    farm = Farm(name=payload.farm_name)
    db.add(farm)
    try:
        db.flush()
        user = User(
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            farm_id=farm.id,
        )
        db.add(user)
        db.flush()
        token = create_session(db, user)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account could not be created with those details.",
        ) from error
    _set_session_cookie(response, token)
    return {"user": _profile(user, farm), "message": "Your private farm account is ready."}


@router.post("/signin")
def signin(payload: SigninInput, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    password_hash = user.password_hash if user else _DUMMY_HASH
    valid_password = verify_password(payload.password, password_hash)
    if user is None or not valid_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
        )

    token = create_session(db, user)
    db.commit()
    farm = db.query(Farm).filter(Farm.id == user.farm_id).one()
    _set_session_cookie(response, token)
    return {"user": _profile(user, farm), "message": "Signed in."}


@router.get("/me")
def current_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    farm = db.query(Farm).filter(Farm.id == user.farm_id).one()
    return {"user": _profile(user, farm)}


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True)
    if "full_name" in changes:
        user.full_name = changes["full_name"]
    if "phone" in changes:
        user.phone = changes["phone"]
    if "farm_name" in changes:
        farm = db.query(Farm).filter(Farm.id == user.farm_id).one()
        farm.name = changes["farm_name"]
    db.commit()
    farm = db.query(Farm).filter(Farm.id == user.farm_id).one()
    return {"user": _profile(user, farm), "message": "Contact details updated."}


@router.post("/signout", status_code=status.HTTP_204_NO_CONTENT)
def signout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.query(AuthSession).filter(
            AuthSession.token_hash == _session_digest(token)
        ).delete(synchronize_session=False)
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)
    response.delete_cookie(CSRF_COOKIE, path="/", secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)
