"""Settings, read from environment variables prefixed FIR_."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FIR_", extra="ignore")

    max_upload_mb: int = 15  # per file
    max_files: int = 25  # per request
    max_pages: int = 20  # pages read per file
    ocr_timeout_s: int = 60  # per page
    ocr_dpi: int = 300
    log_level: str = "INFO"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
