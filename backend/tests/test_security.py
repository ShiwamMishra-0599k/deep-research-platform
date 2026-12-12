import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
import redis
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import limits
from app.config import Settings
from app.db import get_db
from app.main import app
from app.models import User
from app.security import hash_password, issue_token

GOOD = dict(
    database_url="postgresql+psycopg://lumen:strong-pw-123@db/lumen",
    redis_url="redis://r",
    jwt_secret="s" * 40,
    internal_api_key="k" * 40,
    smtp_host="mail",
)


# ── startup secret checks ──────────────────────────────────────
@pytest.mark.parametrize(
    "override",
    [
        {"jwt_secret": "short"},
        {"jwt_secret": "change-me-in-prod-use-a-long-random-string-at-least-32-bytes"},
        {"internal_api_key": "short"},
        {"database_url": "postgresql+psycopg://lumen:lumen@db/lumen"},
        {"database_url": "postgresql+psycopg://lumen@db/lumen"},
        {"jwt_expiration_minutes": 0},
    ],
)
def test_weak_settings_refused(override):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**GOOD, **override})


def test_strong_settings_accepted():
    Settings(_env_file=None, **GOOD)


def test_missing_secret_refused(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


# ── rate limiter ───────────────────────────────────────────────
def test_hit_allows_up_to_limit_then_429():
    for _ in range(3):
        limits.hit("t", 3, 60)
    with pytest.raises(HTTPException) as e:
        limits.hit("t", 3, 60)
    assert e.value.status_code == 429


def test_hit_fails_closed_when_redis_down(monkeypatch):
    broken = MagicMock()
    broken.pipeline.side_effect = redis.ConnectionError()
    monkeypatch.setattr(limits, "r", broken)
    with pytest.raises(HTTPException) as e:
        limits.hit("t", 3, 60)
    assert e.value.status_code == 503


# ── auth via HTTP ──────────────────────────────────────────────
@pytest.fixture
def user():
    return User(id=uuid.uuid4(), email="a@example.com", name="A", password_hash=hash_password("correct-password"),
                email_verified_at=datetime.now(timezone.utc))


@pytest.fixture
def client(user):
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = user
    db.get.return_value = user
    db.refresh.side_effect = lambda o: setattr(o, "created_at", o.created_at or datetime.now(timezone.utc))
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_header_token_works(client, user):
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {issue_token(user)}"})
    assert r.status_code == 200


def test_query_param_token_rejected(client, user):
    r = client.get(f"/api/auth/me?token={issue_token(user)}")
    assert r.status_code == 401


def test_forged_token_rejected(client, user):
    import jwt

    forged = jwt.encode({"sub": user.email, "jti": "x", "exp": 9999999999}, "wrong-secret" * 4)
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_alg_none_token_rejected(client, user):
    import base64, json

    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    token = f'{b64({"alg": "none", "typ": "JWT"})}.{b64({"sub": user.email, "jti": "x", "exp": 9999999999})}.'
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_logout_revokes_token(client, user):
    h = {"Authorization": f"Bearer {issue_token(user)}"}
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/auth/me", headers=h).status_code == 401


@pytest.fixture
def no_ip_limit(monkeypatch):
    """Isolate the per-email rules from the separate per-IP login limit."""
    from app.config import settings

    monkeypatch.setattr(settings, "login_per_minute_per_ip", 1000)


def test_login_failures_lock_attacker_not_victim(client, no_ip_limit, monkeypatch):
    bad = {"email": "a@example.com", "password": "wrong-password"}
    good = {"email": "a@example.com", "password": "correct-password"}
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    # even the right password is refused from the locked email+IP pair: no free guesses
    assert client.post("/api/auth/login", json=good).status_code == 429
    # the victim on another IP is not locked out
    monkeypatch.setattr("app.routers.auth.client_ip", lambda _: "203.0.113.9")
    assert client.post("/api/auth/login", json=good).status_code == 200


def test_login_success_resets_failures(client, no_ip_limit):
    bad = {"email": "a@example.com", "password": "wrong-password"}
    good = {"email": "a@example.com", "password": "correct-password"}
    for _ in range(9):
        client.post("/api/auth/login", json=bad)
    assert client.post("/api/auth/login", json=good).status_code == 200
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(10)]
    assert codes == [401] * 10  # counter started over after the success


