import json, shutil
from pathlib import Path
p=Path(__file__).resolve().parent
c=json.loads((p/'coverage.json').read_text(encoding='utf-8'))
assert c['counts']==dict(pending=0,inspected=1566,unreadable=0,excluded=166)
backup=p/'versions/coverage-before-consolidation.json'
backup.parent.mkdir(exist_ok=True)
if not backup.exists(): shutil.copy2(p/'coverage.json',backup)
by={r['number']:r for r in c['records']}
anomalies={506:'Spacecraft/space-station collage; not booth presentation.',775:'Medicine packaging product photograph; not a booth.',1141:'Handbag advertisement photograph; not a booth.',1199:'Electrical infrastructure/control equipment collage; not a booth hero.',935:'Machinery hall advertising sheet; contextual caution, not a clear whole-booth reference.'}
for r in c['records']:
 r['eligible_for_core_style_evidence']=r['number'] not in anomalies
 if r['number'] in anomalies:
  r.update(classification_observation=anomalies[r['number']],requires_reference_agent_review=True)
for n in [671,1039,1145,1230,1327,1515,1525]:
 by[n]['observation_limit']='Coarse visible form/context only; small, pale, dark or blurred source does not support fine material/detail claims.'
c.update(scope='All retained catalogue records visually inspected; classification anomalies excluded from core style evidence.',complete=True,core_style_evidence_count=1561,classification_anomaly_count=4,contextual_caution_count=1,limitations=['Broad presentation inspection at readable contact-sheet scale, not exhaustive full-resolution detail analysis or output QC.','166 uncertain records remain excluded and were not visually inspected as confirmed booth references.','Previously deleted non-booth sources are outside the retained scope.','Alternate views and related designs recur; record frequency is not independent design prevalence.'],reconciliation={'retained_equals_old_manifest_ids':True,'retained_sha256_mismatches':0,'old_only_count':0})
(p/'coverage.json').write_text(json.dumps(c,indent=2),encoding='utf-8')
def link(n):
 r=by[n]; return f"[{r['id']}](../../References/booth-library/images/{Path(r['path']).name})"
families=[('Quiet architectural studio',[(0,'Rounded white/blue portal on neutral ground'),(17,'Blue wedge and timber floor against black')]),('Luminous technology',[(257,'Repeated blue ribs and illuminated floor'),(783,'Cyan dark-stage technology hierarchy')]),('Hall context',[(316,'Pavilion framed with hall structure'),(43,'Real merchandise and crowd atmosphere')]),('Warm retail and hospitality',[(550,'Timber and warm interior treatment'),(171,'Cream classical arches')]),('Diagrammatic and aerial',[(7,'Elevated minimal shelving presentation'),(39,'Sketch presentation rather than final materials')]),('Playful and themed',[(622,'Tree silhouettes and vivid accent hierarchy'),(796,'Pink toy-house language')])]
reps=[]
for family,items in families:
 for n,reason in items:
  r=by[n];reps.append(dict(family=family,number=n,id=r['id'],path=r['path'],sha256=r['sha256'],reason=reason))
(p/'representatives.json').write_text(json.dumps(reps,indent=2),encoding='utf-8')
guide='''# Mood presentation guide

Saved visual knowledge, 26 November 2026; not model training. The pass covers all 1,566 retained catalogue records in 66 inspected sheets. Four clear classification anomalies and one contextual caution are withheld from core style evidence; 166 uncertain records remain excluded. See coverage.json and anomalies.md. This is presentation learning, not construction verification or Nina’s output visual QC.

## Observed patterns

Whole-booth three-quarter compositions recur, exposing two faces and the platform edge. A low viewpoint emphasizes the fascia; an elevated viewpoint reveals displays and circulation. Frontal, interior, cropped-detail and multi-view presentations also occur. The latter should not be mistaken for whole-booth hero images. Complete silhouette and visible ground contact make structure readable; no numeric lens, dimensions or buildability can be reliably inferred.

Quiet black, grey and white studio backgrounds are substantial recurring alternatives to exhibition halls. Neutral surfaces often carry an existing saturated accent through fascia, frame and furniture; repetition creates hierarchy. Blue technology lighting is one family, not a universal palette. Reflection and gloss recur, but matte timber, fabric-like canopies, simple clay models and documentary photography contradict any single mandatory finish. Light pools and edge lighting highlight a feature; ambient fill and contact shadows keep its supports legible.

People range from absent to silhouettes, posed scale figures and documentary crowds. Props range from sparse seating to dense product displays. Atmosphere must follow the selected presentation family and approved programme; adding crowds or more decoration is not automatically an improvement. Duplicate designs and alternate views mean frequency cannot establish design popularity.

## Observed families and source shortlist

'''
descs={
'Quiet architectural studio':'A complete silhouette against restrained ground/background, with readable shadows and controlled reflection. Black and pale studios are distinct options; preserve surface separation in either.',
'Luminous technology':'Selective luminous lines, ribs or feature surfaces establish focus against darker surroundings. Enough fill remains necessary to show the booth; do not turn every surface into an emitter.',
'Hall context':'Hall structure and neighboring activity establish exhibition scale. Architectural heroes subordinate this context, while real photographs retain clutter and crowds. Choose deliberately between these treatments.',
'Warm retail and hospitality':'Timber, warm pools of light, merchandise and seating create an inviting interior. Classical trim is a separate approved-form option, not a required ingredient of warmth.',
'Diagrammatic and aerial':'Sketches, block models and higher viewpoints explain form or arrangement. Their sparse finish does not establish actual material specifications or justify replacing an approved photoreal presentation.',
'Playful and themed':'Recognizable motifs and more saturated accents dominate hierarchy. Preserve them only when approved; presentation guidance never authorizes importing a tree, house, castle or ship into another concept.'}
for family,items in families:
 guide+=f'### {family}\n\n{descs[family]} Examples: '+ '; '.join(f'{link(n)} — {reason.lower()}' for n,reason in items)+'.\n\n'
