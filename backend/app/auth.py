from .time_utils import utcnow

"""Password accounts and revocable, expiring opaque sessions."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .database import get_db
from .models import User, LoginSession, Problem, Membership, Assignment

router = APIRouter(prefix="/api/auth", tags=["Accounts"])
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=10, max_length=128)


class Registration(Credentials):
    display_name: str = Field(min_length=1, max_length=80)
    role: Literal["learner", "teacher"] = "learner"


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt.encode(), n=16384, r=8, p=1
    ).hex()
    return f"{salt}:{digest}"


def public_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
    }


def new_session(user, db):
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            user_id=user.id,
            expires_at=utcnow() + timedelta(days=7),
        )
    )
    db.commit()
    return {"token": token, "user": public_user(user)}


def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    if not credentials:
        raise HTTPException(401, "Sign in to continue")
    session = db.get(
        LoginSession, hashlib.sha256(credentials.credentials.encode()).hexdigest()
    )
    if not session or session.expires_at <= utcnow():
        raise HTTPException(401, "Your session has expired. Sign in again.")
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(401, "Account not found")
    return user


def require_teacher(user: User = Depends(current_user)):
    if user.role != "teacher":
        raise HTTPException(403, "Teacher account required")
    return user


def visible_problems(db, user):
    shared = (
        db.query(Assignment.problem_id)
        .join(Membership, Assignment.classroom_id == Membership.classroom_id)
        .filter(Membership.user_id == user.id)
    )
    return db.query(Problem).filter(
        (Problem.is_preset == True)
        | (Problem.owner_id == user.id)
        | Problem.id.in_(shared)
    )


def accessible_problem(db, user, problem_id):
    problem = visible_problems(db, user).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(404, "Problem not found")
    return problem


@router.post("/register", status_code=201)
def register(payload: Registration, db: Session = Depends(get_db)):
    if not payload.display_name.strip():
        raise HTTPException(422, "Display name cannot be blank")
    user = User(
        id=secrets.token_hex(16),
        username=payload.username.lower(),
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username already taken")
    return new_session(user, db)


@router.post("/login")
def login(payload: Credentials, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.lower()).first()
    stored = user.password_hash if user else hash_password("invalid-password")
    if (
        not hmac.compare_digest(
            hash_password(payload.password, stored.split(":")[0]), stored
        )
        or not user
    ):
        raise HTTPException(401, "Incorrect username or password")
    return new_session(user, db)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return public_user(user)


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    session = db.get(
        LoginSession, hashlib.sha256(credentials.credentials.encode()).hexdigest()
    )
    db.delete(session)
    db.commit()
    return {"status": "signed_out"}
