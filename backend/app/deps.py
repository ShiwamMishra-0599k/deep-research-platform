from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .limits import is_revoked
from .security import decode_token


def _extract_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if header and header.lower().startswith("bearer "):
        return header[7:].strip()
    return None  # header only: tokens in URLs leak into logs


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing credentials")
    claims = decode_token(token)
    if not claims or not claims.get("jti") or is_revoked(claims["jti"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    email = claims.get("sub")
    if not email:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    user = db.query(User).filter(User.email == email).one_or_none()
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    # A password reset ends every session that started before it.
    if user.tokens_valid_after and claims.get("iat", 0) < user.tokens_valid_after.timestamp():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    return user
