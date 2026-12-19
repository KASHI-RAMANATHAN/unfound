import unittest
from datetime import datetime, timezone

from sale_radar.config import RadarConfig
from sale_radar.intelligence.price_analyzer import PriceAnalyzer
from sale_radar.models import (
    ExtractedOfferSignal,
    ProductRecord,
    SuspiciousFlag,
    VerificationStatus,
)


class TestPriceAnalyzer(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = PriceAnalyzer(RadarConfig())
        self.now = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)
        self.product = ProductRecord(
            product_id="p_test",
            brand_id="b_test",
            title="Test Handloom Shirt",
            category="Apparel",
            official_product_url="https://example.in/p",
            official_image_url="",
            currency="INR",
        )

    def test_genuine_price_drop_is_active(self) -> None:
        observations = [
            {"observed_price": 4000, "original_price": 4000, "observed_at": "2026-10-15T10:00:00+00:00"},
            {"observed_price": 4000, "original_price": 4000, "observed_at": "2026-11-15T10:00:00+00:00"},
            {"observed_price": 3000, "original_price": 4000, "observed_at": "2026-12-14T10:00:00+00:00"},
        ]
        signal = ExtractedOfferSignal(
            original_price=4000.0,
            sale_price=3000.0,
            in_stock=True,
            promo_code="CRAFT25",
            expires_at="2026-12-31T23:59:59+00:00",
        )
        offer = self.analyzer.evaluate(
            product=self.product,
            signal=signal,
            observations=observations,
            source_evidence_url="https://example.in/p",
            fetch_ok=True,
            now=self.now,
        )
        self.assertEqual(offer.verification_status, VerificationStatus.ACTIVE)
        self.assertEqual(offer.discount_percentage, 25.0)
        self.assertTrue(offer.is_genuine_drop)
        self.assertTrue(offer.is_significant_drop)
        self.assertEqual(offer.suspicious_flags, [])

    def test_inflated_mrp_anchor_is_flagged_and_not_active(self) -> None:
        observations = [
            {"observed_price": 2500, "original_price": 2500, "observed_at": "2026-10-10T10:00:00+00:00"},
            {"observed_price": 2500, "original_price": 2500, "observed_at": "2026-11-10T10:00:00+00:00"},
            {"observed_price": 2550, "original_price": 3800, "observed_at": "2026-12-14T10:00:00+00:00"},
        ]
        signal = ExtractedOfferSignal(original_price=3800.0, sale_price=2550.0, in_stock=True)
        offer = self.analyzer.evaluate(
            product=self.product,
            signal=signal,
            observations=observations,
            source_evidence_url="https://example.in/p",
            fetch_ok=True,
            now=self.now,
        )
        self.assertIn(SuspiciousFlag.INFLATED_MRP_ANCHOR.value, offer.suspicious_flags)
        self.assertEqual(offer.verification_status, VerificationStatus.UNVERIFIED)
        self.assertFalse(offer.is_genuine_drop)

    def test_stale_crossed_out_price_not_treated_as_active(self) -> None:
        observations = [
            {"observed_price": 1999, "original_price": 2999, "observed_at": "2026-09-01T10:00:00+00:00"},
            {"observed_price": 1999, "original_price": 2999, "observed_at": "2026-10-15T10:00:00+00:00"},
            {"observed_price": 1999, "original_price": 2999, "observed_at": "2026-12-14T10:00:00+00:00"},
        ]
        signal = ExtractedOfferSignal(original_price=2999.0, sale_price=1999.0, in_stock=True)
        offer = self.analyzer.evaluate(
            product=self.product,
            signal=signal,
            observations=observations,
            source_evidence_url="https://example.in/p",
            fetch_ok=True,
            now=self.now,
        )
        self.assertIn(SuspiciousFlag.STALE_CROSSED_OUT_PRICE.value, offer.suspicious_flags)
        self.assertEqual(offer.verification_status, VerificationStatus.UNVERIFIED)

    def test_expired_and_out_of_stock_states(self) -> None:
        expired_sig = ExtractedOfferSignal(
            original_price=2000.0,
            sale_price=1500.0,
            in_stock=True,
            expires_at="2026-11-30T23:59:59+00:00",
        )
        exp_offer = self.analyzer.evaluate(
            product=self.product,
            signal=expired_sig,
            observations=[],
            source_evidence_url="https://example.in/p",
            fetch_ok=True,
            now=self.now,
        )
        self.assertEqual(exp_offer.verification_status, VerificationStatus.EXPIRED)

        oos_sig = ExtractedOfferSignal(original_price=2000.0, sale_price=1500.0, in_stock=False)
        oos_offer = self.analyzer.evaluate(
            product=self.product,
            signal=oos_sig,
            observations=[],
            source_evidence_url="https://example.in/p",
            fetch_ok=True,
            now=self.now,
        )
        self.assertEqual(oos_offer.verification_status, VerificationStatus.UNAVAILABLE)


if __name__ == "__main__":
    unittest.main()
