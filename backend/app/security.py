import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings
from .models import User

_ALG = "HS256"


def _pw_bytes(plain: str) -> bytes:
    # bcrypt reads at most 72 bytes; passlib truncated the same way, so old hashes still match
    return plain.encode()[:72]


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(_pw_bytes(plain), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_pw_bytes(plain), hashed.encode())
    except ValueError:  # malformed stored hash
        return False


def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.email,
        "uid": str(user.id),
        "name": user.name,
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expiration_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALG)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token, settings.jwt_secret, algorithms=[_ALG], options={"require": ["exp", "jti", "sub"]}
        )
    except jwt.PyJWTError:
        return None
