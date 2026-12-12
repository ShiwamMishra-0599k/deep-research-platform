from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

_WEAK_DB_PASSWORDS = {"", "lumen", "postgres", "password", "changeme"}


class Settings(BaseSettings):
    # No defaults for secrets: the app must not start without real ones.
    database_url: str
    jwt_secret: str
    redis_url: str
    internal_api_key: str
    jwt_expiration_minutes: int = 60
    research_agent_url: str = "http://localhost:8004"
    cors_allowed_origins: str = "http://localhost:5173"
    port: int = 8080

    # Email (SMTP). Dev uses Mailpit; prod a free SMTP relay. See ARCHITECTURE.md.
    smtp_host: str
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    mail_from: str = "Lumen <no-reply@localhost>"
    app_base_url: str = "http://localhost:5173"  # links in emails point here
    verify_link_ttl_s: int = 24 * 3600
    reset_link_ttl_s: int = 15 * 60

    # Rate limits and cost caps
    query_per_minute: int = 5
    query_per_day: int = 50
    global_query_per_day: int = 2  # all users combined, per UTC day: bounds the Anthropic spend
    register_per_hour_per_ip: int = 5
    login_per_minute_per_ip: int = 10
    login_fail_per_15min_per_email_ip: int = 10
    login_fail_per_hour_per_email: int = 100
    mail_per_hour_per_email: int = 3  # caps mail any one address can receive from us
    mail_per_hour_per_ip: int = 10

    # hide_input_in_errors: a failed check must not print secrets into logs
    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=False, extra="ignore", hide_input_in_errors=True
    )

    @model_validator(mode="after")
    def _refuse_weak_secrets(self) -> "Settings":
        if len(self.jwt_secret) < 32 or "change-me" in self.jwt_secret:
            raise ValueError("JWT_SECRET must be a random string of at least 32 characters")
        if len(self.internal_api_key) < 32:
            raise ValueError("INTERNAL_API_KEY must be a random string of at least 32 characters")
        if (make_url(self.database_url).password or "") in _WEAK_DB_PASSWORDS:
            raise ValueError("DATABASE_URL uses an empty or default password")
        if not 1 <= self.jwt_expiration_minutes <= 24 * 60:
            raise ValueError("JWT_EXPIRATION_MINUTES must be between 1 and 1440")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


settings = Settings()
