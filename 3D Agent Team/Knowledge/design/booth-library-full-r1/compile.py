import json
from pathlib import Path
root=Path(__file__).resolve().parent
team=root.parents[2]
manifest=json.loads((team/'References/booth-library/full-learning-r1/manifest.json').read_text(encoding='utf-8'))
lookup={x['learning_number']:x for x in manifest}
records=[]
for p in sorted(root.glob('notes-*.json')):
    start=int(p.stem.split('-')[1])
    for offset,row in enumerate(json.loads(p.read_text(encoding='utf-8'))):
        n=start+offset
        source=lookup[n]
        records.append(dict(learning_number=n,id=source['id'],sha256=source['sha256'],observation=row[0],lesson=row[1],tags=row[2].split(','),uncertainty='Single small reference view; actual dimensions, materials, access widths and unseen elevations are unverified.',inspected_sheet=n//4))
assert len({r['learning_number'] for r in records})==len(records)
(root/'records.jsonl').write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in records)+'\n',encoding='utf-8')
ids={r['id'] for r in records}
sheets=sorted({r['inspected_sheet'] for r in records})
missing=[x['id'] for x in manifest if x['id'] not in ids]
coverage=dict(total=len(manifest),reviewed=len(records),reviewed_ids=sorted(ids),missing_ids=missing,unreadable_ids=[],inspected_sheets=sheets,complete=not missing)
(root/'coverage.json').write_text(json.dumps(coverage,indent=2),encoding='utf-8')
(root/'progress.json').write_text(json.dumps(dict(reviewed=len(records),total=len(manifest),last_learning_number=max((r['learning_number'] for r in records),default=-1),next_learning_number=len(records),complete=not missing),indent=2),encoding='utf-8')
tags={}
for r in records:
    for tag in r['tags']:tags.setdefault(tag,[]).append(r['id'])
(root/'retrieval-index.json').write_text(json.dumps(tags,indent=2),encoding='utf-8')
print(json.dumps(dict(reviewed=len(records),missing=len(missing),sheets=len(sheets))))
