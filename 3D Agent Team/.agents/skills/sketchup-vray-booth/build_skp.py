"""Headless SketchUp booth builder (team skill helper, SketchUp + V-Ray trial combination, 2026-11-30).

Builds an editable SketchUp model from the same booth spec Blender uses, through SketchUp's own C API
(SketchUpAPI.dll). SketchUp does not need to be open and nothing is shown on screen.

Run:
  python build_skp.py --spec "<project>/Booth/02 Plan/concepts/vNN/concept.json" \
      --out "<project>/Booth/00 Preview" --version vNN [--stem name] [--label concept|model]

Writes <out>/sketchup/vNN/<stem>-<label>-vNN.skp, report.json and report.md. Never overwrites a file.
Stage 11 final model: --spec Booth/02 Plan/booth-spec-asdrawn.json --out "Booth/06 Render" --label model.

Spec: booth-spec skill (mm, front-left floor corner 0,0,0, x along front, y into booth, z up). Shapes mirror
the Blender builder: box | arc | profile | cylinder (z) | rounded_u | curved_ribbon | band, design moves
(wrap_frame, slats, stepped_fascia, canopy, stripe_l, slanted_panel), kits, tilt, rot, scale, parent_id
(nested groups), instance_of (same geometry), cutouts (rect/circle/arch through front/back of box or
elevation-profile elements). Anything else is reported as unsupported and built as its bounding box,
never silently.

Model contents: one group per element (name = element id, tag BOOTH-<type group>, attribute dictionary
"booth" with the spec fields), one group per assembly, materials "mat <id>" with colours from the palette and
an attribute dictionary "booth_render" (roughness, metallic, coat, emit, pattern) that the live V-Ray step
turns into V-Ray materials, scenes Hero / Front / Top from the spec's render hints, units in millimetres.
The readback reopens the saved .skp and checks every element's world bounding box against the spec.
"""
import ctypes as C
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SU_DIR = r"C:\Program Files\SketchUp\SketchUp 2026\SketchUp"
MM_PER_IN = 25.4
TOL_MM = 2.0
UNSUPPORTED = []
EMISSIVE = {"lightbox", "led_wall"}

# ---------------------------------------------------------------- C API binding
os.add_dll_directory(SU_DIR)
api = C.CDLL(os.path.join(SU_DIR, "SketchUpAPI.dll"))


class Ref(C.Structure):
    _fields_ = [("ptr", C.c_void_p)]


class P3(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double), ("z", C.c_double)]


class V3(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double), ("z", C.c_double)]


class P2(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double)]


class Col(C.Structure):
    _fields_ = [("r", C.c_ubyte), ("g", C.c_ubyte), ("b", C.c_ubyte), ("a", C.c_ubyte)]


class Xf(C.Structure):
    _fields_ = [("values", C.c_double * 16)]


class MatInput(C.Structure):
    _fields_ = [("num_uv_coords", C.c_size_t), ("uv_coords", P2 * 4),
                ("vertex_indices", C.c_size_t * 4), ("material", Ref)]


class BBox(C.Structure):
    _fields_ = [("min", P3), ("max", P3)]


for fn in ("SUGroupToEntity", "SUMaterialToEntity", "SUGroupToDrawingElement", "SUFaceToEntity",
           "SUEdgeToDrawingElement"):
    getattr(api, fn).restype = Ref


def ok(result, what):
    if result != 0:
        raise RuntimeError(f"SketchUp API {what} failed with code {result}")


def su_string_get(fn, ref):
    s = Ref()
    api.SUStringCreate(C.byref(s))
    try:
        ok(fn(ref, C.byref(s)), "get string")
        n = C.c_size_t()
        api.SUStringGetUTF8Length(s, C.byref(n))
        buf = C.create_string_buffer(n.value + 1)
        out = C.c_size_t()
        api.SUStringGetUTF8(s, n.value + 1, buf, C.byref(out))
        return buf.value.decode("utf-8")
    finally:
        api.SUStringRelease(C.byref(s))


def set_attr(entity, dict_name, values):
    d = Ref()
    ok(api.SUEntityGetAttributeDictionary(entity, dict_name.encode(), C.byref(d)), "attribute dictionary")
    for k, v in values.items():
        tv = Ref()
        api.SUTypedValueCreate(C.byref(tv))
        if isinstance(v, bool):
            api.SUTypedValueSetBool(tv, C.c_bool(v))
        elif isinstance(v, (int, float)):
            api.SUTypedValueSetDouble(tv, C.c_double(float(v)))
        else:
            if not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            api.SUTypedValueSetString(tv, v.encode("utf-8"))
        ok(api.SUAttributeDictionarySetValue(d, k.encode(), tv), f"set attribute {k}")
        api.SUTypedValueRelease(C.byref(tv))


# ---------------------------------------------------------------- small matrix maths (4x4, row-major, mm)
def mat_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def mat_t(x, y, z):
    return [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def mat_rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def mat_rx(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]]


def mat_s(sx, sy, sz):
    return [[sx, 0, 0, 0], [0, sy, 0, 0], [0, 0, sz, 0], [0, 0, 0, 1]]


IDENT = mat_t(0, 0, 0)


def apply(m, p):
    x, y, z = p
    return tuple(m[r][0] * x + m[r][1] * y + m[r][2] * z + m[r][3] for r in range(3))


def local_matrix(e):
    """Same convention as the Blender builder: T @ Rz(rot) @ Rx(-tilt) @ S."""
    sc = e.get("scale", [1, 1, 1])
    if len(sc) != 3 or any(float(v) <= 0 for v in sc):
        raise ValueError(f"{e['id']}: scale must contain three positive numbers")
    m = mat_t(*(float(e.get(k, 0) or 0) for k in ("x", "y", "z")))
    m = mat_mul(m, mat_rz(float(e.get("rot") or 0)))
    m = mat_mul(m, mat_rx(-float(e.get("tilt") or 0)))
    return mat_mul(m, mat_s(*map(float, sc)))


def to_su_xf(m):
    """Row-major mm matrix -> SUTransformation (column-major, translation in inches)."""
    x = Xf()
    for r in range(4):
        for c in range(4):
            v = m[r][c]
            if c == 3 and r < 3:
                v /= MM_PER_IN
            x.values[c * 4 + r] = v
    return x


def from_su_xf(x):
    m = [[x.values[c * 4 + r] for c in range(4)] for r in range(4)]
    for r in range(3):
        m[r][3] *= MM_PER_IN
    return m


def resolve(spec):
    """Validate the parent/instance DAG, inherit linked geometry, return nodes, order, local and world matrices."""
    import copy
    geometry = ("w", "d", "h", "shape", "cutouts", "kit", "table_radius", "facing")
    entries = list(spec.get("assemblies", [])) + list(spec.get("elements", []))
    nodes = {e["id"]: copy.deepcopy(e) for e in entries}
    if len(nodes) != len(entries):
        raise ValueError("Element and assembly IDs must be globally unique")
    asm = {e["id"] for e in spec.get("assemblies", [])}
    order, local, world, visiting = [], {}, {}, set()

    def visit(eid):
        if eid in order:
            return
        if eid in visiting:
            raise ValueError(f"Component dependency cycle at {eid}")
        if eid not in nodes:
            raise ValueError(f"Unknown component dependency {eid}")
        visiting.add(eid)
        e = nodes[eid]
        for dep in list(e.get("depends_on", [])) + [e[k] for k in ("parent_id", "instance_of") if e.get(k)]:
            visit(dep)
        if e.get("instance_of"):
            src = nodes[e["instance_of"]]
            for k in geometry:
                if k in src:
                    e[k] = copy.deepcopy(src[k])
        local[eid] = local_matrix(e)
        world[eid] = mat_mul(world[e["parent_id"]], local[eid]) if e.get("parent_id") else local[eid]
        visiting.discard(eid)
        order.append(eid)

    for eid in nodes:
        visit(eid)
    return nodes, order, local, world, asm


