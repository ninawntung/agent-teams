"""Labelled structure sketch sheet (Workflow v3 pilot), drawn from Blender's structure output.

    python .agents/skills/structure-sketch/structure_sheet.py "<...>/<id>-structure.json"
        -> <id>-sketch.png: hand-drawn lines, yellow light cones, handwritten labels with leader lines,
           reference thumbnail, idea line and must-have tick list.
    python .agents/skills/structure-sketch/structure_sheet.py --combine a-sketch.png b-sketch.png c-sketch.png --out structures-G1.png
"""
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PANEL_W = 560


def font(names, size):
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def hand(size, bold=False):
    return font(("segoeprb.ttf", "comicbd.ttf") if bold else ("segoepr.ttf", "comic.ttf"), size)


def plain(size, bold=False):
    return font(("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf"), size)


def arrow(d, start, end, colour=(25, 25, 25), width=2):
    import math
    d.line([start, end], fill=colour, width=width)
    ang = math.atan2(end[1] - start[1], end[0] - start[0])
    s = 12
    p1 = (end[0] - s * math.cos(ang - 0.4), end[1] - s * math.sin(ang - 0.4))
    p2 = (end[0] - s * math.cos(ang + 0.4), end[1] - s * math.sin(ang + 0.4))
    d.polygon([end, p1, p2], fill=colour)


