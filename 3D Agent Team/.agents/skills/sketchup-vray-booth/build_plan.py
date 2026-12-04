"""Headless SketchUp layout plan (SketchUp Drafter helper, Nina 2026-11-30).

Draws the proposed booth layout as an editable SketchUp plan plus a plan picture, from one layout spec.
SketchUp need not be open.

Draw:      python -I build_plan.py --layout "<project>/Booth/02 Plan/layouts/vNN/layout.json"
Read back: python -I build_plan.py --readback "<edited>.skp" --layout "<...>/vNN/layout.json" --version vMM
           (writes <...>/vMM/layout.json with the moves/rotations/resizes Nina made in SketchUp, then draw vMM)

Outputs next to layout.json (never overwritten): <project>-layout-vNN.skp, <project>-layout-vNN.png,
layout-report.json, layout-report.md.

Layout spec = booth-spec format (mm, origin front-left floor corner, x along the front, y into the booth) with
status "layout": footprint (width, depth, open_sides), optional venue.max_height, optional walls
{height, thickness} (black walls on the closed sides unless the layout has its own wall elements),
requirements [{id, item, qty}] and elements [{id, type, label, x, y, w, d, h?, rot?, shape?, kit?,
requirement: "R1" | ["R1","R2"], on_wall: true for posters/hangers/holders}]. Elements without h are drawn
flat. Plan outlines: kit meeting_round_N = round table + N chairs, table_round/stool/plant_pot = circle,
shape cylinder = circle, shape profile (plan) = polygon, anything else = its rotated rectangle.
Optional dims [{from: [x,y], to: [x,y], offset: mm, label?}] and plan_units "cm" (default) or "mm".
"""
import copy
import ctypes as C
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, [sys.argv[0]]
import build_skp as B  # noqa: E402  (shared C API binding, matrices and mesh builder)
sys.argv = _argv

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

api, Ref, P3, V3, ok = B.api, B.Ref, B.P3, B.V3, B.ok
MM = B.MM_PER_IN
TEMPLATE = r"C:\Program Files\SketchUp\SketchUp 2026\SketchUp\resources\en-US\Templates\Temp01b - Simple.skp"
FLOOR_RGB, WALL_RGB, ITEM_RGB = (91, 146, 216), (12, 12, 12), (255, 255, 255)
FLOOR_T = 20.0
TOL = 2.0
api.SUFontFromEntity.restype = Ref


# ---------------------------------------------------------------- plan geometry (world mm, 2D)
def circle(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def outlines(e, m):
    """Plan outlines [(kind, points)] of one element in world mm; kind 'main' or 'part'."""
    w, d = float(e.get("w", 0)), float(e.get("d", 0))
    shape = e.get("shape") or {}
    kit = e.get("kit", "")

    def tr(pts):
        return [B.apply(m, (x, y, 0))[:2] for x, y in pts]
    if kit.startswith("meeting_round_"):
        n = int(kit.rsplit("_", 1)[-1])
        r = float(e.get("table_radius", 400))
        out = [("main", tr(circle(w / 2, d / 2, r)))]
        ring = r + 330
        for k in range(n):
            a = math.radians(-90 + k * 360 / n)
            out.append(("part", tr(circle(w / 2 + ring * math.cos(a), d / 2 + ring * math.sin(a), 225, 32))))
        return out
    if kit in ("table_round", "bar_table", "stool", "plant_pot") or (shape.get("kind") == "cylinder" and shape.get("axis", "z") == "z"):
        r = float(shape.get("radius", min(w, d) / 2))
        return [("main", tr(circle(w / 2, d / 2, r)))]
    if shape.get("kind") == "profile" and shape.get("plane") == "plan" and shape.get("points"):
        return [("main", tr([tuple(map(float, p)) for p in shape["points"]]))]
    return [("main", tr([(0, 0), (w, 0), (w, d), (0, d)]))]


def convex_hull(pts):
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def overlap(a, b, gap=1.0):
    """Separating-axis test on convex hulls; True when they overlap by more than gap mm."""
    for poly in (a, b):
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            ln = math.hypot(nx, ny) or 1.0
            nx, ny = nx / ln, ny / ln
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) + gap or max(pb) <= min(pa) + gap:
                return False
    return True