# ---------------------------------------------------------------- mesh building (local mm)
class Mesh:
    """Polygons with optional holes; each poly = {'loops': [outer, hole...], 'mat': index}."""

    def __init__(self):
        self.polys = []

    def add(self, pts, mat=0, holes=()):
        self.polys.append({"loops": [list(map(tuple, pts))] + [list(map(tuple, h)) for h in holes], "mat": mat})
        return self.polys[-1]

    def part(self, build, matrix):
        n = len(self.polys)
        build()
        for p in self.polys[n:]:
            p["loops"] = [[apply(matrix, v) for v in loop] for loop in p["loops"]]


def box_mesh(m, w, d, h, x0=0.0, y0=0.0, z0=0.0, mat=0):
    vs = [(x0 + x, y0 + y, z0 + z) for x in (0, w) for y in (0, d) for z in (0, h)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        m.add([vs[i] for i in f], mat)


def extrude_polygon(m, pts, depth, plane, holes=(), mats=None):
    """pts in (u, v); elevation: u->x, v->z, extruded along y; plan: u->x, v->y, extruded along z.
    mats = (cap, side_list_or_int). Holes cut straight through."""
    def p3(u, v, t):
        return (u, t, v) if plane == "elevation" else (u, v, t)
    cap_m, side_m = (mats or (0, 0))
    a = [p3(u, v, 0) for u, v in pts]
    b = [p3(u, v, depth) for u, v in pts]
    ha = [[p3(u, v, 0) for u, v in hl] for hl in holes]
    hb = [[p3(u, v, depth) for u, v in hl] for hl in holes]
    m.add(a, cap_m, ha)
    m.add(list(reversed(b)), cap_m, [list(reversed(x)) for x in hb])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        mi = side_m[i] if isinstance(side_m, (list, tuple)) else side_m
        m.add((a[i], a[j], b[j], b[i]), mi)
    for hl_a, hl_b in zip(ha, hb):
        k = len(hl_a)
        for i in range(k):
            j = (i + 1) % k
            m.add((hl_a[i], hl_a[j], hl_b[j], hl_b[i]), cap_m)


def arc_pts(cx, cy, r, a0, a1, step_deg=4.0, include_start=True):
    n = max(2, int(abs(a1 - a0) / step_deg) + 1)
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(0 if include_start else 1, n + 1)]


