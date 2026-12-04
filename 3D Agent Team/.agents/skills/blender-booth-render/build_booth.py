"""Headless booth builder for Blender Render (team skill helper, owned by Agent Upgrade).

Run (Blender does not need to be open):
  "C:\\Program Files\\Blender Foundation\\Blender 5.1\\blender.exe" --background --factory-startup \
      --python build_booth.py -- --spec <spec.json> --out <folder> --mode concept|model|render --version v01
      [--extra scene_extra.py] [--artwork "<folder with G-id images>"] [--width 1920] [--samples 64]
      [--stage dark|pale] [--hero left|right]

Modes
  concept  Workflow v4 stage 7. Spec = Booth/02 Plan/concepts/vNN/concept.json, --out = Booth/00 Preview.
           Studio stage, soft key/fill/top light, emissive light lines with glow, three cameras
           (<id>-hero.png, <id>-front.png, <id>-top.png), .blend, .glb and report -> <out>/vNN/
  model    stage 11: full materials, saves <stem>-model-vNN.blend + .glb and a readback report, no render -> <out>/model/vNN/
  render   stage 12: model + lighting + artwork, four hall cameras at --width (default 3000) -> <out>/renders/vNN/
Concept --scene-only saves the editable scene and machine report only; no rendering or exports.
Every normal mode writes report.json and report.md (element bbox vs spec, height, footprint, counts, placeholders,
unsupported shapes, files). Never overwrites a file. Stage/hero default to the spec's "render" hints.
Spec: booth-spec skill (mm, front-left floor corner 0,0,0, x along front, y into booth, z up), incl. shape fields
box | arc | profile | cylinder | rounded_u | curved_ribbon, cutouts, tilt, finish_faces, finish_description.
--extra runs a project script after the build with `scene`, `spec`, `objects` (id -> object) and `M` (mm->m) defined.
"""
import json
import math
import time
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly_runtime as assembly

M = 0.001  # spec mm -> Blender metres
EMISSIVE = {"lightbox", "led_wall"}
TOL_MM = 2.0
UNSUPPORTED = []


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"mode": "model", "version": "v01", "width": 0, "samples": 0, "extra": "", "artwork": "", "stage": "", "hero": "",
           "booth": "", "open": "front", "view": "low-left", "aspect": "4:3", "fill": "0.6", "wall": "2500", "resume": "", "draft": False, "scene-only": False}
    key = None
    for a in argv:
        if a.startswith("--"):
            key = a[2:]
            out[key] = True
        elif key:
            out[key] = a
            key = None
    if out["mode"] not in ("concept", "model", "render", "massing", "structure"):
        raise SystemExit("--mode must be concept, model, render, massing or structure")
    if out["mode"] == "massing":
        if not out.get("booth") or not out.get("out"):
            raise SystemExit("massing needs --booth WxDxH (mm) and --out")
    elif not out.get("spec") or not out.get("out"):
        raise SystemExit("need --spec and --out")
    for k in ("spec", "out", "extra", "artwork", "mood", "resume"):  # Blender resolves relative render paths oddly
        if isinstance(out.get(k), str) and out[k]:
            out[k] = str(Path(out[k]).resolve())
    if out["draft"] and out["mode"] != "concept":
        raise SystemExit("--draft requires --mode concept")
    if out["scene-only"] and (out["mode"] != "concept" or out["draft"]):
        raise SystemExit("--scene-only requires concept mode and cannot combine with --draft")
    return out


# ---------- size guide (explicit per-call input role for mood generation) ----------
def massing_main(a):
    """To-scale size guide: footprint, closed walls, max-height frame, people, labels; camera like the reference view."""
    w, d, h = (float(v) for v in str(a["booth"]).lower().split("x"))
    open_sides = {s.strip() for s in str(a["open"]).split(",") if s.strip()}
    wall_h = min(float(a["wall"]), h)
    aw, ah = (float(v) for v in str(a["aspect"]).split(":"))
    out_dir = Path(a["out"]) / a["version"]
    name = f"size-guide-{a['view']}"
    if out_dir.exists() and any(out_dir.glob(f"{name}.*")):
        raise SystemExit(f"{out_dir} already has {name}; use the next version")
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_scene("concept", a["width"] or 1448, a["samples"] or 48, "pale")
    scene.render.resolution_y = int(scene.render.resolution_x * ah / aw)
    col = scene.collection

    def block(nm, x, y, z, bw, bd, bh, rgba, rough=0.7, emit=0.0):
        bm = bmesh.new()
        box_mesh(bm, bw, bd, bh, x, y, z)
        bm.transform(Matrix.Scale(M, 4))
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(nm, me)
        col.objects.link(ob)
        ob.data.materials.append(material(f"m {nm}", rgba, rough, emit))
        return ob

    studio({"footprint": {"width": w, "depth": d}}, col, "pale")
    block("FLOOR", 0, 0, 0, w, d, 30, hex_rgba("#5E7488"), 0.95)
    for i in range(1, int(w // 1000) + 1):  # 1 m grid
        if i * 1000 < w:
            block(f"GRID_x{i}", i * 1000 - 6, 0, 30, 12, d, 2, hex_rgba("#DDE4EA"), 0.8)
    for j in range(1, int(d // 1000) + 1):
        if j * 1000 < d:
            block(f"GRID_y{j}", 0, j * 1000 - 6, 30, w, 12, 2, hex_rgba("#DDE4EA"), 0.8)
    t = 100
    wall_rgba = hex_rgba("#E9E7E1")
    if "back" not in open_sides:
        block("WALL_back", 0, d - t, 0, w, t, wall_h, wall_rgba)
    if "left" not in open_sides:
        block("WALL_left", 0, 0, 0, t, d, wall_h, wall_rgba)
    if "right" not in open_sides:
        block("WALL_right", w - t, 0, 0, t, d, wall_h, wall_rgba)
    if "front" not in open_sides:
        block("WALL_front", 0, 0, 0, w, t, wall_h, wall_rgba)
    bar, edge = 40, hex_rgba("#E0602A")  # max-height envelope edges, orange
    for (x, y) in ((0, 0), (w - bar, 0), (0, d - bar), (w - bar, d - bar)):
        block(f"ENV_post_{x}_{y}", x, y, 0, bar, bar, h, edge, 0.5, 1.5)
    block("ENV_top_front", 0, 0, h - bar, w, bar, bar, edge, 0.5, 1.5)
    block("ENV_top_back", 0, d - bar, h - bar, w, bar, bar, edge, 0.5, 1.5)
    block("ENV_top_left", 0, 0, h - bar, bar, d, bar, edge, 0.5, 1.5)
    block("ENV_top_right", w - bar, 0, h - bar, bar, d, bar, edge, 0.5, 1.5)
    for k, (px, py) in enumerate(((w * 0.88, -700), (w * 0.55, d * 0.5))):  # 1750 mm people
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, segments=20, radius1=190, radius2=150, depth=1480, cap_ends=True, matrix=Matrix.Translation((px, py, 740)))
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=120, matrix=Matrix.Translation((px, py, 1630)))
        bm.transform(Matrix.Scale(M, 4))
        me = bpy.data.meshes.new(f"PERSON{k}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(f"PERSON{k}", me)
        col.objects.link(ob)
        ob.data.materials.append(material("person", hex_rgba("#3A3F46"), 0.7))

    lo, hi = (0, 0, 0), (w * M, d * M, h * M)
    c = Vector((w * M / 2, d * M / 2, h * M / 2))
    concept_lights(lo, hi, "pale", {"elements": []})
    view = str(a["view"])
    side = -1 if "left" in view else (1 if "right" in view else 0)
    if view.startswith("low"):
        direction, target_z = Vector((0.42 * side, -1.0, 0.06)), h * M * 0.42
    elif view.startswith("high"):
        direction, target_z = Vector((0.45 * side, -1.0, 0.75)), h * M * 0.3
    else:
        direction, target_z = Vector((0.35 * side, -1.0, 0.18)), h * M * 0.45
    direction.normalize()
    lens = 28.0
    fov_h = 2 * math.atan(18 / lens)
    radius = (Vector(hi) - Vector(lo)).length / 2
    dist = radius / math.tan(fov_h / 2) / float(a["fill"])
    cam = bpy.data.objects.new("CAM_guide", bpy.data.cameras.new("CAM_guide"))
    cam.data.lens = lens
    col.objects.link(cam)
    target = Vector((c.x, c.y, target_z))
    cam.location = target + direction * dist
    cam.location.z = max(cam.location.z, 0.9)
    look_at(cam, target)
    scene.camera = cam

    def label(txt, loc, size=0.32):
        cu = bpy.data.curves.new(txt, "FONT")
        cu.body, cu.size, cu.align_x = txt, size, "CENTER"
        ob = bpy.data.objects.new(f"LBL {txt}", cu)
        col.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (cam.location - Vector(loc)).to_track_quat("Z", "Y").to_euler()
        ob.data.materials.append(material("label", hex_rgba("#1E2328"), 0.6))
    label(f"{w / 1000:g} m wide (front)", (w * M * 0.4, -0.4, 0.08))
    label(f"{d / 1000:g} m deep", (-0.95 if side <= 0 else w * M + 0.95, d * M * 0.35, 0.08))
    label(f"{h / 1000:g} m max height", (0.0 if side <= 0 else w * M, -0.1, h * M + 0.25))
    label("open: " + ", ".join(sorted(open_sides)), (w * M / 2, d * M * 0.5, wall_h * M + 0.2), 0.26)

    scene.render.filepath = str(out_dir / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    lines = [f"# Size guide - {name}", "",
             f"Booth {w:g} x {d:g} mm, maximum height {h:g} mm, open sides: {', '.join(sorted(open_sides))}; closed walls drawn at {wall_h:g} mm.",
             f"View {view}, aspect {a['aspect']}, booth fills about {float(a['fill']):.0%} of the frame width; 1 m floor grid; orange frame = height limit; figures 1.75 m.",
             "Use as the second image input to mood generation for size and proportion only (first input = Nina's supplied reference image for style).",
             "Not a design: walls, grid and frame are scale cues.", "", f"File: {scene.render.filepath}"]
    (out_dir / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"mode": "massing", "file": scene.render.filepath, "booth_mm": [w, d, h], "open": sorted(open_sides), "view": view}))


def hex_rgba(value, fallback=(0.7, 0.7, 0.7, 1.0)):
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return fallback
    srgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, 1.0)


# ---------- geometry (local mm, origin at element min corner, before tilt/rot) ----------
def box_mesh(bm, w, d, h, x0=0.0, y0=0.0, z0=0.0):
    vs = [bm.verts.new((x0 + x, y0 + y, z0 + z)) for x in (0, w) for y in (0, d) for z in (0, h)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])


