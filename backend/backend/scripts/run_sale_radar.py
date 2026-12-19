"""Run the standalone Sale Radar engine against this local UNFOUND backend.

The engine stays an independent package. This script only sets the documented
environment variables (see unfound-sale-radar/docs/INTEGRATION.md), then starts
it on a separate port so it does not clash with FastAPI on 8000.

Usage:
    python scripts/run_sale_radar.py                 # serve on 127.0.0.1:8010
    python scripts/run_sale_radar.py --scan-once     # one verification pass
    python scripts/run_sale_radar.py --port 8012
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parents[1]
ENGINE_DIR = Path(os.environ.get("SALE_RADAR_ENGINE_PATH", str(REPO_ROOT / "unfound-sale-radar")))


def _load_backend_env() -> None:
    """Read backend/.env without importing the app (avoids DB setup)."""
    env_file = BACKEND_DIR / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> int:
    _load_backend_env()
    os.environ.setdefault("UNFOUND_ADAPTER_MODE", "rest")
    os.environ.setdefault("UNFOUND_INTELLIGENCE_API_URL", "http://127.0.0.1:8000/api")
    # Optional: the backend only enforces a token when INTELLIGENCE_SERVICE_TOKEN is set.
    os.environ.setdefault("UNFOUND_INTELLIGENCE_API_TOKEN", os.environ.get("INTELLIGENCE_SERVICE_TOKEN", ""))
    os.environ.setdefault("SALE_RADAR_HOST", "127.0.0.1")
    os.environ.setdefault("SALE_RADAR_PORT", "8010")
    os.environ.setdefault("SALE_RADAR_DB_PATH", str(ENGINE_DIR / "data" / "sale_radar.db"))
    # Manual scans by default; set SALE_RADAR_SCAN_INTERVAL=1800 to enable the loop.
    os.environ.setdefault("SALE_RADAR_SCAN_INTERVAL", "0")

    if not (ENGINE_DIR / "sale_radar" / "main.py").exists():
        print(f"Sale Radar package not found at {ENGINE_DIR}", file=sys.stderr)
        return 1
    sys.path.insert(0, str(ENGINE_DIR))
    from sale_radar.main import main as radar_main  # type: ignore[import-not-found]

    print(
        f"Sale Radar -> {os.environ['UNFOUND_INTELLIGENCE_API_URL']} "
        f"(adapter={os.environ['UNFOUND_ADAPTER_MODE']})",
        flush=True,
    )
    return radar_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
