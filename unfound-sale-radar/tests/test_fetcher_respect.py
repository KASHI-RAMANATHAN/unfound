import io
import tempfile
import unittest
import urllib.error
from pathlib import Path

from sale_radar.config import RadarConfig
from sale_radar.crawler.fetcher import RespectfulFetcher
from sale_radar.db.store import RadarStore


class _FakeHTTPResponse:
    def __init__(self, body: str, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self._buf = io.BytesIO(body.encode("utf-8"))
        self.status = status
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestFetcherRespect(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.store = RadarStore(self.db_path)
        self.config = RadarConfig(
            db_path=self.db_path,
            min_domain_interval_seconds=0.0,
            max_retries=0,
        )

    def tearDown(self) -> None:
        self.store.close()
        self.tmpdir.cleanup()

    def test_refuses_robots_disallowed_paths(self) -> None:
        def fake_opener(req, timeout=5):
            if req.full_url.endswith("/robots.txt"):
                return _FakeHTTPResponse("User-agent: *\nDisallow: /private-sale\n")
            raise AssertionError("Should not request disallowed URL")

        fetcher = RespectfulFetcher(self.config, self.store, opener=fake_opener)
        outcome = fetcher.fetch_live_url("https://brand.in/private-sale/item")
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.access_restricted)
        self.assertIn("robots.txt", outcome.error_reason)

    def test_refuses_captcha_pages_without_bypass(self) -> None:
        def fake_opener(req, timeout=5):
            if req.full_url.endswith("/robots.txt"):
                return _FakeHTTPResponse("User-agent: *\nAllow: /\n")
            return _FakeHTTPResponse("<html><body>Please verify you are human - g-recaptcha</body></html>")

        fetcher = RespectfulFetcher(self.config, self.store, opener=fake_opener)
        outcome = fetcher.fetch_live_url("https://brand.in/product/1")
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.access_restricted)
        self.assertIn("CAPTCHA", outcome.error_reason)

    def test_respects_http_403_and_caches_successful_fetches(self) -> None:
        calls = {"product": 0}

        def fake_opener(req, timeout=5):
            if req.full_url.endswith("/robots.txt"):
                return _FakeHTTPResponse("User-agent: *\nAllow: /\n")
            if "blocked" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
            calls["product"] += 1
            return _FakeHTTPResponse("<html><body><span>₹1,000</span></body></html>", headers={"ETag": '"v1"'})

        fetcher = RespectfulFetcher(self.config, self.store, opener=fake_opener)
        blocked = fetcher.fetch_live_url("https://brand.in/blocked")
        self.assertFalse(blocked.ok)
        self.assertTrue(blocked.access_restricted)

        first = fetcher.fetch_live_url("https://brand.in/ok")
        second = fetcher.fetch_live_url("https://brand.in/ok")
        self.assertTrue(first.ok)
        self.assertFalse(first.from_cache)
        self.assertTrue(second.ok)
        self.assertTrue(second.from_cache)
        self.assertEqual(calls["product"], 1)


if __name__ == "__main__":
    unittest.main()
