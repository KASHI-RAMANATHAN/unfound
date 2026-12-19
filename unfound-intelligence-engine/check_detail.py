import sqlite3

c = sqlite3.connect(r'D:\PROJECTS\UNFOUND\unfound-intelligence-engine\UNFOUND\intelligence-engine\data\unfound_intelligence.db')

# Show sample images with full data
samples = c.execute(
    'SELECT id, image_url, reuse_permission, licence_note, attribution, width, height, source_page_url FROM image_references LIMIT 8'
).fetchall()

print('Sample images (first 8):')
for s in samples:
    print(f'  id={s[0]}')
    url_preview = s[1][:100] if s[1] else "-"
    print(f'    url={url_preview}')
    print(f'    perm={s[2]}')
    note_preview = s[3][:80] if s[3] else "-"
    print(f'    licence_note={note_preview}')
    print(f'    attribution={s[4]}')
    print(f'    width={s[5]} height={s[6]}')
    src_preview = s[7][:80] if s[7] else "-"
    print(f'    source={src_preview}')
    print()

# Show unique licences/notes
notes = c.execute('SELECT DISTINCT licence_note FROM image_references').fetchall()
print('Unique licence notes:')
for n in notes:
    print(f'  {n[0][:120] if n[0] else "None"}')

# Show unique attributions
attrs = c.execute('SELECT DISTINCT attribution FROM image_references WHERE attribution IS NOT NULL').fetchall()
print('Unique attributions:')
for a in attrs:
    print(f'  {a[0]}')

c.close()
