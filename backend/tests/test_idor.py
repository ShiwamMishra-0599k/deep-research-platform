"""One user must not reach another's data. Real SQL (SQLite), so the ownership filters are exercised."""
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Conversation, Message, User
from app.security import issue_token


@compiles(JSONB, "sqlite")
def _jsonb_on_sqlite(*_, **__):
    return "JSON"


@pytest.fixture
def world():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine, expire_on_commit=False)
    now = datetime.now(timezone.utc)
    owner, other = (
        User(id=uuid.uuid4(), email=f"{n}@example.com", name=n, password_hash="x", email_verified_at=now)
        for n in ("owner", "other")
    )
    conv = Conversation(id=uuid.uuid4(), user_id=owner.id, title="private")
    db.add_all([owner, other, conv, Message(conversation_id=conv.id, role="USER", content="secret question")])
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    auth = lambda u: {"Authorization": f"Bearer {issue_token(u)}"}
    yield TestClient(app), db, conv, auth(owner), auth(other)
    app.dependency_overrides.clear()
    db.close()


@pytest.mark.parametrize(
    "method,suffix,body",
    [
        ("GET", "", None),
        ("GET", "/messages", None),
        ("PATCH", "", {"title": "hijacked"}),
        ("DELETE", "", None),
        ("POST", "/query", {"query": "q"}),
    ],
)
def test_other_user_gets_404_and_changes_nothing(world, method, suffix, body):
    client, db, conv, _, other = world
    r = client.request(method, f"/api/conversations/{conv.id}{suffix}", json=body, headers=other)
    assert r.status_code == 404
    assert "secret question" not in r.text
    db.expire_all()
    assert db.get(Conversation, conv.id).title == "private"
    assert db.query(Message).count() == 1


def test_list_shows_only_own_conversations(world):
    client, _, conv, owner, other = world
    assert client.get("/api/conversations", headers=other).json() == []
    assert [c["id"] for c in client.get("/api/conversations", headers=owner).json()] == [str(conv.id)]


def test_owner_can_read_messages(world):
    client, _, conv, owner, _ = world
    r = client.get(f"/api/conversations/{conv.id}/messages", headers=owner)
    assert r.status_code == 200 and r.json()[0]["content"] == "secret question"
