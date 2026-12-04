import asyncio

import httpx

from research_agent.agent import tools

ITEMS = [{"title": "a", "text": "x", "url": "u1"}, {"title": "b", "text": "y", "url": "u2"}]


def _run(monkeypatch, handler, key="k"):
    monkeypatch.setattr(tools.settings, "NVIDIA_API_KEY", key)
    real = httpx.AsyncClient
    monkeypatch.setattr(tools.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return asyncio.run(tools._rank_format("q", ITEMS))


def test_rerank_reorders(monkeypatch):
    out = _run(monkeypatch, lambda r: httpx.Response(200, json={"rankings": [{"index": 0, "logit": 1}, {"index": 1, "logit": 5}]}))
    assert out.index("u2") < out.index("u1")


def test_rerank_failure_keeps_order(monkeypatch):
    out = _run(monkeypatch, lambda r: httpx.Response(500))
    assert out.index("u1") < out.index("u2")


def test_no_key_skips_call(monkeypatch):
    def boom(r):
        raise AssertionError("called")
    out = _run(monkeypatch, boom, key="")
    assert "u1" in out
