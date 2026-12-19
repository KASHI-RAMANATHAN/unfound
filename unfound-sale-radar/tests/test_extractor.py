import unittest

from sale_radar.extractor.offer_extractor import OfferExtractor


class TestOfferExtractor(unittest.TestCase):
    def setUp(self) -> None:
        self.extractor = OfferExtractor()

    def test_extracts_json_ld_prices_promo_and_expiry(self) -> None:
        html = """
        <html>
          <head>
            <script type="application/ld+json">
              {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": "Chanderi Kurta",
                "offers": {
                  "@type": "Offer",
                  "priceCurrency": "INR",
                  "price": "3200",
                  "priceValidUntil": "2027-01-15",
                  "availability": "https://schema.org/InStock",
                  "priceSpecification": [
                    {"priceType": "https://schema.org/ListPrice", "price": "4000"}
                  ]
                }
              }
            </script>
          </head>
          <body>
            <p>Use code LOOM20 at checkout. Valid until 2027-01-15.</p>
          </body>
        </html>
        """
        sig = self.extractor.extract(html)
        self.assertEqual(sig.title, "Chanderi Kurta")
        self.assertEqual(sig.currency, "INR")
        self.assertEqual(sig.original_price, 4000.0)
        self.assertEqual(sig.sale_price, 3200.0)
        self.assertEqual(sig.promo_code, "LOOM20")
        self.assertTrue(sig.in_stock)
        self.assertIsNotNone(sig.expires_at)
        self.assertTrue(sig.expires_at.startswith("2027-01-15"))

    def test_extracts_semantic_html_fallback_without_json_ld(self) -> None:
        html = """
        <html>
          <head>
            <meta property="og:title" content="Terracotta Kettle" />
            <meta property="product:price:amount" content="1440" />
            <meta property="product:price:currency" content="INR" />
          </head>
          <body>
            <del>₹1,800</del>
            <span class="sale-price">₹1,440</span>
            <p>Save 20% off — Valid till 20 Jan 2027</p>
          </body>
        </html>
        """
        sig = self.extractor.extract(html)
        self.assertEqual(sig.original_price, 1800.0)
        self.assertEqual(sig.sale_price, 1440.0)
        self.assertEqual(sig.stated_discount_pct, 20.0)
        self.assertTrue(sig.expires_at.startswith("2027-01-20"))

    def test_never_invents_missing_prices_or_promo_codes(self) -> None:
        html = "<html><body><h1>Artisan Craft Story</h1><p>Read about our heritage.</p></body></html>"
        sig = self.extractor.extract(html)
        self.assertIsNone(sig.original_price)
        self.assertIsNone(sig.sale_price)
        self.assertIsNone(sig.promo_code)
        self.assertIsNone(sig.expires_at)


if __name__ == "__main__":
    unittest.main()
