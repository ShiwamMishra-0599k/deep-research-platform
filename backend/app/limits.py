"""Redis-backed rate limits, cost caps and token revocation. Fails closed if Redis is down."""
import hashlib
import logging
import secrets
import time

import redis
from fastapi import HTTPException, Request, status

from .config import settings

log = logging.getLogger(__name__)
r = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=2)


def _unavailable() -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Service temporarily unavailable")


def _too_many(window_s: int) -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Too many requests. Please try again later.",
        headers={"Retry-After": str(window_s)},
    )


def _key(name: str, window_s: int) -> str:
    return f"rl:{name}:{int(time.time() // window_s)}"


def client_ip(request: Request) -> str:
    # Real client IP only when uvicorn trusts the proxy (FORWARDED_ALLOW_IPS, see docker-compose).
    return request.client.host if request.client else "unknown"


def record(name: str, window_s: int) -> int:
    """Add one event to the current fixed window and return the window's count."""
    try:
        pipe = r.pipeline()
        pipe.incr(key := _key(name, window_s))
        pipe.expire(key, window_s)
        count, _ = pipe.execute()
        return count
    except redis.RedisError:
        log.exception("rate limiter unavailable")
        raise _unavailable()


def count(name: str, window_s: int) -> int:
    try:
        return int(r.get(_key(name, window_s)) or 0)
    except redis.RedisError:
        log.exception("rate limiter unavailable")
        raise _unavailable()


def reset(name: str, window_s: int) -> None:
    try:
        r.delete(_key(name, window_s))
    except redis.RedisError:
        log.exception("rate limiter unavailable")
        raise _unavailable()


def hit(name: str, limit: int, window_s: int) -> None:
    """Count this request; raise 429 once `limit` is exceeded within the window."""
    if record(name, window_s) > limit:
        raise _too_many(window_s)


def ensure_below(name: str, limit: int, window_s: int) -> None:
    """Raise 429 if `limit` events were already recorded (does not count this request)."""
    if count(name, window_s) >= limit:
        raise _too_many(window_s)


def revoke_token(jti: str, ttl_s: int) -> None:
    try:
        r.set(f"auth:revoked:{jti}", 1, ex=max(ttl_s, 1))
    except redis.RedisError:
        log.exception("token revocation failed")
        raise _unavailable()


def is_revoked(jti: str) -> bool:
    try:
        return bool(r.exists(f"auth:revoked:{jti}"))
    except redis.RedisError:
        log.exception("revocation check failed")
        raise _unavailable()


def _link_key(kind: str, token: str) -> str:
    # Only a hash is stored: a Redis dump does not hand out working links.
    return f"link:{kind}:{hashlib.sha256(token.encode()).hexdigest()}"


def issue_link_token(kind: str, value: str, ttl_s: int) -> str:
    token = secrets.token_urlsafe(32)
    try:
        r.set(_link_key(kind, token), value, ex=ttl_s)
    except redis.RedisError:
        log.exception("link token store failed")
        raise _unavailable()
    return token


def consume_link_token(kind: str, token: str) -> str | None:
    """Return the stored value and delete it, so each link works exactly once."""
    try:
        return r.getdel(_link_key(kind, token))
    except redis.RedisError:
        log.exception("link token lookup failed")
        raise _unavailable()
