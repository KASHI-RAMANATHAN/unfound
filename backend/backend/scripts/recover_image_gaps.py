"""Second pass for products that still have no official image.

Tries later gallery images (so one duplicate does not block a product) and, when the
stored product URL is dead, the brand's public Shopify product feed with a strict
title match. Only official brand sources are used.
"""
import asyncio
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import asyncpg
import requests

from recover_official_images import (
    DB_URL, OUT_DIR, MANIFEST, PUBLIC_PREFIX, UA, HEADERS, allowed, brand_domain_ok,
    download_image, extract_candidates, get, slugify,
)


def norm_title(t: str) -> str:
    t = re.sub(r"\$[\d.,]+\s*USD", "", t or "", flags=re.I)
    return re.sub(r"[^a-z0-9 ]", " ", t.lower()).strip()


def hashes_on_disk():
    out = set()
    for p in OUT_DIR.rglob("*.jpg"):
        out.add(hashlib.sha1(p.read_bytes()).hexdigest())
    return out


def shopify_products(domain):
    for scheme in ("https://", "https://www."):
        try:
            r = requests.get(scheme + domain + "/products.json?limit=250", headers=HEADERS, timeout=20)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict) and data.get("products"):
                    return data["products"]
        except Exception:
            pass
    return []


async def main():
    conn = await asyncpg.connect(DB_URL)
    seen = hashes_on_disk()
    rows = await conn.fetch(
        """select p.id, p.name, p.slug, p.official_url, b.name brand, b.slug bslug, b.domain, b.official_url base
           from products p join brands b on b.id=p.brand_id
           where p.image_url is null order by b.name, p.name"""
    )
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    fixed = 0
    for row in rows:
        got = None
        purl = row["official_url"]
        # 1) Retry the product page, accepting a later gallery photograph.
        if purl and allowed(purl):
            try:
                r = get(purl)
                if r.status_code == 200:
                    cands, _ = extract_candidates(r.text, r.url)
                    tried = 0
                    for _, u in cands:
                        if not brand_domain_ok(u, row["domain"] or ""):
                            continue
                        tried += 1
                        if tried > 12:
                            break
                        g, _e = download_image(u, row["domain"] or "", OUT_DIR / row["bslug"] / slugify(row["slug"]))
                        if g and g["sha1"] not in seen:
                            g["source_url"] = u
                            g["page_url"] = purl
                            got = g
                            break
            except Exception:
                pass
        # 2) Dead product URL: strict title match against the public product feed.
        if not got:
            products = shopify_products(row["domain"] or "")
            want = set(norm_title(row["name"]).split())
            best, best_score = None, 0.0
            for p in products:
                have = set(norm_title(p.get("title", "")).split())
                if not want or not have:
                    continue
                score = len(want & have) / len(want | have)
                if score > best_score:
                    best, best_score = p, score
            if best and best_score >= 0.75 and best.get("images"):
                for im in best["images"][:5]:
                    u = im.get("src")
                    if not u:
                        continue
                    g, _e = download_image(u, row["domain"] or "", OUT_DIR / row["bslug"] / slugify(row["slug"]))
                    if g and g["sha1"] not in seen:
                        g["source_url"] = u
                        g["page_url"] = f"https://{row['domain']}/products/{best.get('handle','')}"
                        got = g
                        break
        if not got:
            print("STILL EMPTY", row["brand"], "|", row["name"])
            continue
        seen.add(got["sha1"])
        rel = f"{PUBLIC_PREFIX}/{row['bslug']}/{slugify(row['slug'])}.jpg"
        await conn.execute(
            "update products set image_url=$1, image_permission_status='source_display', last_checked_at=now() where id=$2",
            rel, row["id"],
        )
        await conn.execute(
            """insert into evidence (id, entity_type, entity_id, evidence_type, source_url, observed_field,
                    observed_value, permission_status, review_status, notes, checked_at)
               values (gen_random_uuid(), 'product', $1, 'image_rights', $2, 'image_url', $3, 'unknown', 'pending', $4, now())""",
            row["id"], got["page_url"], got["source_url"],
            f"official source image; local copy {rel}; recovered in second pass",
        )
        for b in manifest["brands"]:
            if b["slug"] == row["bslug"]:
                b["discovered"] = b.get("discovered", 0) + 1
                b["retrieved"] = b.get("retrieved", 0) + 1
                b["matched"] = b.get("matched", 0) + 1
        fixed += 1
        print("FIXED", row["brand"], "|", row["name"], "->", got["source_url"][:90])
    MANIFEST.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print("fixed:", fixed, "remaining:", len(rows) - fixed)
    await conn.close()


asyncio.run(main())