def circle_pts(cx, cy, r, seg):
    return [(cx + r * math.cos(2 * math.pi * k / seg), cy + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]


def cyl(m, cx, cy, z0, r, h, seg=24, mat=0):
    m.part(lambda: extrude_polygon(m, circle_pts(0, 0, r, seg), h, "plan", mats=(mat, mat)), mat_t(cx, cy, z0))


def arc_mesh(m, w, d, h, radius, side):
    radius = max(float(radius), w / 2 + 1)
    half = math.asin(min(1.0, (w / 2) / radius))
    sag = radius - math.sqrt(max(radius ** 2 - (w / 2) ** 2, 0))
    steps = max(8, int(math.degrees(2 * half) / 5))
    thick = max(d - sag, 20.0)
    outer, inner = [], []
    for i in range(steps + 1):
        t = -half + 2 * half * i / steps
        u = w / 2 + radius * math.sin(t)
        bulge = radius * math.cos(t) - (radius - sag)
        if side == "back":
            outer.append((u, d - sag + bulge))
            inner.append((u, d - sag + bulge - thick))
        else:
            outer.append((u, sag - bulge))
            inner.append((u, sag - bulge + thick))
    extrude_polygon(m, outer + list(reversed(inner)), h, "plan")


def dedupe(pts, tol=0.01):
    out = []
    for p in pts:
        if not out or abs(out[-1][0] - p[0]) > tol or abs(out[-1][1] - p[1]) > tol:
            out.append(p)
    if len(out) > 2 and abs(out[0][0] - out[-1][0]) <= tol and abs(out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def rounded_u_mesh(m, w, d, h, shape):
    r = float(shape.get("radius", min(w, h) / 4))
    b = float(shape.get("band", 300))
    ri = float(shape.get("inner_radius", max(r - b, 1)))
    outer = [(0.0, 0.0), (0.0, h - r)] + arc_pts(r, h - r, r, 180, 90, include_start=False) + \
            [(w - r, h)] + arc_pts(w - r, h - r, r, 90, 0, include_start=False) + [(w, 0.0)]
    icx0, icx1, icz = b + ri, w - b - ri, h - b - ri
    inner = [(w - b, 0.0), (w - b, icz)] + arc_pts(icx1, icz, ri, 0, 90, include_start=False) + \
            [(icx0, h - b)] + arc_pts(icx0, icz, ri, 90, 180, include_start=False) + [(b, 0.0)]
    pts = dedupe(outer + inner)
    no = len(dedupe(outer))
    sides = [1 if (i < no - 1 or i == no - 1 or i == len(pts) - 1) else 2 for i in range(len(pts))]
    extrude_polygon(m, pts, d, "elevation", mats=(0, sides))
    if shape.get("bottom_open") is False:
        UNSUPPORTED.append("rounded_u bottom_open=false built open")


def ribbon_mesh(m, e, w, d, h, shape):
    pts = []
    world = shape.get("coordinate_space", "local") == "world"
    ox, oz = (float(e.get("x", 0)), float(e.get("z", 0))) if world else (0.0, 0.0)
    for c in shape.get("path", []):
        cmd = c.get("command")
        if cmd in ("move", "line"):
            pts.append(tuple(map(float, c["point"])))
        elif cmd == "arc":
            a0, a1 = float(c["start_angle"]), float(c["end_angle"])
            if c.get("clockwise") and a1 > a0:
                a1 -= 360
            if not c.get("clockwise") and a1 < a0:
                a1 += 360
            pts += arc_pts(float(c["center"][0]), float(c["center"][1]), float(c["radius"]), a0, a1, include_start=not pts)
    pts = [(x - ox, z - oz) for x, z in pts]
    if len(pts) < 2:
        UNSUPPORTED.append(f"{e['id']}: curved_ribbon without a usable path; built as its bounding box")
        box_mesh(m, w, d, h)
        return
    half = float(shape.get("width", 20)) / 2
    left, right = [], []
    for i, (x, z) in enumerate(pts):
        x0, z0 = pts[max(i - 1, 0)]
        x1, z1 = pts[min(i + 1, len(pts) - 1)]
        ln = math.hypot(x1 - x0, z1 - z0) or 1.0
        nx, nz = -(z1 - z0) / ln, (x1 - x0) / ln
        left.append((x + nx * half, z + nz * half))
        right.append((x - nx * half, z - nz * half))
    extrude_polygon(m, dedupe(left + list(reversed(right))), float(shape.get("depth", d)), "elevation")


def pchip(ctrl):
    pts = sorted((float(s), float(v)) for s, v in ctrl)
    if len(pts) == 1:
        return lambda s: pts[0][1]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    n = len(pts)
    hk = [xs[i + 1] - xs[i] or 1e-6 for i in range(n - 1)]
    dk = [(ys[i + 1] - ys[i]) / hk[i] for i in range(n - 1)]
    mm = [0.0] * n
    mm[0], mm[-1] = dk[0], dk[-1]
    for i in range(1, n - 1):
        if dk[i - 1] * dk[i] > 0:
            w1, w2 = 2 * hk[i] + hk[i - 1], hk[i] + 2 * hk[i - 1]
            mm[i] = (w1 + w2) / (w1 / dk[i - 1] + w2 / dk[i])
    if n == 2:
        mm[0] = mm[1] = dk[0]

    def f(s):
        if s <= xs[0]:
            return ys[0]
        if s >= xs[-1]:
            return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= s)
        t = (s - xs[i]) / hk[i]
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[i] + h10 * hk[i] * mm[i] + h01 * ys[i + 1] + h11 * hk[i] * mm[i + 1]
    return f


def _norm(v):
    ln = math.hypot(*v) or 1.0
    return (v[0] / ln, v[1] / ln)


def band_path(plan, radius, step=50.0):
    p = [tuple(map(float, q)) for q in plan]
    pts = [p[0]]
    for i in range(1, len(p) - 1):
        a, b, c = p[i - 1], p[i], p[i + 1]
        u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu < 1 or lv < 1:
            continue
        un, vn = _norm(u), _norm(v)
        ang = math.acos(max(-1.0, min(1.0, un[0] * vn[0] + un[1] * vn[1])))
        r = min(float(radius), 0.45 * min(lu, lv) * math.tan(ang / 2)) if radius else 0
        if r <= 1 or abs(ang - math.pi) < 1e-3:
            pts.append(b)
            continue
        off = r / math.tan(ang / 2)
        t0 = (b[0] + un[0] * off, b[1] + un[1] * off)
        t1 = (b[0] + vn[0] * off, b[1] + vn[1] * off)
        bis = _norm((un[0] + vn[0], un[1] + vn[1]))
        dist = r / math.sin(ang / 2)
        centre = (b[0] + bis[0] * dist, b[1] + bis[1] * dist)
        a0 = math.atan2(t0[1] - centre[1], t0[0] - centre[0])
        a1 = math.atan2(t1[1] - centre[1], t1[0] - centre[0])
        if a1 - a0 > math.pi:
            a1 -= 2 * math.pi
        if a0 - a1 > math.pi:
            a1 += 2 * math.pi
        k = max(4, int(abs(a1 - a0) / math.radians(6)))
        pts += [(centre[0] + r * math.cos(a0 + (a1 - a0) * j / k), centre[1] + r * math.sin(a0 + (a1 - a0) * j / k)) for j in range(k + 1)]
    pts.append(p[-1])
    out, s = [(pts[0][0], pts[0][1], 0.0)], 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 0.5:
            continue
        k = max(1, int(math.ceil(seg / step)))
        for j in range(1, k + 1):
            out.append((x0 + (x1 - x0) * j / k, y0 + (y1 - y0) * j / k, s + seg * j / k))
        s += seg
    return out


def band_mesh(m, e, w, d, h, shape):
    """Material index 0 front, 1 top/bottom/ends, 2 back, 3 underside glow, 4 top glow (as in Blender)."""
    path = band_path(shape.get("plan") or [[0, 0], [w, 0]], shape.get("corner_radius", 0))
    total = path[-1][2] or 1.0
    top = pchip(shape.get("top") or [[0, h], [total, h]])
    bottom = pchip(shape.get("bottom") or [[0, 0], [total, 0]])
    t = float(shape.get("thickness", 100))
    sign = -1.0 if shape.get("inside", "left") == "right" else 1.0
    n = len(path)
    normals = []
    for i in range(n):
        x0, y0, _ = path[max(i - 1, 0)]
        x1, y1, _ = path[min(i + 1, n - 1)]
        ln = math.hypot(x1 - x0, y1 - y0) or 1.0
        normals.append((-(y1 - y0) / ln * sign, (x1 - x0) / ln * sign))
    ob, ot, ib, it = [], [], [], []
    for (x, y, s), (nx, ny) in zip(path, normals):
        zb, zt = bottom(s), max(top(s), bottom(s) + 10)
        ob.append((x, y, zb))
        ot.append((x, y, zt))
        ib.append((x + nx * t, y + ny * t, zb))
        it.append((x + nx * t, y + ny * t, zt))
    under = 3 if shape.get("underside_glow") else 1
    topm = 4 if shape.get("top_glow") else 1
    for i in range(n - 1):
        j = i + 1
        for vs, mi in (((ob[i], ob[j], ot[j], ot[i]), 0), ((ot[i], ot[j], it[j], it[i]), topm),
                       ((it[i], it[j], ib[j], ib[i]), 2), ((ib[i], ib[j], ob[j], ob[i]), under)):
            m.add(vs, mi)
    for k in (0, n - 1):
        m.add((ob[k], ot[k], it[k], ib[k]), 1)


def move_wrap_frame(m, e, w, d, h, s):
    b = float(s.get("band", 450))
    r = float(s.get("corner_radius", 600))
    sl, sr = float(s.get("slant_left_mm", 0)), float(s.get("slant_right_mm", 0))
    ov = min(float(s.get("overhang", 0)), d * 0.8)
    depth = d - ov
    outer = [(p[0], p[1]) for p in band_path([[0, 0], [sl, h], [w - sr, h], [w, 0]], r, step=40)]
    inner = [(p[0], p[1]) for p in band_path([[b, 0], [sl + b, h - b], [w - sr - b, h - b], [w - b, 0]], max(r - b, 1), step=40)]
    pts = dedupe(outer + list(reversed(inner)), 0.5)
    m.part(lambda: extrude_polygon(m, pts, depth, "elevation"), mat_t(0, ov, 0))
    if ov > 0:
        cut = h - b
        top = [p for p in outer if p[1] >= cut]
        if len(top) >= 2:
            extrude_polygon(m, dedupe([(top[0][0], cut)] + top + [(top[-1][0], cut)], 0.5), ov, "elevation")


def move_slats(m, e, w, d, h, s):
    n = max(1, int(s.get("count", 4)))
    t = float(s.get("thickness", 120))
    sx, sy = float(s.get("step_x", 0)), float(s.get("step_y", 0))
    fw = max(w - (n - 1) * abs(sx), 100)
    fd = max(d - (n - 1) * abs(sy), 40)
    pitch = (h - t) / (n - 1) if n > 1 else 0
    for i in range(n):
        x0 = (i if sx >= 0 else (n - 1 - i)) * abs(sx)
        y0 = (i if sy >= 0 else (n - 1 - i)) * abs(sy)
        z0 = i * pitch
        if s.get("round_ends"):
            rr = fd / 2
            plan = [(rr, 0)] + [(fw - rr + rr * math.sin(math.radians(a)), rr - rr * math.cos(math.radians(a))) for a in range(0, 181, 15)] + \
                   [(rr - rr * math.sin(math.radians(a)), rr + rr * math.cos(math.radians(a))) for a in range(0, 181, 15)]
            plan = dedupe(plan, 0.5)
            m.part(lambda plan=plan: extrude_polygon(m, plan, t, "plan"), mat_t(x0, y0, z0))
        else:
            box_mesh(m, fw, fd, t, x0, y0, z0)


def move_canopy(m, e, w, d, h, s):
    front = float(s.get("front", h * 0.35))
    yz = [(0, h - front), (d, 0), (d, h), (0, h)]
    a = [(0, y, z) for y, z in yz]
    b = [(w, y, z) for y, z in yz]
    m.add(a)
    m.add(list(reversed(b)))
    for i in range(4):
        j = (i + 1) % 4
        m.add((a[i], a[j], b[j], b[i]))


def move_stripe_l(m, e, w, d, h, s):
    ft = float(s.get("floor_thickness", 12))
    wt = float(s.get("wall_thickness", 20))
    box_mesh(m, w, d - wt, ft, 0, 0, 0)
    box_mesh(m, w, wt, h, 0, d - wt, 0)


def move_slanted_panel(m, e, w, d, h, s):
    lean = float(s.get("lean_mm", 600))
    t = max(w - abs(lean), 40)
    x0 = 0 if lean >= 0 else abs(lean)
    extrude_polygon(m, [(x0, 0), (x0 + t, 0), (x0 + t + lean, h), (x0 + lean, h)], d, "elevation")


MOVES = {"wrap_frame": move_wrap_frame, "slats": move_slats, "stepped_fascia": move_slats,
         "canopy": move_canopy, "stripe_l": move_stripe_l, "slanted_panel": move_slanted_panel}
KITS = ("chair", "table_round", "meeting_round_2", "meeting_round_3", "meeting_round_4", "bar_table", "stool", "plant_pot")


def chair(m, cx, cy, facing):
    def build():
        box_mesh(m, 450, 430, 40, -225, -215, 440)
        box_mesh(m, 450, 30, 380, -225, 185, 480)
        for lx, ly in ((-205, -195), (185, -195), (-205, 175), (185, 175)):
            box_mesh(m, 22, 22, 440, lx, ly, 0)
    m.part(build, mat_mul(mat_t(cx, cy, 0), mat_rz(facing)))


def round_table(m, cx, cy, r=400, h=740):
    cyl(m, cx, cy, h - 30, r, 30, 40)
    cyl(m, cx, cy, 30, 40, h - 60, 16)
    cyl(m, cx, cy, 0, min(250, r * 0.6), 30, 28)


def kit_mesh(m, e, w, d, h, kit):
    cx, cy = w / 2, d / 2
    if kit == "chair":
        chair(m, cx, cy, float(e.get("facing", 0)))
    elif kit in ("table_round", "bar_table"):
        round_table(m, cx, cy, min(w, d) / 2, h if kit == "bar_table" else min(h, 740))
    elif kit == "stool":
        cyl(m, cx, cy, h - 40, min(w, d) / 2, 40, 24)
        cyl(m, cx, cy, 0, 25, h - 40, 12)
        cyl(m, cx, cy, 0, min(w, d) / 2 * 0.8, 20, 24)
    elif kit == "plant_pot":
        r = min(w, d) / 2
        ph = min(500, h * 0.35)
        cyl(m, cx, cy, 0, r * 0.75, ph, 24)
        for k in range(7):
            m.part(lambda: box_mesh(m, 40, r * 0.9, 10, -20, 0, 0),
                   mat_mul(mat_mul(mat_t(cx, cy, ph), mat_rz(k * 360 / 7)), mat_rx(50)))
        cyl(m, cx, cy, ph, 20, h - ph, 8)
    else:
        n = int(kit.rsplit("_", 1)[-1])
        r = float(e.get("table_radius", 400))
        round_table(m, cx, cy, r)
        ring = r + 330
        for k in range(n):
            a = math.radians(-90 + k * 360 / n)
            chair(m, cx + ring * math.cos(a), cy + ring * math.sin(a), math.degrees(a) - 90)


def cutout_loop(c):
    """Opening outline in elevation (u along x, v along z) for front/back cutouts."""
    u, v, cw, ch = (float(c.get(k, 0)) for k in ("u", "v", "w", "h"))
    kind = c.get("kind", "rect")
    if kind == "circle":
        return [(u + cw / 2 + p[0], v + cw / 2 + p[1]) for p in circle_pts(0, 0, cw / 2, 48)]
    if kind == "arch":
        r = cw / 2
        pts = [(u, v), (u + cw, v), (u + cw, v + ch - r)]
        pts += [(u + r + r * math.cos(t), v + ch - r + r * math.sin(t)) for t in [math.pi * k / 16 for k in range(1, 16)]]
        return pts + [(u, v + ch - r)]
    return [(u, v), (u + cw, v), (u + cw, v + ch), (u, v + ch)]


def make_mesh(e):
    w, d, h = float(e.get("w", 0)), float(e.get("d", 0)), float(e.get("h", 0))
    shape = e.get("shape") or {}
    kind = shape.get("kind", "box")
    cuts = e.get("cutouts") or []
    m = Mesh()
    if cuts:
        if all(c.get("face", "front") in ("front", "back") for c in cuts) and (
                kind == "box" or (kind == "profile" and shape.get("plane", "elevation") == "elevation" and shape.get("points"))):
            outline = [(0, 0), (w, 0), (w, h), (0, h)] if kind == "box" else [tuple(map(float, p)) for p in shape["points"]]
            extrude_polygon(m, outline, d, "elevation", holes=[cutout_loop(c) for c in cuts])
            return m
        UNSUPPORTED.append(f"{e['id']}: cutouts on '{kind}' or on side faces are not built in SketchUp; element built without them")
    if e.get("kit") in KITS:
        kit_mesh(m, e, w, d, h, e["kit"])
    elif e.get("kit"):
        UNSUPPORTED.append(f"{e['id']}: kit '{e['kit']}' unknown (known: {', '.join(KITS)}); built as its bounding box")
        box_mesh(m, w, d, h)
    elif kind == "arc":
        arc_mesh(m, w, d, h, shape.get("radius", w), shape.get("side", "front"))
    elif kind == "profile" and shape.get("points"):
        plane = shape.get("plane", "elevation")
        extrude_polygon(m, dedupe([tuple(map(float, p)) for p in shape["points"]]), d if plane == "elevation" else h, plane)
    elif kind == "cylinder" and shape.get("axis", "z") == "z":
        r = float(shape.get("radius", min(w, d) / 2))
        m.part(lambda: extrude_polygon(m, circle_pts(0, 0, r, 48), h, "plan"), mat_t(w / 2, d / 2, 0))
    elif kind == "rounded_u":
        rounded_u_mesh(m, w, d, h, shape)
    elif kind == "curved_ribbon":
        ribbon_mesh(m, e, w, d, h, shape)
    elif kind == "band":
        band_mesh(m, e, w, d, h, shape)
    elif kind in MOVES:
        MOVES[kind](m, e, w, d, h, shape)
    else:
        if kind != "box":
            UNSUPPORTED.append(f"{e['id']}: shape '{kind}' built as its bounding box")
        box_mesh(m, w, d, h)
    return m


# ---------------------------------------------------------------- mesh clean-up: weld, split non-planar, orient
def _key(p):
    return (round(p[0], 2), round(p[1], 2), round(p[2], 2))


def _newell(loop):
    nx = ny = nz = 0.0
    for i, a in enumerate(loop):
        b = loop[(i + 1) % len(loop)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def _planar(loop, tol=0.5):
    n = _newell(loop)
    ln = math.sqrt(sum(c * c for c in n))
    if ln < 1e-9:
        return False
    n = tuple(c / ln for c in n)
    o = loop[0]
    return all(abs(sum((p[i] - o[i]) * n[i] for i in range(3))) <= tol for p in loop)


def clean(mesh):
    """Return (verts, faces) with faces = {'loops': [[vertex index...]...], 'mat': i}, consistently outward."""
    verts, index = [], {}

    def vid(p):
        k = _key(p)
        if k not in index:
            index[k] = len(verts)
            verts.append(p)
        return index[k]

    faces = []
    for poly in mesh.polys:
        loops = []
        for loop in poly["loops"]:
            ids = []
            for p in loop:
                i = vid(p)
                if not ids or ids[-1] != i:
                    ids.append(i)
            if len(ids) > 1 and ids[0] == ids[-1]:
                ids.pop()
            loops.append(ids)
        outer = loops[0]
        if len(set(outer)) < 3:
            continue
        pts = [verts[i] for i in outer]
        if len(loops) == 1 and len(outer) > 3 and not _planar(pts):
            for k in range(1, len(outer) - 1):          # fan split of a twisted quad/polygon
                faces.append({"loops": [[outer[0], outer[k], outer[k + 1]]], "mat": poly["mat"]})
        else:
            if math.sqrt(sum(c * c for c in _newell(pts))) < 1e-6:
                continue                                  # degenerate
            faces.append({"loops": [outer] + [l for l in loops[1:] if len(set(l)) >= 3], "mat": poly["mat"]})

    # consistent orientation per connected component (shared edges traversed in opposite directions)
    edge_faces = defaultdict(list)
    for fi, f in enumerate(faces):
        for loop in f["loops"]:
            for a, b in zip(loop, loop[1:] + loop[:1]):
                edge_faces[frozenset((a, b))].append((fi, a, b))
    flipped = [None] * len(faces)
    for start in range(len(faces)):
        if flipped[start] is not None:
            continue
        comp, stack = [start], [start]
        flipped[start] = False
        while stack:
            fi = stack.pop()
            for loop in faces[fi]["loops"]:
                for a, b in zip(loop, loop[1:] + loop[:1]):
                    da, db = (b, a) if flipped[fi] else (a, b)
                    for fj, x, y in edge_faces[frozenset((a, b))]:
                        if fj == fi or flipped[fj] is not None:
                            continue
                        # the neighbour must traverse the shared edge opposite to our effective direction
                        flipped[fj] = (x, y) == (da, db)
                        comp.append(fj)
                        stack.append(fj)
        vol = 0.0
        for fi in comp:
            loop = faces[fi]["loops"][0]
            if flipped[fi]:
                loop = list(reversed(loop))
            p0 = verts[loop[0]]
            for k in range(1, len(loop) - 1):
                p1, p2 = verts[loop[k]], verts[loop[k + 1]]
                vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                        + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0]))
        if vol < 0:
            for fi in comp:
                flipped[fi] = not flipped[fi]
    for fi, f in enumerate(faces):
        if flipped[fi]:
            f["loops"] = [list(reversed(l)) for l in f["loops"]]
    return verts, faces