def test_login_per_ip_limit(client):
    bad = {"email": "a@example.com", "password": "wrong-password"}
    codes = [client.post("/api/auth/login", json={**bad, "email": f"u{i}@example.com"}).status_code for i in range(11)]
    assert codes == [401] * 10 + [429]


def test_query_rate_limited_per_user(client, user, monkeypatch):
    async def no_stream(*_):
        return
        yield

    from app.config import settings

    monkeypatch.setattr(settings, "global_query_per_day", 500)  # isolate the per-user limit
    monkeypatch.setattr("app.routers.research._owned", lambda *a: MagicMock(title="t"))
    monkeypatch.setattr("app.routers.research.stream_research", no_stream)
    monkeypatch.setattr("app.routers.research.SessionLocal", MagicMock())
    h = {"Authorization": f"Bearer {issue_token(user)}"}
    url = f"/api/conversations/{uuid.uuid4()}/query"
    codes = [client.post(url, json={"query": "q"}, headers=h).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_stream_error_does_not_leak_details(client, user, monkeypatch):
    async def boom(*_):
        raise RuntimeError("secret internal detail")
        yield

    monkeypatch.setattr("app.routers.research._owned", lambda *a: MagicMock(title="t"))
    monkeypatch.setattr("app.routers.research.stream_research", boom)
    h = {"Authorization": f"Bearer {issue_token(user)}"}
    r = client.post(f"/api/conversations/{uuid.uuid4()}/query", json={"query": "q"}, headers=h)
    assert "secret internal detail" not in r.text and "ref " in r.text


def test_global_cap_defaults_to_two_per_day():
    from app.config import Settings

    assert Settings.model_fields["global_query_per_day"].default == 2


def test_global_daily_cap(client, monkeypatch):
    from app.config import settings

    async def no_stream(*_):
        return
        yield

    monkeypatch.setattr(settings, "global_query_per_day", 2)
    monkeypatch.setattr("app.routers.research._owned", lambda *a: MagicMock(title="t"))
    monkeypatch.setattr("app.routers.research.stream_research", no_stream)
    monkeypatch.setattr("app.routers.research.SessionLocal", MagicMock())
    codes = []
    for _ in range(3):  # three different users, one query each
        u = User(id=uuid.uuid4(), email="x@example.com", name="X", password_hash="x")
        h = {"Authorization": f"Bearer {issue_token(u)}"}
        codes.append(client.post(f"/api/conversations/{uuid.uuid4()}/query", json={"query": "q"}, headers=h).status_code)
    assert codes == [200, 200, 429]


def test_password_hashing_handles_long_and_bad_input():
    from app.security import hash_password, verify_password

    long_pw = "p" * 128  # max allowed by LoginRequest; bcrypt itself rejects > 72 bytes
    h = hash_password(long_pw)
    assert verify_password(long_pw, h)
    assert not verify_password("wrong", h)
    assert not verify_password(long_pw, "not-a-bcrypt-hash")


def test_token_without_jti_rejected(client, user):
    import jwt
    from app.config import settings

    t = jwt.encode({"sub": user.email, "exp": 9999999999}, settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401


def test_readiness_reports_failures_without_details(client, monkeypatch):
    import app.main as main

    def boom():
        raise RuntimeError("password=supersecret host=db")

    monkeypatch.setattr(main, "_db_ping", boom)
    monkeypatch.setattr(main.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    r = client.get("/health/ready")
    assert r.status_code == 503
    assert r.json()["checks"] == {"db": "error", "redis": "ok", "agent": "error"}
    assert "supersecret" not in r.text


def test_register_per_ip_limit(client, monkeypatch):
    monkeypatch.setattr("app.mailer.account_exists", lambda *a: None)  # the mocked db "finds" every email
    codes = [
        client.post("/api/auth/register", json={"email": f"n{i}@example.com", "password": "long-enough-pw", "name": "N"}).status_code
        for i in range(6)
    ]
    assert codes == [202] * 5 + [429]


def test_expired_token_rejected(client, user):
    import jwt
    from app.config import settings

    t = jwt.encode({"sub": user.email, "jti": "x", "exp": 1}, settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401