def extrude_polygon(bm, pts, depth, plane):
    """pts in (u, v); elevation: u->x, v->z, extruded along y; plan: u->x, v->y, extruded along z.
    Returns (cap_a, cap_b, sides) where sides[i] joins pts[i] -> pts[i+1]."""
    def p3(u, v, t):
        return (u, t, v) if plane == "elevation" else (u, v, t)
    a = [bm.verts.new(p3(u, v, 0)) for u, v in pts]
    b = [bm.verts.new(p3(u, v, depth)) for u, v in pts]
    cap_a = bm.faces.new(a)
    cap_b = bm.faces.new(list(reversed(b)))
    n = len(pts)
    sides = []
    for i in range(n):
        j = (i + 1) % n
        sides.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    return cap_a, cap_b, sides


def arc_pts(cx, cy, r, a0, a1, step_deg=4.0, include_start=True):
    n = max(2, int(abs(a1 - a0) / step_deg) + 1)
    out = []
    for k in range(0 if include_start else 1, n + 1):
        t = math.radians(a0 + (a1 - a0) * k / n)
        out.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return out


def arc_mesh(bm, w, d, h, radius, side):
    """Wall curved in plan across its width w; thickness d; sagitta kept inside the bbox depth."""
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
    extrude_polygon(bm, outer + list(reversed(inner)), h, "plan")


def rounded_u_mesh(bm, w, d, h, shape):
    """Inverted-U portal in elevation: legs to the floor, rounded top corners, band width `band`.
    Material index 0 = front/back faces, 1 = outer reveal, 2 = inner reveal."""
    r = float(shape.get("radius", min(w, h) / 4))
    b = float(shape.get("band", 300))
    ri = float(shape.get("inner_radius", max(r - b, 1)))
    outer = [(0.0, 0.0), (0.0, h - r)] + arc_pts(r, h - r, r, 180, 90, include_start=False) + \
            [(w - r, h)] + arc_pts(w - r, h - r, r, 90, 0, include_start=False) + [(w, 0.0)]
    icx0, icx1, icz = b + ri, w - b - ri, h - b - ri
    inner = [(w - b, 0.0), (w - b, icz)] + arc_pts(icx1, icz, ri, 0, 90, include_start=False) + \
            [(icx0, h - b)] + arc_pts(icx0, icz, ri, 90, 180, include_start=False) + [(b, 0.0)]
    pts = []
    for p in outer + inner:  # drop consecutive duplicates
        if not pts or abs(pts[-1][0] - p[0]) > 0.01 or abs(pts[-1][1] - p[1]) > 0.01:
            pts.append(p)
    no = len([p for p in outer])
    cap_a, cap_b, sides = extrude_polygon(bm, pts, d, "elevation")
    cap_a.material_index = cap_b.material_index = 0
    for i, f in enumerate(sides):
        if i < no - 1:
            f.material_index = 1
        elif i == no - 1 or i == len(sides) - 1:
            f.material_index = 1  # floor ends of the legs
        else:
            f.material_index = 2
    if shape.get("bottom_open") is False:
        UNSUPPORTED.append("rounded_u bottom_open=false built open")


def ribbon_mesh(bm, e, w, d, h, shape):
    """Thin strip following a move/line/arc path in elevation (x,z); world or local coordinates."""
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
        UNSUPPORTED.append(f"{e['id']}: curved_ribbon without a usable path")
        box_mesh(bm, w, d, h)
        return
    half = float(shape.get("width", 20)) / 2
    left, right = [], []
    for i, (x, z) in enumerate(pts):
        x0, z0 = pts[max(i - 1, 0)]
        x1, z1 = pts[min(i + 1, len(pts) - 1)]
        tx, tz = x1 - x0, z1 - z0
        ln = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / ln, tx / ln
        left.append((x + nx * half, z + nz * half))
        right.append((x - nx * half, z - nz * half))
    extrude_polygon(bm, left + list(reversed(right)), float(shape.get("depth", d)), "elevation")


def pchip(ctrl):
    """Smooth curve through control points [[s, v], ...] (monotone cubic: no overshoot, no bumps between points)."""
    pts = sorted((float(s), float(v)) for s, v in ctrl)
    if len(pts) == 1:
        return lambda s: pts[0][1]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    n = len(pts)
    hk = [xs[i + 1] - xs[i] or 1e-6 for i in range(n - 1)]
    dk = [(ys[i + 1] - ys[i]) / hk[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = dk[0], dk[-1]
    for i in range(1, n - 1):
        if dk[i - 1] * dk[i] > 0:
            w1, w2 = 2 * hk[i] + hk[i - 1], hk[i] + 2 * hk[i - 1]
            m[i] = (w1 + w2) / (w1 / dk[i - 1] + w2 / dk[i])
    if n == 2:
        m[0] = m[1] = dk[0]

    def f(s):
        if s <= xs[0]:
            return ys[0]
        if s >= xs[-1]:
            return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= s)
        t = (s - xs[i]) / hk[i]
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[i] + h10 * hk[i] * m[i] + h01 * ys[i + 1] + h11 * hk[i] * m[i + 1]
    return f


def band_path(plan, radius, step=50.0):
    """Plan polyline with rounded corners, sampled about every `step` mm: list of (x, y, s)."""
    p = [tuple(map(float, q)) for q in plan]
    pts = [p[0]]
    for i in range(1, len(p) - 1):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[i + 1])
        u, v = (a - b), (c - b)
        if u.length < 1 or v.length < 1:
            continue
        ang = u.angle(v)
        r = min(float(radius), 0.45 * min(u.length, v.length) * math.tan(ang / 2)) if radius else 0
        if r <= 1 or abs(ang - math.pi) < 1e-3:
            pts.append(p[i])
            continue
        off = r / math.tan(ang / 2)
        t0, t1 = b + u.normalized() * off, b + v.normalized() * off
        bis = (u.normalized() + v.normalized()).normalized()
        centre = b + bis * (r / math.sin(ang / 2))
        a0 = math.atan2(t0.y - centre.y, t0.x - centre.x)
        a1 = math.atan2(t1.y - centre.y, t1.x - centre.x)
        if a1 - a0 > math.pi:
            a1 -= 2 * math.pi
        if a0 - a1 > math.pi:
            a1 += 2 * math.pi
        k = max(4, int(abs(a1 - a0) / math.radians(6)))
        pts += [(centre.x + r * math.cos(a0 + (a1 - a0) * j / k), centre.y + r * math.sin(a0 + (a1 - a0) * j / k)) for j in range(k + 1)]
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


def band_mesh(bm, e, w, d, h, shape):
    """Fascia band: follows a plan path (may wrap corners with rounded turns), height varies smoothly along it.
    `plan` = visible face line in local mm; thickness grows to the `inside` (left of travel by default).
    `top` / `bottom` = control points [[s along path mm, z local mm], ...] joined by a smooth curve.
    Material index 0 = front face, 1 = top/bottom/ends, 2 = back face, 3 = underside glow, 4 = top glow."""
    plan = shape.get("plan") or [[0, 0], [w, 0]]
    path = band_path(plan, shape.get("corner_radius", 0))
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
        ob.append(bm.verts.new((x, y, zb)))
        ot.append(bm.verts.new((x, y, zt)))
        ib.append(bm.verts.new((x + nx * t, y + ny * t, zb)))
        it.append(bm.verts.new((x + nx * t, y + ny * t, zt)))
    under = 3 if shape.get("underside_glow") else 1
    topm = 4 if shape.get("top_glow") else 1
    for i in range(n - 1):
        j = i + 1
        for vs, mi in (((ob[i], ob[j], ot[j], ot[i]), 0), ((ot[i], ot[j], it[j], it[i]), topm),
                       ((it[i], it[j], ib[j], ib[i]), 2), ((ib[i], ib[j], ob[j], ob[i]), under)):
            bm.faces.new(vs).material_index = mi
    for k in (0, n - 1):
        bm.faces.new((ob[k], ot[k], it[k], ib[k])).material_index = 1


# ---------- design moves (Nina 2026-11-27): ready-made feature generators Design combines by name ----------
def move_wrap_frame(bm, e, w, d, h, s):
    """Thick frame rising from the floor, over the top and down again (inverted U), rounded top corners,
    optionally leaning legs and a top band cantilevering forward. bbox: w x d x h; overhang is inside d (front)."""
    b = float(s.get("band", 450))
    r = float(s.get("corner_radius", 600))
    sl, sr = float(s.get("slant_left_mm", 0)), float(s.get("slant_right_mm", 0))
    ov = min(float(s.get("overhang", 0)), d * 0.8)
    depth = d - ov
    outer = [(p[0], p[1]) for p in band_path([[0, 0], [sl, h], [w - sr, h], [w, 0]], r, step=40)]
    inner = [(p[0], p[1]) for p in band_path([[b, 0], [sl + b, h - b], [w - sr - b, h - b], [w - b, 0]], max(r - b, 1), step=40)]
    pts = []
    for p in outer + list(reversed(inner)):
        if not pts or abs(pts[-1][0] - p[0]) > 0.5 or abs(pts[-1][1] - p[1]) > 0.5:
            pts.append(p)
    _part(bm, lambda: extrude_polygon(bm, pts, depth, "elevation"), Matrix.Translation((0, ov, 0)))
    if ov > 0:  # cantilevered top band in front of the legs, following the frame's rounded top outline
        cut = h - b
        top = [p for p in outer if p[1] >= cut]
        if len(top) >= 2:
            poly = [(top[0][0], cut)] + top + [(top[-1][0], cut)]
            clean = []
            for p in poly:
                if not clean or abs(clean[-1][0] - p[0]) > 0.5 or abs(clean[-1][1] - p[1]) > 0.5:
                    clean.append(p)
            extrude_polygon(bm, clean, ov, "elevation")


def move_slats(bm, e, w, d, h, s):
    """Stack of horizontal fins (slats), evenly spaced over the height; each fin may shift along x (step_x)
    or y (step_y) for a stepped or wave effect; round_ends gives stadium-shaped fins."""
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
            _part(bm, lambda plan=plan: extrude_polygon(bm, plan, t, "plan"), Matrix.Translation((x0, y0, z0)))
        else:
            box_mesh(bm, fw, fd, t, x0, y0, z0)


