"""Incremental element cache for build_booth; concept JSON remains authoritative."""
import copy
import hashlib
import json
import math
import time
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

M = .001
GEOMETRY = ('w', 'd', 'h', 'shape', 'cutouts', 'kit', 'table_radius', 'facing')

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()

def file_digest(path):
    p = Path(path)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else 'missing'

def local_matrix(e):
    scale = e.get('scale', [1, 1, 1])
    if len(scale) != 3 or any(float(v) <= 0 for v in scale):
        raise ValueError(f"{e['id']}: scale must contain three positive numbers")
    return (Matrix.Translation(Vector([float(e.get(k, 0))*M for k in ('x','y','z')]))
            @ Matrix.Rotation(math.radians(float(e.get('rot') or 0)), 4, 'Z')
            @ Matrix.Rotation(-math.radians(float(e.get('tilt') or 0)), 4, 'X')
            @ Matrix.Diagonal((*map(float, scale), 1)))

def resolve(spec):
    """Validate DAG, resolve inherited geometry, and compute local-to-world matrices."""
    entries = list(spec.get('assemblies', [])) + list(spec.get('elements', []))
    nodes = {e['id']: copy.deepcopy(e) for e in entries}
    if len(nodes) != len(entries):
        raise ValueError('Element and assembly IDs must be globally unique')
    assembly_ids = {e['id'] for e in spec.get('assemblies', [])}
    order, matrices, visiting = [], {}, set()
    def visit(eid):
        if eid in order: return
        if eid in visiting: raise ValueError(f'Component dependency cycle at {eid}')
        if eid not in nodes: raise ValueError(f'Unknown component dependency {eid}')
        visiting.add(eid)
        e = nodes[eid]
        for hidden in e.get('hidden_geometry', []):
            if hidden.get('status') not in ('visible', 'inferred', 'unresolved'):
                raise ValueError(f'{eid}: hidden geometry status must be visible, inferred or unresolved')
        for source in e.get('sources', []):
            region=source.get('region_xywh_norm')
            if region and (len(region)!=4 or any(float(v)<0 or float(v)>1 for v in region)
                           or region[0]+region[2]>1.000001 or region[1]+region[3]>1.000001):
                raise ValueError(f'{eid}: source region must lie within normalized image bounds')
        deps = list(e.get('depends_on', []))
        deps += [e[k] for k in ('parent_id', 'instance_of') if e.get(k)]
        for dep in deps: visit(dep)
        if e.get('instance_of'):
            source = nodes[e['instance_of']]
            if e['instance_of'] in assembly_ids: raise ValueError('instance_of must name an element')
            for k in GEOMETRY:
                if k in e and e.get(k) != source.get(k):
                    raise ValueError(f'{eid}: linked instance geometry differs from source ({k})')
                if k in source: e[k] = copy.deepcopy(source[k])
            if e.get('cutouts'): raise ValueError('Linked instances with cutouts are not supported; use independent elements')
            if (e.get('shape') or {}).get('coordinate_space')=='world':
                raise ValueError('Linked instances require local-space geometry')
        if e.get('parent_id') and (e.get('shape') or {}).get('coordinate_space')=='world':
            raise ValueError('Parented components require local-space geometry')
        mat = local_matrix(e)
        if e.get('parent_id'): mat = matrices[e['parent_id']] @ mat
        matrices[eid] = mat
        visiting.remove(eid); order.append(eid)
    for eid in nodes: visit(eid)
    return nodes, order, matrices, assembly_ids

def source_fingerprint(spec):
    paths = set()
    for p in spec.get('reference_images', []):
        if isinstance(p, str): paths.add(p)
        elif isinstance(p, dict) and p.get('path'): paths.add(p['path'])
    for key in ('mood_image', 'mood_annotated'):
        if spec.get(key): paths.add(spec[key])
    for e in spec.get('assemblies', []) + spec.get('elements', []) + spec.get('mood_inventory', []):
        for source in e.get('sources', []):
            if source.get('image'): paths.add(source['image'])
    return {str(p):file_digest(p) for p in sorted(paths)}

def purge_unused():
    for attr in ('meshes','curves','cameras','lights','materials','images','node_groups'):
        for block in list(getattr(bpy.data, attr)):
            if block.users == 0: getattr(bpy.data, attr).remove(block)

