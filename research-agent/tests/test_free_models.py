import pytest
from pydantic import ValidationError

from research_agent.config import Settings

KEY = "k" * 48


def test_paid_model_refused_by_default():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_MODEL="anthropic/claude-sonnet-4-6",
                 ALLOW_PAID_MODELS=False)


def test_free_model_is_the_default():
    s = Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_MODEL=Settings.model_fields["OPENROUTER_MODEL"].default)
    assert s.OPENROUTER_MODEL.endswith(":free") and not s.ALLOW_PAID_MODELS


def test_paid_model_allowed_only_when_opted_in():
    Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_MODEL="anthropic/claude-sonnet-4-6",
             ALLOW_PAID_MODELS=True)


async def test_follow_ups_never_use_openai_without_opt_in(monkeypatch):
    from research_agent.blocks import follow_up_generator as fug

    s = Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_API_KEY="", OPENAI_API_KEY="sk-paid")
    monkeypatch.setattr(fug, "get_settings", lambda: s)
    monkeypatch.setattr(fug, "AsyncOpenAI", lambda **k: pytest.fail("paid client created"))
    assert await fug.generate_follow_ups("q", "answer", []) == []


def test_paid_fallback_model_refused():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_FALLBACK_MODELS="x/y:free,openai/gpt-4o")


def test_fallbacks_follow_primary_without_duplicates():
    s = Settings(_env_file=None, INTERNAL_API_KEY=KEY, OPENROUTER_MODEL="a/b:free",
                 OPENROUTER_FALLBACK_MODELS=" c/d:free , a/b:free,")
    assert s.openrouter_models == ["a/b:free", "c/d:free"]
