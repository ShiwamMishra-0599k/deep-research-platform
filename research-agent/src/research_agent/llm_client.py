"""The one server-side client for NVIDIA-hosted LLMs (Kimi main model, optional fallback).

Rate limit, retries (openai SDK: exponential backoff + jitter on 429/5xx), fallback model,
reasoning_content round-trip and per-call logging live here. Nothing in this module may
log or return the API key.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any

import openai
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_openai import ChatOpenAI

from research_agent.config import Settings, get_settings

logger = logging.getLogger(__name__)

_limiters: dict[str, InMemoryRateLimiter] = {}


def mask(text: object, key: str | None = None) -> str:
    """Hide the API key (and anything shaped like one) in text that may be logged."""
    out = str(text)
    key = key if key is not None else get_settings().NVIDIA_API_KEY
    if key:
        out = out.replace(key, f"{key[:5]}****{key[-3:]}")
    return re.sub(r"nvapi-[A-Za-z0-9_\-]{6,}", "nvapi-****", out)


def _is_transient(exc: BaseException) -> bool:
    return isinstance(exc, (openai.RateLimitError, openai.APIConnectionError, openai.APITimeoutError)) or (
        isinstance(exc, openai.APIStatusError) and exc.status_code >= 500
    )


class LLMLog(BaseCallbackHandler):
    """One log line per call: model, role, latency, time-to-first-token, token usage."""

    def __init__(self, role: str, model: str, key: str):
        self.role, self.model, self.key = role, model, key
        self._t0: dict[Any, float] = {}
        self._first: dict[Any, float] = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self._t0[run_id] = time.monotonic()

    def on_llm_new_token(self, token, *, run_id, **kwargs):
        self._first.setdefault(run_id, time.monotonic())

    def on_llm_end(self, response, *, run_id, **kwargs):
        t0 = self._t0.pop(run_id, None)
        first = self._first.pop(run_id, None)
        usage = {}
        try:
            usage = response.generations[0][0].message.usage_metadata or {}
        except Exception:  # usage is best-effort logging only
            pass
        if t0 is not None:
            logger.info(
                "llm model=%s role=%s latency=%.2fs ttft=%s tokens_in=%s tokens_out=%s",
                self.model, self.role, time.monotonic() - t0,
                f"{first - t0:.2f}s" if first else "n/a",
                usage.get("input_tokens"), usage.get("output_tokens"),
            )

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._t0.pop(run_id, None)
        self._first.pop(run_id, None)
        logger.warning("llm model=%s role=%s error=%s", self.model, self.role, mask(f"{type(error).__name__}: {error}", self.key))


class KimiChat(ChatOpenAI):
    """ChatOpenAI that keeps `reasoning_content` between tool turns and falls back on outage."""

    fallback: Any = None
    keep_reasoning: bool = True

    # -- reasoning_content: provider -> message -> next request -------------------------
    def _create_chat_result(self, response, generation_info=None):
        result = super()._create_chat_result(response, generation_info)
        try:
            choices = response["choices"] if isinstance(response, dict) else response.model_dump()["choices"]
            for gen, ch in zip(result.generations, choices):
                rc = (ch.get("message") or {}).get("reasoning_content")
                if rc:
                    gen.message.additional_kwargs["reasoning_content"] = rc
        except Exception:  # missing reasoning is fine
            pass
        return result

    def _convert_chunk_to_generation_chunk(self, chunk, default_chunk_class, base_generation_info):
        gen = super()._convert_chunk_to_generation_chunk(chunk, default_chunk_class, base_generation_info)
        if gen is not None:
            choices = chunk.get("choices") or []
            rc = (choices[0].get("delta") or {}).get("reasoning_content") if choices else None
            if rc:
                gen.message.additional_kwargs["reasoning_content"] = rc
        return gen

    def _get_request_payload(self, input_, *, stop=None, **kwargs):
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        if self.keep_reasoning and "messages" in payload:
            msgs = self._convert_input(input_).to_messages()
            for src, dst in zip(msgs, payload["messages"]):
                if isinstance(src, AIMessage) and src.additional_kwargs.get("reasoning_content"):
                    dst["reasoning_content"] = src.additional_kwargs["reasoning_content"]
        return payload

    # -- fallback after the SDK's own retries are used up -------------------------------
    # shortcut: async only (the agent is async); add _generate/_stream if sync use appears.
    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        try:
            return await super()._agenerate(messages, stop, run_manager, **kwargs)
        except Exception as e:
            if self.fallback is None or not _is_transient(e):
                raise
            logger.warning("llm primary %s failed (%s); using fallback %s", self.model_name, type(e).__name__, self.fallback.model_name)
            return await self.fallback._agenerate(messages, stop, run_manager, **kwargs)

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        started = False
        try:
            async for chunk in super()._astream(messages, stop, run_manager, **kwargs):
                started = True
                yield chunk
        except Exception as e:
            if started or self.fallback is None or not _is_transient(e):
                raise
            logger.warning("llm primary %s failed (%s); using fallback %s", self.model_name, type(e).__name__, self.fallback.model_name)
            async for chunk in self.fallback._astream(messages, stop, run_manager, **kwargs):
                yield chunk


def nvidia_enabled(s: Settings | None = None) -> bool:
    s = s or get_settings()
    return bool(s.NVIDIA_API_KEY and s.MAIN_MODEL)


def _role(s: Settings, role: str) -> tuple[str, int]:
    return {
        "writer": (s.WRITER_EFFORT, s.WRITER_MAX_TOKENS),
        "checker": (s.CHECKER_EFFORT, s.CHECKER_MAX_TOKENS),
    }[role]


def _make(s: Settings, model: str, role: str, *, reasoning: bool, fallback: KimiChat | None) -> KimiChat:
    effort, max_tokens = _role(s, role)
    limiter = _limiters.setdefault(
        model, InMemoryRateLimiter(requests_per_second=s.LLM_RATE_PER_MIN / 60, max_bucket_size=s.LLM_RATE_PER_MIN)
    )
    return KimiChat(
        model=model,
        api_key=s.NVIDIA_API_KEY,
        base_url=s.NVIDIA_BASE_URL,
        temperature=s.LLM_TEMPERATURE,
        max_tokens=max_tokens,
        max_retries=s.LLM_MAX_RETRIES,
        timeout=s.LLM_TIMEOUT_SECONDS,
        streaming=True,
        stream_usage=True,
        rate_limiter=limiter,
        extra_body={"reasoning_effort": effort} if reasoning else None,
        keep_reasoning=reasoning,
        fallback=fallback,
        callbacks=[LLMLog(role, model, s.NVIDIA_API_KEY)],
    )


def build_chat_model(role: str = "writer") -> KimiChat:
    """Kimi on NVIDIA's free API for `role` ("writer" or "checker"), with the optional fallback."""
    s = get_settings()
    fb = _make(s, s.FALLBACK_MODEL, role, reasoning=False, fallback=None) if s.FALLBACK_MODEL else None
    return _make(s, s.MAIN_MODEL, role, reasoning=True, fallback=fb)
