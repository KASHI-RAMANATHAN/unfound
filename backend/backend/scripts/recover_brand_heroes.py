"""Fetch official homepage hero photographs for brands that missed them.

Accepts a redirect to the site root (unlike the product crawler). Falls back to the
brand's own first matched product photograph, never to stock or unrelated imagery.
"""
import asyncio
import json
import time
from pathlib import Path
import asyncpg

from recover_official_images import (
    DB_URL, OUT_DIR, MANIFEST, PUBLIC_PREFIX, download_image, extract_candidates,
    get, allowed, brand_domain_ok,
)

TARGETS = {"cord-studio", "huemn", "jaywalking", "nappa-dori", "nicobar", "shutiq"}


async def main():
    conn = await asyncpg.connect(DB_URL)
    brands = [dict(r) for r in await conn.fetch("select * from brands")]
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_slug = {b["slug"]: b for b in manifest["brands"]}
    for b in brands:
        if b["slug"] not in TARGETS:
            continue
        stem = OUT_DIR / b["slug"] / "brand"
        got = None
        err = None
        if allowed(b["official_url"]):
            try:
                r = get(b["official_url"])
                if r.status_code == 200:
                    cands, _ = extract_candidates(r.text, r.url)
                    tried = 0
                    for _, u in cands:
                        if not brand_domain_ok(u, b["domain"] or ""):
                            continue
                        tried += 1
                        if tried > 8:
                            break
                        g, e = download_image(u, b["domain"] or "", stem)
                        if g:
                            g["source_url"] = u
                            g["page_url"] = r.url
                            g["local"] = f"{PUBLIC_PREFIX}/{b['slug']}/brand.jpg"
                            got = g
                            break
                    if not got:
                        err = "no valid homepage image"
                else:
                    err = f"home http {r.status_code}"
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
        if not got:
            # Reuse the brand's first official product photograph.
            row = await conn.fetchrow(
                "select image_url, official_url from products where brand_id=$1 and image_permission_status='source_display' order by name limit 1",
                b["id"],
            )
            if row:
                got = {
                    "local": row["image_url"],
                    "source_url": row["official_url"],
                    "page_url": row["official_url"],
                    "width": 0, "height": 0, "bytes": 0, "sha1": "",
                }
                err = None
        if got:
            await conn.execute(
                "update brands set image_url=$1, image_permission_status='source_display', last_checked_at=now() where id=$2",
                got["local"], b["id"],
            )
            await conn.execute("delete from evidence where evidence_type='image_rights' and entity_type='brand' and entity_id=$1", b["id"])
            await conn.execute(
                """insert into evidence (id, entity_type, entity_id, evidence_type, source_url, observed_field,
                        observed_value, permission_status, review_status, notes, checked_at)
                   values (gen_random_uuid(), 'brand', $1, 'image_rights', $2, 'image_url', $3, 'unknown', 'pending', $4, now())""",
                b["id"], got.get("page_url"), got.get("source_url"),
                f"official brand page image; local copy {got['local']}",
            )
            if b["slug"] in by_slug:
                by_slug[b["slug"]]["brand_image"] = got
            print("OK", b["name"], got["local"])
        else:
            print("FAIL", b["name"], err)
    MANIFEST.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    await conn.close()


asyncio.run(main())
