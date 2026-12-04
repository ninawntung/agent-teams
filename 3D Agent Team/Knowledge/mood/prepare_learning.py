import json,hashlib
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
root=Path(__file__).resolve().parents[2]
out=root/'Knowledge/mood'
if (out/'coverage.json').exists():
 raise SystemExit('Coverage already exists. Resume pending batches; do not overwrite the saved visual pass.')
lib=root/'References/booth-library'
items=json.loads((lib/'images.json').read_text(encoding='utf-8-sig'))
old=json.loads((lib/'full-learning-r1/manifest.json').read_text(encoding='utf-8-sig'))
oldmap={x['id']:x['learning_number'] for x in old}
items.sort(key=lambda x:oldmap.get(x['id'],999999))
records=[]
for i,x in enumerate(items):
 p=Path(x['path']); sha=hashlib.sha256(p.read_bytes()).hexdigest()
 records.append(dict(number=i,id=x['id'],path=str(p),sha256=sha,catalogue_sha256=x['sha256'],hash_matches=sha==x['sha256'],batch=i//24+1,status='pending',tags=[],old_learning_number=oldmap.get(x['id'])))
for start in range(0,len(records),24):
 sheet=Image.new('RGB',(1440,1560),'#e6e6e6'); d=ImageDraw.Draw(sheet)
 for j,r in enumerate(records[start:start+24]):
  x=(j%4)*360;y=(j//4)*260
  try:
   im=ImageOps.exif_transpose(Image.open(r['path'])).convert('RGB');im.thumbnail((352,234))
   sheet.paste(im,(x+(360-im.width)//2,y+20+(234-im.height)//2))
  except Exception as e:r['status']='unreadable';r['error']=str(e)
  d.text((x+4,y+3),f"{r['number']:04d} | {r['id'][:8]}",fill='black')
 sheet.save(out/f'contact-sheets/batch-{start//24+1:03d}.jpg',quality=92)
excluded=json.loads((lib/'uncertain-images.json').read_text(encoding='utf-8-sig'))
coverage=dict(version=1,owner='mood_image_generator',date='2026-11-26',scope='retained confirmed booth images',method='Actual visual inspection of 24-image sheets; 352x234 maximum image display, individual enlargement when needed. Tags describe visible presentation, not engineering.',retained_count=len(records),old_manifest_count=len(old),old_only_ids=sorted(set(oldmap)-{r['id'] for r in records}),records=records,excluded=[dict(id=x['id'],path=x['path'],sha256=x['sha256'],status='excluded',reason='uncertain source classification; not inspected as confirmed booth') for x in excluded])
(out/'coverage.json').write_text(json.dumps(coverage,indent=2),encoding='utf-8')
print(json.dumps(dict(retained=len(records),uncertain_excluded=len(excluded),old_manifest=len(old),old_only=len(coverage['old_only_ids']),hash_mismatches=sum(not r['hash_matches'] for r in records),sheets=(len(records)+23)//24)))