def move_canopy(bm, e, w, d, h, s):
    """Cantilever header / canopy: full thickness h at the back (y = d), tapering to `front` mm at the front edge."""
    front = float(s.get("front", h * 0.35))
    yz = [(0, h - front), (d, 0), (d, h), (0, h)]  # (y, z)
    a = [bm.verts.new((0, y, z)) for y, z in yz]
    b2 = [bm.verts.new((w, y, z)) for y, z in yz]
    bm.faces.new(a)
    bm.faces.new(list(reversed(b2)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((a[i], a[j], b2[j], b2[i]))


def move_stripe_l(bm, e, w, d, h, s):
    """Floor-to-wall stripe: a ribbon along the floor from the front that turns up the back wall (one continuous line)."""
    ft = float(s.get("floor_thickness", 12))
    wt = float(s.get("wall_thickness", 20))
    box_mesh(bm, w, d - wt, ft, 0, 0, 0)
    box_mesh(bm, w, wt, h, 0, d - wt, 0)


def move_slanted_panel(bm, e, w, d, h, s):
    """Leaning panel or leg in elevation (parallelogram): its top shifts `lean_mm` along x; thickness = w - |lean|."""
    lean = float(s.get("lean_mm", 600))
    t = max(w - abs(lean), 40)
    x0 = 0 if lean >= 0 else abs(lean)
    pts = [(x0, 0), (x0 + t, 0), (x0 + t + lean, h), (x0 + lean, h)]
    extrude_polygon(bm, pts, d, "elevation")


MOVES = {"wrap_frame": move_wrap_frame, "slats": move_slats, "stepped_fascia": move_slats,
         "canopy": move_canopy, "stripe_l": move_stripe_l, "slanted_panel": move_slanted_panel}


KITS = ("chair", "table_round", "meeting_round_2", "meeting_round_3", "meeting_round_4", "bar_table", "stool", "plant_pot")


def _part(bm, fn, matrix):
    before = set(bm.verts)
    fn()
    new = [v for v in bm.verts if v not in before]
    bmesh.ops.transform(bm, matrix=matrix, verts=new)


def _cyl(bm, cx, cy, z0, r, h, seg=24):
    bmesh.ops.create_cone(bm, segments=seg, radius1=r, radius2=r, depth=h, cap_ends=True,
                          matrix=Matrix.Translation((cx, cy, z0 + h / 2)))


def _chair(bm, cx, cy, facing_deg):
    """Side chair, 450 wide, seat 460 high, back 820; local front faces -y before rotation."""
    def build():
        box_mesh(bm, 450, 430, 40, -225, -215, 440)          # seat
        box_mesh(bm, 450, 30, 380, -225, 185, 480)            # back
        for lx, ly in ((-205, -195), (185, -195), (-205, 175), (185, 175)):
            box_mesh(bm, 22, 22, 440, lx, ly, 0)              # legs
    _part(bm, build, Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(facing_deg), 4, "Z"))


def _round_table(bm, cx, cy, r=400, h=740):
    _cyl(bm, cx, cy, h - 30, r, 30, 40)                       # top
    _cyl(bm, cx, cy, 30, 40, h - 60, 16)                      # stem
    _cyl(bm, cx, cy, 0, min(250, r * 0.6), 30, 28)            # base


def kit_mesh(bm, e, w, d, h, kit):
    """Standard furniture built from one spec line; the element bbox is the whole set."""
    cx, cy = w / 2, d / 2
    if kit == "chair":
        _chair(bm, cx, cy, float(e.get("facing", 0)))
    elif kit in ("table_round", "bar_table"):
        _round_table(bm, cx, cy, min(w, d) / 2, h if kit == "bar_table" else min(h, 740))
    elif kit == "stool":
        _cyl(bm, cx, cy, h - 40, min(w, d) / 2, 40, 24)
        _cyl(bm, cx, cy, 0, 25, h - 40, 12)
        _cyl(bm, cx, cy, 0, min(w, d) / 2 * 0.8, 20, 24)
    elif kit == "plant_pot":
        r = min(w, d) / 2
        _cyl(bm, cx, cy, 0, r * 0.75, min(500, h * 0.35), 24)        # pot
        for k in range(7):                                             # simple leaf blades fanning out
            a = math.radians(k * 360 / 7)
            def blade(a=a):
                box_mesh(bm, 40, r * 0.9, 10, -20, 0, 0)
            _part(bm, blade, Matrix.Translation((cx, cy, min(500, h * 0.35))) @ Matrix.Rotation(a, 4, "Z")
                  @ Matrix.Rotation(math.radians(50), 4, "X"))
        _cyl(bm, cx, cy, min(500, h * 0.35), 20, h - min(500, h * 0.35), 8)
    else:  # meeting_round_N: round table + N chairs facing it
        n = int(kit.rsplit("_", 1)[-1])
        r = float(e.get("table_radius", 400))
        _round_table(bm, cx, cy, r)
        ring = r + 330
        for k in range(n):
            a = math.radians(-90 + k * 360 / n)
            _chair(bm, cx + ring * math.cos(a), cy + ring * math.sin(a), math.degrees(a) - 90)


def make_element(e, collection):
    w, d, h = float(e.get("w", 0)), float(e.get("d", 0)), float(e.get("h", 0))
    shape = e.get("shape") or {}
    kind = shape.get("kind", "box")
    bm = bmesh.new()
    if e.get("kit") in KITS:
        kit_mesh(bm, e, w, d, h, e["kit"])
    elif e.get("kit"):
        UNSUPPORTED.append(f"{e['id']}: kit '{e['kit']}' unknown (known: {', '.join(KITS)}); built as its bounding box")
        box_mesh(bm, w, d, h)
    elif kind == "arc":
        arc_mesh(bm, w, d, h, shape.get("radius", w), shape.get("side", "front"))
    elif kind == "profile" and shape.get("points"):
        plane = shape.get("plane", "elevation")
        extrude_polygon(bm, [tuple(map(float, p)) for p in shape["points"]], d if plane == "elevation" else h, plane)
    elif kind == "cylinder" and shape.get("axis", "z") == "z":
        r = float(shape.get("radius", min(w, d) / 2))
        bmesh.ops.create_cone(bm, segments=48, radius1=r, radius2=r, depth=h, cap_ends=True,
                              matrix=Matrix.Translation((w / 2, d / 2, h / 2)))
    elif kind == "rounded_u":
        rounded_u_mesh(bm, w, d, h, shape)
    elif kind == "curved_ribbon":
        ribbon_mesh(bm, e, w, d, h, shape)
    elif kind == "band":
        band_mesh(bm, e, w, d, h, shape)
    elif kind in MOVES:
        MOVES[kind](bm, e, w, d, h, shape)
    else:
        if kind != "box":
            UNSUPPORTED.append(f"{e['id']}: shape '{kind}' built as its bounding box")
        box_mesh(bm, w, d, h)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.transform(Matrix.Scale(M, 4))
    mesh = bpy.data.meshes.new(e["id"])
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(e["id"], mesh)
    collection.objects.link(obj)
    cuts = []
    for i, c in enumerate(e.get("cutouts") or []):
        cut = cutter(e, c, w, d, h, collection, i)
        mod = obj.modifiers.new(f"cut{i}", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", cut
        cuts.append(cut)
    tilt = math.radians(float(e.get("tilt") or 0))
    rot = math.radians(float(e.get("rot") or 0))
    obj.matrix_world = (Matrix.Translation(Vector((float(e.get("x", 0)), float(e.get("y", 0)), float(e.get("z", 0)))) * M)
                        @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Rotation(-tilt, 4, "X"))
    for cut in cuts:
        cut.parent = obj
    obj["spec_type"] = e.get("type", "")
    return obj


def cutter(e, c, w, d, h, collection, i):
    face = c.get("face", "front")
    u, v, cw, ch = (float(c.get(k, 0)) for k in ("u", "v", "w", "h"))
    bm = bmesh.new()
    margin = 50.0
    if face in ("front", "back"):
        if c.get("kind") == "circle":
            bmesh.ops.create_cone(bm, segments=48, radius1=cw / 2, radius2=cw / 2, depth=d + 2 * margin, cap_ends=True,
                                  matrix=Matrix.Translation((u + cw / 2, d / 2, v + cw / 2)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        elif c.get("kind") == "arch":
            r = cw / 2
            pts = [(u, v), (u + cw, v), (u + cw, v + ch - r)]
            pts += [(u + r + r * math.cos(t), v + ch - r + r * math.sin(t)) for t in [math.pi * k / 16 for k in range(1, 16)]]
            pts += [(u, v + ch - r)]
            extrude_polygon(bm, pts, d + 2 * margin, "elevation")
            bm.transform(Matrix.Translation((0, -margin, 0)))
        else:
            box_mesh(bm, cw, d + 2 * margin, ch, u, -margin, v)
    else:
        box_mesh(bm, w + 2 * margin, cw, ch, -margin, u, v)
    bm.transform(Matrix.Scale(M, 4))
    mesh = bpy.data.meshes.new(f"{e['id']}_cut{i}")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj.display_type = "WIRE"
    obj.hide_render = True
    obj["spec_cutter"] = True
    return obj


# ---------- materials ----------
def material(name, rgba, rough=0.6, emit=0.0, image=None, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    output = nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if coat and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emit:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    if image:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(image), check_existing=True)
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.diffuse_color = rgba
    return mat


def finish_colour(e, palette, key=None):
    f = key if key is not None else e.get("finish", "")
    return hex_rgba(palette.get(f, f), hex_rgba(palette.get("neutral", "#B0B0B0")))


def is_strip(e):
    dims = sorted(float(e.get(k, 0)) for k in ("w", "d", "h"))
    return (e.get("shape") or {}).get("kind") == "curved_ribbon" or (dims[0] <= 40 and dims[2] >= 300)


def style_materials(e, palette, image=None):
    """Materials for one element: list (index order matters for rounded_u)."""
    etype = e.get("type", "")
    desc = f"{e.get('finish_description', '')} {e.get('material', '')} {e.get('material_system', '')}".lower()
    rgba = finish_colour(e, palette)
    rough, metallic, coat, emit = 0.65, 0.0, 0.0, 0.0
    if "gloss" in desc or "acrylic" in desc or "laminate" in desc:
        rough, coat = 0.18, 0.4
    elif "satin" in desc or etype in ("fascia", "portal", "header", "counter"):
        rough = 0.35
    if "timber" in desc or "wood" in desc:
        rough = 0.45
        if not str(e.get("finish", "")).startswith("#") and "look" in desc:
            rgba = hex_rgba("#B98D5E")
    if "metal" in desc or "chrome" in desc or "aluminium" in desc:
        metallic, rough = 0.85, 0.3
    if etype == "floor" or "carpet" in desc:
        rough = 0.95
    if etype in EMISSIVE:
        emit = 6.0
    if etype == "screen":
        rgba, rough, coat, emit = hex_rgba("#1B2A36"), 0.08, 0.6, 0.6
    if etype == "light":
        if is_strip(e):
            emit, rough = 22.0, 0.4
        else:
            rgba, metallic, rough = hex_rgba("#2A2D31"), 0.6, 0.4
    pattern = next((p for p in ("water", "backlit", "ribbed") if p in desc), None)
    if pattern == "backlit" and not emit:
        emit = 2.5
    base = material(f"mat {e['id']}", rgba, rough, emit, image, metallic, coat)
    if pattern and not image:
        apply_pattern(base, pattern, rgba, float(e.get("rib_spacing_mm") or 150))
    faces = e.get("finish_faces") or {}
    shape = e.get("shape") or {}
    if shape.get("kind") == "band":
        edges = material(f"mat {e['id']} edges", finish_colour(e, palette, faces.get("edges", e.get("finish", ""))), rough)
        back = material(f"mat {e['id']} back", finish_colour(e, palette, faces.get("back", e.get("finish", ""))), rough)
        glow_u = material(f"mat {e['id']} underside glow", hex_rgba(shape.get("underside_glow") or "#FFFFFF"), 0.4, 12.0)
        glow_t = material(f"mat {e['id']} top glow", hex_rgba(shape.get("top_glow") or "#FFFFFF"), 0.4, 12.0)
        return [base, edges, back, glow_u, glow_t]
    if shape.get("kind") == "rounded_u":
        outer = material(f"mat {e['id']} outer", finish_colour(e, palette, faces.get("outer_reveal", e.get("finish", ""))), rough)
        inner = material(f"mat {e['id']} inner", finish_colour(e, palette, faces.get("inner_reveal", e.get("finish", ""))), rough)
        front = material(f"mat {e['id']} front", finish_colour(e, palette, faces.get("front", e.get("finish", ""))), rough, emit, image, metallic, coat)
        return [front, outer, inner]
    return [base]


def apply_pattern(mat, kind, rgba, rib_spacing_mm=150.0):
    """Procedural surface character: 'water' ripple (glowing, rippled), 'ribbed' (horizontal grooves every
    rib_spacing_mm, shaded dark in the groove), 'backlit' (glow only)."""
    if kind == "backlit":
        return
    try:
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        if kind == "water":
            mapping.inputs["Scale"].default_value = (5.0, 5.0, 2.2)
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            try:
                vor.feature = "SMOOTH_F1"
            except TypeError:
                pass
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 3.0
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            mix = nt.nodes.new("ShaderNodeVectorMath")
            mix.operation = "ADD"
            nt.links.new(mapping.outputs["Vector"], mix.inputs[0])
            nt.links.new(noise.outputs["Color"], mix.inputs[1])
            nt.links.new(mix.outputs["Vector"], vor.inputs["Vector"])
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            dark = tuple(c * 0.35 for c in rgba[:3]) + (1.0,)
            light = tuple(min(1.0, c * 1.15 + 0.03) for c in rgba[:3]) + (1.0,)
            ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = dark, light
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.15, 0.85
            nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = max(bsdf.inputs["Emission Strength"].default_value, 0.9)
            bsdf.inputs["Roughness"].default_value = 0.12
            nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
            bump.inputs["Strength"].default_value = 0.35
        else:  # ribbed
            wave = nt.nodes.new("ShaderNodeTexWave")
            wave.wave_type = "BANDS"
            try:
                wave.bands_direction = "Z"
            except (AttributeError, TypeError):
                pass
            # band period = 2*pi / (20 * scale) metres
            wave.inputs["Scale"].default_value = 0.31416 / max(rib_spacing_mm * 0.001, 0.02)
            try:
                wave.wave_profile = "SAW"
            except (AttributeError, TypeError):
                pass
            nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.interpolation = "CONSTANT"
            ramp.color_ramp.elements[0].color = tuple(c * 0.35 for c in rgba[:3]) + (1.0,)
            ramp.color_ramp.elements[1].color = tuple(rgba[:3]) + (1.0,)
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.0, 0.1
            nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
            bump.inputs["Strength"].default_value = 0.5
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    except Exception as exc:  # noqa: BLE001
        UNSUPPORTED.append(f"{mat.name}: pattern '{kind}' skipped ({type(exc).__name__}: {exc})")


def compose_compare(mood_path, render_path, out_path):
    """Side-by-side: chosen mood (left) and concept render (right), same height."""
    import numpy as np
    a = bpy.data.images.load(str(mood_path))
    b = bpy.data.images.load(str(render_path))
    h = min(a.size[1], b.size[1], 1200)
    for im in (a, b):
        im.scale(max(1, round(im.size[0] * h / im.size[1])), h)
    gap = 24
    W = a.size[0] + gap + b.size[0]
    out = np.ones((h, W, 4), dtype=np.float32)
    out[:, :, :3] = 0.2
    for im, x0 in ((a, 0), (b, a.size[0] + gap)):
        px = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        out[:, x0:x0 + im.size[0], :] = px.reshape(h, im.size[0], 4)
    img = bpy.data.images.new("compare", W, h, alpha=False)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    return str(out_path)


def render_sketch(scene, cam, out_path, lines_only=True):
    """Line drawing of the booth from the hero camera (white surfaces, black outlines), to compare part by part
    with the annotated mood. Freestyle lines where available, else Workbench outlines."""
    scene.camera = cam
    for o in scene.objects:  # booth only: no hall void or stage clutter
        if o.name.startswith("STAGE_hall_") or (o.name == "STAGE_floor" and lines_only):
            o.hide_render = True
    scene.render.use_compositing = False
    try:
        scene.view_settings.view_transform = "Standard"
    except TypeError:
        pass
    white = bpy.data.materials.new("sketch white")
    white.use_nodes = True
    nt = white.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], outn.inputs["Surface"])
    vl = scene.view_layers[0]
    world = scene.world or bpy.data.worlds.new("sketch world")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (1, 1, 1, 1)
        bg.inputs["Strength"].default_value = 1.0
    if hasattr(scene.render, "use_freestyle"):
        vl.material_override = white
        scene.render.use_freestyle = True
        scene.render.line_thickness_mode = "ABSOLUTE"
        scene.render.line_thickness = max(1.2, scene.render.resolution_x / 1100)
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        fs.crease_angle = math.radians(140)
        ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("sketch")
        ls.select_by_visibility = True
        for k in ("select_silhouette", "select_border", "select_crease", "select_external_contour", "select_contour"):
            setattr(ls, k, True)
        if ls.linestyle is None:
            ls.linestyle = bpy.data.linestyles.new("sketch")
        ls.linestyle.color = (0.08, 0.08, 0.08)
        ls.linestyle.thickness = scene.render.line_thickness
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        sh = scene.display.shading
        sh.light, sh.color_type, sh.single_color = "FLAT", "SINGLE", (1, 1, 1)
        sh.show_object_outline, sh.object_outline_color = True, (0.08, 0.08, 0.08)
        sh.show_cavity, sh.cavity_type = True, "SCREEN"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return str(out_path)


def inventory_check(spec, objects):
    rows, problems = [], []
    for item in spec.get("mood_inventory") or []:
        status = item.get("status", "?")
        ids = item.get("elements") or []
        missing = [i for i in ids if i not in objects]
        if status in ("kept", "replaced") and (not ids or missing):
            problems.append(f"{item.get('id', '?')} {item.get('part', '')}: {status} but " + (f"missing elements {missing}" if ids else "no elements"))
        rows.append({"id": item.get("id"), "part": item.get("part"), "status": status, "elements": len(ids), "missing": missing,
                     "reason": item.get("reason", "")})
    return rows, problems


def front_uv(obj, w, h):
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        uv[loop.index].uv = (co.x / (w * M or 1), co.z / (h * M or 1))


# ---------- scene ----------
def engines():
    return [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]


def setup_scene(mode, width, samples, stage):
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.length_unit = "METRIC", "MILLIMETERS"
    available = engines()
    scene.render.engine = next((e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES") if e in available), available[0])
    width = int(width or {"model": 960, "concept": 1920}.get(mode, 3000))
    scene.render.resolution_x, scene.render.resolution_y = width, int(width * 9 / 16)
    samples = int(samples or (96 if mode == "concept" else 64))
    if scene.render.engine == "CYCLES":
        scene.cycles.samples, scene.cycles.use_denoising = samples, True
    elif hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = samples
        for attr, val in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 8)):
            try:
                setattr(scene.eevee, attr, val)
            except (AttributeError, TypeError):
                pass
    scene.render.image_settings.file_format = "PNG"
    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except TypeError:
            continue
    try:
        looks = [i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items]
        pick = next((l for l in looks if "Medium High Contrast" in l), None)
        if pick and mode == "concept":
            scene.view_settings.look = pick
    except (KeyError, TypeError):
        pass
    world = bpy.data.worlds.new("world") if not scene.world else scene.world
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    if mode == "concept":
        colour, strength = ((0.012, 0.013, 0.016, 1), 1.0) if stage == "dark" else ((0.78, 0.79, 0.8, 1), 0.9)
    else:
        colour, strength = (0.8, 0.8, 0.82, 1), 0.6
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = colour, strength
    return scene


def add_glare(scene):
    """Soft bloom on emissive light lines; skipped quietly if the compositor API differs."""
    try:
        if hasattr(scene, "compositing_node_group"):
            tree = bpy.data.node_groups.new("Concept Comp", "CompositorNodeTree")
            scene.compositing_node_group = tree
            rl = tree.nodes.new("CompositorNodeRLayers")
            glare = tree.nodes.new("CompositorNodeGlare")
            out = tree.nodes.new("NodeGroupOutput")
            tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            for name, val in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", 4.0), ("Strength", 0.45), ("Size", 0.45)):
                if name in glare.inputs:
                    try:
                        glare.inputs[name].default_value = val
                    except (TypeError, ValueError):
                        pass
            if hasattr(glare, "glare_type"):
                glare.glare_type = "BLOOM"
            tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
            tree.links.new(glare.outputs["Image"], out.inputs[0])
            return "bloom"
        scene.use_nodes = True
        tree = scene.node_tree
        rl = next(n for n in tree.nodes if n.type == "R_LAYERS")
        comp = next(n for n in tree.nodes if n.type == "COMPOSITE")
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.glare_type, glare.threshold, glare.size = "FOG_GLOW", 1.0, 7
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
        return "fog_glow"
    except Exception as exc:  # noqa: BLE001
        return f"off ({type(exc).__name__}: {exc})"


def add_light(name, kind, loc, energy, rot=(0, 0, 0), size=None, colour=None):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    if size and kind == "AREA":
        data.size = size
    if colour:
        data.color = colour
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = loc, rot
    return obj


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def hall_cameras(spec):
    fw = float(spec["footprint"]["width"]) * M
    fd = float(spec["footprint"]["depth"]) * M
    span = max(fw, fd)
    centre = (fw / 2, fd / 2, 1.2)
    eye = 1.6
    places = {
        "CAM_front": ((fw / 2, -span * 1.3, eye), (fw / 2, fd / 2, 1.3)),
        "CAM_3q_left": ((-span * 0.6, -span * 1.0, eye), centre),
        "CAM_3q_right": ((fw + span * 0.6, -span * 1.0, eye), centre),
        "CAM_aerial": ((-span * 0.55, -span * 0.9, span * 1.0 + 1.5), (fw / 2, fd / 2, 0.6)),
    }
    out = {}
    for name, (loc, target) in places.items():
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.data.lens = 28
        bpy.context.scene.collection.objects.link(cam)
        cam.location = loc
        look_at(cam, target)
        out[name] = cam
    return out


def concept_cameras(lo, hi, hero_side, aspect):
    """Hero three-quarter (raised, like library renders), eye-level front, orthographic top; framed to the booth bbox."""
    c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))
    radius = (Vector(hi) - Vector(lo)).length / 2
    out = {}
    lens = 35.0
    fov_h = 2 * math.atan(18 / lens)
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    dist = radius / math.sin(min(fov_h, fov_v) / 2) * 0.82
    sx = -1 if hero_side != "right" else 1
    d = Vector((0.62 * sx, -1.0, 0.42)).normalized()
    target = Vector((c.x, c.y, hi[2] * 0.42))
    cam = bpy.data.objects.new("CAM_hero", bpy.data.cameras.new("CAM_hero"))
    cam.data.lens = lens
    bpy.context.scene.collection.objects.link(cam)
    cam.location = target + d * dist
    look_at(cam, target)
    out["hero"] = cam
    cam = bpy.data.objects.new("CAM_front", bpy.data.cameras.new("CAM_front"))
    cam.data.lens = lens
    bpy.context.scene.collection.objects.link(cam)
    width = hi[0] - lo[0]
    fdist = (width / 2) / math.tan(fov_h / 2) * 1.12 + (c.y - lo[1])
    cam.location = Vector((c.x, c.y - fdist, 1.65))
    look_at(cam, (c.x, c.y, hi[2] * 0.45))
    out["front"] = cam
    cam = bpy.data.objects.new("CAM_top", bpy.data.cameras.new("CAM_top"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(hi[0] - lo[0], (hi[1] - lo[1]) * aspect) * 1.15
    bpy.context.scene.collection.objects.link(cam)
    cam.location = Vector((c.x, c.y, hi[2] + 10))
    cam.rotation_euler = (0, 0, 0)
    out["top"] = cam
    return out


def hall(spec, collection):
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    bm = bmesh.new()
    box_mesh(bm, fw * 5, fd * 5, 1, -fw * 2, -fd * 3, -1)
    bm.transform(Matrix.Scale(M, 4))
    mesh = bpy.data.meshes.new("HALL_floor")
    bm.to_mesh(mesh)
    bm.free()
    floor = bpy.data.objects.new("HALL_floor", mesh)
    collection.objects.link(floor)
    floor.data.materials.append(material("hall floor", (0.35, 0.35, 0.36, 1), 0.8))
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, segments=16, radius1=180, radius2=160, depth=1450, cap_ends=True,
                          matrix=Matrix.Translation((fw + 600, -700, 725)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=120, matrix=Matrix.Translation((fw + 600, -700, 1630)))
    bm.transform(Matrix.Scale(M, 4))
    mesh = bpy.data.meshes.new("SCALE_person")
    bm.to_mesh(mesh)
    bm.free()
    person = bpy.data.objects.new("SCALE_person", mesh)
    collection.objects.link(person)
    person.data.materials.append(material("person", (0.25, 0.27, 0.3, 1), 0.7))


def studio(spec, collection, stage):
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    bm = bmesh.new()
    box_mesh(bm, 60000, 60000, 1, fw / 2 - 30000, fd / 2 - 30000, -1.5)
    bm.transform(Matrix.Scale(M, 4))
    mesh = bpy.data.meshes.new("STAGE_floor")
    bm.to_mesh(mesh)
    bm.free()
    floor = bpy.data.objects.new("STAGE_floor", mesh)
    collection.objects.link(floor)
    if stage == "dark":
        floor.data.materials.append(material("stage floor", hex_rgba("#0E1013"), 0.22, coat=0.5))
    else:
        floor.data.materials.append(material("stage floor", hex_rgba("#D9DADB"), 0.55))


def hall_roof(spec, collection, top_mm):
    """Stage backdrop, not booth: dark hall void with light trusses seen through the open ceiling, like the hall
    in library renders and moods. Only over the footprint and visible only from below, so outside the booth the
    studio stays clean; it is not a booth ceiling and is not in the spec or the bbox check."""
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    walls = [float(e.get("z", 0)) + float(e.get("h", 0)) for e in spec.get("elements", []) if e.get("type") == "wall"]
    z = min(max(walls or [top_mm - 600]) + 150, top_mm)  # just above the walls, hidden behind headers from outside
    inset = 300.0
    dark = material("hall roof", hex_rgba("#121417"), 0.85)
    steel = material("hall truss", hex_rgba("#3A3F45"), 0.5, metallic=0.6)
    for m in (dark, steel):
        m.use_backface_culling = True
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((inset, inset, z), (inset, fd - inset, z), (fw - inset, fd - inset, z), (fw - inset, inset, z))]  # faces down
    bm.faces.new(vs)
    rb = bmesh.new()
    xs = 750.0
    while xs < fw:  # slim trusses across the depth: two chords and posts
        box_mesh(rb, 50, fd - 2 * inset, 50, xs - 25, inset, z - 60)
        box_mesh(rb, 50, fd - 2 * inset, 50, xs - 25, inset, z - 330)
        yy = inset
        while yy <= fd - inset:
            box_mesh(rb, 25, 25, 270, xs - 12, yy, z - 330)
            yy += 600
        xs += 1500
    for b, name, mat in ((bm, "STAGE_hall_roof", dark), (rb, "STAGE_hall_truss", steel)):
        b.transform(Matrix.Scale(M, 4))
        mesh = bpy.data.meshes.new(name)
        b.to_mesh(mesh)
        b.free()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        obj.data.materials.append(mat)


def glow_washes(spec, k):
    """Soft area lights along glowing coves, backlit strips and band undersides so the glow washes the walls below,
    not only a thin bright line."""
    count = 0
    for e in spec.get("elements", []):
        shape = e.get("shape") or {}
        desc = f"{e.get('finish_description', '')} {e.get('type', '')}".lower()
        x, y, z = (float(e.get(c, 0)) for c in ("x", "y", "z"))
        w, d, h = (float(e.get(c, 0)) for c in ("w", "d", "h"))
        runs = []
        if shape.get("kind") == "band" and shape.get("underside_glow"):
            plan = shape.get("plan") or [[0, 0], [w, 0]]
            for (ax, ay), (bx, by) in zip(plan, plan[1:]):
                runs.append(((x + ax, y + ay), (x + bx, y + by), z, shape["underside_glow"]))
        elif z >= 2000 and min(w, d, h) <= 60 and max(w, d) >= 800 and any(t in desc for t in ("backlit", "cove", "glow", "led")):
            colour = e.get("finish") if str(e.get("finish", "")).startswith("#") else "#BFF5EF"
            if w >= d:
                runs.append(((x, y + d / 2), (x + w, y + d / 2), z, colour))
            else:
                runs.append(((x + w / 2, y), (x + w / 2, y + d), z, colour))
        for (ax, ay), (bx, by), zz, colour in runs:
            length = math.hypot(bx - ax, by - ay)
            if length < 300:
                continue
            rgb = hex_rgba(colour)[:3]
            peak = max(rgb) or 1.0
            light = add_light(f"WASH_{e['id']}_{count}", "AREA", (((ax + bx) / 2) * M, ((ay + by) / 2) * M, (zz - 30) * M),
                              22 * k * length * M, rot=(0, 0, math.atan2(by - ay, bx - ax)),
                              colour=tuple(c / peak for c in rgb))
            light.data.shape = "RECTANGLE"
            light.data.size, light.data.size_y = length * M, 0.12
            count += 1
    return count


def concept_lights(lo, hi, stage, spec):
    c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] / 2))
    span = max(hi[0] - lo[0], hi[1] - lo[1], 3.0)
    k = 1.0 if stage == "dark" else 0.55
    key = add_light("KEY", "AREA", (c.x - span * 0.9, c.y - span * 1.3, hi[2] + span * 0.6), 950 * k * (span / 6) ** 2, size=span * 0.9,
                    colour=(1.0, 0.96, 0.9))
    look_at(key, c)
    fill = add_light("FILL", "AREA", (c.x + span * 1.1, c.y - span * 1.0, hi[2] * 0.7), 380 * k * (span / 6) ** 2, size=span * 1.2,
                     colour=(0.9, 0.95, 1.0))
    look_at(fill, c)
    top = add_light("TOP", "AREA", (c.x, c.y, hi[2] + 3.0), 300 * k * (span / 6) ** 2, size=span * 0.8)
    look_at(top, (c.x, c.y, 0))
    for e in spec.get("elements", []):
        if e.get("type") == "light" and not is_strip(e):
            x = (float(e["x"]) + float(e.get("w", 0)) / 2) * M
            y = (float(e["y"]) + float(e.get("d", 0)) / 2) * M
            z = float(e.get("z", 0)) * M
            s = add_light(f"SPOT_{e['id']}", "SPOT", (x, y, z), 120, colour=(1.0, 0.92, 0.8))
            s.data.spot_size = math.radians(55)
            s.data.spot_blend = 0.6
            aim_x = c.x if abs(x - c.x) > 0.5 else x
            look_at(s, (x + (aim_x - x) * 0.25, y, 0.9))


