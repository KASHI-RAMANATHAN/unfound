import json
import tempfile
import unittest
from pathlib import Path

from sale_radar.api.server import SaleRadarApplication
from sale_radar.config import RadarConfig


class TestApiAndStore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "api_test.db"
        self.config = RadarConfig(
            db_path=db_path,
            min_domain_interval_seconds=0.0,
            background_scan_interval_seconds=0,
        )
        self.app = SaleRadarApplication(self.config)
        self.app.bootstrap()

    def tearDown(self) -> None:
        self.app.store.close()
        self.tmpdir.cleanup()

    def test_bootstrap_verifies_genuine_and_flags_suspicious_and_expired(self) -> None:
        status, _, body = self.app.handle_request("GET", "/api/offers")
        self.assertEqual(status, 200)
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["count"], 8)

        by_product = {o["product_id"]: o for o in payload["offers"]}
        # Genuine active offer
        self.assertEqual(by_product["prod_neelam_chanderi_01"]["verification_status"], "active")
        self.assertEqual(by_product["prod_neelam_chanderi_01"]["promo_code"], "WEAVE30")
        self.assertEqual(by_product["prod_neelam_chanderi_01"]["discount_percentage"], 30.0)
        self.assertTrue(by_product["prod_neelam_chanderi_01"]["is_genuine_drop"])

        # Suspicious inflated MRP anchor must be flagged & not active
        self.assertTrue(by_product["prod_vanya_kurta_07"]["is_flagged"])
        self.assertIn("INFLATED_MRP_ANCHOR", by_product["prod_vanya_kurta_07"]["suspicious_flags"])
        self.assertEqual(by_product["prod_vanya_kurta_07"]["verification_status"], "unverified")

        # Expired festive offer
        self.assertEqual(by_product["prod_kochi_runner_08"]["verification_status"], "expired")

    def test_summary_map_ready_and_openapi_endpoints(self) -> None:
        status, _, summary_raw = self.app.handle_request("GET", "/api/radar/summary")
        self.assertEqual(status, 200)
        summary = json.loads(summary_raw.decode("utf-8"))
        self.assertEqual(summary["active_verified_count"], 6)
        self.assertEqual(summary["flagged_suspicious_count"], 1)
        self.assertEqual(summary["expired_count"], 1)
        self.assertIn("active_verified_count", summary["definitions"])
        self.assertIn("errors_count", summary["definitions"])

        status, _, map_raw = self.app.handle_request("GET", "/api/radar/map-ready")
        self.assertEqual(status, 200)
        map_data = json.loads(map_raw.decode("utf-8"))
        self.assertGreaterEqual(map_data["total_clusters"], 5)
        self.assertEqual(map_data["region"], "India")

        status, _, spec_raw = self.app.handle_request("GET", "/api/openapi.json")
        self.assertEqual(status, 200)
        spec = json.loads(spec_raw.decode("utf-8"))
        self.assertIn("/offers", spec["paths"])

    def test_scan_limits_subset_verify_and_evidence(self) -> None:
        req_body = json.dumps({
            "mode": "manual",
            "limit": 1,
            "product_ids": ["prod_neelam_chanderi_01", "prod_vanya_kurta_07"],
        }).encode("utf-8")
        status, _, body = self.app.handle_request("POST", "/api/scans/run", req_body)
        self.assertEqual(status, 200)
        scan = json.loads(body.decode("utf-8"))["scan"]
        self.assertEqual(scan["products_checked"], 1)
        self.assertIn("unavailable", scan["summary"])
        self.assertIn("error(s)", scan["summary"])

        # Direct limit is capped at the configured maximum.
        capped = self.app.engine.run_scan_cycle(mode="manual", limit=10_000)
        self.assertLessEqual(capped["products_checked"], self.config.scan_max_limit)

        status, _, body = self.app.handle_request(
            "POST", "/api/offers/prod_neelam_chanderi_01/verify", json.dumps({}).encode("utf-8")
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body.decode("utf-8"))["product_id"], "prod_neelam_chanderi_01")
        status, _, _ = self.app.handle_request(
            "POST", "/api/offers/does_not_exist/verify", json.dumps({}).encode("utf-8")
        )
        self.assertEqual(status, 404)

        status, content_type, evidence = self.app.handle_request(
            "GET", "/api/evidence/neelam_chanderi_overshirt.html"
        )
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"html", evidence.lower())
        status, _, _ = self.app.handle_request("GET", "/api/evidence/missing.html")
        self.assertEqual(status, 404)

    def test_inspect_snapshot_endpoint(self) -> None:
        req_body = json.dumps({"url": "snapshot://neelam_chanderi_overshirt.html"}).encode("utf-8")
        status, _, body = self.app.handle_request("POST", "/api/inspect-url", req_body)
        self.assertEqual(status, 200)
        report = json.loads(body.decode("utf-8"))
        self.assertTrue(report["reachable"])
        self.assertEqual(report["extracted"]["promo_code"], "WEAVE30")
        self.assertEqual(report["extracted"]["sale_price"], 3360.0)


if __name__ == "__main__":
    unittest.main()
