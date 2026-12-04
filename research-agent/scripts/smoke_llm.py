"""Server-side smoke test: one streaming call + one tool-calling round trip on MAIN_MODEL.

Run from research-agent/:  PYTHONPATH=src python scripts/smoke_llm.py
Reads NVIDIA_API_KEY from .env; prints results only, never the key.
"""
import asyncio
import sys

from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool

from research_agent.config import get_settings
from research_agent.llm_client import build_chat_model, mask, nvidia_enabled


@tool
def get_time_in_city(city: str) -> str:
    """Return the current local time in a city."""
    return f"It is 14:05 in {city}."


async def main() -> int:
    if not nvidia_enabled():
        print("NVIDIA_API_KEY / MAIN_MODEL not set in .env")
        return 1
    llm = build_chat_model("writer")
    print("model:", get_settings().MAIN_MODEL)

    text, chunks = "", 0
    async for c in llm.astream("Reply with exactly: pong"):
        chunks += 1
        text += c.content if isinstance(c.content, str) else ""
    print(f"stream: {chunks} chunks, text={text.strip()[:60]!r}")

    bound = llm.bind_tools([get_time_in_city])
    msgs = [HumanMessage("What time is it in Paris? Use the tool.")]
    ai = await bound.ainvoke(msgs)
    print("tool_calls:", [(t["name"], t["args"]) for t in ai.tool_calls],
          "| reasoning kept:", bool(ai.additional_kwargs.get("reasoning_content")))
    if not ai.tool_calls:
        return 2
    msgs += [ai, ToolMessage(get_time_in_city.invoke(ai.tool_calls[0]["args"]), tool_call_id=ai.tool_calls[0]["id"])]
    final = await bound.ainvoke(msgs)
    print("final:", str(final.content)[:120])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except Exception as e:
        print("FAILED:", mask(f"{type(e).__name__}: {e}"))
        sys.exit(3)
