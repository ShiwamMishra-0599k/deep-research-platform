import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import mailer
from ..config import settings
from ..db import get_db
from ..deps import _extract_token, get_current_user
from ..limits import (
    client_ip, consume_link_token, ensure_below, hit, issue_link_token, record, reset, revoke_token,
)
from ..models import User
from ..schemas import (
    AuthResponse, DeleteAccountRequest, EmailRequest, LinkTokenRequest, LoginRequest, MeResponse,
    MessageResponse, RegisterRequest, ResetPasswordRequest,
)
from ..security import decode_token, hash_password, issue_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
# Compared against when the email is unknown, so response time does not reveal registered emails.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")
_CHECK_INBOX = "If that address can be used, we have sent an email. Check your inbox."
_BAD_LINK = "This link is invalid or has expired. Please request a new one."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(email: str) -> str:
    return email.lower().strip()


def _mail_limits(request: Request, email: str) -> None:
    # Applied the same way whether or not the account exists, so a 429 reveals nothing.
    hit(f"mail-ip:{client_ip(request)}", settings.mail_per_hour_per_ip, 3600)
    hit(f"mail-email:{email}", settings.mail_per_hour_per_email, 3600)


def _find(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).one_or_none()


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def register(
    req: RegisterRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> MessageResponse:
    """Same response, same work, for new and existing emails: sign-up does not reveal accounts."""
    hit(f"register-ip:{client_ip(request)}", settings.register_per_hour_per_ip, 3600)
    email = _norm(req.email)
    _mail_limits(request, email)
    password_hash = hash_password(req.password)  # hashed on both paths so timing matches
    if _find(db, email):
        tasks.add_task(mailer.account_exists, email)
        return MessageResponse(message=_CHECK_INBOX)
    user = User(email=email, password_hash=password_hash, name=req.name.strip())
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # a parallel sign-up won the race
        db.rollback()
        tasks.add_task(mailer.account_exists, email)
        return MessageResponse(message=_CHECK_INBOX)
    db.refresh(user)
    token = issue_link_token("verify", str(user.id), settings.verify_link_ttl_s)
    tasks.add_task(mailer.verify_email, email, token)
    return MessageResponse(message=_CHECK_INBOX)


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
def verify_email(req: LinkTokenRequest, db: Session = Depends(get_db)) -> Response:
    uid = consume_link_token("verify", req.token)
    user = db.get(User, uuid.UUID(uid)) if uid else None
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _BAD_LINK)
    if not user.email_verified_at:
        user.email_verified_at = _now()
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/verify-email/resend", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def resend_verification(
    req: EmailRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> MessageResponse:
    email = _norm(req.email)
    _mail_limits(request, email)
    user = _find(db, email)
    if user and not user.email_verified_at:
        token = issue_link_token("verify", str(user.id), settings.verify_link_ttl_s)
        tasks.add_task(mailer.verify_email, email, token)
    return MessageResponse(message=_CHECK_INBOX)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def forgot_password(
    req: EmailRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> MessageResponse:
    email = _norm(req.email)
    _mail_limits(request, email)
    user = _find(db, email)
    if user:
        token = issue_link_token("reset", str(user.id), settings.reset_link_ttl_s)
        tasks.add_task(mailer.reset_password, email, token)
    return MessageResponse(message=_CHECK_INBOX)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)) -> Response:
    uid = consume_link_token("reset", req.token)
    user = db.get(User, uuid.UUID(uid)) if uid else None
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _BAD_LINK)
    user.password_hash = hash_password(req.password)
    user.tokens_valid_after = _now()  # signs out every existing session
    user.email_verified_at = user.email_verified_at or _now()  # the link proved inbox access
    db.commit()
    reset(f"login-fail:{user.email}", 3600)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    email = _norm(req.email)
    hit(f"login-ip:{client_ip(request)}", settings.login_per_minute_per_ip, 60)
    # Only failures count, keyed per email+IP, so a stranger cannot lock a user out;
    # the looser per-email ceiling still stops guessing spread across many IPs.
    pair, ceiling = f"login-fail:{email}:{client_ip(request)}", f"login-fail:{email}"
    ensure_below(pair, settings.login_fail_per_15min_per_email_ip, 900)
    ensure_below(ceiling, settings.login_fail_per_hour_per_email, 3600)
    user = _find(db, email)
    if not verify_password(req.password, user.password_hash if user else _DUMMY_HASH) or not user:
        record(pair, 900)
        record(ceiling, 3600)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    reset(pair, 900)
    # Checked only after the password matched, so it reveals nothing to a stranger.
    if not user.email_verified_at:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please confirm your email first. Check your inbox.")
    return AuthResponse(token=issue_token(user), id=user.id, email=user.email, name=user.name)


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user)) -> MeResponse:
    return MeResponse(id=user.id, email=user.email, name=user.name)


def _revoke_current(request: Request) -> None:
    claims = decode_token(_extract_token(request) or "") or {}
    revoke_token(claims["jti"], int(claims["exp"] - time.time()))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, _: User = Depends(get_current_user)) -> Response:
    _revoke_current(request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    req: DeleteAccountRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Permanently deletes the user; conversations and messages go with it (ON DELETE CASCADE)."""
    hit(f"delete-account:{user.id}", 5, 900)  # a stolen token cannot brute-force the password here
    if not verify_password(req.password, user.password_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Wrong password")  # 403: session stays valid
    db.delete(user)
    db.commit()
    _revoke_current(request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