def world_bbox_mm(obj, depsgraph):
    return assembly.bounds(obj, depsgraph)


def expected_bbox_mm(e):
    return assembly.expected(e, assembly.local_matrix(e))


def project_px(scene, cam, co_mm):
    from bpy_extras.object_utils import world_to_camera_view
    v = world_to_camera_view(scene, cam, Vector(co_mm) * M)
    return [round(v.x * scene.render.resolution_x, 1), round((1 - v.y) * scene.render.resolution_y, 1), round(v.z, 3)]


def label_visible(scene, cam, obj, anchor_mm):
    """True when the first thing the camera sees toward the anchor is the labelled element itself (or nothing)."""
    dg = bpy.context.evaluated_depsgraph_get()
    target = Vector(anchor_mm) * M
    direction = target - cam.location
    dist = direction.length
    hit, _loc, _n, _i, hobj, _m = scene.ray_cast(dg, cam.location, direction.normalized(), distance=max(dist - 0.12, 0.01))
    return (not hit) or (obj is not None and hobj is not None and hobj.name == obj.name)


FEATURE_TYPES = {"fascia", "portal", "header", "truss", "column", "lightbox"}
SUPPORT_TYPES = {"wall", "storage", "column", "portal", "fascia", "header", "truss", "other"}
DISPLAY_TYPES = {"screen", "lightbox", "led_wall"}


