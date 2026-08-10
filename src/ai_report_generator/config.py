from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Financial Report Generator"
    environment: str = "development"
    port: int = 8000

    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-lite-latest"

    # Cap extracted document text sent to the LLM (chars).
    max_document_chars: int = 120_000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
