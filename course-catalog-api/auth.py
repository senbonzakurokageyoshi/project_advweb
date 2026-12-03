"""Login, registration, permission checks."""

import logging
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import services
from db import get_db
from models import Enrollment, User
from schemas import Token, UserOut
from security import DUMMY_HASH, create_access_token, password_hash, read_access_token

log = logging.getLogger("api")

SessionDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
router = APIRouter(prefix="/auth", tags=["auth"])


def unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def authenticate(db: Session, email: str, password: str) -> User | None:
    email = email.lower()
    user = db.scalar(select(User).where(User.email == email))
    hashed = user.password_hash if user else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user and valid else None


# ── Register ──────────────────────────────────────────────────────────────────

class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2)
    password: str = Field(min_length=15, max_length=128)


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: SessionDep):
    user = services.register(db, data.email, data.name, data.password)
    return user


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep):
    email = form.username.lower()
    services.check_login_rate(email)

    user = authenticate(db, email, form.password)
    if user is None:
        services.record_failed_login(email)
        log.warning("Failed login attempt for %s", email)
        raise unauthorized("Incorrect email or password")

    services.clear_login_attempts(email)
    return Token(access_token=create_access_token(user.id))


# ── Current user ──────────────────────────────────────────────────────────────

def get_optional_user(
    token: Annotated[str | None, Depends(oauth2_scheme)], db: SessionDep
) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized("Invalid or expired token")
    return user


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        log.warning("Forbidden: user %d tried admin action", user.id)
        raise HTTPException(403, "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def can_access_student(user: User, student_id: int) -> bool:
    return user.role == "admin" or user.student_id == student_id


def require_enrolled_or_admin(lesson_id: int, user: User, db: Session) -> None:
    """Raise 403 if user is not enrolled in the lesson's course (unless admin/preview)."""
    from models import Lesson
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(404, "Lesson not found")
    if user.role == "admin":
        return
    if lesson.is_preview:
        return
    enrolled = db.scalar(
        select(Enrollment).where(
            Enrollment.course_id == lesson.course_id,
            Enrollment.student_id == user.student_id,
        )
    )
    if enrolled is None:
        raise HTTPException(403, "Not enrolled in this course")
