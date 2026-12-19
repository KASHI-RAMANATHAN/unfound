"""Sale Radar integration: mock and live backends behind one service."""
from __future__ import annotations

import json
import sys
import threading
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.core.errors import AppError, NotFoundError

MOCK_NOTE = "Mock mode uses Sale Radar's bundled demonstration catalogue and snapshots. No network calls, no credentials."


class SaleRadarError(AppError):
    def __init__(self, message: str, *, details: Any = None):
        super().__init__(message, code="sale_radar_unavailable", status_code=503, details=details)


@dataclass
class SaleRadarResult:
    payload: dict[str, Any]
    mode: str
    mock: bool
    warning: Optional[str] = None


def _with_mode(payload: dict[str, Any], mode: str, mock: bool, warning: Optional[str] = None) -> dict[str, Any]:
    body = dict(payload)
    body["mode"] = mode
    body["mock"] = mock
    if mock:
        body["notice"] = MOCK_NOTE
    if warning:
        body["warning"] = warning
    return body


class InProcessMockBackend:
    """Runs the standalone Sale Radar engine inside the backend process.

    It uses the bundled file adapter and official snapshot evidence, so it is
    offline, needs no credentials, and can run on every developer machine.
    """

    def __init__(self, engine_dir: Path, db_path: str) -> None:
        package_dir = engine_dir / "sale_radar"
        if not package_dir.is_dir():
            raise SaleRadarError(
                "Sale Radar package not found. Set SALE_RADAR_ENGINE_PATH.",
                details={"expected": str(package_dir)},
            )
        if str(engine_dir) not in sys.path:
            sys.path.insert(0, str(engine_dir))
        from sale_radar.api.server import SaleRadarApplication  # type: ignore[import-not-found]
        from sale_radar.config import RadarConfig  # type: ignore[import-not-found]

        config = RadarConfig(
            db_path=Path(db_path),
            adapter_mode="file",
            min_domain_interval_seconds=0.0,
            background_scan_interval_seconds=0,
        )
        self._app = SaleRadarApplication(config)
        self._app.bootstrap()
        self._lock = threading.Lock()

    def _call(self, method: str, path: str, body: Optional[dict[str, Any]] = None) -> tuple[int, dict[str, Any]]:
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
        with self._lock:
            status, _content_type, data = self._app.handle_request(method, path, raw)
        return status, json.loads(data.decode("utf-8")) if data else {}

    def offers(self, params: dict[str, Any]) -> dict[str, Any]:
        query = {k: v for k, v in params.items() if v not in (None, "")}
        path = "/api/offers"
        if query:
            path = f"{path}?{urllib.parse.urlencode(query, doseq=True)}"
        status, payload = self._call("GET", path)
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not list offers", details=payload)
        return payload

    def offer(self, offer_id: str) -> dict[str, Any]:
        status, payload = self._call("GET", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}")
        if status == 404:
            raise NotFoundError("Offer not found")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not load the offer", details=payload)
        return payload

    def history(self, offer_id: str) -> dict[str, Any]:
        status, payload = self._call(
            "GET", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}/history"
        )
        if status == 404:
            raise NotFoundError("Offer not found")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not load price history", details=payload)
        return payload

    def summary(self) -> dict[str, Any]:
        status, payload = self._call("GET", "/api/radar/summary")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not build a summary", details=payload)
        return payload

    def map_ready(self) -> dict[str, Any]:
        status, payload = self._call("GET", "/api/radar/map-ready")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not build the map", details=payload)
        return payload

    def brands(self) -> dict[str, Any]:
        status, payload = self._call("GET", "/api/brands")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not list brands", details=payload)
        return payload

    def categories(self) -> dict[str, Any]:
        status, payload = self._call("GET", "/api/categories")
        if status != 200:
            raise SaleRadarError("Sale Radar mock engine could not list categories", details=payload)
        return payload

    def scan(self, body: dict[str, Any]) -> dict[str, Any]:
        status, payload = self._call("POST", "/api/scans/run", body)
        if status != 200:
            raise SaleRadarError("Sale Radar mock scan failed", details=payload)
        return payload

    def inspect_url(self, body: dict[str, Any]) -> dict[str, Any]:
        status, payload = self._call("POST", "/api/inspect-url", body)
        if status != 200:
            raise SaleRadarError("Sale Radar mock inspection failed", details=payload)
        return payload

    def verify_offer(self, offer_id: str, body: dict[str, Any]) -> dict[str, Any]:
        status, payload = self._call(
            "POST", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}/verify", body
        )
        if status == 404:
            raise NotFoundError("Offer not found")
        if status != 200:
            raise SaleRadarError("Sale Radar mock offer re-verification failed", details=payload)
        return payload

    def evidence(self, filename: str) -> dict[str, Any]:
        with self._lock:
            status, content_type, data = self._app.handle_request(
                "GET", f"/api/evidence/{urllib.parse.quote(filename, safe='')}"
            )
        if status == 404:
            raise NotFoundError("Evidence snapshot not found")
        if status != 200:
            raise SaleRadarError("Sale Radar mock evidence could not be loaded")
        return {"content_type": content_type, "content": data.decode("utf-8", errors="replace")}


