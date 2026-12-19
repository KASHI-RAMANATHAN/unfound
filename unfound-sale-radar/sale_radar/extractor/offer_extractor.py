"""Evidence-grounded offer, price, promo code, and expiry extraction.

Never invents prices, discounts, or promo codes. Only extracts values explicitly
present in:
1. Schema.org JSON-LD (`Product` / `Offer` / `AggregateOffer`)
2. OpenGraph / product meta tags (`product:price:amount`, `og:price:amount`)
3. Semantic HTML price elements (`<del>`, `<s>`, `data-compare-price`, `data-sale-price`,
   `data-promo-code`, `data-offer-expires`, INR `₹` / `Rs.` patterns)
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Optional

from sale_radar.models import ExtractedOfferSignal

PRICE_RE = re.compile(r"(?:₹|Rs\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
DISCOUNT_PCT_RE = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*%\s*(?:off|discount|save)", re.IGNORECASE)
PROMO_CODE_RE = re.compile(
    r"(?:use\s+code|promo\s*code|coupon\s*code|code)\s*[:\-]?\s*['\"]?([A-Z0-9]{4,18})['\"]?",
    re.IGNORECASE,
)
EXPIRY_ISO_RE = re.compile(
    r"(?:valid\s+(?:till|until)|expires?\s*(?:on)?|ends?\s*(?:on)?)\s*[:\-]?\s*"
    r"(\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)?)",
    re.IGNORECASE,
)
EXPIRY_TEXT_DATE_RE = re.compile(
    r"(?:valid\s+(?:till|until)|expires?\s*(?:on)?|ends?\s*(?:on)?)\s*[:\-]?\s*"
    r"(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})",
    re.IGNORECASE,
)


class _StructuredHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.json_ld_blocks: list[str] = []
        self.meta_tags: dict[str, str] = {}
        self.title_text: str = ""
        self.strike_texts: list[str] = []
        self.sale_price_texts: list[str] = []
        self.promo_attr_values: list[str] = []
        self.campaign_attr_values: list[str] = []
        self.expiry_attr_values: list[str] = []
        self.compare_attr_values: list[str] = []
        self.current_attr_values: list[str] = []
        self.body_chunks: list[str] = []

        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._in_title = False
        self._in_strike = False
        self._strike_buf: list[str] = []
        self._in_sale_el = False
        self._sale_buf: list[str] = []
        self._in_script_or_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        tag_l = tag.lower()

        if tag_l == "script":
            self._in_script_or_style = True
            if "ld+json" in attr_map.get("type", "").lower():
                self._in_json_ld = True
                self._json_ld_buf = []
            return
        if tag_l == "style":
            self._in_script_or_style = True
            return
        if tag_l == "title":
            self._in_title = True

        if tag_l == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").lower()
            val = attr_map.get("content", "").strip()
            if key and val:
                self.meta_tags[key] = val

        # Explicit semantic data attributes
        if "data-compare-price" in attr_map:
            self.compare_attr_values.append(attr_map["data-compare-price"])
        if "data-original-price" in attr_map:
            self.compare_attr_values.append(attr_map["data-original-price"])
        if "data-sale-price" in attr_map:
            self.current_attr_values.append(attr_map["data-sale-price"])
        if "data-current-price" in attr_map:
            self.current_attr_values.append(attr_map["data-current-price"])
        if "data-promo-code" in attr_map:
            self.promo_attr_values.append(attr_map["data-promo-code"])
        if "data-campaign-name" in attr_map:
            self.campaign_attr_values.append(attr_map["data-campaign-name"])
        if "data-offer-expires" in attr_map:
            self.expiry_attr_values.append(attr_map["data-offer-expires"])

        cls = attr_map.get("class", "").lower()
        if tag_l in ("del", "s", "strike") or "compare-price" in cls or "original-price" in cls or "mrp" in cls:
            self._in_strike = True
            self._strike_buf = []
        elif "sale-price" in cls or "current-price" in cls or "offer-price" in cls:
            self._in_sale_el = True
            self._sale_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "script":
            if self._in_json_ld:
                self.json_ld_blocks.append("".join(self._json_ld_buf).strip())
                self._in_json_ld = False
            self._in_script_or_style = False
            return
        if tag_l == "style":
            self._in_script_or_style = False
            return
        if tag_l == "title":
            self._in_title = False
        if self._in_strike and tag_l in ("del", "s", "strike", "span", "div"):
            text = "".join(self._strike_buf).strip()
            if text:
                self.strike_texts.append(text)
            self._in_strike = False
        if self._in_sale_el and tag_l in ("span", "div", "p", "strong"):
            text = "".join(self._sale_buf).strip()
            if text:
                self.sale_price_texts.append(text)
            self._in_sale_el = False

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._in_script_or_style:
            return
        if self._in_title:
            self.title_text += data
        if self._in_strike:
            self._strike_buf.append(data)
        if self._in_sale_el:
            self._sale_buf.append(data)
        cleaned = " ".join(data.split())
        if cleaned:
            self.body_chunks.append(cleaned)


class OfferExtractor:
    """Extracts verified price, promo code, stock, and expiry signals from HTML."""

    def extract(self, html: str, fallback_currency: str = "INR") -> ExtractedOfferSignal:
        parser = _StructuredHTMLParser()
        parser.feed(html)
        parser.close()

        signal = ExtractedOfferSignal(currency=fallback_currency)
        body_text = " ".join(parser.body_chunks)

        # 1. JSON-LD Schema.org Product/Offer extraction (highest reliability)
        json_ld_data = self._extract_from_json_ld(parser.json_ld_blocks)
        if json_ld_data:
            signal.title = json_ld_data.get("title") or signal.title
            signal.currency = json_ld_data.get("currency") or signal.currency
            signal.sale_price = json_ld_data.get("sale_price")
            signal.original_price = json_ld_data.get("original_price")
            signal.expires_at = json_ld_data.get("expires_at")
            signal.in_stock = json_ld_data.get("in_stock")
            signal.extraction_method = "json_ld"
            signal.raw_evidence["json_ld"] = json_ld_data

        # 2. OpenGraph / Meta tags
        meta_price = self._parse_number(
            parser.meta_tags.get("product:price:amount")
            or parser.meta_tags.get("og:price:amount")
        )
        meta_currency = (
            parser.meta_tags.get("product:price:currency")
            or parser.meta_tags.get("og:price:currency")
        )
        if meta_currency:
            signal.currency = meta_currency.upper()
        if signal.sale_price is None and meta_price is not None:
            signal.sale_price = meta_price
            if signal.extraction_method == "none":
                signal.extraction_method = "meta_tags"
        if not signal.title:
            signal.title = parser.meta_tags.get("og:title") or parser.title_text.strip() or None

        # 3. Semantic compare-at / strikethrough / data attributes
        if signal.original_price is None:
            for raw in parser.compare_attr_values + parser.strike_texts:
                val = self._parse_price_from_text(raw)
                if val is not None:
                    signal.original_price = val
                    break

        if signal.sale_price is None:
            for raw in parser.current_attr_values + parser.sale_price_texts:
                val = self._parse_price_from_text(raw)
                if val is not None:
                    signal.sale_price = val
                    if signal.extraction_method == "none":
                        signal.extraction_method = "semantic_html"
                    break

        # 4. Out-of-stock textual indicator fallback
        if signal.in_stock is None:
            lower_body = body_text.lower()
            if "out of stock" in lower_body or "sold out" in lower_body:
                signal.in_stock = False
            elif "in stock" in lower_body or "add to bag" in lower_body or "add to cart" in lower_body:
                signal.in_stock = True

        # 5. Stated discount % claim (used to cross-check math for suspicious mismatches)
        disc_match = DISCOUNT_PCT_RE.search(body_text)
        if disc_match:
            try:
                signal.stated_discount_pct = float(disc_match.group(1))
            except ValueError:
                pass

        # 6. Official promo code & campaign name (explicit only)
        if parser.promo_attr_values:
            code = parser.promo_attr_values[0].strip().upper()
            if code:
                signal.promo_code = code
        else:
            promo_match = PROMO_CODE_RE.search(body_text)
            if promo_match:
                candidate = promo_match.group(1).strip().upper()
                if candidate not in {"CODE", "HERE", "NONE", "FREE"}:
                    signal.promo_code = candidate

        if parser.campaign_attr_values:
            signal.campaign_name = parser.campaign_attr_values[0].strip() or None

        # 7. Explicit expiry date (attribute -> JSON-LD priceValidUntil -> text pattern)
        if parser.expiry_attr_values:
            signal.expires_at = self._normalize_date(parser.expiry_attr_values[0]) or signal.expires_at
        if not signal.expires_at:
            m_iso = EXPIRY_ISO_RE.search(body_text)
            if m_iso:
                signal.expires_at = self._normalize_date(m_iso.group(1))
            else:
                m_txt = EXPIRY_TEXT_DATE_RE.search(body_text)
                if m_txt:
                    signal.expires_at = self._normalize_date(m_txt.group(1))

        signal.raw_evidence.update(
            {
                "strike_prices": parser.strike_texts[:3],
                "sale_price_texts": parser.sale_price_texts[:3],
                "promo_code": signal.promo_code,
                "expires_at": signal.expires_at,
                "stated_discount_pct": signal.stated_discount_pct,
            }
        )
        return signal

    def _extract_from_json_ld(self, blocks: list[str]) -> Optional[dict[str, Any]]:
        for block in blocks:
            if not block:
                continue
            try:
                parsed = json.loads(block)
            except json.JSONDecodeError:
                continue
            candidates = parsed if isinstance(parsed, list) else [parsed]
            # Handle @graph container
            expanded: list[dict[str, Any]] = []
            for item in candidates:
                if isinstance(item, dict):
                    if isinstance(item.get("@graph"), list):
                        expanded.extend(g for g in item["@graph"] if isinstance(g, dict))
                    else:
                        expanded.append(item)

            for obj in expanded:
                obj_type = obj.get("@type", "")
                if isinstance(obj_type, list):
                    is_product = any(t.lower() == "product" for t in obj_type if isinstance(t, str))
                else:
                    is_product = isinstance(obj_type, str) and obj_type.lower() == "product"
                if not is_product:
                    continue

                offers = obj.get("offers")
                if isinstance(offers, list):
                    offers = offers[0] if offers else None
                if not isinstance(offers, dict):
                    continue

                sale_price = self._parse_number(offers.get("price") or offers.get("lowPrice"))
                original_price = self._parse_number(offers.get("highPrice"))
                # Check Shopify-style priceSpecification listPrice
                price_spec = offers.get("priceSpecification")
                if isinstance(price_spec, list):
                    for spec in price_spec:
                        if isinstance(spec, dict):
                            ptype = str(spec.get("priceType", "")).lower()
                            if "listprice" in ptype or "strikethrough" in ptype:
                                original_price = self._parse_number(spec.get("price")) or original_price
                elif isinstance(price_spec, dict):
                    ptype = str(price_spec.get("priceType", "")).lower()
                    if "listprice" in ptype or "strikethrough" in ptype:
                        original_price = self._parse_number(price_spec.get("price")) or original_price

                avail = str(offers.get("availability", "")).lower()
                in_stock: Optional[bool] = None
                if "instock" in avail:
                    in_stock = True
                elif "outofstock" in avail or "discontinued" in avail:
                    in_stock = False

                return {
                    "title": obj.get("name"),
                    "currency": str(offers.get("priceCurrency", "INR")).upper(),
                    "sale_price": sale_price,
                    "original_price": original_price,
                    "expires_at": self._normalize_date(offers.get("priceValidUntil")),
                    "in_stock": in_stock,
                }
        return None

    @staticmethod
    def _parse_number(value: Any) -> Optional[float]:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value) if value > 0 else None
        cleaned = str(value).replace(",", "").strip()
        try:
            num = float(cleaned)
            return num if num > 0 else None
        except ValueError:
            return None

    @classmethod
    def _parse_price_from_text(cls, text: str) -> Optional[float]:
        match = PRICE_RE.search(text)
        if match:
            return cls._parse_number(match.group(1))
        return cls._parse_number(text)

    @staticmethod
    def _normalize_date(raw: Optional[str]) -> Optional[str]:
        if not raw:
            return None
        val = raw.strip()
        if not val:
            return None
        # Try ISO first
        try:
            dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
        except ValueError:
            pass
        for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(val, fmt).replace(
                    hour=23, minute=59, second=59, tzinfo=timezone.utc
                )
                return dt.isoformat()
            except ValueError:
                continue
        return None
