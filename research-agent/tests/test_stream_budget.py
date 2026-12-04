"""The agent must end cleanly (not 'Research failed') when search is down or the step budget runs out."""
import types

from langgraph.errors import GraphRecursionError

from research_agent import http_handler as h
from research_agent.agent.tools import NO_SEARCH



def _agent(events, then=None):
    async def astream_events(*a, **k):
        for e in events:
            yield e
        if then:
            raise then
    return types.SimpleNamespace(astream_events=astream_events)


async def _run(monkeypatch, agent):
    async def get_agent():
        return agent
    monkeypatch.setattr(h, "get_agent", get_agent)
    monkeypatch.setattr(h, "format_blocks", lambda text, *_: types.SimpleNamespace(follow_ups=None, model_dump=lambda: {"text": text}))
    async def no_follow_ups(*a):
        return []
    monkeypatch.setattr(h, "generate_follow_ups", no_follow_ups)
    return "".join([c async for c in h.stream_research(h.ResearchRequest(query="q"))])


def _search_end():
    return {"event": "on_tool_end", "name": "web_search", "data": {"output": NO_SEARCH, "input": {"query": "q"}}}


async def test_stops_after_two_empty_searches(monkeypatch):
    out = await _run(monkeypatch, _agent([_search_end(), _search_end(), _search_end()]))
    assert "event: done" in out and "error" not in out and out.count(NO_SEARCH) == 0


async def test_budget_exhaustion_is_not_an_error(monkeypatch):
    out = await _run(monkeypatch, _agent([], then=GraphRecursionError("limit")))
    assert "event: done" in out and "event: error" not in out
