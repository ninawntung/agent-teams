import json,sys,subprocess
from pathlib import Path
p=Path(__file__).resolve().parent
c=json.loads((p/'coverage.json').read_text())
b=int(sys.argv[1]);tags=sys.argv[2].split(';'); note=sys.argv[3]
rr=[r for r in c['records'] if r['batch']==b]
assert len(tags)==len(rr),(len(tags),len(rr))
for r,t in zip(rr,tags):
 assert r['status']!='unreadable'
 r.update(status='inspected',tags=t.strip().split(','),inspection='Mood visual observation of contact sheet',sheet=f'contact-sheets/batch-{b:03d}.jpg')
counts={s:sum(r['status']==s for r in c['records']) for s in ['pending','inspected','unreadable']}
c['counts']=dict(**counts,excluded=len(c['excluded']))
c['complete']=counts['pending']==counts['unreadable']==0
(p/'coverage.json').write_text(json.dumps(c,indent=2),encoding='utf-8')
(p/f'batches/batch-{b:03d}.md').write_text(f'# Visual batch {b:03d}\n\nObserved by Mood Image Generator, 2026-11-26. Source tiles {rr[0]["number"]:04d}-{rr[-1]["number"]:04d}.\n\n{note}\n\n'+ '\n'.join(f'- {r["number"]:04d} / `{r["id"]}`: '+', '.join(r['tags']) for r in rr)+'\n',encoding='utf-8')
subprocess.run([sys.executable,str(p.parents[1]/'Dashboard/agent_log.py'),'event','--agent','mood_image_generator','--act',f'Inspected retained library batch {b:03d}: {len(rr)} readable source images; saved individual visual tags and presentation observations with hash-linked coverage checkpoint.','--result','ok','--files',str(p/f'batches/batch-{b:03d}.md'),'--next','Continue unfinished visual batches, then consolidate guide.','--folder',str(p.parents[1]/'Requests/20261126-170629-eb57ab39/mood-learning-run')],capture_output=True)
print(c['counts'])
