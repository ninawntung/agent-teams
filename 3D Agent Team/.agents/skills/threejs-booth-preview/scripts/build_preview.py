"""Build a local schematic Three.js preview using only Python's standard library."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

VERSION = '0.180.0'
LIMITATIONS = [
    'Schematic geometry only; no construction, visual QC, collision, access or budget approval.',
    'Boxes and simple polygon profiles only. No arcs, cutouts or nonzero tilt.',
    'Graphics, textures, material detail, lights and furniture detail are not reproduced.',
    'Bounds use transformed vertices; overlap, clearances and stability are not checked.',
    'Browser requires WebGL and internet access to jsDelivr for pinned Three.js modules. No source data is uploaded by this preview.',
    'Browser runtime and visual appearance are not verified by this generator; Nina owns visual review.',
]

def number(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name}: requires a finite number')
    if positive and value <= 0:
        raise ValueError(f'{name}: requires a positive dimension')
    return value

def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def intersects(a, b, c, d):
    def on(a, b, p):
        return abs(cross(a,b,p)) < 1e-9 and min(a[0],b[0]) <= p[0] <= max(a[0],b[0]) and min(a[1],b[1]) <= p[1] <= max(a[1],b[1])
    return (cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0) or any((on(a,b,c),on(a,b,d),on(c,d,a),on(c,d,b)))

def validate(raw, source):
    if not isinstance(raw, dict) or raw.get('units') != 'mm':
        raise ValueError(f'{source}: units must be mm')
    fp = raw.get('footprint', {})
    for key in ('width', 'depth'):
        number(fp.get(key), f'footprint.{key}', True)
    sides = fp.get('open_sides')
    if not isinstance(sides, list) or any(s not in ('front','back','left','right') for s in sides) or len(set(sides)) != len(sides):
        raise ValueError('footprint.open_sides: requires unique front/back/left/right values')
    height = number(raw.get('venue',{}).get('max_height'), 'venue.max_height', True)
    if not isinstance(raw.get('elements'), list) or not raw['elements']:
        raise ValueError('elements: requires a nonempty array')
    palette = raw.get('palette', {})
    if not isinstance(palette, dict):
        raise ValueError('palette must be an object of #RRGGBB values')
    if any(not isinstance(v,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in palette.values()):
        raise ValueError('palette colours must be #RRGGBB')
    elements, ids, warnings, all_vertices = [], set(), [], []
    for original in raw['elements']:
        e = dict(original)
        ident = e.get('id')
        if not isinstance(ident,str) or not ident.strip() or ident in ids:
            raise ValueError(f'element id must be nonempty and unique: {ident!r}')
        ids.add(ident)
        if not isinstance(e.get('type'),str) or not e['type']:
            raise ValueError(f'{ident}: type is required')
        for key in ('x','y','z','w','d','h','rot'):
            number(e.get(key), f'{ident}.{key}', key in ('w','d','h'))
        if e.get('cutouts') or number(e.get('tilt',0),f'{ident}.tilt') != 0:
            raise ValueError(f'{ident}: cutouts/tilt unsupported; ask Planner/Design to resolve the input or request faithful preview-tool support; do not simplify silently')
        for key in ('rotation','scale','geometry','holes','radius','transform'):
            if key in e:
                raise ValueError(f'{ident}: unsupported geometry field {key}; use canonical booth-spec fields')
        shape = e.get('shape')
        w,d,h = e['w'],e['d'],e['h']
        if shape is None:
            vertices = [(x,y,z) for x in (0,w) for y in (0,d) for z in (0,h)]
        else:
            if not isinstance(shape,dict) or shape.get('kind') != 'profile' or shape.get('plane') not in ('plan','elevation'):
                raise ValueError(f'{ident}: only shape.kind=profile with plane=plan/elevation supported; no silent box substitution')
            if set(shape)-{'kind','plane','points'}:
                raise ValueError(f'{ident}: unsupported additional shape fields')
            pts = shape.get('points')
            if not isinstance(pts,list) or len(pts)<3:
                raise ValueError(f'{ident}: profile needs at least 3 points')
            for p in pts:
                if not isinstance(p,list) or len(p)!=2:
                    raise ValueError(f'{ident}: each profile point needs two numbers')
                for v in p: number(v,f'{ident}.profile point')
            if pts[-1] == pts[0]: pts = pts[:-1]
            if len(set(map(tuple,pts))) != len(pts) or len(pts)<3:
                raise ValueError(f'{ident}: duplicate/degenerate profile points')
            vmax = d if shape['plane']=='plan' else h
            if any(not (0<=u<=w and 0<=v<=vmax) for u,v in pts):
                raise ValueError(f'{ident}: profile points exceed declared local dimensions')
            if min(p[0] for p in pts)!=0 or min(p[1] for p in pts)!=0 or max(p[0] for p in pts)!=w or max(p[1] for p in pts)!=vmax:
                raise ValueError(f'{ident}: profile extrema must match declared bounding dimensions')
            n=len(pts)
            for i in range(n):
                if abs(cross(pts[i-1],pts[i],pts[(i+1)%n])) < 1e-9:
                    raise ValueError(f'{ident}: remove collinear/degenerate profile vertices')
                for j in range(i+1,n):
                    if j==i+1 or (i==0 and j==n-1): continue
                    if intersects(pts[i],pts[(i+1)%n],pts[j],pts[(j+1)%n]):
                        raise ValueError(f'{ident}: self-intersecting profile')
            e['shape']={**shape,'points':pts}
            vertices = ([(u,v,z) for u,v in pts for z in (0,h)] if shape['plane']=='plan'
                        else [(u,y,v) for u,v in pts for y in (0,d)])
        angle=math.radians(e['rot']); c,s=math.cos(angle),math.sin(angle)
        world=[(e['x']+x*c-y*s,e['y']+x*s+y*c,e['z']+z) for x,y,z in vertices]
        e['bounds']={'min':[min(p[i] for p in world) for i in range(3)],'max':[max(p[i] for p in world) for i in range(3)]}
        lo,hi=e['bounds']['min'],e['bounds']['max']
        if lo[0]<-1e-6 or lo[1]<-1e-6 or hi[0]>fp['width']+1e-6 or hi[1]>fp['depth']+1e-6:
            warnings.append(f'{ident}: geometry extends outside footprint')
        if lo[2]<-1e-6 or hi[2]>height+1e-6:
            warnings.append(f'{ident}: geometry below floor or above venue max_height')
        finish=e.get('finish')
        e['color']=palette.get(finish) if isinstance(finish,str) else None
        if e['color'] is None and isinstance(finish,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',finish): e['color']=finish
        if e['color'] is None:
            e['color']='#b8c9d4'; warnings.append(f'{ident}: unspecified/unresolved finish; neutral schematic colour used')
        all_vertices.extend(world); elements.append(e)
    label = ' · '.join(str(v) for v in (raw.get('project'),raw.get('approach') or Path(source).stem) if v)
    return {'label':label, 'footprint':fp, 'venue':{'max_height':height},'elements':elements,
            'warnings':warnings,'bounds':{'min':[min(p[i] for p in all_vertices) for i in range(3)],'max':[max(p[i] for p in all_vertices) for i in range(3)]}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec',action='append',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    try:
        if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
            raise ValueError('Output must be a new or empty directory; existing output is preserved')
        options=[]; sources=[]
        for path in args.spec:
            content=path.read_bytes()
            options.append(validate(json.loads(content.decode('utf-8-sig')),str(path)))
            sources.append({'path':str(path.resolve()),'sha256':hashlib.sha256(content).hexdigest()})
        report={'threejs_version':VERSION,'sources':sources,'coordinate_convention':'mm; x right, y into booth, z up; local minimum corner translated to x,y,z; right-handed rot degrees about z at that corner.',
                'limitations':LIMITATIONS,'options':[{'label':o['label'],'element_count':len(o['elements']),'bounds_mm':o['bounds'],'warnings':o['warnings']} for o in options]}
        assets=Path(__file__).resolve().parent.parent/'assets'
        html=(assets/'preview.html').read_text(encoding='utf-8').replace('__THREE_VERSION__',VERSION)
        data=json.dumps(options,ensure_ascii=True,allow_nan=False).replace('<','\\u003c')
        html=html.replace('__OPTIONS_JSON__',data).replace('__VIEWER_JS__',(assets/'viewer.js').read_text(encoding='utf-8'))
        args.output.mkdir(parents=True,exist_ok=True)
        (args.output/'index.html').write_text(html,encoding='utf-8')
        (args.output/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        lines=['# Schematic booth preview','','Awaiting Nina’s visual review.', '',report['coordinate_convention'],'','## Runtime','Serve this output directory locally: `python -m http.server 8000 --bind 127.0.0.1` then open http://127.0.0.1:8000/.','',*['- '+s for s in LIMITATIONS],'','## Source hashes']
        lines += [f"- {s['path']}: `{s['sha256']}`" for s in sources]
        for o in report['options']:
            lines += ['',f"## {o['label']}",f"Elements: {o['element_count']}. Bounds (mm): {o['bounds_mm']}"]+['- '+w for w in o['warnings']]
        (args.output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        print(f'Saved {args.output.resolve()} ({len(options)} options); see report.md for limitations.')
        return 0
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr); return 2

if __name__=='__main__':
    sys.exit(main())
