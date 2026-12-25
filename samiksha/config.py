"""Application configuration loaded safely from environment / .env."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration. Secrets are never exposed in public summaries."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Samiksha"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "sqlite:///./data/samiksha.db"

    # Ollama (existing local models only — never auto-pull)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_default_model: str = "qwen2.5:1.5b"
    ollama_embed_model: str = "hf.co/mradermacher/gte-large-GGUF:Q8_0"
    ollama_max_context: int = Field(default=2048, ge=256, le=32768)

    # Gemini API (optional, secret)
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
    gemini_default_model: str = "gemini-2.0-flash"

    # Resource safety guardrails
    max_tests_per_run: int = Field(default=10, ge=1, le=200)
    max_response_tokens: int = Field(default=512, ge=32, le=4096)
    request_timeout_seconds: int = Field(default=60, ge=5, le=300)
    max_concurrent_requests: int = Field(default=1, ge=1, le=4)
    memory_min_free_mb: int = Field(default=1024, ge=256, le=16384)

    audit_export_dir: str = "./data/audits"
    log_dir: str = "./logs"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value().strip())

    def ensure_runtime_dirs(self) -> None:
        """Create local runtime directories if missing (no external I/O)."""
        Path(self.audit_export_dir).mkdir(parents=True, exist_ok=True)
        Path(self.log_dir).mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            db_path = self.database_url.removeprefix("sqlite:///")
            if db_path and db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def safe_public_summary(self) -> dict:
        """Return non-sensitive config fields safe for API responses and logs."""
        return {
            "app_name": self.app_name,
            "app_env": self.app_env,
            "app_version": self.app_version,
            "ollama_base_url": self.ollama_base_url,
            "ollama_default_model": self.ollama_default_model,
            "ollama_embed_model": self.ollama_embed_model,
            "ollama_max_context": self.ollama_max_context,
            "gemini_configured": self.gemini_configured,
            "gemini_default_model": self.gemini_default_model,
            "limits": {
                "max_tests_per_run": self.max_tests_per_run,
                "max_response_tokens": self.max_response_tokens,
                "request_timeout_seconds": self.request_timeout_seconds,
                "max_concurrent_requests": self.max_concurrent_requests,
                "memory_min_free_mb": self.memory_min_free_mb,
            },
        }


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()
