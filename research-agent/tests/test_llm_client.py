import asyncio

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from research_agent import llm_client
from research_agent.config import get_settings

KEY = "nvapi-FAKE-test-only-000000"


@pytest.fixture
def cfg(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "NVIDIA_API_KEY", KEY)
    monkeypatch.setattr(s, "FALLBACK_MODEL", "")
    return s


def test_mask_hides_key_and_nvapi_shapes(cfg):
    out = llm_client.mask(f"Authorization: Bearer {KEY} other nvapi-FAKEFAKEFAKE")
    assert KEY not in out and "FAKEFAKEFAKE" not in out and "nvapi-" in out


def test_reasoning_effort_and_max_tokens_per_role(cfg):
    w, c = llm_client.build_chat_model("writer"), llm_client.build_chat_model("checker")
    assert w.extra_body == {"reasoning_effort": "high"} and w.max_tokens == 12000
    assert c.extra_body == {"reasoning_effort": "low"} and c.max_tokens == 512
    assert w.openai_api_base == "https://integrate.api.nvidia.com/v1"


def test_reasoning_content_round_trips_into_next_request(cfg):
    m = llm_client.build_chat_model("writer")
    history = [
        HumanMessage("q"),
        AIMessage("", tool_calls=[{"id": "c1", "name": "web_search", "args": {"query": "x"}}],
                  additional_kwargs={"reasoning_content": "thinking..."}),
        ToolMessage("result", tool_call_id="c1"),
    ]
    payload = m._get_request_payload(history)
    assistant = [d for d in payload["messages"] if d["role"] == "assistant"][0]
    assert assistant["reasoning_content"] == "thinking..."
    tool = [d for d in payload["messages"] if d["role"] == "tool"][0]
    assert tool["tool_call_id"] == "c1"


def test_fallback_model_gets_no_reasoning_fields(cfg, monkeypatch):
    monkeypatch.setattr(cfg, "FALLBACK_MODEL", "mistralai/fallback")
    m = llm_client.build_chat_model("writer")
    assert m.fallback.model_name == "mistralai/fallback" and m.fallback.extra_body is None
    payload = m.fallback._get_request_payload([AIMessage("a", additional_kwargs={"reasoning_content": "r"})])
    assert "reasoning_content" not in payload["messages"][0]


def _ok(model, text):
    return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 0, "model": model,
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]})


def _wire(cfg, monkeypatch, primary_replies):
    """Primary answers from `primary_replies` in order; fallback always answers. Returns (model, seen)."""
    import json
    monkeypatch.setattr(cfg, "FALLBACK_MODEL", "mistralai/fallback")
    seen, replies = [], list(primary_replies)

    def handler(req):
        model = json.loads(req.content)["model"]
        seen.append(model)
        if model == cfg.MAIN_MODEL:
            return replies.pop(0)
        return _ok(model, "from fallback")

    m = llm_client.build_chat_model("writer")
    m.streaming = m.fallback.streaming = False
    m.overload_delay = 0
    for mm in (m, m.fallback):
        mm.root_async_client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=cfg.NVIDIA_BASE_URL)
    return m, seen


def test_503_retries_once_then_falls_back(cfg, monkeypatch):
    down = lambda: httpx.Response(503, json={"message": "Overloaded"})
    m, seen = _wire(cfg, monkeypatch, [down(), down(), down()])
    out = asyncio.run(m.ainvoke("hi"))
    assert out.content == "from fallback"
    assert seen == [cfg.MAIN_MODEL, cfg.MAIN_MODEL, "mistralai/fallback"]


def test_503_then_ok_stays_on_primary(cfg, monkeypatch):
    m, seen = _wire(cfg, monkeypatch, [httpx.Response(503, json={}), _ok(cfg.MAIN_MODEL, "kimi")])
    assert asyncio.run(m.ainvoke("hi")).content == "kimi" and "mistralai/fallback" not in seen


def test_429_backs_off_longer_and_stays_on_primary(cfg, monkeypatch):
    sleeps = []
    real_next = llm_client.KimiChat._next_delay

    def spy(self, e, attempt, overload_retried):
        d = real_next(self, e, attempt, overload_retried)
        sleeps.append(d)
        return 0 if d is not None else None  # record the policy's delay, don't actually wait

    monkeypatch.setattr(llm_client.KimiChat, "_next_delay", spy)
    limited = lambda: httpx.Response(429, json={"message": "rate"})
    m, seen = _wire(cfg, monkeypatch, [limited(), limited(), limited(), _ok(cfg.MAIN_MODEL, "kimi")])
    assert asyncio.run(m.ainvoke("hi")).content == "kimi"
    assert seen.count(cfg.MAIN_MODEL) == 4 and "mistralai/fallback" not in seen
    assert sleeps[0] <= 1 and sleeps[2] >= 2  # 1s*jitter, then 4s*jitter: backoff grows