def auto_walls(lay):
    """Black walls inside the footprint on every closed side (unless the layout has wall elements)."""
    if any(e.get("type") == "wall" for e in lay.get("elements", [])):
        return []
    fw, fd = float(lay["footprint"]["width"]), float(lay["footprint"]["depth"])
    wl = lay.get("walls") or {}
    t = float(wl.get("thickness", 100))
    h = float(wl.get("height", (lay.get("venue") or {}).get("max_height") or 2500))
    open_s = set(lay["footprint"].get("open_sides", ["front"]))
    walls = []
    if "back" not in open_s:
        walls.append({"id": "WALL-BACK", "type": "wall", "x": 0, "y": fd - t, "w": fw, "d": t, "h": h})
    if "left" not in open_s:
        walls.append({"id": "WALL-LEFT", "type": "wall", "x": 0, "y": 0, "w": t, "d": fd, "h": h})
    if "right" not in open_s:
        walls.append({"id": "WALL-RIGHT", "type": "wall", "x": fw - t, "y": 0, "w": t, "d": fd, "h": h})
    if "front" not in open_s:
        walls.append({"id": "WALL-FRONT", "type": "wall", "x": 0, "y": 0, "w": fw, "d": t, "h": h})
    return walls


# ---------------------------------------------------------------- checks
def check(lay, world):
    fw, fd = float(lay["footprint"]["width"]), float(lay["footprint"]["depth"])
    outside, overlaps, hulls = [], [], {}
    for e in lay.get("elements", []):
        pts = [p for _, poly in outlines(e, world[e["id"]]) for p in poly]
        if not pts:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if min(xs) < -TOL or min(ys) < -TOL or max(xs) > fw + TOL or max(ys) > fd + TOL:
            outside.append({"id": e["id"], "plan_bbox_mm": [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]})
        if not e.get("on_wall") and float(e.get("z", 0) or 0) < 50:
            hulls[e["id"]] = convex_hull(pts)
    ids = list(hulls)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if overlap(hulls[ids[i]], hulls[ids[j]]):
                overlaps.append([ids[i], ids[j]])
    have = set()
    for e in lay.get("elements", []):
        r = e.get("requirement")
        have.update(r if isinstance(r, list) else ([r] if r else []))
    missing = [r for r in lay.get("requirements", []) if r.get("id") not in have]
    h_cap = float((lay.get("venue") or {}).get("max_height") or 0)
    too_tall = [e["id"] for e in lay.get("elements", []) if h_cap and float(e.get("z", 0) or 0) + float(e.get("h", 0) or 0) > h_cap + TOL]
    return {"outside_footprint": outside, "overlaps": overlaps, "requirements_missing": missing, "over_height_cap": too_tall,
            "ok": not (outside or overlaps or missing or too_tall)}


