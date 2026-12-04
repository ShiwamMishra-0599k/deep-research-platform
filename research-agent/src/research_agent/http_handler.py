"""HTTP/SSE handler — runs Deep Agent and streams checkpoints + final blocks."""
from __future__ import annotations

import asyncio
import datetime
import json
import logging
import re
import uuid
from typing import Any, AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel, Field

from langgraph.errors import GraphRecursionError

from research_agent.agent.graph import get_agent
from research_agent.agent.tools import NO_SEARCH
from research_agent.config import get_settings
from research_agent.blocks.block_formatter import ToolResult, format_blocks
from research_agent.blocks.checkpoint_formatter import format_tool_end, format_tool_start
from research_agent.blocks.follow_up_generator import generate_follow_ups

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.DOTALL | re.IGNORECASE)
_CLARIFICATION_PREFIX = "[CLARIFICATION]"


class HistoryEntry(BaseModel):
    role: str
    content: str


class ResearchRequest(BaseModel):
    query: str
    conversation_history: list[HistoryEntry] = Field(default_factory=list)


def _sse(event: str, data: Any) -> str:
    """Format an SSE message. data is JSON-serialized."""
    payload = json.dumps(data, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def _failed(what: str) -> str:
    """Log the real error with a ref id; the client only sees the ref."""
    ref = uuid.uuid4().hex[:12]
    logger.exception("%s ref=%s", what, ref)
    return _sse("error", {"status": "failed", "content": f"Research failed. Please try again. (ref {ref})"})


def _build_messages(req: ResearchRequest) -> list:
    messages: list = []
    for entry in req.conversation_history:
        if not entry.content:
            continue
        if entry.role == "user":
            messages.append(HumanMessage(content=entry.content))
        elif entry.role == "assistant":
            messages.append(AIMessage(content=entry.content))

    today = datetime.datetime.now(datetime.timezone.utc).strftime("%A, %d %B %Y")
    query = f"{req.query}\n\nContext:\nToday's date: {today}"
    messages.append(HumanMessage(content=query))
    return messages


def _extract_text(output) -> str:
    if output is None or not hasattr(output, "content"):
        return ""
    content = output.content
    if isinstance(content, str):
        return _THINK_RE.sub("", content).strip()
    if isinstance(content, list):
        text_parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return _THINK_RE.sub("", " ".join(p for p in text_parts if p.strip()).strip()).strip()
    return ""


async def stream_research(req: ResearchRequest) -> AsyncIterator[str]:
    """Run the agent, yield SSE events: checkpoint, blocks/clarification, done, error."""
    yield _sse("checkpoint", {
        "status": "in_progress",
        "content": "Researching your query...",
    })

    try:
        agent = await get_agent()
    except Exception:
        yield _failed("Agent init failed")
        return

    messages = _build_messages(req)
    final_text = ""
    tool_results: list[ToolResult] = []

    settings = get_settings()
    try:
        async with asyncio.timeout(settings.AGENT_TIMEOUT_SECONDS):
            async for event in agent.astream_events(
                {"messages": messages},
                # each model call + its tool run is 2 graph steps; AGENT_MAX_STEPS counts model calls
                config={"recursion_limit": 2 * settings.AGENT_MAX_STEPS + 1},
                version="v2",
            ):
                etype = event.get("event", "")

                if etype == "on_tool_start":
                    tool_name = event.get("name", "")
                    tool_input = event.get("data", {}).get("input", {})
                    if isinstance(tool_input, str):
                        tool_input = {"query": tool_input}
                    msg_text = format_tool_start(tool_name, tool_input)
                    if msg_text:
                        yield _sse("checkpoint", {
                            "status": "in_progress",
                            "content": msg_text,
                            "tool": tool_name,
                        })

                elif etype == "on_tool_end":
                    tool_name = event.get("name", "")
                    raw_output = event.get("data", {}).get("output")
                    tool_output = str(raw_output.content) if hasattr(raw_output, "content") else str(raw_output or "")
                    tool_input = event.get("data", {}).get("input", {})
                    if isinstance(tool_input, str):
                        tool_input = {"query": tool_input}

                    tool_results.append(ToolResult(
                        tool_name=tool_name, input=tool_input, output=tool_output,
                    ))

                    # Models ignore "don't retry": stop after 2 empty searches to save free-tier calls
                    if sum(r.output == NO_SEARCH for r in tool_results) >= 2:
                        logger.warning("Search unavailable; ending run early")
                        break

                    end_msg = format_tool_end(tool_name, tool_output)
                    if end_msg:
                        yield _sse("checkpoint", {
                            "status": "in_progress",
                            "content": end_msg,
                            "tool": tool_name,
                        })

                elif etype == "on_chat_model_end":
                    output = event.get("data", {}).get("output")
                    candidate = _extract_text(output)
                    if candidate:
                        final_text = candidate

    except GraphRecursionError:  # step budget used up: answer with what we have, not an error
        logger.warning("Agent step budget exhausted")
    except Exception:  # includes TimeoutError
        yield _failed("Agent stream failed")
        return

    if not final_text:
        final_text = "I couldn't find specific information for your query. Please try rephrasing."

    stripped = final_text.strip()
    if stripped.startswith(_CLARIFICATION_PREFIX):
        question = stripped[len(_CLARIFICATION_PREFIX):].strip()
        yield _sse("clarification", {"status": "completed", "content": question})
        yield _sse("done", {"status": "completed"})
        return

    try:
        research_response = format_blocks(final_text, tool_results, req.query)
        try:
            tool_names = list({r.tool_name for r in tool_results})
            follow_ups = await asyncio.wait_for(
                generate_follow_ups(req.query, final_text, tool_names),
                timeout=3.0,
            )
            research_response.follow_ups = follow_ups
        except Exception:
            logger.debug("Follow-up generation skipped")

        yield _sse("blocks", {
            "status": "completed",
            "data": research_response.model_dump(),
        })
    except Exception:
        yield _failed("Block formatting failed")
        return

    yield _sse("done", {"status": "completed"})
