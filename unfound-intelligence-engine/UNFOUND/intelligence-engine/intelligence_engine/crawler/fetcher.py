"""Polite HTTP fetcher with SSRF protection, rate limiting, conditional caching, and restriction detection."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx

from intelligence_engine.config import EngineConfig
from intelligence_engine.crawler.robots import RobotsPolicyManager
from intelligence_engine.quality.validation import is_safe_public_url
from intelligence_engine.storage.repositories import CacheRepository

logger = logging.getLogger(__name__)

_RESTRICTION_MARKERS = (
    "cf-browser-verification",
    "checking your browser before accessing",
    "attention required! | cloudflare",
    "g-recaptcha",
    "h-captcha",
    "verify you are human",
    "please enable javascript and cookies to continue",
    "access to this page has been denied",
)


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: str  # "ok", "not_modified", "blocked", "disallowed_robots", "error", "unsafe_url"
    status_code: Optional[int] = None
    content_type: str = ""
    text: str = ""
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    error: Optional[str] = None


def _looks_restricted(status_code: int, body: str) -> bool:
    if status_code in {401, 403, 429, 451}:
        return True
    lower = body[:20_000].lower()
    if any(marker in lower for marker in _RESTRICTION_MARKERS):
        return True
    return False


class PoliteFetcher:
    """Rate-limited, robots-aware, cache-enabled HTTP fetcher."""

    def __init__(
        self,
        config: EngineConfig,
        robots: Optional[RobotsPolicyManager] = None,
        cache_repo: Optional[CacheRepository] = None,
        transport: Optional[httpx.BaseTransport] = None,
        resolve_dns_for_ssrf: bool = True,
    ) -> None:
        self.config = config
        self._transport = transport
        self._resolve_dns = resolve_dns_for_ssrf if transport is None else False
        self.robots = robots or RobotsPolicyManager(
            user_agent=config.crawler_user_agent,
            timeout_seconds=min(config.crawler_timeout_seconds, 10.0),
            respect_robots=config.crawler_respect_robots,
            transport=transport,
        )
        self.cache_repo = cache_repo
        self._last_domain_request: dict[str, float] = {}

    def _respect_rate_limit(self, url: str) -> None:
        domain = urlparse(url).netloc.lower()
        robots_delay = self.robots.crawl_delay(url) or 0.0
        min_delay = max(self.config.crawler_rate_limit_seconds, robots_delay)
        if min_delay <= 0:
            return
        last_ts = self._last_domain_request.get(domain)
        if last_ts is not None:
            elapsed = time.monotonic() - last_ts
            if elapsed < min_delay:
                time.sleep(min_delay - elapsed)
        self._last_domain_request[domain] = time.monotonic()

    def fetch(self, url: str, check_robots: bool = True, use_cache: bool = True) -> FetchResult:
        if not is_safe_public_url(url, resolve_dns=self._resolve_dns):
            return FetchResult(url=url, final_url=url, status="unsafe_url", error="URL failed safety check")

        if check_robots and not self.robots.can_fetch(url):
            return FetchResult(
                url=url,
                final_url=url,
                status="disallowed_robots",
                error="Disallowed by robots.txt",
            )

        headers: dict[str, str] = {
            "User-Agent": self.config.crawler_user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        }

        if use_cache and self.cache_repo is not None:
            cached = self.cache_repo.get_crawl_cache(url)
            if cached is not None:
                ttl = timedelta(hours=self.config.crawler_cache_ttl_hours)
                fetched_at = cached.fetched_at
                if fetched_at.tzinfo is None:
                    fetched_at = fetched_at.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - fetched_at <= ttl:
                    if cached.etag:
                        headers["If-None-Match"] = cached.etag
                    if cached.last_modified:
                        headers["If-Modified-Since"] = cached.last_modified

        current_url = url
        max_redirects = 5

        try:
            with httpx.Client(
                timeout=self.config.crawler_timeout_seconds,
                follow_redirects=False,
                transport=self._transport,
            ) as client:
                for _ in range(max_redirects + 1):
                    self._respect_rate_limit(current_url)
                    resp = client.get(current_url, headers=headers)

                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            break
                        next_url = urljoin(current_url, location)
                        if not is_safe_public_url(next_url, resolve_dns=self._resolve_dns):
                            return FetchResult(
                                url=url,
                                final_url=current_url,
                                status="unsafe_url",
                                error="Redirect target failed safety check",
                            )
                        if check_robots and not self.robots.can_fetch(next_url):
                            return FetchResult(
                                url=url,
                                final_url=next_url,
                                status="disallowed_robots",
                                error="Redirect target disallowed by robots.txt",
                            )
                        current_url = next_url
                        continue

                    if resp.status_code == 304:
                        return FetchResult(
                            url=url,
                            final_url=current_url,
                            status="not_modified",
                            status_code=304,
                        )

                    raw_bytes = resp.content[: self.config.crawler_max_bytes]
                    encoding = resp.encoding or "utf-8"
                    text = raw_bytes.decode(encoding, errors="replace")
                    content_type = resp.headers.get("content-type", "")

                    if _looks_restricted(resp.status_code, text):
                        return FetchResult(
                            url=url,
                            final_url=current_url,
                            status="blocked",
                            status_code=resp.status_code,
                            content_type=content_type,
                            error=f"Restricted or anti-bot response (HTTP {resp.status_code})",
                        )

                    if resp.status_code >= 400:
                        return FetchResult(
                            url=url,
                            final_url=current_url,
                            status="error",
                            status_code=resp.status_code,
                            content_type=content_type,
                            error=f"HTTP {resp.status_code}",
                        )

                    etag = resp.headers.get("etag")
                    last_mod = resp.headers.get("last-modified")
                    if use_cache and self.cache_repo is not None:
                        content_hash = hashlib.sha256(raw_bytes).hexdigest()
                        self.cache_repo.upsert_crawl_cache(
                            url=url,
                            etag=etag,
                            last_modified=last_mod,
                            content_hash=content_hash,
                            status_code=resp.status_code,
                        )

                    return FetchResult(
                        url=url,
                        final_url=current_url,
                        status="ok",
                        status_code=resp.status_code,
                        content_type=content_type,
                        text=text,
                        etag=etag,
                        last_modified=last_mod,
                    )

                return FetchResult(
                    url=url,
                    final_url=current_url,
                    status="error",
                    error="Too many redirects",
                )
        except httpx.HTTPError as exc:
            logger.debug("HTTP fetch error for %s: %s", url, exc)
            return FetchResult(url=url, final_url=current_url, status="error", error=str(exc))