def prepare(spec, a, builder):
    start = time.perf_counter()
    nodes, order, matrices, assembly_ids = resolve(spec)
    signature = digest({'builder':file_digest(builder), 'runtime':file_digest(__file__),
                        'sources':source_fingerprint(spec), 'mode':a['mode'],
                        'settings':spec.get('render', {}), 'stage':a.get('stage'), 'hero':a.get('hero'),
                        'blender':bpy.app.version_string, 'footprint':spec.get('footprint')})
    old = {}; reason = 'no resume requested'
    resume = a.get('resume')
    if resume:
        p = Path(resume)
        if not p.is_file(): raise ValueError(f'Resume scene missing: {p}')
        bpy.ops.wm.open_mainfile(filepath=str(p))
        try: old = json.loads(bpy.context.scene.get('booth_cache', '{}'))
        except (TypeError, ValueError): old = {}
        reason = 'signature changed or scene has no compatible cache'
    warm = bool(resume and old.get('signature') == signature and not a.get('extra') and not old.get('extra'))
    if a.get('extra') or old.get('extra'): reason = 'custom extra script: conservative full rebuild'
    stats = {'strategy':'incremental' if warm else 'full', 'reason':'compatible cache' if warm else reason,
             'reused':[], 'rebuilt':[], 'updated_transform':[], 'updated_material':[], 'linked_instances':[],
             'retired':sorted(set(old.get('elements',{}))- (set(nodes)-assembly_ids)),
             'environment':'stage, cameras and lights refreshed every run; no environment reuse claimed'}
    if not warm:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        old = {}
    else:
        # Retain only managed element trees, including boolean cutters.
        if hasattr(bpy.context.scene, 'compositing_node_group'):
            bpy.context.scene.compositing_node_group = None
        for o in list(bpy.data.objects):
            if not o.get('booth_owner'): bpy.data.objects.remove(o, do_unlink=True)
        for col in list(bpy.data.collections):
            if col.name != 'BOOTH': bpy.data.collections.remove(col)
        purge_unused()
    booth = bpy.data.collections.get('BOOTH') or bpy.data.collections.new('BOOTH')
    if booth.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(booth)
    return {'nodes':nodes,'order':order,'matrices':matrices,'assemblies':assembly_ids,'old':old,
            'stats':stats,'signature':signature,'booth':booth,'started':start,'warm':warm}

def delete_owner(eid):
    for o in list(bpy.data.objects):
        if o.get('booth_owner') == eid: bpy.data.objects.remove(o, do_unlink=True)

def build(ctx, spec, a, make_element, style_materials, front_uv):
    start = time.perf_counter()
    objects, records, placeholders = {}, {}, []
    graphics = {g['on']:g for g in spec.get('graphics',[]) if g.get('on')}
    existing = {o.get('booth_id'):o for o in bpy.data.objects if o.get('booth_id')}
    previous = ctx['old'].get('elements', {})
    dirty_geometry = set()
    for eid in ctx['stats']['retired']: delete_owner(eid)
    node_changes = set()
    for eid in ctx['order']:
        e = ctx['nodes'][eid]
        if ctx['old'].get('nodes',{}).get(eid) != digest(e): node_changes.add(eid)
        if eid in ctx['assemblies']: continue
        image = None; g = graphics.get(eid)
        if g:
            art = Path(a['artwork']) if a.get('artwork') else None
            if art and a['mode']=='render':
                image = next((p for p in art.glob(f"{g['id']}.*") if p.suffix.lower() in ('.png','.jpg','.jpeg','.tif','.tiff')),None)
            if not image: placeholders.append(g['id'])
        geometry_input={k:e.get(k) for k in GEOMETRY}
        if (e.get('shape') or {}).get('coordinate_space')=='world':
            geometry_input['world_origin']=[e.get('x'),e.get('z')]
        geom = digest(geometry_input)
        transform = digest([list(row) for row in ctx['matrices'][eid]])
        material = digest({'element':{k:v for k,v in e.items() if k not in ('x','y','z','rot','tilt','scale','parent_id','depends_on','sources','hidden_geometry')},
                           'palette':spec.get('palette',{}), 'image':file_digest(image) if image else None})
        old = previous.get(eid,{})
        dependencies = list(e.get('depends_on',[])) + ([e['parent_id']] if e.get('parent_id') else [])
        rebuild = (eid not in existing or old.get('geometry') != geom
                   or any(d in dirty_geometry for d in dependencies)
                   or any(d in node_changes for d in e.get('depends_on',[])))
        if e.get('instance_of') in dirty_geometry: rebuild = True
        if old.get('instance_of') != e.get('instance_of'): rebuild = True
        if rebuild:
            delete_owner(eid)
            if e.get('instance_of'):
                src=objects[e['instance_of']]
                obj=bpy.data.objects.new(eid,src.data); ctx['booth'].objects.link(obj)
            else: obj=make_element(e,ctx['booth'])
            obj['booth_id']=eid; obj['booth_owner']=eid
            for child in obj.children_recursive: child['booth_owner']=eid
            obj['geometry_build_token']=f'{time.time_ns()}'
            ctx['stats']['rebuilt'].append(eid); dirty_geometry.add(eid)
        else:
            obj=existing[eid]; ctx['stats']['reused'].append(eid)
        obj.matrix_world=ctx['matrices'][eid]
        obj['spec_type']=e.get('type','')
        if not rebuild and old.get('transform')!=transform: ctx['stats']['updated_transform'].append(eid)
        if rebuild or old.get('material')!=material:
            mats=style_materials(e,spec.get('palette',{}),image)
            # Linked meshes use object material slots, preserving distinct per-instance finishes.
            while len(obj.data.materials)<len(mats): obj.data.materials.append(None)
            for i,mat in enumerate(mats): obj.material_slots[i].link='OBJECT'; obj.material_slots[i].material=mat
            if image: front_uv(obj,float(e.get('w',0)),float(e.get('h',0)))
            if not rebuild: ctx['stats']['updated_material'].append(eid)
        if e.get('instance_of'): ctx['stats']['linked_instances'].append({'id':eid,'source':e['instance_of']})
        objects[eid]=obj
        records[eid]={'geometry':geom,'transform':transform,'material':material,'instance_of':e.get('instance_of')}
    ctx['records']=records
    ctx['stats']['geometry_seconds']=round(time.perf_counter()-start,4)
    purge_unused()
    bpy.context.view_layer.update()
    return objects,placeholders

