from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    ai_access_token: str = ""
    ai_model_base_url: str = "http://127.0.0.1:8080/v1"
    ai_model_name: str = "Qwen3-1.7B-GGUF"
    ai_model_api_key: str = ""
    ai_max_tokens: int = 700
    ai_temperature: float = 0.6
    ai_request_timeout_seconds: float = 90.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
