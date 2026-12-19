import asyncio, sqlite3

async def m():
    c = sqlite3.connect('data/unfound_intelligence.db')
    rows = c.execute('SELECT reuse_permission, COUNT(*) FROM image_references GROUP BY reuse_permission').fetchall()
    print('Engine image permissions:')
    for r in rows:
        print(f'  {r[0]}: {r[1]}')
    total = c.execute('SELECT COUNT(*) FROM image_references').fetchone()[0]
    print(f'Total: {total}')
    # Show some sample images with their data
    samples = c.execute('SELECT id, image_url, reuse_permission, licence_note, attribution FROM image_references LIMIT 5').fetchall()
    print('\nSample images:')
    for s in samples:
        url_preview = s[1][:80] if s[1] else "-"
        note_preview = s[3][:80] if s[3] else "-"
        print(f'  id={s[0]} perm={s[2]} url={url_preview} note={note_preview} attr={s[4]}')
    c.close()

asyncio.run(m())
