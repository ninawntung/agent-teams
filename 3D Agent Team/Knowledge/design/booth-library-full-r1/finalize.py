import json, re, shutil
from pathlib import Path

root = Path(__file__).resolve().parent
team = root.parents[2]
records = [json.loads(line) for line in (root/'records.jsonl').read_text(encoding='utf-8').splitlines()]
manifest = json.loads((team/'References/booth-library/full-learning-r1/manifest.json').read_text(encoding='utf-8'))
lookup = {row['learning_number']: row for row in manifest}
assert len(records) == len(manifest) == 1566
assert {row['learning_number'] for row in records} == set(range(1566))
assert len({row['id'] for row in records}) == 1566
for row in records:
    source = lookup[row['learning_number']]
    assert row['id'] == source['id'] and row['sha256'] == source['sha256']
    assert all(row[key] for key in ('observation', 'lesson', 'tags', 'uncertainty'))
assert {row['inspected_sheet'] for row in records} == set(range(392))
coverage = json.loads((root/'coverage.json').read_text(encoding='utf-8'))
assert coverage['complete'] and not coverage['missing_ids'] and not coverage['unreadable_ids']
assert set(coverage['reviewed_ids']) == {row['id'] for row in records}
tags = json.loads((root/'retrieval-index.json').read_text(encoding='utf-8'))
assert set().union(*(set(ids) for ids in tags.values())) == {row['id'] for row in records}
synthesis = (root/'synthesis.md').read_text(encoding='utf-8')
for source_id in re.findall(r'\*\*([a-f0-9]{16})\*\*', synthesis):
    assert source_id in {row['id'] for row in records}, source_id
report = dict(records=len(records), unique_ids=len({r['id'] for r in records}), inspected_sheets=392,
              missing_ids=0, unreadable_ids=0, provenance_matches=1566, retrieval_tags=len(tags),
              synthesis_source_ids_valid=True, kind='technical coverage validation; not visual QC')
(root/'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

backup = root/'prior-note-backups'
backup.mkdir(exist_ok=True)
for name in ('README.md', 'inbox.md', 'booth-library-first-sample.md'):
    p = root.parent/name
    if not (backup/name).exists(): shutil.copy2(p, backup/name)
    current = p.read_text(encoding='utf-8')
    if name == 'README.md' and 'booth-library-full-r1/synthesis.md' not in current:
        current += '\n\n## Current booth-library learning\n\n[Full design synthesis](booth-library-full-r1/synthesis.md) — independently inspected all 1,566 confirmed sources on 392 sheets, 2026-11-26. [Records and retrieval guide](booth-library-full-r1/README.md). The 12-image pilot is historical; use full-r1 for current coverage.\n'
    elif name == 'booth-library-first-sample.md' and 'Historical pilot' not in current:
        current = current.replace('# Booth library: first visual sample', '# Booth library: first visual sample\n\n> Historical pilot (coverage superseded 2026-11-26). Full independent design learning now covers all 1,566 confirmed sources: [full-r1 synthesis](booth-library-full-r1/synthesis.md) and [exact coverage](booth-library-full-r1/coverage.json). Original observations below are preserved.', 1)
    elif name == 'inbox.md':
        current = current.replace('remaining collection unreviewed.)', 'remaining collection unreviewed at that pilot checkpoint; superseded 2026-11-26 by full-r1: all 1,566 confirmed sources independently inspected, see Knowledge/design/booth-library-full-r1/synthesis.md and coverage.json.)')
        current = current.replace('Detailed learning is still a pilot.', 'Detailed learning was still a pilot at this notice. (acknowledged 2026-11-26: full-r1 now completes independent design learning of all 1,566 confirmed sources on 392 sheets; see Knowledge/design/booth-library-full-r1/synthesis.md, records.jsonl and coverage.json. Membership preserved; no further sorting or deletion.)')
    p.write_text(current, encoding='utf-8')
print(json.dumps(report))
