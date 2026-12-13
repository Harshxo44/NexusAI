from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "NexusAI"
    app_env: str = "development"
    log_level: str = "INFO"
    llm_primary_provider: str = "openai"
    llm_fallback_provider: str | None = None
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    llm_timeout_seconds: float = 30
    llm_max_retries: int = 2


@lru_cache
def get_settings() -> Settings:
    return Settings()