def dashed_arrow(d, start, end, colour=(90, 90, 90)):
    import math
    L = math.hypot(end[0] - start[0], end[1] - start[1]) or 1
    n = int(L // 14)
    for k in range(0, n, 2):
        a, b = k / n, min((k + 1) / n, 1)
        d.line([(start[0] + (end[0] - start[0]) * a, start[1] + (end[1] - start[1]) * a),
                (start[0] + (end[0] - start[0]) * b, start[1] + (end[1] - start[1]) * b)], fill=colour, width=2)
    arrow(d, (start[0] + (end[0] - start[0]) * 0.97, start[1] + (end[1] - start[1]) * 0.97), end, colour)


def sheet(meta_path):
    meta_path = Path(meta_path)
    m = json.loads(meta_path.read_text(encoding="utf-8"))
    base = Image.open(m["files"]["hand"]).convert("RGBA")
    W, H = base.size
    cones = Image.new("RGBA", base.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cones)
    for tri in m.get("cones", []):
        cd.polygon([tuple(p) for p in tri], fill=(255, 232, 90, 85))
    img = Image.alpha_composite(base, cones)
    d = ImageDraw.Draw(img)
    f = hand(max(20, W // 62), True)
    # labels: two margin columns, stacked so they never overlap, leader arrow to the part
    shown = list(m.get("labels", []))  # hidden parts keep their label, with a dashed arrow (drawing convention: behind)
    hidden = []
    left = sorted([l for l in shown if l["px"][0] < W / 2], key=lambda l: l["px"][1])
    right = sorted([l for l in shown if l["px"][0] >= W / 2], key=lambda l: l["px"][1])
    gap = int(f.size * 1.9)
    for side, items in (("L", left), ("R", right)):
        y_prev = -1e9
        for l in items:
            ax, ay = l["px"][0], l["px"][1]
            text = l["text"].upper() + ("" if l.get("visible", True) else " (BEHIND)")
            tw = d.textlength(text, font=f)
            ty = max(ay - 50, y_prev + gap, 20)
            ty = min(ty, H - gap)
            y_prev = ty
            tx = 24 if side == "L" else W - 24 - tw
            d.text((tx, ty), text, font=f, fill=(20, 20, 20) if l.get("visible", True) else (90, 90, 90))
            sx = tx + tw + 8 if side == "L" else tx - 8
            if l.get("visible", True):
                arrow(d, (sx, ty + f.size * 0.7), (ax, ay))
            else:
                dashed_arrow(d, (sx, ty + f.size * 0.7), (ax, ay))
    out = Image.new("RGB", (W + PANEL_W, H), (250, 250, 247))
    out.paste(img.convert("RGB"), (0, 0))
    od = ImageDraw.Draw(out)
    x0, y = W + 28, 26
    od.text((x0, y), m.get("title", m["structure_id"]), font=plain(30, True), fill=(20, 20, 20))
    y += 46
    for line in textwrap.wrap(m.get("idea", ""), 46)[:4]:
        od.text((x0, y), line, font=plain(19), fill=(60, 60, 60))
        y += 25
    y += 10
    free = m.get("origin") == "free"
    if free:  # Design's own shape from the theme: no shape reference
        od.rounded_rectangle((x0, y, x0 + 330, y + 34), 8, fill=(255, 236, 150), outline=(190, 150, 20), width=2)
        od.text((x0 + 12, y + 4), "FREE DESIGN - no shape reference", font=plain(18, True), fill=(90, 60, 0))
        y += 46
        if m.get("form_sources"):
            for line in textwrap.wrap("Forms: " + ", ".join(m["form_sources"]), 52)[:2]:
                od.text((x0, y), line, font=plain(16), fill=(80, 80, 80))
                y += 21
            y += 6
    ref = m.get("style_image") if free else m.get("reference_image")
    if ref and Path(ref).exists():
        th = Image.open(ref).convert("RGB")
        th.thumbnail((PANEL_W - 56, 300 if not free else 220))
        out.paste(th, (x0, y))
        cap = "Material and light reference only (not shape)" if free else "Reference (style only)"
        od.text((x0, y + th.size[1] + 4), cap, font=plain(15), fill=(110, 110, 110))
        y += th.size[1] + 34
    fp = m.get("footprint_mm") or {}
    od.text((x0, y), f"{fp.get('width', '?')} x {fp.get('depth', '?')} mm, open: {', '.join(fp.get('open_sides', []))}; "
                     f"top {m.get('max_height_mm')} mm {'OK' if m.get('height_ok') else 'OVER CAP'}",
            font=plain(17, True), fill=(20, 20, 20) if m.get("height_ok") else (200, 30, 30))
    y += 34
    od.text((x0, y), "Must-haves", font=plain(21, True), fill=(20, 20, 20))
    y += 30
    for c in m.get("checklist", []):
        mark, col = ("OK", (30, 140, 60)) if c["ok"] else ("MISSING", (200, 30, 30))
        line = f"{c['id']} {c['item']}"[:44]
        od.text((x0, y), line, font=plain(17), fill=(40, 40, 40))
        od.text((W + PANEL_W - 150, y), f"{c['got']}/{c['need']} {mark}", font=plain(17, True), fill=col)
        y += 24
    sc = m.get("structure_checks")
    if sc:
        y += 12
        od.text((x0, y), "One structure", font=plain(21, True), fill=(20, 20, 20))
        y += 30
        rows = []
        for f in sc.get("floating", []):
            rows.append((f"Floating: {f['label'] or f['id']} - " + (f.get("note") or f"{f['gap_mm']} mm from {f['nearest']}"), False))
        for f in sc.get("loose_displays", []):
            rows.append((f"Not housed: {f['label'] or f['id']} " + (f"({f['note']})" if f.get("note") else f"({f['gap_mm']} mm off)"), False))
        lv = list(sc.get("display_top_levels_mm", {}))
        rows.append((f"Display tops at {len(lv)} heights: {', '.join(lv)} mm", not sc.get("too_many_levels")))
        if not sc.get("floating") and not sc.get("loose_displays"):
            rows.insert(0, ("Feature joins the walls; displays housed", True))
        for text, ok in rows[:8]:
            col = (30, 140, 60) if ok else (200, 30, 30)
            for k, line in enumerate(textwrap.wrap(("OK  " if ok else "FIX  ") + text, 52)[:2]):
                od.text((x0 + (0 if k == 0 else 34), y), line, font=plain(16, k == 0), fill=col)
                y += 21
    if hidden:
        y += 10
        od.text((x0, y), "Behind walls in this view:", font=plain(17, True), fill=(90, 90, 90))
        y += 24
        for line in textwrap.wrap(", ".join(hidden), 50)[:3]:
            od.text((x0, y), line, font=plain(17), fill=(90, 90, 90))
            y += 22
    target = meta_path.with_name(m.get("sheet_name") or f"{m['prefix']}-sketch.png")
    out.save(target)
    return target


def combine(paths, out):
    ims = [Image.open(p).convert("RGB") for p in paths]
    w = max(i.size[0] for i in ims)
    H = sum(i.size[1] for i in ims) + 30 * (len(ims) - 1)
    canvas = Image.new("RGB", (w, H), (225, 225, 222))
    y = 0
    for i in ims:
        canvas.paste(i, (0, y))
        y += i.size[1] + 30
    canvas.save(out)
    return out


if __name__ == "__main__":
    argv = sys.argv[1:]
    if not argv:
        raise SystemExit(__doc__)
    if argv[0] == "--combine":
        out = argv[argv.index("--out") + 1]
        print(combine([p for p in argv[1:argv.index("--out")]], out))
    else:
        print(sheet(argv[0]))
