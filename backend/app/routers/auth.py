import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..deps import _extract_token, get_current_user
from ..limits import client_ip, ensure_below, hit, record, reset, revoke_token
from ..models import User
from ..schemas import AuthResponse, LoginRequest, MeResponse, RegisterRequest
from ..security import decode_token, hash_password, issue_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
# Compared against when the email is unknown, so response time does not reveal registered emails.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


@router.post("/register", response_model=AuthResponse)
def register(req: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    hit(f"register-ip:{client_ip(request)}", settings.register_per_hour_per_ip, 3600)
    email = req.email.lower().strip()
    if db.query(User).filter(User.email == email).one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(email=email, password_hash=hash_password(req.password), name=req.name.strip())
    db.add(user)
    db.commit()
    db.refresh(user)
    return AuthResponse(token=issue_token(user), id=user.id, email=user.email, name=user.name)


@router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    email = req.email.lower().strip()
    hit(f"login-ip:{client_ip(request)}", settings.login_per_minute_per_ip, 60)
    # Only failures count, keyed per email+IP, so a stranger cannot lock a user out;
    # the looser per-email ceiling still stops guessing spread across many IPs.
    pair, ceiling = f"login-fail:{email}:{client_ip(request)}", f"login-fail:{email}"
    ensure_below(pair, settings.login_fail_per_15min_per_email_ip, 900)
    ensure_below(ceiling, settings.login_fail_per_hour_per_email, 3600)
    user = db.query(User).filter(User.email == email).one_or_none()
    if not verify_password(req.password, user.password_hash if user else _DUMMY_HASH) or not user:
        record(pair, 900)
        record(ceiling, 3600)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    reset(pair, 900)
    return AuthResponse(token=issue_token(user), id=user.id, email=user.email, name=user.name)


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user)) -> MeResponse:
    return MeResponse(id=user.id, email=user.email, name=user.name)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, _: User = Depends(get_current_user)) -> Response:
    claims = decode_token(_extract_token(request) or "") or {}
    revoke_token(claims["jti"], int(claims["exp"] - time.time()))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