def _gap(a, b):
    return math.sqrt(sum(max(0.0, a[0][i] - b[1][i], b[0][i] - a[1][i]) ** 2 for i in range(3)))


def structure_checks(spec, boxes):
    """One-structure checks (Nina 2026-11-27): features must sit on or join the structure (no floating parts),
    displays must sit on a wall or in the feature, and display tops should share a few common heights."""
    els = {e["id"]: e for e in spec.get("elements", [])}
    role = {}
    for i, e in els.items():
        r = e.get("role")
        if not r:
            kind = (e.get("shape") or {}).get("kind", "")
            if e.get("type") in DISPLAY_TYPES or (e.get("must_have") and e.get("type") == "other" and float(e.get("d", 0)) <= 80):
                r = "display"
            elif e.get("type") in FEATURE_TYPES or kind in ("band", "rounded_u", "curved_ribbon"):
                r = "feature"
            elif e.get("type") in ("wall", "storage"):
                r = "structure"
            else:
                r = "item"
        role[i] = r
    floating, loose, tops = [], [], {}
    # chain to the floor: structure/feature parts connected (gap <= 50 mm) to something standing on the floor
    nodes = [i for i in boxes if role.get(i) in ("structure", "feature") and els[i].get("type") not in ("light", "floor")]
    grounded = {i for i in nodes if boxes[i][0][2] <= 30}
    changed = True
    while changed:
        changed = False
        for i in nodes:
            if i not in grounded and any(_gap(boxes[i], boxes[j]) <= 50 for j in grounded):
                grounded.add(i)
                changed = True
    for i in nodes:
        if role[i] == "feature" and i not in grounded:
            floating.append({"id": i, "label": els[i].get("label", ""), "gap_mm": None, "nearest": None,
                             "note": "not connected to anything standing on the floor"})
    # hovering over walls: a feature passing over a wall top with a visible gap (30-1500 mm)
    for i in nodes:
        if role[i] != "feature":
            continue
        flo, fhi = boxes[i]
        for j in nodes:
            if role[j] != "structure":
                continue
            wlo, whi = boxes[j]
            overlap = min(fhi[0], whi[0]) - max(flo[0], wlo[0]) > -60 and min(fhi[1], whi[1]) - max(flo[1], wlo[1]) > -60 and max(min(fhi[0], whi[0]) - max(flo[0], wlo[0]), min(fhi[1], whi[1]) - max(flo[1], wlo[1])) > 300
            gap = flo[2] - whi[2]
            if overlap and 30 < gap <= 1500:
                floating.append({"id": i, "label": els[i].get("label", ""), "gap_mm": round(gap), "nearest": j,
                                 "note": f"hovers {round(gap)} mm above {els[j].get('label') or j}"})
    for i, e in els.items():
        if i not in boxes or role[i] not in ("feature", "display"):
            continue
        lo, hi = boxes[i]
        if lo[2] <= 30:  # stands on the floor
            continue
        others = [(j, boxes[j]) for j in boxes if j != i and role.get(j) in ("structure", "feature")
                  and els[j].get("type") not in ("light", "floor")]
        best = min((( _gap(boxes[i], bb), j) for j, bb in others), default=(1e9, None))
        limit = 50 if role[i] == "feature" else 30
        if best[0] > limit:
            (floating if role[i] == "feature" else loose).append(
                {"id": i, "label": e.get("label", ""), "gap_mm": round(best[0]), "nearest": best[1]})
        if role[i] == "display":
            rot = float(e.get("rot") or 0) % 90
            if 5 < rot < 85:
                loose.append({"id": i, "label": e.get("label", ""), "gap_mm": 0, "nearest": None,
                              "note": f"turned {float(e.get('rot')):.0f} deg, not parallel to a wall"})
            tops.setdefault(int(round(hi[2] / 50.0) * 50), []).append(i)
    levels = sorted(tops)
    return {"floating": floating, "loose_displays": loose,
            "display_top_levels_mm": {str(k): tops[k] for k in levels},
            "too_many_levels": len(levels) > 3}


