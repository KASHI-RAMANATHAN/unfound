"""Runtime configuration for UNFOUND Sale Radar."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PACKAGE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class RadarConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    db_path: Path = BASE_DIR / "data" / "sale_radar.db"
    # Adapter mode: "file" (verified JSON catalog) or "rest" (live UNFOUND Intelligence Engine HTTP API)
    adapter_mode: str = "file"
    intelligence_api_url: str = ""
    intelligence_api_token: str = ""
    catalog_file: Path = PACKAGE_DIR / "fixtures" / "unfound_catalog.json"
    snapshots_dir: Path = PACKAGE_DIR / "fixtures" / "snapshots"
    # Respectful crawler policy
    user_agent: str = "UNFOUND-SaleRadar/1.0 (+https://unfound.in/sale-radar-bot)"
    request_timeout_seconds: float = 8.0
    min_domain_interval_seconds: float = 2.0
    cache_ttl_seconds: int = 900
    max_retries: int = 2
    retry_backoff_seconds: float = 1.0
    # Background worker interval (0 disables background loop)
    background_scan_interval_seconds: int = 1800
    # Conservative scan limits. A scan never touches the whole catalogue by
    # default; larger scans need explicit confirmation from the operator.
    scan_default_limit: int = 25
    scan_confirm_threshold: int = 25
    scan_max_limit: int = 200
    # Stale strikethrough threshold in days
    stale_strikethrough_days: int = 45
    # Anchor inflation threshold: if original_price rose > 15% right before sale while sale >= median
    anchor_inflation_threshold_pct: float = 15.0

    @classmethod
    def from_env(cls) -> "RadarConfig":
        return cls(
            host=os.environ.get("SALE_RADAR_HOST", "127.0.0.1"),
            port=int(os.environ.get("SALE_RADAR_PORT", "8000")),
            db_path=Path(os.environ.get("SALE_RADAR_DB_PATH", str(BASE_DIR / "data" / "sale_radar.db"))),
            adapter_mode=os.environ.get("UNFOUND_ADAPTER_MODE", "file").lower(),
            intelligence_api_url=os.environ.get("UNFOUND_INTELLIGENCE_API_URL", ""),
            intelligence_api_token=os.environ.get("UNFOUND_INTELLIGENCE_API_TOKEN", ""),
            catalog_file=Path(
                os.environ.get(
                    "UNFOUND_CATALOG_FILE",
                    str(PACKAGE_DIR / "fixtures" / "unfound_catalog.json"),
                )
            ),
            snapshots_dir=Path(
                os.environ.get(
                    "SALE_RADAR_SNAPSHOTS_DIR",
                    str(PACKAGE_DIR / "fixtures" / "snapshots"),
                )
            ),
            request_timeout_seconds=float(os.environ.get("SALE_RADAR_TIMEOUT", "8.0")),
            min_domain_interval_seconds=float(os.environ.get("SALE_RADAR_DOMAIN_DELAY", "2.0")),
            cache_ttl_seconds=int(os.environ.get("SALE_RADAR_CACHE_TTL", "900")),
            max_retries=int(os.environ.get("SALE_RADAR_MAX_RETRIES", "2")),
            background_scan_interval_seconds=int(
                os.environ.get("SALE_RADAR_SCAN_INTERVAL", "1800")
            ),
            scan_default_limit=int(os.environ.get("SALE_RADAR_SCAN_DEFAULT_LIMIT", "25")),
            scan_confirm_threshold=int(os.environ.get("SALE_RADAR_SCAN_CONFIRM_THRESHOLD", "25")),
            scan_max_limit=int(os.environ.get("SALE_RADAR_SCAN_MAX_LIMIT", "200")),
        )
