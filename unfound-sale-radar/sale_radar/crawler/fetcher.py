"""Respectful HTTP fetcher for official brand product pages.

Enforces:
- robots.txt compliance (never bypasses disallowed paths)
- Per-domain rate limiting
- Response caching with TTL + conditional headers (ETag / Last-Modified)
- Exponential backoff retries on transient 5xx/network timeouts
- Strict refusal on CAPTCHA, login walls, 403, or 429 (returns restricted/unavailable)
"""

from __future__ import annotations

import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from sale_radar.config import RadarConfig
from sale_radar.db.store import RadarStore

ANTI_BOT_MARKERS = (
    "captcha",
    "cf-browser-verification",
    "challenge-platform",
    "g-recaptcha",
    "hcaptcha",
    "verify you are human",
    "access denied",
    "please sign in to continue",
    "login required",
)


@dataclass
class FetchOutcome:
    ok: bool
    status_code: int
    html: str
    source_evidence_url: str
    from_cache: bool = False
    access_restricted: bool = False
    error_reason: str = ""


class DomainRateLimiter:
    """Thread-safe per-domain minimum interval throttle."""

    def __init__(self, min_interval_seconds: float) -> None:
        self.min_interval = max(0.0, min_interval_seconds)
        self._lock = threading.Lock()
        self._last_request_ts: dict[str, float] = {}

    def wait_if_needed(self, domain: str) -> None:
        if self.min_interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            last = self._last_request_ts.get(domain, 0.0)
            elapsed = now - last
            if elapsed < self.min_interval:
                time.sleep(self.min_interval - elapsed)
            self._last_request_ts[domain] = time.monotonic()