def sheet_meta(scene, cam, spec, objects, checks, top_m, raw, prefix, out_dir, files, sheet_name=None):
    """Labels (with occlusion), light cones, must-have counts and one-structure checks for the labelled sheet;
    writes <prefix>-structure.json and draws the sheet with structure_sheet.py (system Python)."""
    import subprocess
    hi = [0, 0, top_m]
    labels, cones = [], []
    for e in spec.get("elements", []):
        x, y, z = (float(e.get(k, 0)) for k in ("x", "y", "z"))
        w, d, h = (float(e.get(k, 0)) for k in ("w", "d", "h"))
        if e.get("label"):
            anchor = e.get("label_at_mm") or list((objects[e["id"]].matrix_world @ Vector((w/2*M, min(d,60)*M, h*.55*M))) / M)
            labels.append({"id": e["id"], "text": e["label"], "px": project_px(scene, cam, anchor),
                           "visible": label_visible(scene, cam, objects.get(e["id"]), anchor)})
        if e.get("type") == "light" and not is_strip(e) and e.get("cone", True):
            zb = max(0.0, z - float(e.get("cone_drop_mm", 2400)))
            r = float(e.get("cone_radius_mm", 450))
            cx, cy = x + w / 2, y + d / 2
            cones.append([project_px(scene, cam, p)[:2] for p in ((cx, cy, z), (cx - r, cy, zb), (cx + r, cy, zb))])
    counts = Counter()
    for e in spec.get("elements", []):
        tags = e.get("must_have") or []
        for t in ([tags] if isinstance(tags, str) else tags):
            counts[t] += int(e.get("count", 1))
    checklist = []
    for item in spec.get("checklist", []):
        need = item.get("qty", 1)
        got = counts.get(item["id"], 0)
        ok = got >= need if isinstance(need, (int, float)) else got > 0
        checklist.append({"id": item["id"], "item": item.get("item", ""), "need": need, "got": got, "ok": ok})
    over = max(0.0, hi[2] / M - float((spec.get("venue") or {}).get("max_height") or 1e9))
    meta = {"structure_id": raw, "prefix": prefix, "title": spec.get("title", raw), "idea": spec.get("idea", ""),
            "reference_image": (spec.get("reference_images") or [""])[0], "size": [scene.render.resolution_x, scene.render.resolution_y],
            "origin": spec.get("origin", "reference"), "style_image": spec.get("style_image", ""), "form_sources": spec.get("form_sources", []),
            "labels": labels, "cones": cones, "checklist": checklist, "max_height_mm": round(hi[2] / M),
            "height_ok": over == 0, "footprint_mm": spec.get("footprint"), "files": files, "unsupported": UNSUPPORTED,
            "structure_checks": checks}
    if sheet_name:
        meta["sheet_name"] = sheet_name
    meta_path = out_dir / f"{prefix}-structure.json"
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    sheet_script = Path(__file__).resolve().parents[1] / "structure-sketch" / "structure_sheet.py"
    try:  # labelled sheet is drawn by system Python (Pillow), not Blender's Python
        r = subprocess.run(["python", str(sheet_script), str(meta_path)], capture_output=True, text=True, timeout=120)
        meta["sheet"] = (r.stdout.strip().splitlines() or [""])[-1] if r.returncode == 0 else f"sheet failed: {r.stderr[-300:]}"
    except Exception as exc:  # noqa: BLE001
        meta["sheet"] = f"sheet skipped ({type(exc).__name__}): run structure_sheet.py on {meta_path}"
    return meta


