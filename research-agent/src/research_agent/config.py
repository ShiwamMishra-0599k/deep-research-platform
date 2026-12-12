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
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    # Comma-separated; OpenRouter tries these in order when the primary errors or is rate-limited (429).
    OPENROUTER_FALLBACK_MODELS: str = "google/gemma-4-31b-it:free,nvidia/nemotron-3.5-super-vl:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_TEMPERATURE: float = 0.3

    # LLM — NVIDIA free API (primary when NVIDIA_API_KEY is set); key is server-side only.
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    MAIN_MODEL: str = "moonshotai/kimi-k3.1-pro"
    FALLBACK_MODEL: str = ""  # exact id from its build.nvidia.com page (e.g. Mistral Large 4); blank = none
    LLM_RATE_PER_MIN: int = 38
    LLM_MAX_RETRIES: int = 4
    LLM_TIMEOUT_SECONDS: int = 120
    WRITER_EFFORT: str = "high"  # reasoning_effort: low | high | max
    WRITER_MAX_TOKENS: int = 12000
    CHECKER_EFFORT: str = "low"
    CHECKER_MAX_TOKENS: int = 512

    # LLM — Anthropic (paid; used first when a key is set). Cost is bounded by the backend's
    # GLOBAL_QUERY_PER_DAY cap, not by this flag. Sonnet answers, Haiku does sub-agent work and follow-ups.
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MAIN_MODEL: str = "claude-sonnet-5-5"
    ANTHROPIC_SUB_MODEL: str = "claude-haiku-5-5"

    # Paid models (any non ":free" OpenRouter model, and OpenAI) are refused unless this is true.
    ALLOW_PAID_MODELS: bool = False

    # LLM — OpenAI fallback (paid: used only when ALLOW_PAID_MODELS=true)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"

    # Exa (primary web search)
    EXA_API_KEY: str = ""
    EXA_MAX_RESULTS: int = 5

    # Tavily (fallback web search)
    # Optional NVIDIA rerank of search results; blank key = skip. Check the model id and URL on your build.nvidia.com model page.
    NVIDIA_API_KEY: str = ""
    RERANK_MODEL: str = "nvidia/nemotron-3.5-rerank-1b"  # or nvidia/nemotron-3.5-rerank-8b (slower, same top hits in tests)
    RERANK_URL: str = ""  # blank = derived from RERANK_MODEL

    @property
    def rerank_url(self) -> str:
        return self.RERANK_URL or f"https://ai.api.nvidia.com/v1/retrieval/{self.RERANK_MODEL}/reranking"
    TAVILY_API_KEY: str = ""
    TAVILY_MAX_RESULTS: int = 5
    TAVILY_SEARCH_DEPTH: str = "advanced"

    # Jina Reader (optional — free tier works without key)
    JINA_API_KEY: str = ""

    @model_validator(mode="after")
    def _no_paid_model_by_accident(self) -> "Settings":
        if not self.ALLOW_PAID_MODELS and not all(m.endswith(":free") for m in self.openrouter_models):
            raise ValueError(
                "OPENROUTER_MODEL or a fallback is a paid model; use ':free' models or set ALLOW_PAID_MODELS=true"
            )
        return self

    @property
    def openrouter_models(self) -> list[str]:
        """Primary first, then fallbacks; every entry passes the paid-model guard."""
        extra = [m.strip() for m in self.OPENROUTER_FALLBACK_MODELS.split(",") if m.strip()]
        return [self.OPENROUTER_MODEL] + [m for m in extra if m != self.OPENROUTER_MODEL]

    @field_validator("INTERNAL_API_KEY")
    @classmethod
    def _strong_key(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("INTERNAL_API_KEY must be a random string of at least 32 characters")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
