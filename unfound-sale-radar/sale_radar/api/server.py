"""Modular HTTP REST API server for UNFOUND Sale Radar."""

from __future__ import annotations

import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional

from sale_radar.adapters.intelligence_adapter import build_adapter
from sale_radar.api.openapi import build_openapi_spec
from sale_radar.config import RadarConfig
from sale_radar.crawler.fetcher import RespectfulFetcher
from sale_radar.db.store import RadarStore
from sale_radar.extractor.offer_extractor import OfferExtractor
from sale_radar.intelligence.price_analyzer import PriceAnalyzer
from sale_radar.intelligence.radar_ranker import RadarRanker
from sale_radar.worker.scheduler import VerificationEngine


class SaleRadarApplication:
    """Dependency-wired application container (testable without opening sockets)."""

    def __init__(self, config: RadarConfig) -> None:
        self.config = config
        self.store = RadarStore(config.db_path)
        self.adapter = build_adapter(config)
        self.fetcher = RespectfulFetcher(config, self.store)
        self.extractor = OfferExtractor()
        self.analyzer = PriceAnalyzer(config)
        self.engine = VerificationEngine(
            config=config,
            store=self.store,
            adapter=self.adapter,
            fetcher=self.fetcher,
            extractor=self.extractor,
            analyzer=self.analyzer,
        )

    def bootstrap(self) -> None:
        """Ensures initial catalog sync and baseline verification if empty.

        The bundled file adapter is small and offline, so an empty database is
        scanned immediately. A live UNFOUND catalogue can contain hundreds of
        products; crawling all of them at startup would be slow and impolite, so
        the operator triggers that scan explicitly.
        """
        offers = self.store.list_offers()
        if not offers and self.config.adapter_mode != "rest":
            # Bootstrap verification is bounded by the conservative default limit.
            self.engine.run_scan_cycle(mode="bootstrap", limit=self.config.scan_default_limit)
        else:
            self.engine.sync_catalog()

    def handle_request(
        self,
        method: str,
        raw_path: str,
        body_bytes: bytes = b"",
    ) -> tuple[int, str, bytes]:
        parsed = urllib.parse.urlparse(raw_path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)

        if method == "OPTIONS":
            return HTTPStatus.NO_CONTENT, "application/json", b""

        # Serve verified snapshot HTML evidence files
        if method == "GET" and path.startswith("/api/evidence/"):
            filename = Path(path.replace("/api/evidence/", "", 1)).name
            target = (self.config.snapshots_dir / filename).resolve()
            snapshots_root = self.config.snapshots_dir.resolve()
            if not str(target).startswith(str(snapshots_root)) or not target.exists():
                return self._json_response(HTTPStatus.NOT_FOUND, {"error": "Evidence snapshot not found"})
            return HTTPStatus.OK, "text/html; charset=utf-8", target.read_bytes()

        if method == "GET" and path == "/api/health":
            latest = self.store.get_latest_scan()
            return self._json_response(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "service": "unfound-sale-radar",
                    "version": "1.0.0",
                    "adapter_mode": self.config.adapter_mode,
                    "latest_scan": latest,
                },
            )

        if method == "GET" and path == "/api/openapi.json":
            return self._json_response(HTTPStatus.OK, build_openapi_spec())

        if method == "GET" and path == "/api/offers":
            offers = self.store.list_offers(
                status=self._q(query, "status"),
                category=self._q(query, "category"),
                brand_id=self._q(query, "brand_id"),
                search=self._q(query, "search"),
                flagged_only=self._q_bool(query, "flagged_only"),
                genuine_only=self._q_bool(query, "genuine_only"),
                sort=self._q(query, "sort") or "radar_score",
            )
            return self._json_response(
                HTTPStatus.OK,
                {"count": len(offers), "offers": offers},
            )

        if path.startswith("/api/offers/"):
            rest = path[len("/api/offers/"):]
            parts = [p for p in rest.split("/") if p]
            if len(parts) == 1 and method == "GET":
                offer = self.store.get_offer(urllib.parse.unquote(parts[0]))
                if not offer:
                    return self._json_response(HTTPStatus.NOT_FOUND, {"error": "Offer not found"})
                return self._json_response(HTTPStatus.OK, offer)

            if len(parts) == 2 and parts[1] == "history" and method == "GET":
                offer = self.store.get_offer(urllib.parse.unquote(parts[0]))
                if not offer:
                    return self._json_response(HTTPStatus.NOT_FOUND, {"error": "Offer not found"})
                return self._json_response(
                    HTTPStatus.OK,
                    {
                        "offer_id": offer["offer_id"],
                        "product_id": offer["product_id"],
                        "currency": offer["currency"],
                        "historical_median_price": offer["historical_median_price"],
                        "historical_min_price": offer["historical_min_price"],
                        "observations": offer["price_history"],
                    },
                )

            if len(parts) == 2 and parts[1] == "verify" and method == "POST":
                payload = self._parse_json_body(body_bytes)
                force_live = bool(payload.get("force_live", False))
                updated = self.engine.verify_offer_by_id(
                    urllib.parse.unquote(parts[0]),
                    force_live=force_live,
                )
                if not updated:
                    return self._json_response(HTTPStatus.NOT_FOUND, {"error": "Offer not found"})
                return self._json_response(HTTPStatus.OK, updated)

        if method == "GET" and path == "/api/brands":
            brands = self.store.list_brands()
            return self._json_response(HTTPStatus.OK, {"count": len(brands), "brands": brands})

        if method == "GET" and path == "/api/categories":
            categories = self.store.list_categories()
            return self._json_response(
                HTTPStatus.OK, {"count": len(categories), "categories": categories}
            )

        if method == "GET" and path == "/api/radar/summary":
            offers = self.store.list_offers()
            brands = self.store.list_brands()
            latest = self.store.get_latest_scan()
            summary = RadarRanker.build_summary(offers, brands, latest)
            return self._json_response(HTTPStatus.OK, summary)

        if method == "GET" and path == "/api/radar/map-ready":
            offers = self.store.list_offers()
            return self._json_response(
                HTTPStatus.OK, RadarRanker.build_location_deal_map(offers)
            )

        if method == "GET" and path == "/api/scans/latest":
            latest = self.store.get_latest_scan()
            return self._json_response(HTTPStatus.OK, {"latest_scan": latest})

        if method == "POST" and path == "/api/scans/run":
            payload = self._parse_json_body(body_bytes)
            mode = str(payload.get("mode", "manual"))
            force_live = bool(payload.get("force_live", False))
            product_ids = payload.get("product_ids") if isinstance(payload.get("product_ids"), list) else None
            brand_ids = payload.get("brand_ids") if isinstance(payload.get("brand_ids"), list) else None
            limit_raw = payload.get("limit")
            limit = int(limit_raw) if isinstance(limit_raw, (int, float)) else None
            scan = self.engine.run_scan_cycle(
                mode=mode,
                force_live=force_live,
                product_ids=product_ids,
                brand_ids=brand_ids,
                limit=limit,
            )
            return self._json_response(HTTPStatus.OK, {"scan": scan})

        if method == "POST" and path == "/api/inspect-url":
            payload = self._parse_json_body(body_bytes)
            url = str(payload.get("url", "")).strip()
            if not url:
                return self._json_response(
                    HTTPStatus.BAD_REQUEST, {"error": "Missing required 'url' field"}
                )
            # Support inspecting bundled snapshot evidence safely via snapshot://<filename>
            if url.startswith("snapshot://"):
                fname = Path(url.replace("snapshot://", "", 1)).name
                outcome = self.fetcher.fetch_snapshot(fname, f"/api/evidence/{fname}")
                if not outcome.ok:
                    return self._json_response(
                        HTTPStatus.OK,
                        {
                            "url": url,
                            "reachable": False,
                            "access_restricted": outcome.access_restricted,
                            "status_code": outcome.status_code,
                            "verification_status": "unverified" if outcome.access_restricted else "unavailable",
                            "reason": outcome.error_reason,
                            "extracted": None,
                        },
                    )
                sig = self.extractor.extract(outcome.html)
                disc = (
                    round(((sig.original_price - sig.sale_price) / sig.original_price) * 100.0, 2)
                    if sig.original_price and sig.sale_price and sig.original_price > sig.sale_price
                    else 0.0
                )
                return self._json_response(
                    HTTPStatus.OK,
                    {
                        "url": f"/api/evidence/{fname}",
                        "reachable": True,
                        "access_restricted": False,
                        "status_code": 200,
                        "from_cache": False,
                        "verification_status": "active" if disc > 0 or sig.promo_code else "unverified",
                        "extracted": {
                            "title": sig.title,
                            "currency": sig.currency,
                            "original_price": sig.original_price,
                            "sale_price": sig.sale_price,
                            "discount_percentage": disc,
                            "promo_code": sig.promo_code,
                            "campaign_name": sig.campaign_name,
                            "expires_at": sig.expires_at,
                            "in_stock": sig.in_stock,
                            "extraction_method": sig.extraction_method,
                            "stated_discount_pct": sig.stated_discount_pct,
                        },
                    },
                )
            report = self.engine.inspect_url(url)
            return self._json_response(HTTPStatus.OK, report)

        return self._json_response(HTTPStatus.NOT_FOUND, {"error": f"Route not found: {path}"})

    @staticmethod
    def _q(query: dict[str, list[str]], key: str) -> Optional[str]:
        vals = query.get(key)
        return vals[0] if vals else None

    @staticmethod
    def _q_bool(query: dict[str, list[str]], key: str) -> bool:
        val = (query.get(key) or [""])[0].lower()
        return val in ("1", "true", "yes")

    @staticmethod
    def _parse_json_body(body_bytes: bytes) -> dict[str, Any]:
        if not body_bytes:
            return {}
        try:
            parsed = json.loads(body_bytes.decode("utf-8"))
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _json_response(status: int, payload: Any) -> tuple[int, str, bytes]:
        return status, "application/json; charset=utf-8", json.dumps(payload).encode("utf-8")


def create_http_server(config: RadarConfig) -> tuple[ThreadingHTTPServer, SaleRadarApplication]:
    app = SaleRadarApplication(config)
    app.bootstrap()

    class RequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._dispatch("OPTIONS")

        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(min(length, 1024 * 1024)) if length > 0 else b""
            try:
                status, content_type, data = app.handle_request(method, self.path, body)
            except Exception as exc:
                status = HTTPStatus.INTERNAL_SERVER_ERROR
                content_type = "application/json; charset=utf-8"
                data = json.dumps({"error": f"Internal error: {exc}"}).encode("utf-8")

            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.end_headers()
            if data:
                self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer((config.host, config.port), RequestHandler)
    return server, app