def structure_main(a):
    """Workflow v3 pilot: one to-scale structure option -> clay render (mood image 1), clean line drawing (outline
    check), hand-drawn line drawing plus label/light-cone positions and must-have count for the labelled sketch sheet."""
    import subprocess
    spec_path = Path(a["spec"])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    hints = spec.get("render") or {}
    raw = str(spec.get("structure_id") or spec.get("concept_id") or "structure")
    prefix = "-".join("".join(ch if ch.isalnum() else " " for ch in raw).split())[:40] or "structure"
    out_dir = Path(a["out"]) / a["version"]
    if out_dir.exists() and any(out_dir.glob(f"{prefix}-*")):
        raise SystemExit(f"{out_dir} already has {prefix}-* files; use the next version or another structure_id")
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_scene("concept", a["width"] or 1600, a["samples"] or 48, "pale")
    booth = bpy.data.collections.new("BOOTH")
    scene.collection.children.link(booth)
    studio(spec, scene.collection, "pale")
    clay = material("clay", (0.78, 0.78, 0.77, 1), 0.6)
    dark = material("clay screen", (0.06, 0.07, 0.08, 1), 0.15)
    glow = material("clay glow", (1.0, 0.97, 0.9, 1), 0.4, 6.0)
    objects = {}
    for e in spec.get("elements", []):
        if e.get("type") in ("floor", "raised_floor") and float(e.get("z", 0)) == 0 and float(e.get("h", 0)) <= 150                 and not (e.get("shape") or {}).get("kind"):
            # sketch only: sink the floor slab just below 0 so parts standing at z=0 show their base edges
            e = dict(e, z=-float(e.get("h", 0)) - 2)
        obj = make_element(e, booth)
        objects[e["id"]] = obj
        desc = f"{e.get('finish_description', '')}".lower()
        m = dark if e.get("type") == "screen" else glow if (e.get("type") == "light" and is_strip(e)) or "backlit" in desc else clay
        if e.get("type") == "light" and not is_strip(e):
            m = material("clay fixture", (0.2, 0.2, 0.22, 1), 0.4)
        for _ in range(5):
            obj.data.materials.append(m)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    box_by_id = {i: world_bbox_mm(o, depsgraph) for i, o in objects.items()}
    boxes = list(box_by_id.values())
    lo = [min(b[0][i] for b in boxes) * M for i in range(3)]
    hi = [max(b[1][i] for b in boxes) * M for i in range(3)]
    checks = structure_checks(spec, box_by_id)
    aw, ah = (float(v) for v in str(hints.get("aspect", "4:3")).split(":"))
    scene.render.resolution_y = int(scene.render.resolution_x * ah / aw)
    cam = concept_cameras(lo, hi, hints.get("hero_side", "left"), aw / ah)["hero"]
    if hints.get("hero_camera_mm") and hints.get("hero_target_mm"):
        cam.location = Vector(hints["hero_camera_mm"]) * M
        look_at(cam, Vector(hints["hero_target_mm"]) * M)
        if hints.get("lens_mm"):
            cam.data.lens = float(hints["lens_mm"])
    else:  # frontal three-quarter into the open side, pulled back to leave room for handwritten labels
        target = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] * 0.4))
        sx = 1 if hints.get("hero_side") == "right" else -1
        dist = (cam.location - target).length * float(hints.get("sketch_pullback", 1.12))
        cam.location = target + Vector((float(hints.get("sketch_side", 0.16)) * sx, -1.0, float(hints.get("sketch_rise", 0.27)))).normalized() * dist
        look_at(cam, target)
    scene.camera = cam
    concept_lights(lo, hi, "pale", spec)
    files = {}
    scene.render.filepath = str(out_dir / f"{prefix}-clay.png")
    bpy.ops.render.render(write_still=True)
    files["clay"] = scene.render.filepath
    files["lines"] = render_sketch(scene, cam, out_dir / f"{prefix}-lines.png")
    if hasattr(scene.render, "use_freestyle"):
        ls = scene.view_layers[0].freestyle_settings.linesets[0].linestyle
        # default: solid, even, continuous marker lines like a designer's line sketch; "pencil" adds wobble
        ls.color = (0.05, 0.05, 0.05)
        ls.thickness = max(1.6, scene.render.resolution_x / 900)
        scene.render.line_thickness = ls.thickness
        try:
            ls.caps = "ROUND"
            ls.chaining = "PLAIN"
            ls.use_same_object = False
        except (AttributeError, TypeError):
            pass
        if hints.get("sketch_style") == "pencil":
            try:
                noise = ls.geometry_modifiers.new(name="hand", type="SPATIAL_NOISE")
                noise.amplitude, noise.scale, noise.octaves = 1.1, 70.0, 2
            except Exception as exc:  # noqa: BLE001
                UNSUPPORTED.append(f"pencil line style skipped ({type(exc).__name__})")
    scene.render.filepath = str(out_dir / f"{prefix}-hand.png")
    bpy.ops.render.render(write_still=True)
    files["hand"] = scene.render.filepath

    meta = sheet_meta(scene, cam, spec, objects, checks, hi[2], raw, prefix, out_dir, files)
    print(json.dumps({k: meta[k] for k in ("structure_id", "max_height_mm", "height_ok", "checklist", "structure_checks", "unsupported", "sheet")}))


