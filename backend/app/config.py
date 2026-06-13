"""Environment-backed settings. Keys are never hardcoded; load from .env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo-root .env (backend/app/config.py -> repo root is three parents up), so
# the keys load no matter which directory uvicorn is launched from. A .env in
# the backend/ dir, if present, takes precedence.
_REPO_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT_ENV, ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    gemini_api_key: str = ""
    sarvam_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # The CORS origin for the Vite dev server.
    frontend_origin: str = "http://localhost:5173"

    # Sarvam expects this as a string; keep every TTS call on the same rate so
    # the stdlib `wave` concat sees identical params on each segment.
    speech_sample_rate: str = "22050"

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def sarvam_enabled(self) -> bool:
        return bool(self.sarvam_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