def save_cache(ctx, scene, a, unsupported=()):
    scene['booth_cache']=json.dumps({'signature':ctx['signature'],'extra':bool(a.get('extra')),
        'elements':ctx['records'],'nodes':{i:digest(e) for i,e in ctx['nodes'].items()},'unsupported':list(unsupported)})

def bounds(obj, depsgraph):
    ev=obj.evaluated_get(depsgraph)
    mesh=ev.to_mesh()
    try:
        pts=[ev.matrix_world @ v.co for v in mesh.vertices]
        if not pts: raise ValueError(f'{obj.name}: evaluated mesh has no vertices')
        return ([min(p[i] for p in pts)/M for i in range(3)], [max(p[i] for p in pts)/M for i in range(3)])
    finally: ev.to_mesh_clear()

def expected(e, matrix):
    explicit=e.get('expected_bbox_mm')
    if explicit:
        if len(explicit)!=6: raise ValueError('expected_bbox_mm needs six world-space numbers')
        return list(explicit[:3]),list(explicit[3:])
    pts=[matrix @ Vector((x*M,y*M,z*M)) for x in (0,float(e.get('w',0)))
         for y in (0,float(e.get('d',0))) for z in (0,float(e.get('h',0)))]
    return ([min(p[i] for p in pts)/M for i in range(3)],[max(p[i] for p in pts)/M for i in range(3)])

def evaluated_digest(obj, depsgraph):
    ev=obj.evaluated_get(depsgraph); mesh=ev.to_mesh()
    try:
        return digest({'vertices':[[round(v,7) for v in p.co] for p in mesh.vertices],
                       'faces':[list(p.vertices) for p in mesh.polygons]})
    finally: ev.to_mesh_clear()

def transformed_lights(before, objects, ctx):
    """Existing light helpers emit world positions from local spec numbers; apply parent/rotation delta."""
    for o in bpy.data.objects:
        if o.name in before or o.type!='LIGHT': continue
        for eid in sorted(objects,key=len,reverse=True):
            if o.name==f'SPOT_{eid}' or o.name.startswith(f'WASH_{eid}_'):
                e=ctx['nodes'][eid]
                offset=Matrix.Translation(Vector([float(e.get(k,0))*M for k in ('x','y','z')]))
                o.matrix_world=objects[eid].matrix_world @ offset.inverted() @ o.matrix_world
                break

def assembly_report(ctx, boxes):
    result=[]
    for eid in ctx['assemblies']:
        members=[]
        for child in boxes:
            p=ctx['nodes'][child].get('parent_id')
            while p:
                if p==eid: members.append(child); break
                p=ctx['nodes'][p].get('parent_id')
        result.append({'id':eid,'members':members,'sources':ctx['nodes'][eid].get('sources',[]),
                       'hidden_geometry':ctx['nodes'][eid].get('hidden_geometry',[]),
                       'bbox_mm':([min(boxes[c][0][i] for c in members) for i in range(3)]
                                  +[max(boxes[c][1][i] for c in members) for i in range(3)]) if members else None})
    return result
