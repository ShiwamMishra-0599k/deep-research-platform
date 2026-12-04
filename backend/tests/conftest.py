import os

# Valid settings before the app is imported (secrets are required, no defaults).
os.environ.update(
    DATABASE_URL="postgresql+psycopg://lumen:test-db-password@localhost:5433/lumen",
    REDIS_URL="redis://localhost:6379/1",
    JWT_SECRET="t" * 48,
    INTERNAL_API_KEY="k" * 48,
    SMTP_HOST="localhost",
)

import fakeredis  # noqa: E402
import pytest  # noqa: E402

from app import limits  # noqa: E402


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(limits, "r", fake)
    return fake