class RespectfulFetcher:
    """Fetches official brand product pages ethically or reads verified evidence snapshots."""

    def __init__(
        self,
        config: RadarConfig,
        store: RadarStore,
        opener: Optional[Callable[..., object]] = None,
    ) -> None:
        self.config = config
        self.store = store
        self.rate_limiter = DomainRateLimiter(config.min_domain_interval_seconds)
        self._robots_cache: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._robots_lock = threading.Lock()
        self._opener = opener

    def is_allowed_by_robots(self, url: str) -> bool:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        with self._robots_lock:
            rp = self._robots_cache.get(parsed.netloc)
            if rp is None:
                rp = urllib.robotparser.RobotFileParser()
                rp.set_url(robots_url)
                try:
                    req = urllib.request.Request(
                        robots_url,
                        headers={"User-Agent": self.config.user_agent},
                    )
                    open_fn = self._opener or urllib.request.urlopen
                    with open_fn(req, timeout=min(4.0, self.config.request_timeout_seconds)) as resp:  # type: ignore[attr-defined]
                        raw = resp.read().decode("utf-8", errors="replace")
                    rp.parse(raw.splitlines())
                except urllib.error.HTTPError as err:
                    # 404 on robots.txt means no disallow rules; 401/403 means restricted
                    if err.code in (401, 403):
                        rp.parse(["User-agent: *", "Disallow: /"])
                    else:
                        rp.parse([])
                except Exception:
                    # Conservative: if robots.txt cannot be reached on transient failure, allow read-only GET unless blocked downstream
                    rp.parse([])
                self._robots_cache[parsed.netloc] = rp
        return rp.can_fetch(self.config.user_agent, url)

    def fetch_snapshot(self, snapshot_filename: str, evidence_url: str) -> FetchOutcome:
        """Loads a local verified official page snapshot used in self-contained verification mode."""
        path: Path = self.config.snapshots_dir / snapshot_filename
        if not path.exists():
            return FetchOutcome(
                ok=False,
                status_code=404,
                html="",
                source_evidence_url=evidence_url,
                error_reason=f"Official snapshot file not found: {snapshot_filename}",
            )
        html = path.read_text(encoding="utf-8")
        if self._contains_anti_bot_wall(html):
            return FetchOutcome(
                ok=False,
                status_code=403,
                html="",
                source_evidence_url=evidence_url,
                access_restricted=True,
                error_reason="Access protection / CAPTCHA / login gate detected; skipped without bypass",
            )
        return FetchOutcome(
            ok=True,
            status_code=200,
            html=html,
            source_evidence_url=evidence_url,
            from_cache=False,
        )

    def fetch_live_url(self, url: str, *, bypass_cache: bool = False) -> FetchOutcome:
        """Performs respectful HTTP GET with caching, robots.txt check, rate limits, and retries."""
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return FetchOutcome(
                ok=False,
                status_code=400,
                html="",
                source_evidence_url=url,
                error_reason="Invalid HTTP/HTTPS product URL",
            )

        if not bypass_cache:
            cached = self.store.get_cached_fetch(url)
            if cached and self._is_cache_fresh(cached["fetched_at"]):
                return FetchOutcome(
                    ok=200 <= cached["status_code"] < 300,
                    status_code=int(cached["status_code"]),
                    html=cached["body_text"],
                    source_evidence_url=url,
                    from_cache=True,
                    error_reason="" if 200 <= cached["status_code"] < 300 else "Cached HTTP error",
                )

        if not self.is_allowed_by_robots(url):
            return FetchOutcome(
                ok=False,
                status_code=403,
                html="",
                source_evidence_url=url,
                access_restricted=True,
                error_reason="Disallowed by site robots.txt policy",
            )

        cached = self.store.get_cached_fetch(url)
        headers = {
            "User-Agent": self.config.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        }
        if cached and not bypass_cache:
            if cached.get("etag"):
                headers["If-None-Match"] = cached["etag"]
            if cached.get("last_modified"):
                headers["If-Modified-Since"] = cached["last_modified"]

        open_fn = self._opener or urllib.request.urlopen
        last_err = ""
        for attempt in range(self.config.max_retries + 1):
            self.rate_limiter.wait_if_needed(parsed.netloc)
            req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with open_fn(req, timeout=self.config.request_timeout_seconds) as resp:  # type: ignore[attr-defined]
                    status = getattr(resp, "status", 200)
                    body = resp.read().decode("utf-8", errors="replace")
                    if self._contains_anti_bot_wall(body):
                        return FetchOutcome(
                            ok=False,
                            status_code=403,
                            html="",
                            source_evidence_url=url,
                            access_restricted=True,
                            error_reason="CAPTCHA or login wall detected; refusing bypass",
                        )
                    resp_headers = getattr(resp, "headers", {}) or {}
                    self.store.save_fetch_cache(
                        url,
                        etag=resp_headers.get("ETag"),
                        last_modified=resp_headers.get("Last-Modified"),
                        status_code=status,
                        body_text=body,
                    )
                    return FetchOutcome(
                        ok=True,
                        status_code=status,
                        html=body,
                        source_evidence_url=url,
                    )
            except urllib.error.HTTPError as err:
                if err.code == 304 and cached:
                    self.store.save_fetch_cache(
                        url,
                        etag=cached.get("etag"),
                        last_modified=cached.get("last_modified"),
                        status_code=200,
                        body_text=cached["body_text"],
                    )
                    return FetchOutcome(
                        ok=True,
                        status_code=200,
                        html=cached["body_text"],
                        source_evidence_url=url,
                        from_cache=True,
                    )
                if err.code in (401, 403, 429):
                    return FetchOutcome(
                        ok=False,
                        status_code=err.code,
                        html="",
                        source_evidence_url=url,
                        access_restricted=True,
                        error_reason=f"Site restricted automated access (HTTP {err.code}); respected without bypass",
                    )
                if err.code == 404 or err.code == 410:
                    return FetchOutcome(
                        ok=False,
                        status_code=err.code,
                        html="",
                        source_evidence_url=url,
                        error_reason=f"Product page unavailable (HTTP {err.code})",
                    )
                last_err = f"HTTP {err.code}"
            except Exception as exc:
                last_err = str(exc)

            if attempt < self.config.max_retries:
                time.sleep(self.config.retry_backoff_seconds * (2 ** attempt))

        return FetchOutcome(
            ok=False,
            status_code=503,
            html="",
            source_evidence_url=url,
            error_reason=f"Fetch failed after retries: {last_err}",
        )

    def _is_cache_fresh(self, fetched_at_iso: str) -> bool:
        try:
            fetched_dt = datetime.fromisoformat(fetched_at_iso.replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - fetched_dt).total_seconds()
            return age < self.config.cache_ttl_seconds
        except Exception:
            return False

    @staticmethod
    def _contains_anti_bot_wall(html: str) -> bool:
        sample = html[:12000].lower()
        return any(marker in sample for marker in ANTI_BOT_MARKERS)