# ---------------------------------------------------------------- materials
def hex_rgb(value, fallback=(176, 176, 176)):
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return fallback
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def finish_rgb(e, palette, key=None):
    f = key if key is not None else e.get("finish", "")
    return hex_rgb(palette.get(f, f), hex_rgb(palette.get("neutral", "#B0B0B0")))


def is_strip(e):
    dims = sorted(float(e.get(k, 0)) for k in ("w", "d", "h"))
    return (e.get("shape") or {}).get("kind") == "curved_ribbon" or (dims[0] <= 40 and dims[2] >= 300)


def material_plan(e, palette):
    """Same finish rules as the Blender builder. Returns [(name, rgb, render_hints)] in material-index order."""
    etype = e.get("type", "")
    desc = f"{e.get('finish_description', '')} {e.get('material', '')} {e.get('material_system', '')}".lower()
    rgb = finish_rgb(e, palette)
    rough, metallic, coat, emit = 0.65, 0.0, 0.0, 0.0
    if "gloss" in desc or "acrylic" in desc or "laminate" in desc:
        rough, coat = 0.18, 0.4
    elif "satin" in desc or etype in ("fascia", "portal", "header", "counter"):
        rough = 0.35
    if "timber" in desc or "wood" in desc:
        rough = 0.45
        if not str(e.get("finish", "")).startswith("#") and "look" in desc:
            rgb = hex_rgb("#B98D5E")
    if "metal" in desc or "chrome" in desc or "aluminium" in desc:
        metallic, rough = 0.85, 0.3
    if etype == "floor" or "carpet" in desc:
        rough = 0.95
    if etype in EMISSIVE:
        emit = 6.0
    if etype == "screen":
        rgb, rough, coat, emit = hex_rgb("#1B2A36"), 0.08, 0.6, 0.6
    if etype == "light":
        if is_strip(e):
            emit, rough = 22.0, 0.4
        else:
            rgb, metallic, rough = hex_rgb("#2A2D31"), 0.6, 0.4
    pattern = next((p for p in ("water", "backlit", "ribbed") if p in desc), "")
    if pattern == "backlit" and not emit:
        emit = 2.5

    def hints(r=rough, mt=metallic, ct=coat, em=emit, pt=pattern):
        return {"roughness": r, "metallic": mt, "coat": ct, "emit": em, "pattern": pt,
                "rib_spacing_mm": float(e.get("rib_spacing_mm") or 150), "finish_description": desc.strip()}
    base = (f"mat {e['id']}", rgb, hints())
    faces = e.get("finish_faces") or {}
    shape = e.get("shape") or {}
    if shape.get("kind") == "band":
        return [base,
                (f"mat {e['id']} edges", finish_rgb(e, palette, faces.get("edges", e.get("finish", ""))), hints(em=0, pt="")),
                (f"mat {e['id']} back", finish_rgb(e, palette, faces.get("back", e.get("finish", ""))), hints(em=0, pt="")),
                (f"mat {e['id']} underside glow", hex_rgb(shape.get("underside_glow") or "#FFFFFF"), hints(0.4, 0, 0, 12.0, "")),
                (f"mat {e['id']} top glow", hex_rgb(shape.get("top_glow") or "#FFFFFF"), hints(0.4, 0, 0, 12.0, ""))]
    if shape.get("kind") == "rounded_u":
        return [(f"mat {e['id']} front", finish_rgb(e, palette, faces.get("front", e.get("finish", ""))), hints()),
                (f"mat {e['id']} outer", finish_rgb(e, palette, faces.get("outer_reveal", e.get("finish", ""))), hints(em=0, pt="")),
                (f"mat {e['id']} inner", finish_rgb(e, palette, faces.get("inner_reveal", e.get("finish", ""))), hints(em=0, pt=""))]
    return [base]