# ---------------------------------------------------------------- picture (Nina's plan style)
def font(size, bold=False, text=""):
    cjk = any(ord(ch) > 0x2E80 for ch in text)
    names = (["msyhbd.ttc", "msyh.ttc"] if cjk else ["arialbd.ttf", "arial.ttf"]) if bold else (["msyh.ttc"] if cjk else ["arial.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{n}", size)
        except OSError:
            pass
    return ImageFont.load_default()


def draw_png(lay, world, walls, path, units):
    fw, fd = float(lay["footprint"]["width"]), float(lay["footprint"]["depth"])
    s = 1400.0 / max(fw, fd * 1.25)
    mx, my = 120, 120
    W, H = int(fw * s + 2 * mx), int(fd * s + 2 * my + 40)
    im = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(im)

    def px(p):
        return (mx + p[0] * s, my + (fd - p[1]) * s)          # y into the booth = up on the sheet
    div = 10.0 if units == "cm" else 1.0
    dr.rectangle([px((0, fd)), px((fw, 0))], fill=FLOOR_RGB)
    for wl in walls:
        x, y, w, d = (float(wl[k]) for k in ("x", "y", "w", "d"))
        dr.rectangle([px((x, y + d)), px((x + w, y))], fill=WALL_RGB)
    elems = sorted(lay.get("elements", []), key=lambda e: (0 if e.get("type") == "wall" else 1, float(e.get("z", 0) or 0)))
    for e in elems:
        fill = WALL_RGB if e.get("type") == "wall" else ITEM_RGB
        for kind, poly in outlines(e, world[e["id"]]):
            dr.polygon([px(p) for p in poly], fill=fill, outline=(0, 0, 0), width=2)
    for e in elems:                                           # labels on top of all shapes
        label = e.get("label") or e["id"]
        if e.get("type") == "wall" and not e.get("label"):
            continue
        main = [p for k, poly in outlines(e, world[e["id"]]) if k == "main" for p in poly]
        xs, ys = [px(p)[0] for p in main], [px(p)[1] for p in main]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        tall = bh > bw * 1.6
        small = min(bw, bh) < 34
        if small:                                             # tiny item: label beside it, like the example
            f = font(17, False, label)
            box = dr.multiline_textbbox((0, 0), label, font=f, align="left")
            tw, th = box[2] - box[0], box[3] - box[1]
            fx0, fy0, fx1, fy1 = mx, my, mx + fw * s, my + fd * s
            if max(xs) + 8 + tw <= fx1:
                pos, anchor = (max(xs) + 8, cy), "lm"
            elif min(xs) - 8 - tw >= fx0:
                pos, anchor = (min(xs) - 8, cy), "rm"
            else:
                pos, anchor = (cx, max(ys) + 6 + th / 2), "mm"
            dr.multiline_text(pos, label, font=f, fill="black", anchor=anchor, align="left")
            continue
        avail_w, avail_h = (bh, bw) if tall else (bw, bh)     # a tall strip reads its label rotated
        size = 26
        while size > 11:
            f = font(size, False, label)
            box = dr.multiline_textbbox((0, 0), label, font=f, align="center")
            if box[2] - box[0] <= max(avail_w - 10, 30) and box[3] - box[1] <= max(avail_h - 8, 12):
                break
            size -= 1
        if tall:
            box = dr.multiline_textbbox((0, 0), label, font=f, align="center")
            tw, th = box[2] - box[0] + 4, box[3] - box[1] + 4
            tile = Image.new("RGBA", (int(tw), int(th)), (255, 255, 255, 0))
            ImageDraw.Draw(tile).multiline_text((2, 2 - box[1]), label, font=f, fill="black", align="center")
            tile = tile.rotate(90, expand=True)
            im.paste(tile, (int(cx - tile.width / 2), int(cy - tile.height / 2)), tile)
        else:
            dr.multiline_text((cx, cy), label, font=f, fill="black", anchor="mm", align="center")

    def dim(a, b, off, text):
        (x1, y1), (x2, y2) = px(a), px(b)
        horiz = abs(y2 - y1) < abs(x2 - x1)
        if horiz:
            y = y1 - off
            dr.line([(x1, y), (x2, y)], fill="black", width=2)
            for x in (x1, x2):
                dr.line([(x, y - 10), (x, y + 10)], fill="black", width=2)
                dr.line([(x, y1), (x, y)], fill=(120, 120, 120), width=1)
            dr.text(((x1 + x2) / 2, y - 6), text, font=font(24, False, text), fill="black", anchor="mb")
        else:
            x = x1 - off
            dr.line([(x, y1), (x, y2)], fill="black", width=2)
            for y in (y1, y2):
                dr.line([(x - 10, y), (x + 10, y)], fill="black", width=2)
                dr.line([(x1, y), (x, y)], fill=(120, 120, 120), width=1)
            t = Image.new("RGBA", (200, 40), (255, 255, 255, 0))
            ImageDraw.Draw(t).text((100, 20), text, font=font(24, False, text), fill="black", anchor="mm")
            t = t.rotate(90, expand=True)
            im.paste(t, (int(x - 34), int((y1 + y2) / 2 - 100)), t)
    fmt = (lambda v: f"{v / div:g}")
    dim((0, fd), (fw, fd), 40, fmt(fw))
    dim((0, fd), (0, 0), 40, fmt(fd))
    dim((fw, fd), (fw, 0), -40 - 0, fmt(fd))
    for dd in lay.get("dims", []):
        a, b = dd["from"], dd["to"]
        dim(tuple(a), tuple(b), float(dd.get("offset", 300)) * s, dd.get("label") or fmt(math.dist(a, b)))
    title = f"{lay.get('project', '')}  layout {lay.get('version', '')}  ({units})  open: {', '.join(lay['footprint'].get('open_sides', []))}"
    dr.text((mx, H - 30), title, font=font(20, False, title), fill=(60, 60, 60))
    im.save(path)


# ---------------------------------------------------------------- SketchUp plan model
class PlanWriter(B.Writer):
    """Starts from SketchUp's metric template so text has a font (a blank C API model cannot save text)."""

    def __init__(self):
        api.SUInitialize()
        self.model = Ref()
        ok(api.SUModelCreateFromFile(C.byref(self.model), TEMPLATE.encode()), "open template")
        self.root = Ref()
        ok(api.SUModelGetEntities(self.model, C.byref(self.root)), "SUModelGetEntities")
        api.SUEntitiesClear(self.root)
        self.layers = {}
        self.units_mm()
        n = C.c_size_t()
        api.SUModelGetNumFonts(self.model, C.byref(n))
        self.fonts = (Ref * max(n.value, 1))()
        got = C.c_size_t()
        api.SUModelGetFonts(self.model, n.value, self.fonts, C.byref(got))
        self.has_font = got.value > 0

    def text(self, s, p_mm):
        if not self.has_font:
            return False
        t = Ref()
        ok(api.SUTextCreate(C.byref(t)), "SUTextCreate")
        ok(api.SUTextSetString(t, s.encode("utf-8")), "SUTextSetString")
        ok(api.SUEntitiesAddTexts(self.root, 1, (Ref * 1)(t)), "SUEntitiesAddTexts")
        # A label without a leader is screen text (pinned to the screen). A pushpin label with a near-zero leader
        # and no arrow stays on its point in the plan; the point only sticks once the text belongs to the model.
        ok(api.SUTextSetLeaderType(t, 2), "SUTextSetLeaderType")
        ok(api.SUTextSetPoint(t, C.byref(P3(*(v / MM for v in p_mm))), None), "SUTextSetPoint")
        api.SUTextSetLeaderVector(t, C.byref(V3(0, 0, 0.01)))
        api.SUTextSetArrowType(t, 0)
        ok(api.SUTextSetFont(t, self.fonts[0]), "SUTextSetFont")
        return True

    def dimension(self, a_mm, b_mm, off_mm):
        d = Ref()
        a, b = P3(*(v / MM for v in a_mm)), P3(*(v / MM for v in b_mm))
        if api.SUDimensionLinearCreate(C.byref(d), C.byref(a), Ref(None), C.byref(b), Ref(None), C.c_double(off_mm / MM)) != 0:
            return False
        api.SUDimensionLinearSetNormal(d, C.byref(V3(0, 0, 1)))
        return api.SUEntitiesAddDimensions(self.root, 1, (Ref * 1)(d)) == 0


def draw_skp(lay, nodes, order, local, world, walls, path):
    w = PlanWriter()
    fw, fd = float(lay["footprint"]["width"]), float(lay["footprint"]["depth"])
    try:
        floor_m = w.material("plan floor", FLOOR_RGB, {"roughness": 0.9, "metallic": 0, "coat": 0, "emit": 0, "pattern": ""})
        wall_m = w.material("plan wall", WALL_RGB, {"roughness": 0.6, "metallic": 0, "coat": 0, "emit": 0, "pattern": ""})
        item_m = w.material("plan item", ITEM_RGB, {"roughness": 0.6, "metallic": 0, "coat": 0, "emit": 0, "pattern": ""})
        g, ents = w.group(w.root, "PLAN-FLOOR", B.mat_t(0, 0, -FLOOR_T), "BOOTH-FLOOR", {"kind": "plan floor"})
        m = B.Mesh()
        B.box_mesh(m, fw, fd, FLOOR_T)
        w.fill(ents, *B.clean(m), [floor_m])
        for wl in walls:
            g, ents = w.group(w.root, wl["id"], B.local_matrix(wl), "BOOTH-WALL", {"id": wl["id"], "type": "wall", "auto": True})
            w.fill(ents, *B.clean(B.make_mesh(wl)), [wall_m])
        groups, labels = {}, 0
        for eid in order:
            e = nodes[eid]
            parent = groups[e["parent_id"]][1] if e.get("parent_id") else w.root
            attrs = {k: e[k] for k in ("id", "type", "label", "requirement", "kit", "on_wall") if e.get(k) not in (None, "", [])}
            attrs["size_mm"] = [e.get("w"), e.get("d"), e.get("h")]
            g, ents = w.group(parent, eid, local[eid], B.TAGS.get(e.get("type", ""), "BOOTH-OTHER"), attrs)
            groups[eid] = (g, ents)
            ee = dict(e)
            if not ee.get("h"):
                ee["h"] = 10.0                                   # flat plan item
            verts, faces = B.clean(B.make_mesh(ee))
            if faces:
                w.fill(ents, verts, faces, [wall_m if e.get("type") == "wall" else item_m])
            main = [p for k, poly in outlines(e, world[eid]) if k == "main" for p in poly]
            if main:
                cx = (max(p[0] for p in main) + min(p[0] for p in main)) / 2
                cy = (max(p[1] for p in main) + min(p[1] for p in main)) / 2
                top = float(e.get("z", 0) or 0) + float(ee["h"]) + 5
                labels += w.text(e.get("label") or eid, (cx, cy, top))
        dims = w.dimension((0, fd, 0), (fw, fd, 0), 400) + w.dimension((0, 0, 0), (0, fd, 0), 400)
        top = max(fw, fd) * 1.3
        w.scenes({"Plan": ([fw / 2, fd / 2, 20000], [fw / 2, fd / 2, 0], top, False, 4 / 3),
                  "3D": ([fw * -0.6, -fd * 1.6, max(fw, fd) * 0.9], [fw / 2, fd / 2, 600], 30.0, True, 4 / 3)})
        w.save(path)
    finally:
        w.close()
    return labels, dims


# ---------------------------------------------------------------- read back Nina's edits
def readback(skp, lay_path, version):
    lay = json.loads(Path(lay_path).read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in lay["elements"]}
    api.SUInitialize()
    m = Ref()
    ok(api.SUModelCreateFromFile(C.byref(m), str(skp).encode("utf-8")), "open edited model")
    root = Ref()
    api.SUModelGetEntities(m, C.byref(root))
    n = C.c_size_t()
    api.SUEntitiesGetNumGroups(root, C.byref(n))
    gs = (Ref * max(n.value, 1))()
    got = C.c_size_t()
    api.SUEntitiesGetGroups(root, n.value, gs, C.byref(got))
    seen, changes = set(), []
    new = copy.deepcopy(lay)
    new_by = {e["id"]: e for e in new["elements"]}
    for k in range(got.value):
        name = B.su_string_get(api.SUGroupGetName, gs[k])
        if name not in by_id:
            continue
        seen.add(name)
        e = by_id[name]
        if e.get("parent_id") or e.get("tilt"):
            continue
        x = B.Xf()
        api.SUGroupGetTransform(gs[k], C.byref(x))
        mm = B.from_su_xf(x)
        sx = math.hypot(mm[0][0], mm[1][0])
        sy = math.hypot(mm[0][1], mm[1][1])
        rot = math.degrees(math.atan2(mm[1][0], mm[0][0]))
        ne = new_by[name]
        upd = {"x": round(mm[0][3], 1), "y": round(mm[1][3], 1), "rot": round(rot, 2),
               "w": round(float(e.get("w", 0)) * sx, 1), "d": round(float(e.get("d", 0)) * sy, 1)}
        diff = {}
        for key, val in upd.items():
            old = float(e.get(key, 0) or 0)
            if abs(val - old) > (0.05 if key == "rot" else 1.0):
                diff[key] = [old, val]
                ne[key] = val if key != "rot" or abs(val) > 0.05 else 0
        if diff:
            changes.append({"id": name, "changed": diff})
    api.SUModelRelease(C.byref(m))
    api.SUTerminate()
    deleted = [i for i in by_id if i not in seen]
    new["version"] = version
    new["source_layout"] = str(Path(lay_path).resolve())
    new["changes_from_" + lay.get("version", "prev")] = {"edited_in_sketchup": str(skp), "moved_resized": changes,
                                                       "deleted_in_sketchup": deleted}
    out = Path(lay_path).parent.parent / version / "layout.json"
    if out.exists():
        raise SystemExit(f"{out} already exists; choose a new --version")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(new, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"written": str(out), "moved_resized": changes, "deleted_in_sketchup": deleted}, indent=1, ensure_ascii=False))
    print("Deleted items stay in the new layout.json; the Drafter removes them only after confirming with Nina.")


