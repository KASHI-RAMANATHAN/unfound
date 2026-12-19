"""Runtime configuration for UNFOUND Intelligence Engine."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator


PACKAGE_ROOT = Path(__file__).resolve().parent.parent


class EngineConfig(BaseModel):
    """Typed engine configuration loaded from environment variables."""

    database_url: str = Field(default="sqlite:///data/unfound_intelligence.db")
    crawler_user_agent: str = Field(
        default="UNFOUND-IntelligenceEngine/0.1 (+https://unfound.in/research; polite-discovery-crawler)"
    )
    crawler_timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    crawler_rate_limit_seconds: float = Field(default=1.5, ge=0.0, le=60.0)
    crawler_max_pages_per_domain: int = Field(default=8, ge=1, le=100)
    crawler_max_depth: int = Field(default=2, ge=0, le=5)
    crawler_max_bytes: int = Field(default=5 * 1024 * 1024, ge=10_240, le=25 * 1024 * 1024)
    crawler_respect_robots: bool = Field(default=True)
    crawler_cache_ttl_hours: int = Field(default=24, ge=0, le=720)

    groq_api_key: Optional[str] = Field(default=None, repr=False)
    groq_model: str = Field(default="llama-3.3-70b-versatile")
    groq_base_url: str = Field(default="https://api.groq.com/openai/v1")
    groq_timeout_seconds: float = Field(default=25.0, ge=2.0, le=120.0)

    sources_file: Path = Field(default=Path("data/sources.json"))
    export_dir: Path = Field(default=Path("data/exports"))
    log_level: str = Field(default="INFO")

    @field_validator("groq_api_key", mode="before")
    @classmethod
    def _empty_key_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = str(value).strip()
        return stripped or None

    @property
    def has_groq_key(self) -> bool:
        return bool(self.groq_api_key)

    def resolved_database_url(self, base_dir: Optional[Path] = None) -> str:
        """Resolve relative sqlite:/// path against base_dir."""
        root = base_dir or PACKAGE_ROOT
        if self.database_url.startswith("sqlite:///") and not self.database_url.startswith("sqlite:////"):
            rel_path = self.database_url.removeprefix("sqlite:///")
            if rel_path == ":memory:":
                return self.database_url
            abs_path = (root / rel_path).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path}"
        return self.database_url

    def resolved_sources_file(self, base_dir: Optional[Path] = None) -> Path:
        root = base_dir or PACKAGE_ROOT
        return self.sources_file if self.sources_file.is_absolute() else (root / self.sources_file).resolve()

    def resolved_export_dir(self, base_dir: Optional[Path] = None) -> Path:
        root = base_dir or PACKAGE_ROOT
        return self.export_dir if self.export_dir.is_absolute() else (root / self.export_dir).resolve()


def load_config(env_file: Optional[Path] = None) -> EngineConfig:
    """Load configuration from optional .env file and process environment."""
    target_env = env_file or (PACKAGE_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    def _get_bool(key: str, default: bool) -> bool:
        raw = os.getenv(key)
        if raw is None:
            return default
        return raw.strip().lower() in {"1", "true", "yes", "on"}

    return EngineConfig(
        database_url=os.getenv("DATABASE_URL", "sqlite:///data/unfound_intelligence.db"),
        crawler_user_agent=os.getenv(
            "CRAWLER_USER_AGENT",
            "UNFOUND-IntelligenceEngine/0.1 (+https://unfound.in/research; polite-discovery-crawler)",
        ),
        crawler_timeout_seconds=float(os.getenv("CRAWLER_TIMEOUT_SECONDS", "15.0")),
        crawler_rate_limit_seconds=float(os.getenv("CRAWLER_RATE_LIMIT_SECONDS", "1.5")),
        crawler_max_pages_per_domain=int(os.getenv("CRAWLER_MAX_PAGES_PER_DOMAIN", "8")),
        crawler_max_depth=int(os.getenv("CRAWLER_MAX_DEPTH", "2")),
        crawler_max_bytes=int(os.getenv("CRAWLER_MAX_BYTES", str(5 * 1024 * 1024))),
        crawler_respect_robots=_get_bool("CRAWLER_RESPECT_ROBOTS", True),
        crawler_cache_ttl_hours=int(os.getenv("CRAWLER_CACHE_TTL_HOURS", "24")),
        groq_api_key=os.getenv("GROQ_API_KEY"),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_timeout_seconds=float(os.getenv("GROQ_TIMEOUT_SECONDS", "25.0")),
        sources_file=Path(os.getenv("SOURCES_FILE", "data/sources.json")),
        export_dir=Path(os.getenv("EXPORT_DIR", "data/exports")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )


def configure_logging(level: str = "INFO") -> None:
    """Configure structured logging without exposing secrets."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