TAGS = {"wall": "BOOTH-WALL", "fascia": "BOOTH-FASCIA", "header": "BOOTH-FASCIA", "portal": "BOOTH-FASCIA",
        "floor": "BOOTH-FLOOR", "raised_floor": "BOOTH-FLOOR", "ramp": "BOOTH-FLOOR", "plinth": "BOOTH-FLOOR",
        "counter": "BOOTH-COUNTER", "furniture": "BOOTH-FURNITURE", "plant": "BOOTH-FURNITURE",
        "shelf": "BOOTH-FURNITURE", "storage": "BOOTH-FURNITURE", "screen": "BOOTH-AV", "led_wall": "BOOTH-AV",
        "lightbox": "BOOTH-AV", "light": "BOOTH-LIGHT"}


# ---------------------------------------------------------------- SketchUp model writing
class Writer:
    def __init__(self):
        api.SUInitialize()
        self.model = Ref()
        ok(api.SUModelCreate(C.byref(self.model)), "SUModelCreate")
        self.root = Ref()
        ok(api.SUModelGetEntities(self.model, C.byref(self.root)), "SUModelGetEntities")
        self.layers = {}
        self.units_mm()

    def units_mm(self):
        try:
            om, op, tv = Ref(), Ref(), Ref()
            ok(api.SUModelGetOptionsManager(self.model, C.byref(om)), "options manager")
            ok(api.SUOptionsManagerGetOptionsProviderByName(om, b"UnitsOptions", C.byref(op)), "UnitsOptions")
            api.SUTypedValueCreate(C.byref(tv))
            for key, val in ((b"LengthFormat", 0), (b"LengthUnit", 2), (b"LengthPrecision", 0)):
                api.SUTypedValueSetInt32(tv, C.c_int32(val))
                api.SUOptionsProviderSetValue(op, key, tv)
            api.SUTypedValueRelease(C.byref(tv))
        except RuntimeError as err:
            print(f"note: units left in inches ({err})")

    def layer(self, name):
        if name not in self.layers:
            lay = Ref()
            ok(api.SULayerCreate(C.byref(lay)), "SULayerCreate")
            ok(api.SULayerSetName(lay, name.encode()), "SULayerSetName")
            arr = (Ref * 1)(lay)
            ok(api.SUModelAddLayers(self.model, 1, arr), "SUModelAddLayers")
            self.layers[name] = lay
        return self.layers[name]

    def material(self, name, rgb, hints):
        mat = Ref()
        ok(api.SUMaterialCreate(C.byref(mat)), "SUMaterialCreate")
        ok(api.SUMaterialSetName(mat, name.encode("utf-8")), "SUMaterialSetName")
        ok(api.SUMaterialSetColor(mat, C.byref(Col(*rgb, 255))), "SUMaterialSetColor")
        arr = (Ref * 1)(mat)
        ok(api.SUModelAddMaterials(self.model, 1, arr), "SUModelAddMaterials")
        set_attr(api.SUMaterialToEntity(mat), "booth_render", hints)
        return mat

    def group(self, parent_entities, name, xf_mm, tag=None, attrs=None):
        g = Ref()
        ok(api.SUGroupCreate(C.byref(g)), "SUGroupCreate")
        ok(api.SUEntitiesAddGroup(parent_entities, g), "SUEntitiesAddGroup")
        ok(api.SUGroupSetName(g, name.encode("utf-8")), "SUGroupSetName")
        x = to_su_xf(xf_mm)
        ok(api.SUGroupSetTransform(g, C.byref(x)), "SUGroupSetTransform")
        if tag:
            ok(api.SUDrawingElementSetLayer(api.SUGroupToDrawingElement(g), self.layer(tag)), "set tag")
        if attrs:
            set_attr(api.SUGroupToEntity(g), "booth", attrs)
        ents = Ref()
        ok(api.SUGroupGetEntities(g, C.byref(ents)), "SUGroupGetEntities")
        return g, ents

    def fill(self, ents, verts, faces, mats):
        gi = Ref()
        ok(api.SUGeometryInputCreate(C.byref(gi)), "SUGeometryInputCreate")
        try:
            arr = (P3 * len(verts))(*[P3(x / MM_PER_IN, y / MM_PER_IN, z / MM_PER_IN) for x, y, z in verts])
            ok(api.SUGeometryInputSetVertices(gi, len(verts), arr), "SetVertices")
            for f in faces:
                loop = Ref()
                ok(api.SULoopInputCreate(C.byref(loop)), "SULoopInputCreate")
                for i in f["loops"][0]:
                    ok(api.SULoopInputAddVertexIndex(loop, C.c_size_t(i)), "AddVertexIndex")
                fidx = C.c_size_t()
                ok(api.SUGeometryInputAddFace(gi, C.byref(loop), C.byref(fidx)), "AddFace")
                for hole in f["loops"][1:]:
                    hl = Ref()
                    ok(api.SULoopInputCreate(C.byref(hl)), "SULoopInputCreate hole")
                    for i in hole:
                        ok(api.SULoopInputAddVertexIndex(hl, C.c_size_t(i)), "AddVertexIndex hole")
                    ok(api.SUGeometryInputFaceAddInnerLoop(gi, fidx, C.byref(hl)), "AddInnerLoop")
                mi = MatInput()
                mi.num_uv_coords = 0
                mi.material = mats[min(f["mat"], len(mats) - 1)]
                ok(api.SUGeometryInputFaceSetFrontMaterial(gi, fidx, C.byref(mi)), "SetFrontMaterial")
            ok(api.SUEntitiesFill(ents, gi, C.c_bool(True)), "SUEntitiesFill")
        finally:
            api.SUGeometryInputRelease(C.byref(gi))
        self.soften(ents)

    @staticmethod
    def soften(ents, max_deg=25.0):
        """Soften and smooth edges between faces meeting at less than max_deg (curves read as smooth)."""
        n = C.c_size_t()
        api.SUEntitiesGetNumEdges(ents, C.c_bool(False), C.byref(n))
        if not n.value:
            return
        edges = (Ref * n.value)()
        got = C.c_size_t()
        api.SUEntitiesGetEdges(ents, C.c_bool(False), n.value, edges, C.byref(got))
        lim = math.cos(math.radians(max_deg))
        for k in range(got.value):
            nf = C.c_size_t()
            api.SUEdgeGetNumFaces(edges[k], C.byref(nf))
            if nf.value != 2:
                continue
            fs = (Ref * 2)()
            c2 = C.c_size_t()
            api.SUEdgeGetFaces(edges[k], 2, fs, C.byref(c2))
            n0, n1 = V3(), V3()
            api.SUFaceGetNormal(fs[0], C.byref(n0))
            api.SUFaceGetNormal(fs[1], C.byref(n1))
            dot = n0.x * n1.x + n0.y * n1.y + n0.z * n1.z
            if lim <= dot < 0.99999:
                api.SUEdgeSetSoft(edges[k], C.c_bool(True))
                api.SUEdgeSetSmooth(edges[k], C.c_bool(True))

    @staticmethod
    def aim(cam, eye, target, fov, persp, aspect):
        """Configure a camera the model or a scene already owns (cameras made apart are not kept)."""
        up = V3(0, 0, 1) if persp else V3(0, 1, 0)
        e = P3(*(v / MM_PER_IN for v in eye))
        t = P3(*(v / MM_PER_IN for v in target))
        ok(api.SUCameraSetOrientation(cam, C.byref(e), C.byref(t), C.byref(up)), "SUCameraSetOrientation")
        ok(api.SUCameraSetPerspective(cam, C.c_bool(persp)), "SUCameraSetPerspective")
        if persp:
            ok(api.SUCameraSetPerspectiveFrustumFOV(cam, C.c_double(fov)), "SUCameraSetPerspectiveFrustumFOV")
        else:
            ok(api.SUCameraSetOrthographicFrustumHeight(cam, C.c_double(fov / MM_PER_IN)), "ortho height")
        if aspect:
            api.SUCameraSetAspectRatio(cam, C.c_double(aspect))

    def scenes(self, cams):
        # Add the scenes to the model first, then aim the camera each scene owns and switch it on.
        scenes = []
        for name in cams:
            sc = Ref()
            ok(api.SUSceneCreate(C.byref(sc)), "SUSceneCreate")
            ok(api.SUSceneSetName(sc, name.encode()), "SUSceneSetName")
            scenes.append(sc)
        arr = (Ref * len(scenes))(*scenes)
        ok(api.SUModelAddScenes(self.model, len(scenes), arr), "SUModelAddScenes")
        for sc, (name, spec) in zip(scenes, cams.items()):
            cam = Ref()
            ok(api.SUSceneGetCamera(sc, C.byref(cam)), "SUSceneGetCamera")
            self.aim(cam, *spec)
            ok(api.SUSceneSetCamera(sc, cam), "SUSceneSetCamera")
            ok(api.SUSceneSetUseCamera(sc, C.c_bool(True)), "SUSceneSetUseCamera")
        cam = Ref()                               # the model's own view opens on the Hero camera
        ok(api.SUModelGetCamera(self.model, C.byref(cam)), "SUModelGetCamera")
        self.aim(cam, *cams.get("Hero", next(iter(cams.values()))))

    def save(self, path):
        ok(api.SUModelSaveToFile(self.model, str(path).encode("utf-8")), "SUModelSaveToFile")

    def close(self):
        api.SUModelRelease(C.byref(self.model))
        api.SUTerminate()