def main():
    started = time.perf_counter()
    a = args()
    if a["draft"]:
        a["width"] = a["width"] or 960
        a["samples"] = a["samples"] or 24
    if a["mode"] == "massing":
        massing_main(a)
        return
    if a["mode"] == "structure":
        structure_main(a)
        return
    spec_path = Path(a["spec"])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    palette = spec.get("palette", {})
    hints = spec.get("render") or {}
    mode, ver = a["mode"], a["version"]
    stage = a["stage"] or hints.get("stage") or "dark"
    hero = a["hero"] or hints.get("hero_side") or "left"
    sub = {"model": "model", "render": "renders", "concept": ""}[mode]
    out_dir = (Path(a["out"]) / sub / ver) if sub else (Path(a["out"]) / ver)
    raw = str(spec.get("concept_id") or spec.get("approach") or "concept")
    prefix = "-".join("".join(ch if ch.isalnum() else " " for ch in raw).split())[:40] or "concept"
    if mode == "concept":
        if out_dir.exists() and any(out_dir.glob(f"{prefix}-*")):
            raise SystemExit(f"{out_dir} already has {prefix}-* files; use the next version")
    elif out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"{out_dir} already has files; use the next version")
    out_dir.mkdir(parents=True, exist_ok=True)

    ctx = assembly.prepare(spec, a, __file__)
    scene = setup_scene(mode, a["width"], a["samples"], stage)
    booth = ctx["booth"]
    if mode == "concept":
        studio(spec, scene.collection, stage)
    else:
        hall(spec, scene.collection)
    objects, placeholders = assembly.build(ctx, spec, a, make_element, style_materials, front_uv)
    UNSUPPORTED.extend(item for item in ctx["old"].get("unsupported", []) if item.split(":",1)[0] in ctx["stats"]["reused"])
    spec["elements"] = [ctx["nodes"][eid] for eid in ctx["order"] if eid not in ctx["assemblies"]]
    lights_before = set(bpy.data.objects.keys())

    depsgraph = bpy.context.evaluated_depsgraph_get()
    boxes = {eid: world_bbox_mm(o, depsgraph) for eid, o in objects.items()}
    lo_all = [min(b[0][i] for b in boxes.values()) for i in range(3)] if boxes else [0, 0, 0]
    hi_all = [max(b[1][i] for b in boxes.values()) for i in range(3)] if boxes else [1, 1, 1]

    glare = "n/a"
    if mode == "concept":
        lo_m, hi_m = [v * M for v in lo_all], [v * M for v in hi_all]
        if hints.get("aspect"):
            aw, ah = (float(v) for v in str(hints["aspect"]).split(":"))
            scene.render.resolution_y = int(scene.render.resolution_x * ah / aw)
        cams = concept_cameras(lo_m, hi_m, hero, scene.render.resolution_x / scene.render.resolution_y)
        if hints.get("hero_camera_mm") and hints.get("hero_target_mm"):  # Design's mood-matching viewpoint
            hc = cams["hero"]
            hc.location = Vector(hints["hero_camera_mm"]) * M
            look_at(hc, Vector(hints["hero_target_mm"]) * M)
            if hints.get("lens_mm"):
                hc.data.lens = float(hints["lens_mm"])
        concept_lights(lo_m, hi_m, stage, spec)
        if hints.get("hall_roof", True):
            hall_roof(spec, scene.collection, hi_all[2])
        washes = glow_washes(spec, 1.0 if stage == "dark" else 0.7)
        glare = add_glare(scene)
    else:
        cams = hall_cameras(spec)
        fw = float(spec["footprint"]["width"]) * M
        add_light("SUN_hall", "SUN", (0, 0, 10), 2.0, (math.radians(50), 0, math.radians(30)))
        key = add_light("KEY_aisle", "AREA", (-2.0, -3.0, 3.5), 400, size=3)
        look_at(key, (fw / 2, 1.0, 1.0))
        for e in spec.get("elements", []):
            if e.get("type") == "light" and not is_strip(e):
                add_light(f"SPOT_{e['id']}", "SPOT", ((float(e["x"]) + float(e.get("w", 0)) / 2) * M,
                          (float(e["y"]) + float(e.get("d", 0)) / 2) * M, (float(e.get("z", 0))) * M), 150)

    assembly.transformed_lights(lights_before, objects, ctx)
    before_extra = set(bpy.data.objects.keys())
    if a["extra"]:
        code = Path(a["extra"]).read_text(encoding="utf-8")
        exec(compile(code, a["extra"], "exec"), {"bpy": bpy, "scene": scene, "spec": spec, "objects": objects, "M": M})
    # Always read evaluated geometry AFTER custom modifiers/transforms and dependency updates.
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    boxes = {eid: world_bbox_mm(o, depsgraph) for eid, o in objects.items()}
    extra_boxes = {o.name: world_bbox_mm(o, depsgraph) for o in bpy.data.objects
                   if o.name not in before_extra and o.type == "MESH" and not o.get("spec_cutter")
                   and o not in objects.values() and not o.hide_render}
    all_boxes = list(boxes.values()) + list(extra_boxes.values())
    lo_all = [min(b[0][i] for b in all_boxes) for i in range(3)] if all_boxes else [0, 0, 0]
    hi_all = [max(b[1][i] for b in all_boxes) for i in range(3)] if all_boxes else [1, 1, 1]
    geometry_done = time.perf_counter()

    rows, mismatches = [], 0
    for e in spec.get("elements", []):
        lo, hi = boxes[e["id"]]
        want = assembly.expected(e, ctx["matrices"][e["id"]])
        # Rotated shaped objects need not touch every transformed cuboid corner.
        # Verify containment unless Design supplies an exact expected world bbox.
        shaped = e.get("kit") or (e.get("shape") or {}).get("kind", "box") != "box" or e.get("cutouts")
        rotated = any(abs(ctx["matrices"][e["id"]][i][j]) > 1e-8 for i in range(3) for j in range(3) if i != j)
        envelope = bool(shaped and rotated and not e.get("expected_bbox_mm"))
        ok = (all(lo[i] >= want[0][i]-TOL_MM and hi[i] <= want[1][i]+TOL_MM for i in range(3)) if envelope
              else all(abs(p-q) <= TOL_MM for p,q in zip(lo+hi,want[0]+want[1])))
        mismatches += 0 if ok else 1
        rows.append({"id": e["id"], "type": e.get("type"), "shape": (e.get("shape") or {}).get("kind", "box"),
                     "bbox_mm": [round(v) for v in lo + hi], "dimensions_mm": [round(hi[i]-lo[i],3) for i in range(3)],
                     "expected_bbox_mm": [round(v,3) for v in want[0]+want[1]], "check": "within transformed envelope" if envelope else "exact extents",
                     "geometry_build_token": objects[e["id"]].get("geometry_build_token"),
                     "mesh": objects[e["id"]].data.name, "evaluated_mesh_hash":assembly.evaluated_digest(objects[e["id"]],depsgraph),
                     "material_rgba":[list(slot.material.diffuse_color) if slot.material else None for slot in objects[e["id"]].material_slots], "match": ok})
    fw, fd = float(spec["footprint"]["width"]), float(spec["footprint"]["depth"])
    max_h = float((spec.get("venue") or {}).get("max_height") or 0)
    footprint_ok = lo_all[0] >= -TOL_MM and lo_all[1] >= -TOL_MM and hi_all[0] <= fw + TOL_MM and hi_all[1] <= fd + TOL_MM
    height_ok = (hi_all[2] <= max_h + TOL_MM) if max_h else None

    stem = spec_path.parent.parent.parent.name.replace(" ", "-") if spec_path.parent.name == "02 Plan" else "booth"
    files = []
    if a["scene-only"]:
        shots = []
        scene.camera = cams["hero"]
    elif mode == "concept":
        shots = [(f"{prefix}-{name}.png", cam) for name, cam in cams.items() if not a["draft"] or name == "hero"]
    elif mode == "render":
        shots = [(f"{name}.png", cam) for name, cam in cams.items()]
    else:
        shots = []
    roof = [o for o in scene.objects if o.name.startswith("STAGE_hall_")]
    roof_z = max((o.matrix_world @ Vector(c)).z for o in roof for c in o.bound_box) if roof else 0
    for fname, cam in shots:
        scene.camera = cam
        for o in roof:  # the hall void is seen only from below, as in the mood; never from above or in plan
            o.hide_render = cam.data.type == "ORTHO" or cam.location.z >= roof_z - 0.2
        scene.render.filepath = str(out_dir / fname)
        bpy.ops.render.render(write_still=True)
        files.append(scene.render.filepath)
    compare, inv_rows, inv_problems = None, [], []
    if mode == "concept":
        inv_rows, inv_problems = inventory_check(spec, objects)
        mood = a.get("mood") if isinstance(a.get("mood"), str) else (spec.get("mood_image") or "")
        if mood and Path(mood).exists() and not a["draft"] and not a["scene-only"]:
            try:
                compare = compose_compare(mood, out_dir / f"{prefix}-hero.png", out_dir / f"{prefix}-compare.png")
                files.append(compare)
            except Exception as exc:  # noqa: BLE001
                UNSUPPORTED.append(f"compare image skipped ({type(exc).__name__}: {exc})")
        elif mood and not a["draft"] and not a["scene-only"]:
            UNSUPPORTED.append(f"compare image skipped: mood image not found {mood}")
    blend = out_dir / (f"{prefix}-concept-{ver}.blend" if mode == "concept" else f"{stem}-{mode}-{ver}.blend")
    assembly.purge_unused()
    assembly.save_cache(ctx, scene, a, UNSUPPORTED)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    files.append(str(blend))
    if mode in ("model", "concept") and not a["draft"] and not a["scene-only"]:
        glb = out_dir / (f"{prefix}-concept-{ver}.glb" if mode == "concept" else f"{stem}-model-{ver}.glb")
        for o in scene.objects:
            o.select_set(o.type == "MESH" and not o.get("spec_cutter") and o.name.split("_")[0] not in ("STAGE", "HALL", "SCALE"))
        bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_apply=True, use_selection=True)
        files.append(str(glb))
    sketch = sketch_compare = None
    match, sheet_info = None, {}
    if mode == "concept" and "hero" in cams and not a["draft"] and not a["scene-only"]:  # after saving, so the .blend keeps the shaded look
        try:
            sketch = render_sketch(scene, cams["hero"], out_dir / f"{prefix}-sketch.png")
            files.append(sketch)
            # labelled explanation sheet (labels, light cones, must-haves, one-structure checks)
            sm = sheet_meta(scene, cams["hero"], spec, objects, structure_checks(spec, boxes), hi_all[2] * M, raw, prefix, out_dir,
                            {"hand": sketch}, sheet_name=f"{prefix}-sketch-sheet.png")
            sheet_info = {"sheet": sm.get("sheet"), "checklist": sm.get("checklist"), "structure_checks": sm.get("structure_checks")}
            if mood and Path(mood).exists():  # automatic match score: concept outline vs the chosen mood
                import subprocess
                ov_script = Path(__file__).resolve().parents[1] / "structure-sketch" / "structure_overlap.py"
                r = subprocess.run(["python", str(ov_script), sketch, str(mood), "--out", str(out_dir / f"{prefix}-match-overlay.png")],
                                   capture_output=True, text=True, timeout=120)
                if r.returncode == 0:
                    match = json.loads(r.stdout.strip().splitlines()[-1])
                    files.append(match.get("overlay"))
                else:
                    UNSUPPORTED.append(f"match score failed: {r.stderr[-200:]}")
            ann = spec.get("mood_annotated") or ""
            if not ann and mood:
                cand = Path(mood).with_name("mood-annotated.png")
                ann = str(cand) if cand.exists() else ""
            left = ann if ann and Path(ann).exists() else (mood if mood and Path(mood).exists() else "")
            if left:
                sketch_compare = compose_compare(left, sketch, out_dir / f"{prefix}-sketch-compare.png")
                files.append(sketch_compare)
        except Exception as exc:  # noqa: BLE001
            UNSUPPORTED.append(f"sketch view skipped ({type(exc).__name__}: {exc})")

    assembly.purge_unused()
    timings = {"build_and_setup_seconds": round(geometry_done-started,4),
               "outputs_seconds": round(time.perf_counter()-geometry_done,4),
               "total_seconds": round(time.perf_counter()-started,4)}
    unresolved = [{"id":e["id"], **item} for e in ctx["nodes"].values() for item in e.get("hidden_geometry", [])
                  if item.get("status") == "unresolved" and item.get("consequential", False)]
    report = {"incremental":ctx["stats"], "timings":timings, "draft":bool(a["draft"]),
              "scene_only":bool(a["scene-only"]), "gate_ready":not bool(a["draft"] or a["scene-only"]) and not unresolved and not spec.get("pilot_scope"), "assemblies":assembly.assembly_report(ctx, boxes),
              "unresolved_consequential":unresolved, "pilot_scope":spec.get("pilot_scope"),
              "extra_mesh_bounds":extra_boxes,
              "hidden_geometry": [{"id":e["id"], "items":e.get("hidden_geometry",[])} for e in ctx["nodes"].values() if e.get("hidden_geometry")],
              "cameras":{name:{"matrix":[list(row) for row in cam.matrix_world], "lens":cam.data.lens} for name,cam in cams.items()},
              "scene_counts":{"objects":len(bpy.data.objects), "meshes":len(bpy.data.meshes),
                              "cameras":len(bpy.data.cameras), "lights":len(bpy.data.lights), "materials":len(bpy.data.materials), "node_groups":len(bpy.data.node_groups)},
              "spec": str(spec_path), "spec_version": spec.get("version"), "mode": mode, "version": ver,
              "engine": scene.render.engine, "resolution": [scene.render.resolution_x, scene.render.resolution_y],
              "stage": stage if mode == "concept" else "hall", "hero_side": hero if mode == "concept" else None, "glare": glare,
              "elements": len(rows), "bbox_mismatches": mismatches, "placeholders": placeholders,
              "max_height_mm": round(hi_all[2]), "venue_max_height_mm": max_h or None, "height_ok": height_ok,
              "extent_mm": [round(v) for v in lo_all + hi_all], "footprint_ok": footprint_ok,
              "counts_by_type": dict(Counter(e.get("type", "") for e in spec.get("elements", []))),
              "unsupported": UNSUPPORTED, "files": files, "rows": rows, "blender": bpy.app.version_string,
              "mood_inventory": inv_rows, "inventory_problems": inv_problems, "compare": compare,
              "sketch": sketch, "sketch_compare": sketch_compare, "match": match, "sheet": sheet_info}
    (out_dir / (f"{prefix}-report.json" if mode == "concept" else "report.json")).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if a["scene-only"]:
        print(json.dumps({"scene_only": True, "blend": str(blend), "footprint_ok": footprint_ok,
                          "height_ok": height_ok, "elements": len(rows), "bbox_mismatches": mismatches}))
        return
    label = {"model": "Model build - geometry check", "render": "Render - awaiting Nina's visual review",
             "concept": "Concept render - awaiting Nina's G3 visual review (to scale; not construction approval)"}[mode]
    if a["draft"]:
        label = "Draft hero only - not a full G3 gate package; awaiting Nina visual review"
    lines = [f"# {label}", "", f"Spec: {spec_path.name} {spec.get('version', '')}; Blender {bpy.app.version_string}; "
             f"engine {scene.render.engine}; {scene.render.resolution_x}x{scene.render.resolution_y}; stage {report['stage']}; glare {glare}",
             f"Elements: {len(rows)}; bbox mismatches: {mismatches}; placeholders: {', '.join(placeholders) or 'none'}",
             f"Max height: {report['max_height_mm']} mm (venue {max_h or 'n/a'}; ok: {height_ok}); extent {report['extent_mm']}; inside footprint: {footprint_ok}",
             "Counts by type: " + ", ".join(f"{k} {v}" for k, v in sorted(report["counts_by_type"].items())),
             "Unsupported: " + ("; ".join(UNSUPPORTED) or "none")]
    lines += ["Incremental: " + json.dumps(ctx["stats"]), "Timings: " + json.dumps(timings)]
    if mode == "concept":
        counts = Counter(r["status"] for r in inv_rows)
        lines += [f"Compare image: {compare or 'none (no mood_image)'}",
                  f"Sketch view: {sketch or 'none'}; sketch compare (annotated mood left): {sketch_compare or 'none'}",
                  "Mood match (outline): " + (f"kept {match['kept']} - {match['verdict']}; overlay {match['overlay']}" if match else "none (no mood_image)"),
                  "Labelled sheet: " + str(sheet_info.get("sheet") or "none") + "; one structure: " + json.dumps((sheet_info.get("structure_checks") or {}).get("floating", [])),
                  f"Mood inventory: {len(inv_rows)} parts - " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "MISSING: no mood_inventory in spec"),
                  "Inventory problems: " + ("; ".join(inv_problems) or "none")]
        lines += [f"- DROPPED {r['id']} {r['part']}: {r['reason']}" for r in inv_rows if r["status"] == "dropped"]
        lines += [f"- REPLACED {r['id']} {r['part']}: {r['reason']}" for r in inv_rows if r["status"] == "replaced"]
    lines += ["",
             "| id | type | shape | bbox mm (x0 y0 z0 x1 y1 z1) | match |", "|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['type']} | {r['shape']} | {' '.join(map(str, r['bbox_mm']))} | "
              f"{'ok' if r['match'] else ('n/a' if r['match'] is None else 'MISMATCH')} |" for r in rows]
    lines += ["", "Files:"] + [f"- {f}" for f in files]
    (out_dir / (f"{prefix}-report.md" if mode == "concept" else "report.md")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("mode", "engine", "glare", "elements", "bbox_mismatches", "max_height_mm",
                                             "height_ok", "footprint_ok", "unsupported", "inventory_problems", "compare",
                                             "sketch_compare", "match", "files")}))


if __name__ == "__main__":
    main()