guide+='''## Proposed working defaults, not library facts

Select the family that supports the approved Design handoff: its form, materials, palette, lighting and intended atmosphere. Keep approved geometry, open sides, budget intent and programme intact. If no presentation is prescribed, propose a quiet neutral studio, complete three-quarter view and restrained props as the starting treatment; use subdued hall context when exhibition atmosphere is part of the brief. This is a practical default, not a measured majority or Nina’s universal preference. Materially conflicting direction needs Nina’s decision.

Prompt-ready presentation clauses: “complete booth silhouette and platform edge within frame”; “two principal faces readable”; “background subordinate to the approved signature feature”; “soft ambient fill with grounded contact shadows”; “selective approved accent lighting”; “material-appropriate sheen and visible surface separation”; “props support the programme without hiding entrances.” Use only applicable clauses. Do not add reflective flooring, crowds, dramatic glow or novel decoration by habit.

Build the mood prompt from subject and approved size/open sides, signature silhouette, wall/header/frame shapes, approved materials, approved palette values, lighting, appropriate people, camera/framing, then finish. Leave identity areas plain; do not reuse another client’s logos, slogans or artwork. Record the chosen family and exact prompt in mood-sheet.md. Mood only — not to scale, not a design to build.

## Reuse and limits

For everyday work read this guide and the resolved Design/Construction handoff, not the entire archive. Representative images are optional style aids; record actual image inputs when used. If Nina explicitly requests matching one source, follow mood-library-reference and supply that actual image through the generation tool. Refresh only new/changed hashes or interpretations Nina corrects. Small, dark, pale or blurred sources support only coarse observations where flagged; fine material, lettering and engineering claims remain unsupported. Save future moods directly with basic format checks for Nina’s visual review.
'''
(p/'style-guide.md').write_text(guide,encoding='utf-8')
(p/'anomalies.md').write_text('# Retained-source classification observations\n\nCatalogue records remain untouched. All listed sources were visually inspected, but excluded from core style evidence. Reference Agent owns any reclassification; no deletion or index edit is requested by this learning run.\n\n'+'\n'.join(f'- {n:04d} {link(n)}: {note}' for n,note in anomalies.items())+'\n\nThe first four are clear non-booth or non-hero subjects; 0935 is a contextual caution rather than a definitive non-booth classification.\n',encoding='utf-8')
(p/'README.md').write_text('''# Mood library knowledge

Start with [style-guide.md](style-guide.md) for future moods. Saved learning is complete for the current retained snapshot: **1,566 inspected, 0 pending, 0 unreadable**. The **166 uncertain records are excluded**, not visually learned as confirmed booths. Four retained classification anomalies and one contextual caution leave 1,561 records eligible for core style evidence.

- [coverage.json](coverage.json): source ID, absolute path, actual SHA256, catalogue hash comparison, batch, status, individual visual tags and limitations.
- [batches/](batches/): 66 actual visual-observation checkpoints; numbers are zero-based source sequence, not dimensions.
- [representatives.json](representatives.json): 12 family examples with exact paths, hashes and reasons.
- [anomalies.md](anomalies.md): classification observations for Reference Agent; source indexes remain unchanged.
- [contact-sheets/](contact-sheets/): inspected 1440×1560 sheets, up to 24 readable tiles each; maximum image area 352×234 pixels per tile.
- [versions/](versions/): preserved pre-consolidation coverage snapshot.

Current retained IDs match the older 1,566-record manifest exactly; all actual file hashes matched catalogue hashes. Deleted non-booth records were outside scope. Prior consultant notes did not count as Mood visual inspection. This is broad presentation study, not exhaustive fine-detail analysis, training, generated artwork, or an output-QC verdict.

Resume by reading coverage and inspecting only pending/unreadable or new/changed sources; checkpoint.py records each completed batch. prepare_learning.py deliberately refuses to overwrite existing coverage. Do not rerun consolidation blindly after future library changes; preserve the current knowledge and update affected conclusions. Nina owns creative direction and visual review.
''',encoding='utf-8')
print('Guide words:',len(guide.split()))
print(c['counts'])