def cameras(spec):
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    top = float((spec.get("venue") or {}).get("max_height") or 4000)
    rh = spec.get("render") or {}
    aspect_s = str(rh.get("aspect", "4:3"))
    try:
        aw, ah = (float(v) for v in aspect_s.split(":"))
        aspect = aw / ah
    except ValueError:
        aspect = 4 / 3
    lens = float(rh.get("lens_mm", 35))
    vfov = math.degrees(2 * math.atan((18.0 / lens) / aspect))   # 36 mm sensor width, as Blender's default
    centre = (fw / 2, fd / 2, top * 0.45)
    side = -1 if rh.get("hero_side", "left") == "left" else 1
    hero_eye = rh.get("hero_camera_mm") or [fw / 2 + side * fw * 1.1, -max(fw, fd) * 1.6, top * 0.75]
    hero_t = rh.get("hero_target_mm") or list(centre)
    front_eye = [fw / 2, -max(fw, fd) * 2.2, top * 0.5]
    return {"Hero": (hero_eye, hero_t, vfov, True, aspect),
            "Front": (front_eye, [fw / 2, fd / 2, top * 0.5], vfov, True, aspect),
            "Top": ([fw / 2, fd / 2, top + 10000], [fw / 2, fd / 2, 0], max(fw, fd) * 1.25, False, aspect)}


