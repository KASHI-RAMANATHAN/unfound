import json
import tempfile
import unittest
from pathlib import Path

from sale_radar.adapters.intelligence_adapter import FileIntelligenceAdapter


class TestUnfoundCatalogAdapter(unittest.TestCase):
    def test_unfound_export_without_coordinates_is_accepted(self) -> None:
        payload = {
            "brands": [
                {
                    "brand_id": "6b1d0f4e-0000-4000-8000-000000000001",
                    "name": "Neelam Loom",
                    "slug": "neelam-loom",
                    "official_website": "https://neelamloom.in",
                    "category": "Apparel",
                    "city": "Jaipur",
                    "state": "",
                    "craft_heritage": "",
                    "verified_by_unfound": True,
                }
            ],
            "products": [
                {
                    "product_id": "6b1d0f4e-0000-4000-8000-000000000002",
                    "brand_id": "6b1d0f4e-0000-4000-8000-000000000001",
                    "title": "Indigo Chanderi Overshirt",
                    "category": "Apparel",
                    "official_product_url": "https://neelamloom.in/products/indigo",
                    "official_image_url": "",
                    "currency": "INR",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            brands, products = FileIntelligenceAdapter(path).fetch_catalog()

        self.assertEqual(len(brands), 1)
        self.assertIsNone(brands[0].latitude)
        self.assertIsNone(brands[0].longitude)
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0].official_image_url, "")

    def test_products_for_unknown_brands_and_blank_urls_are_skipped(self) -> None:
        payload = {
            "brands": [
                {
                    "brand_id": "b1",
                    "name": "One",
                    "slug": "one",
                    "official_website": "",
                }
            ],
            "products": [
                {"product_id": "p0", "brand_id": "missing", "title": "X", "official_product_url": "https://x.in/products/x"},
                {"product_id": "p1", "brand_id": "b1", "title": "No URL", "official_product_url": ""},
                {"product_id": "p2", "brand_id": "b1", "title": "Kept", "official_product_url": "https://one.in/products/kept"},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            brands, products = FileIntelligenceAdapter(path).fetch_catalog()

        self.assertEqual(len(brands), 1)
        self.assertEqual([p.product_id for p in products], ["p2"])


if __name__ == "__main__":
    unittest.main()
