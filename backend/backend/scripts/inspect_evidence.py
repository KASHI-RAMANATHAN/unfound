import asyncio, os, asyncpg, json, re
from collections import Counter

URL = os.environ.get("DATABASE_URL", "postgresql+asyncpg://postgres@127.0.0.1:61465/postgres").replace("postgresql+asyncpg://", "postgresql://")

async def main():
    c = await asyncpg.connect(URL)
    rows = await c.fetch("select entity_type, evidence_type, permission_status, source_url, payload from evidence")
    print("evidence rows:", len(rows))
    print(Counter((r["entity_type"], r["evidence_type"], r["permission_status"]) for r in rows).most_common(20))
    imgs = set()
    for r in rows:
        p = r["payload"]
        if isinstance(p, str):
            try: p = json.loads(p)
            except Exception: p = {}
        if isinstance(p, dict):
            for k, v in p.items():
                if isinstance(v, str) and re.search(r"\.(jpg|jpeg|png|webp|avif)(\?|$)", v, re.I):
                    imgs.add(v)
    print("distinct image-like urls in evidence payloads:", len(imgs))
    for u in list(imgs)[:8]: print(" ", u[:120])
    r = await c.fetchrow("select * from evidence limit 1")
    print({k: (str(v)[:200]) for k, v in dict(r).items()})
    await c.close()

asyncio.run(main())
