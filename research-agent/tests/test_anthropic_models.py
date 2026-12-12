"""Anthropic path: Sonnet answers, Haiku runs sub-agents and follow-ups. No network call is made."""
from types import SimpleNamespace

import pytest

from research_agent.agent import graph
from research_agent.blocks import follow_up_generator


def _settings(**kw):
    base = dict(ANTHROPIC_API_KEY="sk-ant-test", ANTHROPIC_MAIN_MODEL="claude-sonnet-5-5",
                ANTHROPIC_SUB_MODEL="claude-haiku-5-5", LLM_TEMPERATURE=0.3, LLM_TIMEOUT_SECONDS=30)
    return SimpleNamespace(**{**base, **kw})


def test_main_model_is_sonnet(monkeypatch):
    monkeypatch.setattr(graph, "settings", _settings())
    assert graph._build_model().model == "claude-sonnet-5-5"


def test_no_temperature_is_sent(monkeypatch):
    """Claude 5.5 raises on a non-default temperature, so the payload must not carry one."""
    monkeypatch.setattr(graph, "settings", _settings())
    m = graph._build_model()
    m._assert_valid_model_configuration(m._get_request_payload([("user", "hi")]))  # raised before the fix


@pytest.mark.asyncio
async def test_subagent_is_haiku(monkeypatch):
    seen = {}
    monkeypatch.setattr(graph, "settings", _settings())
    monkeypatch.setattr(graph, "_agent", None)  # restored after the test
    monkeypatch.setattr("deepagents.create_deep_agent", lambda **kw: seen.update(kw) or object())
    await graph.get_agent()
    sub = seen["subagents"][0]
    assert sub["name"] == "general-purpose" and sub["model"].model == "claude-haiku-5-5"
    assert seen["model"].model == "claude-sonnet-5-5"


@pytest.mark.asyncio
async def test_follow_ups_use_haiku(monkeypatch):
    used = {}

    class _Llm:
        async def ainvoke(self, _):
            return SimpleNamespace(content=[{"type": "text", "text": 'ok {"follow_ups": [{"label": "A", "query": "q"}]}'}])

    monkeypatch.setattr(follow_up_generator, "get_settings", lambda: _settings())
    monkeypatch.setattr(follow_up_generator, "build_anthropic", lambda s, m, max_tokens=0: used.update(m=m) or _Llm())
    out = await follow_up_generator.generate_follow_ups("q", "answer", ["web_search"])
    assert used["m"] == "claude-haiku-5-5" and out[0].label == "A"
