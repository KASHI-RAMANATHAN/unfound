"""Polite robots.txt inspection and caching."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from intelligence_engine.quality.validation import is_safe_public_url

logger = logging.getLogger(__name__)


@dataclass
class DomainRobotsPolicy:
    can_fetch_root: bool
    parser: Optional[RobotFileParser]
    crawl_delay: Optional[float]
    sitemaps: list[str]
    status_note: str


class RobotsPolicyManager:
    """Fetches and caches robots.txt policies per netloc."""

    def __init__(
        self,
        user_agent: str,
        timeout_seconds: float = 10.0,
        respect_robots: bool = True,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.respect_robots = respect_robots
        self._transport = transport
        self._cache: dict[str, DomainRobotsPolicy] = {}

    def get_policy(self, url: str) -> DomainRobotsPolicy:
        parsed = urlparse(url)
        origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
        if origin in self._cache:
            return self._cache[origin]

        if not self.respect_robots:
            policy = DomainRobotsPolicy(
                can_fetch_root=True,
                parser=None,
                crawl_delay=None,
                sitemaps=[],
                status_note="robots_check_disabled",
            )
            self._cache[origin] = policy
            return policy

        robots_url = f"{origin}/robots.txt"
        if not is_safe_public_url(robots_url):
            policy = DomainRobotsPolicy(
                can_fetch_root=False,
                parser=None,
                crawl_delay=None,
                sitemaps=[],
                status_note="blocked_unsafe_url",
            )
            self._cache[origin] = policy
            return policy

        parser = RobotFileParser()
        parser.set_url(robots_url)

        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
                transport=self._transport,
            ) as client:
                resp = client.get(robots_url)

            if resp.status_code in {404, 410}:
                policy = DomainRobotsPolicy(
                    can_fetch_root=True,
                    parser=None,
                    crawl_delay=None,
                    sitemaps=[],
                    status_note=f"robots_absent_{resp.status_code}",
                )
            elif resp.status_code >= 500:
                # RFC 9309: temporary disallow on 5xx robots.txt
                policy = DomainRobotsPolicy(
                    can_fetch_root=False,
                    parser=None,
                    crawl_delay=None,
                    sitemaps=[],
                    status_note=f"robots_server_error_{resp.status_code}",
                )
            elif resp.status_code in {401, 403}:
                # Conservative: if site explicitly forbids robots.txt with 403, treat as restricted
                policy = DomainRobotsPolicy(
                    can_fetch_root=False,
                    parser=None,
                    crawl_delay=None,
                    sitemaps=[],
                    status_note=f"robots_forbidden_{resp.status_code}",
                )
            else:
                lines = resp.text.splitlines()
                parser.parse(lines)
                sitemaps = [
                    line.split(":", 1)[1].strip()
                    for line in lines
                    if line.lower().startswith("sitemap:")
                ]
                delay = parser.crawl_delay(self.user_agent) or parser.crawl_delay("*")
                policy = DomainRobotsPolicy(
                    can_fetch_root=parser.can_fetch(self.user_agent, origin + "/"),
                    parser=parser,
                    crawl_delay=float(delay) if delay is not None else None,
                    sitemaps=sitemaps,
                    status_note="robots_parsed",
                )
        except httpx.HTTPError as exc:
            logger.debug("robots.txt fetch failed for %s: %s", origin, exc)
            policy = DomainRobotsPolicy(
                can_fetch_root=True,
                parser=None,
                crawl_delay=None,
                sitemaps=[],
                status_note="robots_unreachable_allow_conservative",
            )

        self._cache[origin] = policy
        return policy

    def can_fetch(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        policy = self.get_policy(url)
        if policy.parser is not None:
            return bool(policy.parser.can_fetch(self.user_agent, url))
        return policy.can_fetch_root

    def crawl_delay(self, url: str) -> Optional[float]:
        return self.get_policy(url).crawl_delay

    def sitemaps(self, url: str) -> list[str]:
        return self.get_policy(url).sitemaps
