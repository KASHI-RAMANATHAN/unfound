"""Recover official brand/product photographs from brand websites.

Reads brands + products from the UNFOUND Postgres database, fetches each product's
official page (respecting robots.txt), extracts the canonical image, downloads it,
validates it, stores a local copy, and updates the catalogue.

Rights are NOT assumed. Images are marked `source_display` (shown from the official
source, reuse rights unresolved) and an evidence row records the original image URL
and product page for the rights ledger.

Usage: ./.venv/Scripts/python.exe scripts/recover_official_images.py [--limit N]
"""
import argparse
import asyncio
import hashlib
import io
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import asyncpg
import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "static" / "official-images"
MANIFEST = ROOT / "scripts" / "output" / "official_images.json"
DB_URL = os.environ.get("DATABASE_URL", "postgresql+asyncpg://postgres@127.0.0.1:61465/postgres").replace(
    "postgresql+asyncpg://", "postgresql://"
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36 UNFOUND-catalogue/1.0"
)
HEADERS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,image/avif,image/webp,image/*;q=0.8"}
MAX_BYTES = 15 * 1024 * 1024
MIN_EDGE = 500
PUBLIC_PREFIX = "/static/official-images"

_print_lock = threading.Lock()


def log(*a):
    with _print_lock:
        print(*a, flush=True)


_robots_cache = {}
_robots_lock = threading.Lock()
_last_hit = {}
_rate_lock = threading.Lock()


def robots_for(url: str) -> RobotFileParser:
    origin = "{0.scheme}://{0.netloc}".format(urlparse(url))
    with _robots_lock:
        if origin in _robots_cache:
            return _robots_cache[origin]
    rp = RobotFileParser()
    rp.set_url(origin + "/robots.txt")
    try:
        resp = requests.get(origin + "/robots.txt", headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
        else:
            rp.parse([])
    except Exception:
        rp.parse([])
    with _robots_lock:
        _robots_cache[origin] = rp
    return rp


def allowed(url: str) -> bool:
    try:
        return robots_for(url).can_fetch(UA, url)
    except Exception:
        return True


def polite_delay(url: str):
    host = urlparse(url).netloc
    with _rate_lock:
        now = time.time()
        wait = max(0.0, 0.7 - (now - _last_hit.get(host, 0)))
        _last_hit[host] = now + wait
    if wait:
        time.sleep(wait)


def get(url: str, stream=False):
    polite_delay(url)
    return requests.get(url, headers=HEADERS, timeout=25, allow_redirects=True, stream=stream)


def normalise_image_url(src: str) -> str | None:
    if not src:
        return None
    src = src.strip().replace("&amp;", "&")
    if src.startswith("//"):
        src = "https:" + src
    if src.startswith("data:"):
        return None
    if not src.startswith("http"):
        return None
    src = src.split(" ")[0]
    if re.search(r"\.(svg|gif)(\?|$)", src, re.I):
        return None
    if re.search(r"(logo|favicon|icon|sprite|placeholder|payment|badge)", urlparse(src).path, re.I):
        return None
    return src


def srcset_best(value: str) -> str | None:
    best, best_w = None, -1
    for part in value.split(","):
        bits = part.strip().split()
        if not bits:
            continue
        u = normalise_image_url(bits[0])
        if not u:
            continue
        w = 0
        if len(bits) > 1 and bits[1].endswith("w"):
            try:
                w = int(bits[1][:-1])
            except ValueError:
                w = 0
        if w > best_w:
            best, best_w = u, w
    return best


def jsonld_products(soup):
    out = []
    for tag in soup.find_all("script", type=lambda t: t and "ld+json" in t):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if "@graph" in node and isinstance(node["@graph"], list):
                    stack.extend(node["@graph"])
                t = node.get("@type")
                types = t if isinstance(t, list) else [t]
                if any(x in ("Product", "ProductGroup") for x in types if x):
                    out.append(node)
                for v in node.values():
                    if isinstance(v, (dict, list)):
                        stack.append(v)
            elif isinstance(node, list):
                stack.extend(node)
    return out


def extract_candidates(html: str, page_url: str):
    soup = BeautifulSoup(html, "lxml")
    cands = []

    def add(u, pri):
        u = normalise_image_url(urljoin(page_url, u))
        if u:
            cands.append((pri, u))

    for prod in jsonld_products(soup):
        img = prod.get("image")
        if isinstance(img, str):
            add(img, 100)
        elif isinstance(img, list):
            for i in img:
                if isinstance(i, str):
                    add(i, 98)
                elif isinstance(i, dict) and i.get("url"):
                    add(i["url"], 97)
        elif isinstance(img, dict) and img.get("url"):
            add(img["url"], 99)
    for prop, pri in (("og:image:secure_url", 95), ("og:image", 94), ("twitter:image", 90)):
        for m in soup.find_all("meta", attrs={"property": prop}) + soup.find_all("meta", attrs={"name": prop}):
            add(m.get("content", ""), pri)
    # Product galleries first, then any content image.
    selectors = [
        "[class*=product] img", "[class*=Product] img", "[class*=gallery] img",
        "[class*=Gallery] img", "[class*=media] img", "main img", "article img", "img",
    ]
    seen_sel = set()
    for sel in selectors:
        if sel in seen_sel:
            continue
        seen_sel.add(sel)
        for img in soup.select(sel):
            if img.get("srcset"):
                u = srcset_best(img["srcset"])
                if u:
                    add(u, 70)
            for attr in ("data-zoom-image", "data-large_image", "data-src", "data-original", "src"):
                if img.get(attr):
                    add(img[attr], 60 if attr == "src" else 75)
    # Keep order, dedupe by URL.
    out, seen = [], set()
    for pri, u in sorted(cands, key=lambda x: -x[0]):
        key = u.split("?")[0]
        if key in seen:
            continue
        seen.add(key)
        out.append((pri, u))
    return out, soup


def brand_domain_ok(img_url: str, brand_domain: str) -> bool:
    host = urlparse(img_url).netloc.lower()
    bd = (brand_domain or "").lower().replace("www.", "")
    if not bd:
        return True
    return bd in host or host in bd or any(x in host for x in ("shopify", "cloudinary", "squarespace", "wixstatic", "bigcommerce", "amazonaws", "cloudfront", "imgix", "akamaized"))


def download_image(img_url, brand_domain, dest_stem: Path):
    try:
        r = get(img_url, stream=True)
        if r.status_code != 200:
            return None, f"http {r.status_code}"
        ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
        if not ctype.startswith("image/"):
            return None, f"content-type {ctype}"
        buf = io.BytesIO()
        total = 0
        for chunk in r.iter_content(65536):
            total += len(chunk)
            if total > MAX_BYTES:
                return None, "too large"
            buf.write(chunk)
        buf.seek(0)
        im = Image.open(buf)
        im.load()
        w, h = im.size
        if min(w, h) < MIN_EDGE:
            return None, f"small {w}x{h}"
        # Normalise to a reasonably sized JPEG.
        if im.mode in ("RGBA", "P", "LA"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            im_rgba = im.convert("RGBA")
            bg.paste(im_rgba, mask=im_rgba.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        if max(im.size) > 1600:
            im.thumbnail((1600, 1600), Image.LANCZOS)
        dest = dest_stem.with_suffix(".jpg")
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, "JPEG", quality=88, optimize=True, progressive=True)
        digest = hashlib.sha1(dest.read_bytes()).hexdigest()
        return {"path": dest, "width": im.width, "height": im.height, "bytes": dest.stat().st_size, "sha1": digest, "content_type": ctype}, None
    except Exception as e:
        return None, f"error {type(e).__name__}: {e}"


def pick_image(page_url, brand_domain, dest_stem, want_gallery=False):
    if not allowed(page_url):
        return None, "robots disallow"
    try:
        r = get(page_url)
    except Exception as e:
        return None, f"fetch {type(e).__name__}"
    if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
        return None, f"page http {r.status_code}"
    final = r.url.rstrip("/")
    if page_url.rstrip("/") != final and urlparse(final).path in ("", "/"):
        return None, "redirected to home"
    cands, _ = extract_candidates(r.text, r.url)
    tried = 0
    for pri, u in cands:
        if not brand_domain_ok(u, brand_domain):
            continue
        tried += 1
        if tried > 8:
            break
        got, err = download_image(u, brand_domain, dest_stem)
        if got:
            got["source_url"] = u
            got["page_url"] = page_url
            return got, None
    return None, "no valid image" if not cands else "candidates failed"


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:80] or "image"


def crawl_brand(brand, products, seen_hashes):
    name, bslug, domain, base = brand["name"], brand["slug"], brand["domain"], brand["official_url"]
    stats = {"brand": name, "slug": bslug, "brand_image": None, "discovered": 0, "retrieved": 0, "matched": 0, "failed": 0, "errors": []}
    bdir = OUT_DIR / bslug
    # 1. Brand hero from the official homepage.
    got, err = pick_image(base, domain, bdir / "brand")
    if got:
        rel = f"{PUBLIC_PREFIX}/{bslug}/brand.jpg"
        if got["sha1"] not in seen_hashes:
            seen_hashes.add(got["sha1"])
            stats["brand_image"] = {**{k: v for k, v in got.items() if k != "path"}, "local": rel}
            stats["discovered"] += 1
            stats["retrieved"] += 1
    else:
        stats["errors"].append(f"brand hero: {err}")

    # 2. Each product's official page.
    for p in products:
        purl = p["official_url"]
        stem = bdir / slugify(p["slug"])
        got, err = pick_image(purl, domain, stem)
        if not got:
            stats["failed"] += 1
            if len(stats["errors"]) < 8:
                stats["errors"].append(f"{p['name']}: {err}")
            continue
        if got["sha1"] in seen_hashes:
            stats["failed"] += 1
            stats["errors"].append(f"{p['name']}: duplicate image")
            continue
        seen_hashes.add(got["sha1"])
        rel = f"{PUBLIC_PREFIX}/{bslug}/{stem.name}.jpg"
        stats["discovered"] += 1
        stats["retrieved"] += 1
        stats["matched"] += 1
        p["new_image"] = rel
        p["source_image"] = got["source_url"]
        p["page_url"] = purl
        p["sha1"] = got["sha1"]
        p["dims"] = f"{got['width']}x{got['height']}"
        p["bytes"] = got["bytes"]
        log(f"  [{name}] {p['name']} -> {got['width']}x{got['height']} {got['source_url'][:80]}")
    return stats


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)

    conn = await asyncpg.connect(DB_URL)
    brands = [dict(r) for r in await conn.fetch("select * from brands order by name")]
    rows = await conn.fetch("select id, brand_id, name, slug, official_url, image_url, image_permission_status from products order by name")
    by_brand = {}
    for r in rows:
        d = dict(r)
        by_brand.setdefault(str(d["brand_id"]), []).append(d)
    if args.limit:
        brands = brands[: args.limit]

    log(f"Crawling {len(brands)} brands / {sum(len(by_brand.get(str(b['id']), [])) for b in brands)} products")
    seen_hashes = set()
    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(crawl_brand, b, by_brand.get(str(b["id"]), []), seen_hashes): b for b in brands}
        for fut, b in futures.items():
            try:
                results.append(fut.result())
            except Exception as e:
                results.append({"brand": b["name"], "slug": b["slug"], "error": str(e), "discovered": 0, "retrieved": 0, "matched": 0, "failed": 0, "errors": [str(e)]})

    # Write manifest before DB updates, so a DB failure keeps the evidence.
    manifest = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "brands": results,
                "products": [p for b in brands for p in by_brand.get(str(b["id"]), []) if p.get("new_image")]}
    MANIFEST.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")

    # 3. Update DB. Remove every unrelated Wikimedia URL, set official local copies.
    now = "now()"
    updated = 0
    cleared = 0
    rights_rows = []
    for b in brands:
        stats = next((s for s in results if s["slug"] == b["slug"]), {})
        if stats.get("brand_image"):
            img = stats["brand_image"]
            await conn.execute(
                "update brands set image_url=$1, image_permission_status='source_display', last_checked_at=now() where id=$2",
                img["local"], b["id"],
            )
            rights_rows.append(("brand", b["id"], b["official_url"], img["source_url"], f"official brand page image; local copy {img['local']}"))
        elif (b["image_url"] or "").lower().find("wikimedia") >= 0:
            await conn.execute("update brands set image_url=null, image_permission_status='unknown' where id=$1", b["id"])
            cleared += 1
        for p in by_brand.get(str(b["id"]), []):
            if p.get("new_image"):
                await conn.execute(
                    "update products set image_url=$1, image_permission_status='source_display', last_checked_at=now() where id=$2",
                    p["new_image"], p["id"],
                )
                updated += 1
                rights_rows.append(("product", p["id"], p["page_url"], p["source_image"], f"official product page image; local copy {p['new_image']}; {p.get('dims','')}"))
            elif (p["image_url"] or "").lower().find("wikimedia") >= 0:
                await conn.execute("update products set image_url=null, image_permission_status='unknown' where id=$1", p["id"])
                cleared += 1

    # Rights ledger lives in evidence, separate from permission status.
    await conn.execute("delete from evidence where evidence_type='image_rights'")
    for etype, eid, page, src, note in rights_rows:
        await conn.execute(
            """insert into evidence (id, entity_type, entity_id, evidence_type, source_url, observed_field,
                    observed_value, permission_status, review_status, notes, checked_at)
               values (gen_random_uuid(), $1, $2, 'image_rights', $3, 'image_url', $4, 'unknown', 'pending', $5, now())""",
            etype, eid, page, src, note,
        )

    await conn.close()
    log("\n=== SUMMARY ===")
    for s in sorted(results, key=lambda x: x["brand"]):
        log(f"{s['brand']}: discovered={s.get('discovered',0)} retrieved={s.get('retrieved',0)} matched={s.get('matched',0)} failed={s.get('failed',0)} brand_image={'yes' if s.get('brand_image') else 'no'}")
        for e in s.get("errors", [])[:3]:
            log("   !", e)
    log(f"DB updated products={updated}, wikimedia cleared={cleared}, rights rows={len(rights_rows)}")
    log("manifest:", MANIFEST)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
