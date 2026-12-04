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


def test_falls_back_on_503_after_retries(cfg, monkeypatch):
    monkeypatch.setattr(cfg, "FALLBACK_MODEL", "mistralai/fallback")
    monkeypatch.setattr(cfg, "LLM_MAX_RETRIES", 0)
    seen = []

    def handler(req):
        model = __import__("json").loads(req.content)["model"]
        seen.append(model)
        if model == cfg.MAIN_MODEL:
            return httpx.Response(503, json={"error": "down"})
        return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "from fallback"}}]})

    m = llm_client.build_chat_model("writer")
    m.streaming = False
    m.fallback.streaming = False
    for mm in (m, m.fallback):
        mm.root_async_client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=cfg.NVIDIA_BASE_URL)
    out = asyncio.run(m.ainvoke("hi"))
    assert out.content == "from fallback" and seen == [cfg.MAIN_MODEL, "mistralai/fallback"]