# ---------------------------------------------------------------- readback of the saved file
def readback(path):
    """Reopen the .skp; return {group name: (lo, hi)} in world mm from each group's own faces, plus counts."""
    api.SUInitialize()
    model = Ref()
    ok(api.SUModelCreateFromFile(C.byref(model), str(path).encode("utf-8")), "SUModelCreateFromFile")
    boxes, counts = {}, Counter()

    def walk(ents, parent_m):
        n = C.c_size_t()
        api.SUEntitiesGetNumGroups(ents, C.byref(n))
        if not n.value:
            return
        groups = (Ref * n.value)()
        got = C.c_size_t()
        api.SUEntitiesGetGroups(ents, n.value, groups, C.byref(got))
        for k in range(got.value):
            g = groups[k]
            name = su_string_get(api.SUGroupGetName, g)
            x = Xf()
            api.SUGroupGetTransform(g, C.byref(x))
            wm = mat_mul(parent_m, from_su_xf(x))
            ge = Ref()
            api.SUGroupGetEntities(g, C.byref(ge))
            nf = C.c_size_t()
            api.SUEntitiesGetNumFaces(ge, C.byref(nf))
            counts["faces"] += nf.value
            counts["groups"] += 1
            if nf.value:
                faces = (Ref * nf.value)()
                gf = C.c_size_t()
                api.SUEntitiesGetFaces(ge, nf.value, faces, C.byref(gf))
                lo, hi = [1e18] * 3, [-1e18] * 3
                for fi in range(gf.value):
                    nv = C.c_size_t()
                    api.SUFaceGetNumVertices(faces[fi], C.byref(nv))
                    vs = (Ref * nv.value)()
                    cv = C.c_size_t()
                    api.SUFaceGetVertices(faces[fi], nv.value, vs, C.byref(cv))
                    for vi in range(cv.value):
                        p = P3()
                        api.SUVertexGetPosition(vs[vi], C.byref(p))
                        q = apply(wm, (p.x * MM_PER_IN, p.y * MM_PER_IN, p.z * MM_PER_IN))
                        lo = [min(lo[i], q[i]) for i in range(3)]
                        hi = [max(hi[i], q[i]) for i in range(3)]
                boxes[name] = (lo, hi)
            walk(ge, wm)

    walk_root = Ref()
    api.SUModelGetEntities(model, C.byref(walk_root))
    walk(walk_root, IDENT)
    nm, ns = C.c_size_t(), C.c_size_t()
    api.SUModelGetNumMaterials(model, C.byref(nm))
    api.SUModelGetNumScenes(model, C.byref(ns))
    counts["materials"], counts["scenes"] = nm.value, ns.value
    cams = {}
    if ns.value:
        scs = (Ref * ns.value)()
        got = C.c_size_t()
        api.SUModelGetScenes(model, ns.value, scs, C.byref(got))
        for k in range(got.value):
            name = su_string_get(api.SUSceneGetName, scs[k])
            use, cam = C.c_bool(), Ref()
            api.SUSceneGetUseCamera(scs[k], C.byref(use))
            api.SUSceneGetCamera(scs[k], C.byref(cam))
            e, t, up = P3(), P3(), V3()
            api.SUCameraGetOrientation(cam, C.byref(e), C.byref(t), C.byref(up))
            cams[name] = {"use_camera": bool(use.value), "eye_mm": [round(v * MM_PER_IN) for v in (e.x, e.y, e.z)],
                          "target_mm": [round(v * MM_PER_IN) for v in (t.x, t.y, t.z)]}
    counts["cameras"] = cams
    api.SUModelRelease(C.byref(model))
    api.SUTerminate()
    return boxes, counts


def expected_bbox(e, world_m):
    if e.get("expected_bbox_mm"):
        ex = e["expected_bbox_mm"]
        return list(ex[:3]), list(ex[3:])
    pts = [apply(world_m, (x, y, z)) for x in (0, float(e.get("w", 0))) for y in (0, float(e.get("d", 0)))
           for z in (0, float(e.get("h", 0)))]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


