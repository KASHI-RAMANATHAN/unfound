from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import urlsplit
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")
    app_name: str = "UNFOUND"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "dev-only-change-me-use-openssl-rand-hex-32"
    access_token_expire_minutes: int = 60 * 24
    algorithm: str = "HS256"
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = "postgresql+asyncpg://unfound:unfound_dev@localhost:5432/unfound"
    database_echo: bool = False
    database_pool_size: int = 5
    database_max_overflow: int = 10
    cors_origins_raw: str = Field(default="http://localhost:3000,http://localhost:5173", alias="CORS_ORIGINS")
    cors_allow_credentials: bool = True
    log_level: str = "INFO"
    rank_intent_weight: float = 0.35
    rank_taste_weight: float = 0.25
    rank_budget_weight: float = 0.20
    rank_evidence_weight: float = 0.10
    rank_freshness_weight: float = 0.10
    rank_max_per_brand: int = 3
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60
    fetch_timeout_seconds: float = 5.0
    fetch_max_bytes: int = 1_000_000
    fetch_max_redirects: int = 3
    # Intelligence engine integration (research store lives in the engine's own DB).
    intelligence_enabled: bool = True
    intelligence_engine_path: str = ""
    intelligence_database_url: str = "sqlite:///data/unfound_intelligence.db"
    intelligence_use_groq: bool = True
    # Optional shared token for the service-to-service verified catalog export.
    # Empty means local development: no token required.
    intelligence_service_token: str = ""

    # Sale Radar integration (discount verification; separate local service).
    sale_radar_enabled: bool = True
    # mock: in-process fixture engine (no network, no credentials)
    # live: HTTP calls to the standalone Sale Radar service
    # auto: live first, mock fallback when the service is unreachable
    sale_radar_mode: str = "mock"
    sale_radar_base_url: str = "http://127.0.0.1:8010"
    sale_radar_service_token: str = ""
    sale_radar_timeout_seconds: float = 8.0
    sale_radar_engine_path: str = ""
    sale_radar_mock_db_path: str = ":memory:"
    # Conservative scan limits. Larger scans require explicit confirmation.
    sale_radar_scan_default_limit: int = 25
    sale_radar_scan_confirm_threshold: int = 25
    sale_radar_scan_max_limit: int = 200

    # Image Engine integration (reuses the existing Intelligence Engine image store).
    image_engine_enabled: bool = True
    image_engine_alternative_limit: int = 12

    @property
    def engine_dir(self) -> Path:
        """Absolute path to the standalone intelligence engine package root."""
        if self.intelligence_engine_path:
            p = Path(self.intelligence_engine_path)
            return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()
        return PROJECT_ROOT / "unfound-intelligence-engine" / "UNFOUND" / "intelligence-engine"

    @property
    def sale_radar_engine_dir(self) -> Path:
        """Absolute path to the standalone Sale Radar package root."""
        if self.sale_radar_engine_path:
            p = Path(self.sale_radar_engine_path)
            return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()
        return PROJECT_ROOT / "unfound-sale-radar"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]
    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate_production(self) -> None:
        """Fail closed when production is configured with development defaults.

        Production must not serve API docs, accept localhost CORS origins, use a
        placeholder JWT secret, or run with debug enabled.
        """
        if not self.is_production:
            return
        problems: list[str] = []
        secret = (self.secret_key or "").strip()
        lowered_secret = secret.lower()
        if len(secret) < 32 or "change-me" in lowered_secret or "dev-only" in lowered_secret:
            problems.append("SECRET_KEY must be a random value of at least 32 characters, not a development placeholder")
        if self.debug:
            problems.append("DEBUG must be false in production")
        origins = self.cors_origins
        if not origins:
            problems.append("CORS_ORIGINS must list explicit HTTPS origins in production")
        dev_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
        for origin in origins:
            parsed = urlsplit(origin)
            host = (parsed.hostname or "").lower()
            if parsed.scheme != "https" or not host or host in dev_hosts or host.endswith(".localhost") or host.endswith(".local"):
                problems.append(
                    f"CORS_ORIGINS entry {origin!r} is not allowed in production; use explicit HTTPS origins"
                )
        if problems:
            raise RuntimeError("Invalid production configuration: " + "; ".join(problems))

@lru_cache
def get_settings() -> Settings:
    return Settings()
