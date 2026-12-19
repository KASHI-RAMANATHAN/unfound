"""CLI & standalone server entrypoint for UNFOUND Sale Radar."""

from __future__ import annotations

import argparse
import signal
import sys

from sale_radar.api.server import create_http_server
from sale_radar.config import RadarConfig


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UNFOUND Sale Radar Verification Engine")
    parser.add_argument("--host", default=None, help="Bind host (default from env or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (default from env or 8000)")
    parser.add_argument("--scan-once", action="store_true", help="Run one verification scan and exit")
    args = parser.parse_args(argv)

    base = RadarConfig.from_env()
    config = RadarConfig(
        host=args.host or base.host,
        port=args.port or base.port,
        db_path=base.db_path,
        adapter_mode=base.adapter_mode,
        intelligence_api_url=base.intelligence_api_url,
        intelligence_api_token=base.intelligence_api_token,
        catalog_file=base.catalog_file,
        snapshots_dir=base.snapshots_dir,
        request_timeout_seconds=base.request_timeout_seconds,
        min_domain_interval_seconds=base.min_domain_interval_seconds,
        cache_ttl_seconds=base.cache_ttl_seconds,
        max_retries=base.max_retries,
        background_scan_interval_seconds=base.background_scan_interval_seconds,
    )

    server, app = create_http_server(config)
    if args.scan_once:
        result = app.engine.run_scan_cycle(mode="cli")
        print(result.get("summary", "Scan completed"))
        app.store.close()
        server.server_close()
        return 0

    app.engine.start_background_scheduler()
    print(f"UNFOUND Sale Radar API listening on http://{config.host}:{config.port}", flush=True)

    def _shutdown(_signum: int, _frame: object) -> None:
        app.engine.stop_background_scheduler()
        app.store.close()
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.engine.stop_background_scheduler()
        app.store.close()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