# ---------------------------------------------------------------- main
def main():
    args, key = {}, None
    for t in sys.argv[1:]:
        if t.startswith("--"):
            key = t[2:]
            args[key] = True
        elif key:
            args[key] = t
            key = None
    if not args.get("layout"):
        raise SystemExit(__doc__)
    if args.get("readback"):
        if not args.get("version"):
            raise SystemExit("--readback needs --version vMM for the new layout")
        readback(Path(args["readback"]), Path(args["layout"]), args["version"])
        return
    t0 = time.perf_counter()
    lay_path = Path(args["layout"]).resolve()
    lay = json.loads(lay_path.read_text(encoding="utf-8"))
    version = lay.get("version") or lay_path.parent.name
    project = lay_path.parents[4].name if lay_path.parents[2].name == "02 Plan" else lay.get("project", "booth")
    stem = f"{project.replace(' ', '-')}-layout-{version}"
    out = lay_path.parent
    files = [out / f"{stem}.skp", out / f"{stem}.png", out / "layout-report.json", out / "layout-report.md"]
    for f in files:
        if f.exists():
            raise SystemExit(f"{f} already exists; write the next layout version (files are never overwritten)")
    walls = auto_walls(lay)
    spec = {"elements": lay.get("elements", []), "assemblies": lay.get("assemblies", [])}
    nodes, order, local, world, _ = B.resolve(spec)
    units = lay.get("plan_units", "cm")
    result = check(lay, world)
    draw_png(lay, world, walls, files[1], units)
    labels, dims = draw_skp(lay, nodes, order, local, world, walls, files[0])
    report = {"layout": str(lay_path), "version": version, "skp": str(files[0]), "png": str(files[1]),
              "elements": len(lay.get("elements", [])), "auto_walls": [w["id"] for w in walls],
              "labels_in_skp": labels, "dimensions_in_skp": dims, "checks": result, "unsupported": B.UNSUPPORTED,
              "seconds": round(time.perf_counter() - t0, 2)}
    files[2].write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    c = result
    md = [f"# Layout {version}", "", f"- Plan picture: `{files[1].name}`", f"- SketchUp plan: `{files[0].name}` (scenes Plan, 3D)",
          f"- Elements: {report['elements']}; walls drawn on closed sides: {', '.join(report['auto_walls']) or 'from layout'}",
          f"- Inside footprint: {'OK' if not c['outside_footprint'] else c['outside_footprint']}",
          f"- Overlaps: {'none' if not c['overlaps'] else c['overlaps']}",
          f"- Requirements placed: {'all' if not c['requirements_missing'] else 'MISSING ' + json.dumps(c['requirements_missing'], ensure_ascii=False)}",
          f"- Height cap: {'OK' if not c['over_height_cap'] else c['over_height_cap']}",
          f"- Unsupported: {B.UNSUPPORTED or 'none'}", f"- Time: {report['seconds']} s (headless)",
          "", "Awaiting Nina's layout review (gate GL)."]
    files[3].write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