class LiveBackend:
    """Async HTTP client for the standalone Sale Radar service."""

    def __init__(self, base_url: str, token: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.request(method, url, headers=self._headers(), **kwargs)
        except httpx.HTTPError as exc:
            raise SaleRadarError(f"Sale Radar service is unreachable at {self.base_url}") from exc
        if response.status_code == 404:
            raise NotFoundError("Offer not found")
        if response.status_code >= 400:
            raise SaleRadarError(
                f"Sale Radar service returned HTTP {response.status_code}",
                details={"body": response.text[:500]},
            )
        try:
            return response.json()
        except ValueError as exc:
            raise SaleRadarError("Sale Radar service returned invalid JSON") from exc

    async def offers(self, params: dict[str, Any]) -> dict[str, Any]:
        query = {k: v for k, v in params.items() if v not in (None, "")}
        return await self._request("GET", "/api/offers", params=query)

    async def offer(self, offer_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}")

    async def history(self, offer_id: str) -> dict[str, Any]:
        return await self._request(
            "GET", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}/history"
        )

    async def summary(self) -> dict[str, Any]:
        return await self._request("GET", "/api/radar/summary")

    async def map_ready(self) -> dict[str, Any]:
        return await self._request("GET", "/api/radar/map-ready")

    async def brands(self) -> dict[str, Any]:
        return await self._request("GET", "/api/brands")

    async def categories(self) -> dict[str, Any]:
        return await self._request("GET", "/api/categories")

    async def scan(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/scans/run", json=body)

    async def inspect_url(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/inspect-url", json=body)

    async def verify_offer(self, offer_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST", f"/api/offers/{urllib.parse.quote(offer_id, safe='')}/verify", json=body
        )

    async def evidence(self, filename: str) -> dict[str, Any]:
        url = f"{self.base_url}/api/evidence/{urllib.parse.quote(filename, safe='')}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise SaleRadarError(f"Sale Radar service is unreachable at {self.base_url}") from exc
        if response.status_code == 404:
            raise NotFoundError("Evidence snapshot not found")
        if response.status_code >= 400:
            raise SaleRadarError(f"Sale Radar service returned HTTP {response.status_code}")
        return {
            "content_type": response.headers.get("content-type", "text/html; charset=utf-8"),
            "content": response.text,
        }


class SaleRadarService:
    """Chooses mock or live Sale Radar and normalises the result."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.mode = (settings.sale_radar_mode or "mock").strip().lower()
        self.enabled = bool(settings.sale_radar_enabled)
        self._mock: Optional[InProcessMockBackend] = None
        self._mock_init_lock = threading.Lock()
        self._live = LiveBackend(
            settings.sale_radar_base_url,
            settings.sale_radar_service_token,
            settings.sale_radar_timeout_seconds,
        )

    def _get_mock(self) -> InProcessMockBackend:
        if self._mock is None:
            with self._mock_init_lock:
                if self._mock is None:
                    self._mock = InProcessMockBackend(
                        self.settings.sale_radar_engine_dir,
                        self.settings.sale_radar_mock_db_path,
                    )
        return self._mock

    def _use_live(self) -> bool:
        return self.mode in ("live", "auto")

    def _allow_mock_fallback(self) -> bool:
        return self.mode != "live"

    def _run_mock(self, call):
        return call(self._get_mock())

    async def _run(self, live_call, mock_call) -> SaleRadarResult:
        if not self.enabled:
            return SaleRadarResult({}, "disabled", False)
        if self._use_live():
            try:
                payload = await live_call(self._live)
                return SaleRadarResult(payload, "live", False)
            except SaleRadarError as exc:
                if not self._allow_mock_fallback():
                    raise
                fallback = exc.message
            # Initialising and querying the SQLite engine is blocking work.
            payload = await run_in_threadpool(self._run_mock, mock_call)
            return SaleRadarResult(payload, "auto", True, warning=fallback)
        payload = await run_in_threadpool(self._run_mock, mock_call)
        return SaleRadarResult(payload, "mock", True)

    async def offers(self, params: dict[str, Any]) -> dict[str, Any]:
        limit = int(params.pop("limit", 50))
        result = await self._run(
            lambda live: live.offers(params),
            lambda mock: mock.offers(params),
        )
        if result.mode == "disabled":
            return _with_mode({"count": 0, "returned": 0, "offers": []}, "disabled", False)
        body = result.payload
        offers = list(body.get("offers") or [])
        total = int(body.get("count", len(offers)))
        returned = offers[:limit]
        payload = {"count": total, "returned": len(returned), "offers": returned}
        return _with_mode(payload, result.mode, result.mock, result.warning)

    async def offer(self, offer_id: str) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.offer(offer_id),
            lambda mock: mock.offer(offer_id),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def history(self, offer_id: str) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.history(offer_id),
            lambda mock: mock.history(offer_id),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def summary(self) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.summary(),
            lambda mock: mock.summary(),
        )
        if result.mode == "disabled":
            return _with_mode(
                {
                    "total_offers_tracked": 0,
                    "active_verified_count": 0,
                    "flagged_suspicious_count": 0,
                    "brands_tracked": 0,
                    "latest_scan": None,
                },
                "disabled",
                False,
            )
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def map_ready(self) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.map_ready(),
            lambda mock: mock.map_ready(),
        )
        if result.mode == "disabled":
            return _with_mode(
                {"schema_version": "1.0", "region": "India", "total_clusters": 0, "clusters": []},
                "disabled",
                False,
            )
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def brands(self) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.brands(),
            lambda mock: mock.brands(),
        )
        if result.mode == "disabled":
            return _with_mode({"count": 0, "brands": []}, "disabled", False)
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def categories(self) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.categories(),
            lambda mock: mock.categories(),
        )
        if result.mode == "disabled":
            return _with_mode({"count": 0, "categories": []}, "disabled", False)
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def scan(self, body: dict[str, Any]) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.scan(body),
            lambda mock: mock.scan(body),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def inspect_url(self, url: str) -> dict[str, Any]:
        body = {"url": url}
        result = await self._run(
            lambda live: live.inspect_url(body),
            lambda mock: mock.inspect_url(body),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def verify_offer(self, offer_id: str, *, force_live: bool = False) -> dict[str, Any]:
        body = {"force_live": bool(force_live)}
        result = await self._run(
            lambda live: live.verify_offer(offer_id, body),
            lambda mock: mock.verify_offer(offer_id, body),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        return _with_mode(result.payload, result.mode, result.mock, result.warning)

    async def evidence(self, filename: str) -> dict[str, Any]:
        result = await self._run(
            lambda live: live.evidence(filename),
            lambda mock: mock.evidence(filename),
        )
        if result.mode == "disabled":
            raise SaleRadarError("Sale Radar is disabled (SALE_RADAR_ENABLED=false)")
        payload = dict(result.payload)
        payload["mode"] = result.mode
        payload["mock"] = result.mock
        return payload

    async def health(self) -> dict[str, Any]:
        if not self.enabled:
            return {"status": "disabled", "mode": self.mode, "enabled": False}
        if self._use_live():
            try:
                upstream = await self._live.brands()
                return {
                    "status": "ok",
                    "mode": self.mode,
                    "enabled": True,
                    "upstream": "live",
                    "brands_tracked": upstream.get("count", 0),
                }
            except SaleRadarError as exc:
                if not self._allow_mock_fallback():
                    return {
                        "status": "unavailable",
                        "mode": self.mode,
                        "enabled": True,
                        "upstream": "live",
                        "error": exc.message,
                    }
                return {
                    "status": "degraded",
                    "mode": self.mode,
                    "enabled": True,
                    "upstream": "mock",
                    "warning": exc.message,
                }
        return {"status": "ok", "mode": "mock", "enabled": True, "upstream": "in-process fixtures"}


_service: Optional[SaleRadarService] = None
_service_lock = threading.Lock()


def get_sale_radar_service() -> SaleRadarService:
    global _service
    if _service is None:
        with _service_lock:
            if _service is None:
                _service = SaleRadarService(get_settings())
    return _service
