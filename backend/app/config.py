"""Application settings. TODO: define real settings and validation."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FINTRANS_", env_file=".env", extra="ignore")

    app_name: str = "FinTransFlow API"
    api_v1_prefix: str = "/api/v1"
    # deployment profile — when development/local/dev, OpenAI mock-fallback logs a sanitized hint to the server console
    environment: str = "development"
    # OpenAI-compatible chat API for non-TM segment translation (optional; see `translation_providers`).
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_translation_model: str = "gpt-4o-mini"
    # TODO: cors_origins, database_url, object storage, queue, external MT, etc.


settings = Settings()
