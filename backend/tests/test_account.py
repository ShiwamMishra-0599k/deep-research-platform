"""M3: verification, password reset, enumeration-safe sign-up, account deletion."""
import time
from datetime import datetime, timezone

import pytest

from app import mailer
from app.limits import consume_link_token, issue_link_token
from app.security import issue_token, verify_password

from .test_security import client, user  # noqa: F401  shared fixtures


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: sent.append((to, subject, body)))
    return sent


def _token_from(body: str) -> str:
    return body.split("#token=")[1].split()[0]


def test_link_token_works_once():
    t = issue_link_token("verify", "uid-1", 60)
    assert consume_link_token("verify", t) == "uid-1"
    assert consume_link_token("verify", t) is None
    assert consume_link_token("reset", issue_link_token("verify", "x", 60)) is None  # kinds don't mix


def test_signup_does_not_reveal_existing_accounts(client, user, outbox):  # noqa: F811
    body = {"email": user.email, "password": "another-password", "name": "Mallory"}
    existing = client.post("/api/auth/register", json=body)
    from app.db import get_db
    db = client.app.dependency_overrides[get_db]()
    db.query.return_value.filter.return_value.one_or_none.return_value = None
    new = client.post("/api/auth/register", json={**body, "email": "new@example.com"})
    assert existing.status_code == new.status_code == 202
    assert existing.json() == new.json()
    subjects = [s for _, s, _ in outbox]
    assert subjects == ["You already have a Lumen account", "Confirm your Lumen email"]
    assert all("Mallory" not in b for _, _, b in outbox)  # user text never goes into our emails


def test_unverified_user_cannot_log_in_until_verified(client, user, outbox):  # noqa: F811
    user.email_verified_at = None
    creds = {"email": user.email, "password": "correct-password"}
    assert client.post("/api/auth/login", json=creds).status_code == 403
    t = issue_link_token("verify", str(user.id), 60)
    assert client.post("/api/auth/verify-email", json={"token": t}).status_code == 204
    assert user.email_verified_at is not None
    assert client.post("/api/auth/login", json=creds).status_code == 200
    assert client.post("/api/auth/verify-email", json={"token": t}).status_code == 400  # used up


def test_wrong_password_on_unverified_account_is_plain_401(client, user):  # noqa: F811
    user.email_verified_at = None
    r = client.post("/api/auth/login", json={"email": user.email, "password": "nope-nope"})
    assert r.status_code == 401


def test_forgot_password_same_answer_for_unknown_email(client, user, outbox):  # noqa: F811
    known = client.post("/api/auth/password/forgot", json={"email": user.email})
    from app.db import get_db
    client.app.dependency_overrides[get_db]().query.return_value.filter.return_value.one_or_none.return_value = None
    unknown = client.post("/api/auth/password/forgot", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert len(outbox) == 1 and outbox[0][0] == user.email


def test_reset_password_changes_hash_and_ends_old_sessions(client, user, outbox):  # noqa: F811
    old = issue_token(user)
    time.sleep(1.1)  # iat has 1 s resolution
    client.post("/api/auth/password/forgot", json={"email": user.email})
    t = _token_from(outbox[0][2])
    r = client.post("/api/auth/password/reset", json={"token": t, "password": "brand-new-password"})
    assert r.status_code == 204
    assert verify_password("brand-new-password", user.password_hash)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    time.sleep(1.1)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {issue_token(user)}"}).status_code == 200
    again = client.post("/api/auth/password/reset", json={"token": t, "password": "x" * 10})
    assert again.status_code == 400


def test_mail_rate_limited_per_address(client, user, outbox):  # noqa: F811
    codes = [client.post("/api/auth/password/forgot", json={"email": user.email}).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]
    assert len(outbox) == 3


def test_delete_account_needs_password_and_revokes_token(client, user):  # noqa: F811
    from app.db import get_db
    db = client.app.dependency_overrides[get_db]()
    h = {"Authorization": f"Bearer {issue_token(user)}"}
    assert client.request("DELETE", "/api/auth/me", json={"password": "wrong"}, headers=h).status_code == 403
    db.delete.assert_not_called()
    assert client.request("DELETE", "/api/auth/me", json={"password": "correct-password"}, headers=h).status_code == 204
    db.delete.assert_called_once_with(user)
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_mailer_failure_is_logged_not_raised(monkeypatch, caplog):
    import smtplib

    monkeypatch.undo()  # real send, with a broken SMTP
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("refused")))
    mailer.send("a@example.com", "s", "b")
    assert "sending email failed" in caplog.text
