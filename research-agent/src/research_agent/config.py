from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # failed checks must not print secrets into logs
    )

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8004
    LOG_LEVEL: str = "INFO"

    # Shared secret the backend sends as X-Internal-Key (required, >=32 chars)
    INTERNAL_API_KEY: str

    # Agent budget per query
    AGENT_MAX_STEPS: int = 15
    AGENT_TIMEOUT_SECONDS: int = 300

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # LLM — OpenRouter primary
    OPENROUTER_API_KEY: str = ""
    # Free by default ($0). Free model IDs change: list them at openrouter.ai/models?q=:free
    OPENROUTER_MODEL: str = "google/gemma-4-31b-it:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_TEMPERATURE: float = 0.3

    # Paid models (any non ":free" OpenRouter model, and OpenAI) are refused unless this is true.
    ALLOW_PAID_MODELS: bool = False

    # LLM — OpenAI fallback (paid: used only when ALLOW_PAID_MODELS=true)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"

    # Exa (primary web search)
    EXA_API_KEY: str = ""
    EXA_MAX_RESULTS: int = 5

    # Tavily (fallback web search)
    TAVILY_API_KEY: str = ""
    TAVILY_MAX_RESULTS: int = 5
    TAVILY_SEARCH_DEPTH: str = "advanced"

    # Jina Reader (optional — free tier works without key)
    JINA_API_KEY: str = ""

    @model_validator(mode="after")
    def _no_paid_model_by_accident(self) -> "Settings":
        if not self.ALLOW_PAID_MODELS and not self.OPENROUTER_MODEL.endswith(":free"):
            raise ValueError(
                "OPENROUTER_MODEL is a paid model; use a ':free' model or set ALLOW_PAID_MODELS=true"
            )
        return self

    @field_validator("INTERNAL_API_KEY")
    @classmethod
    def _strong_key(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("INTERNAL_API_KEY must be a random string of at least 32 characters")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
