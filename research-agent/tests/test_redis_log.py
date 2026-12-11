"""The Redis password must never reach the logs."""
import logging
from types import SimpleNamespace

import pytest

from research_agent.infrastructure import redis_client


class _FakeRedis:
    async def ping(self):
        return True


@pytest.mark.asyncio
async def test_connect_does_not_log_password(monkeypatch, caplog):
    monkeypatch.setattr(redis_client, "settings", SimpleNamespace(REDIS_URL="redis://:s3cr3t-pw@redis:6379/2"))
    monkeypatch.setattr(redis_client.aioredis, "from_url", lambda *a, **k: _FakeRedis())
    monkeypatch.setattr(redis_client, "_redis", None)  # restored after the test, so the fake never leaks
    with caplog.at_level(logging.INFO, logger=redis_client.logger.name):
        await redis_client.connect_redis()
    assert "s3cr3t-pw" not in caplog.text
    assert "redis:6379 db 2" in caplog.text