# ---------------------------------------------------------------- main
def parse_args(argv):
    out = {"version": "v01", "stem": "", "label": "concept"}
    key = None
    for a in argv:
        if a.startswith("--"):
            key = a[2:]
            out[key] = True
        elif key:
            out[key] = a
            key = None
    if not out.get("spec") or not out.get("out"):
        raise SystemExit(__doc__)
    return out


def main():
    a = parse_args(sys.argv[1:])
    t0 = time.perf_counter()
    spec_path = Path(a["spec"]).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    version = a["version"]
    stem = a["stem"] or (spec_path.parents[4].name.replace(" ", "-") if spec_path.parent.parent.name == "concepts"
                         else spec_path.stem)
    out_dir = Path(a["out"]).resolve() / "sketchup" / version
    skp = out_dir / f"{stem}-{a['label']}-{version}.skp"
    for f in (skp, out_dir / "report.json", out_dir / "report.md"):
        if f.exists():
            raise SystemExit(f"{f} already exists; use a new --version (files are never overwritten)")
    out_dir.mkdir(parents=True, exist_ok=True)

    nodes, order, local, world, asm_ids = resolve(spec)
    palette = spec.get("palette") or {}
    w = Writer()
    groups = {}
    built = 0
    try:
        for eid in order:
            e = nodes[eid]
            parent_ents = groups[e["parent_id"]][1] if e.get("parent_id") else w.root
            if eid in asm_ids:
                groups[eid] = w.group(parent_ents, eid, local[eid], None,
                                      {"id": eid, "kind": "assembly", "label": e.get("label", "")})
                continue
            attrs = {k: e[k] for k in ("id", "type", "label", "finish", "material", "finish_description", "graphic",
                                         "notes", "must_have", "parent_id", "instance_of") if e.get(k) not in (None, "", [])}
            attrs.update({"spec": str(spec_path), "spec_version": spec.get("version", ""),
                          "shape": (e.get("shape") or {}).get("kind", "box"), "kit": e.get("kit", ""),
                          "size_mm": [e.get("w"), e.get("d"), e.get("h")]})
            g, ents = w.group(parent_ents, eid, local[eid], TAGS.get(e.get("type", ""), "BOOTH-OTHER"), attrs)
            groups[eid] = (g, ents)
            verts, faces = clean(make_mesh(e))
            if not faces:
                UNSUPPORTED.append(f"{eid}: produced no faces (zero size?)")
                continue
            mats = [w.material(n, rgb, hints) for n, rgb, hints in material_plan(e, palette)]
            w.fill(ents, verts, faces, mats)
            built += 1
        w.scenes(cameras(spec))
        w.save(skp)
    finally:
        w.close()
    build_s = time.perf_counter() - t0

    boxes, counts = readback(skp)
    rows, mismatches, missing = [], 0, []
    for e in spec.get("elements", []):
        eid = e["id"]
        if eid not in boxes:
            missing.append(eid)
            continue
        lo, hi = boxes[eid]
        want = expected_bbox(e, world[eid])
        shaped = e.get("kit") or (e.get("shape") or {}).get("kind", "box") != "box" or e.get("cutouts")
        rotated = any(abs(world[eid][i][j]) > 1e-8 for i in range(3) for j in range(3) if i != j)
        envelope = bool(shaped and rotated and not e.get("expected_bbox_mm"))
        good = (all(lo[i] >= want[0][i] - TOL_MM and hi[i] <= want[1][i] + TOL_MM for i in range(3)) if envelope
                else all(abs(p - q) <= TOL_MM for p, q in zip(lo + hi, want[0] + want[1])))
        mismatches += 0 if good else 1
        rows.append({"id": eid, "type": e.get("type"), "shape": (e.get("shape") or {}).get("kind", "box"),
                     "bbox_mm": [round(v, 1) for v in lo + hi], "expected_bbox_mm": [round(v, 1) for v in want[0] + want[1]],
                     "check": "within transformed envelope" if envelope else "exact extents", "match": good})
    all_lo = [min(b[0][i] for b in boxes.values()) for i in range(3)] if boxes else [0, 0, 0]
    all_hi = [max(b[1][i] for b in boxes.values()) for i in range(3)] if boxes else [0, 0, 0]
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    max_h = float((spec.get("venue") or {}).get("max_height") or 0)
    footprint_ok = all_lo[0] >= -TOL_MM and all_lo[1] >= -TOL_MM and all_hi[0] <= fw + TOL_MM and all_hi[1] <= fd + TOL_MM
    height_ok = (all_hi[2] <= max_h + TOL_MM) if max_h else None
    want_cams = cameras(spec)
    cams = counts.pop("cameras", {})
    cameras_ok = all(n in cams and cams[n]["use_camera"] and
                     max(abs(a - b) for a, b in zip(cams[n]["eye_mm"], want_cams[n][0])) <= 5 for n in want_cams)
    report = {"tool": "build_skp.py (SketchUp C API, headless)", "spec": str(spec_path), "spec_version": spec.get("version"),
              "skp": str(skp), "elements": len(spec.get("elements", [])), "assemblies": len(asm_ids), "built": built,
              "missing": missing, "bbox_mismatches": mismatches, "footprint_ok": footprint_ok, "height_ok": height_ok, "cameras_ok": cameras_ok, "scene_cameras": cams,
              "overall_bbox_mm": [round(v, 1) for v in all_lo + all_hi], "max_height_mm": max_h,
              "readback_counts": dict(counts), "unsupported": UNSUPPORTED, "build_seconds": round(build_s, 2),
              "total_seconds": round(time.perf_counter() - t0, 2), "rows": rows}
    (out_dir / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    bad = [r for r in rows if not r["match"]]
    md = [f"# SketchUp {a['label']} build {version}", "",
          f"- Spec: `{spec_path}` ({spec.get('version', '')})", f"- Model: `{skp}`",
          f"- Elements: {report['elements']} in spec, {built} built, {len(missing)} missing; assemblies {len(asm_ids)}",
          f"- Bounding-box mismatches: {mismatches}",
          f"- Footprint {'OK' if footprint_ok else 'OUTSIDE'} ({fw:.0f} x {fd:.0f} mm); height "
          f"{'OK' if height_ok else ('n/a' if height_ok is None else 'OVER')} (top {all_hi[2]:.0f} mm, cap {max_h:.0f} mm)",
          f"- Scene cameras {'OK' if cameras_ok else 'NOT SAVED: ' + json.dumps(cams)}",
          f"- Readback: {counts['groups']} groups, {counts['faces']} faces, {counts['materials']} materials, {counts['scenes']} scenes",
          f"- Time: {report['total_seconds']} s (headless, SketchUp not opened)", "",
          "## Unsupported (built as noted, never silently)", ""] + ([f"- {u}" for u in UNSUPPORTED] or ["- none"]) + \
         ["", "## Mismatches", ""] + ([f"- {r['id']} ({r['shape']}, {r['check']}): got {r['bbox_mm']}, expected {r['expected_bbox_mm']}"
                                       for r in bad] or ["- none"]) + \
         ["", "Next: open the .skp in SketchUp (live), apply V-Ray from the `booth_render` material hints and render "
          "through the `sketchup` MCP (sketchup-vray-booth skill)."]
    (out_dir / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:8]))
    print(f"report: {out_dir / 'report.md'}")


if __name__ == "__main__":
    main()
