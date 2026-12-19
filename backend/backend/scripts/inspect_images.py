import asyncio, os, asyncpg
from collections import Counter

URL = os.environ.get("DATABASE_URL", "postgresql+asyncpg://postgres@127.0.0.1:61465/postgres").replace("postgresql+asyncpg://", "postgresql://")

async def main():
    c = await asyncpg.connect(URL)
    tables = await c.fetch("select table_name from information_schema.tables where table_schema='public'")
    print("TABLES:", [t["table_name"] for t in tables])
    for t in ["brands", "products", "events", "evidence", "sources", "collections", "collection_items"]:
        try:
            n = await c.fetchval(f'select count(*) from "{t}"')
            print(t, n)
        except Exception as e:
            print(t, "ERR", e)
    print("products with image:", await c.fetchval("select count(*) from products where image_url is not null"))
    print("products distinct image:", await c.fetchval("select count(distinct image_url) from products where image_url is not null"))
    print("products wikimedia:", await c.fetchval("select count(*) from products where image_url ilike '%wikimedia%'"))
    print("brands wikimedia:", await c.fetchval("select count(*) from brands where image_url ilike '%wikimedia%'"))
    rows = await c.fetch("select b.name, count(p.id) n from brands b left join products p on p.brand_id=b.id group by b.name order by b.name")
    for r in rows:
        print("BRAND", r["name"], r["n"])
    rows = await c.fetch("select b.name brand, p.name, p.slug, p.official_url, p.image_url from products p join brands b on b.id=p.brand_id order by b.name limit 12")
    for r in rows:
        print("PROD", r["brand"], "|", r["name"], "|", r["official_url"], "|", (r["image_url"] or "")[:70])
    print("evidence cols:", [d["column_name"] for d in await c.fetch("select column_name from information_schema.columns where table_name='evidence'")])
    await c.close()

asyncio.run(main())
