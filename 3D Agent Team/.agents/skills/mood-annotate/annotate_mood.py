"""Annotated mood sheet (Workflow v2, stage 4): Design's parts-and-light map drawn on the chosen mood itself.

Design writes <project>/Booth/00 Mood/vNN/mood-annotations.json; this script draws numbered outlines, glow and
wash markers and a legend onto the actual mood image (no regeneration, so nothing is invented).

    python .agents/skills/mood-annotate/annotate_mood.py "<project>/Booth/00 Mood/v02/mood-annotations.json"
        [--out "<...>/mood-annotated.png"]

JSON:
{
  "mood_image": "<path to the chosen mood>",
  "parts": [
    {"id": "M02", "label": "dark wave housing", "kind": "part", "box": [0.17, 0.17, 0.40, 0.93],
     "colour": "#23473F", "material": "satin dark", "size": "about 1.8 m wide, floor to crown", "note": "outer edges wavy"},
    {"id": "L01", "label": "green neon tubes", "kind": "glow", "poly": [[x, y], ...], "colour": "#9BFF5A",
     "light": "tube itself glows lime", "ratio": "tube about 1/3 of blade width"},
    {"id": "L03", "label": "cove under green ring", "kind": "wash", "poly": [[x, y], ...], "colour": "#7FE8E0",
     "light": "hidden LED, washes walls cyan about 1 m down"}
  ],
  "ratios": ["housing about 30% of front width", "band at the housing about 1.5x band at the right end"]
}
kind: part (object outline), glow (surface that glows itself), wash (where hidden light lands), lightbox, screen.
Coordinates: fractions of the image (0-1) or pixels; `box` = [x0, y0, x1, y1], `poly` = list of points.
"""
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KIND_COLOUR = {"part": (255, 140, 40), "glow": (150, 255, 80), "wash": (255, 225, 60), "lightbox": (90, 220, 255),
               "screen": (200, 120, 255)}
LEGEND_W = 640


def font(size, bold=False):
    for name in (("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def to_px(points, w, h):
    frac = all(0 <= v <= 1.0 for p in points for v in p)
    return [(x * w, y * h) if frac else (float(x), float(y)) for x, y in points]


def shape_points(part, w, h):
    if part.get("poly"):
        return to_px(part["poly"], w, h)
    if part.get("box"):
        x0, y0, x1, y1 = part["box"]
        a, b = to_px([(x0, y0), (x1, y1)], w, h)
        return [a, (b[0], a[1]), b, (a[0], b[1])]
    return []


def hex_rgb(value, default):
    try:
        v = str(value).lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, TypeError):
        return default


def main():
    argv = sys.argv[1:]
    if not argv:
        raise SystemExit(__doc__)
    src = Path(argv[0])
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else src.with_name("mood-annotated.png")
    data = json.loads(src.read_text(encoding="utf-8"))
    mood = Path(data["mood_image"])
    if not mood.is_absolute():
        mood = (src.parent / mood).resolve()
    base = Image.open(mood).convert("RGB")
    w, h = base.size
    scale = max(1.0, 1400 / w)
    if scale > 1:
        base = base.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        w, h = base.size
    dim = Image.blend(base, Image.new("RGB", base.size, (0, 0, 0)), 0.18)
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    parts = data.get("parts", [])
    tags = []
    for p in parts:
        pts = shape_points(p, w / scale if scale > 1 else w, h / scale if scale > 1 else h)
        pts = [(x * scale, y * scale) for x, y in pts] if scale > 1 else pts
        if len(pts) < 2:
            continue
        col = KIND_COLOUR.get(p.get("kind", "part"), KIND_COLOUR["part"])
        if p.get("kind") == "wash":
            od.polygon(pts, fill=col + (70,))
            od.line(pts + [pts[0]], fill=col + (230,), width=3)
        elif p.get("kind") == "glow":
            od.polygon(pts, fill=col + (40,))
            od.line(pts + [pts[0]], fill=col + (255,), width=4)
        else:
            od.line(pts + [pts[0]], fill=col + (255,), width=3)
        tx = min(x for x, _ in pts)
        ty = min(y for _, y in pts)
        tags.append((p.get("id", "?"), tx, ty, col))
    img = Image.alpha_composite(dim.convert("RGBA"), overlay)
    d = ImageDraw.Draw(img)
    ftag = font(22, True)
    placed = []
    for tid, x, y, col in tags:
        tw = d.textlength(tid, font=ftag) + 14
        x, y = max(4, min(x, w - tw - 4)), max(4, y - 32)
        while any(abs(x - px) < tw and abs(y - py) < 30 for px, py in placed):
            y += 30
        placed.append((x, y))
        d.rounded_rectangle((x, y, x + tw, y + 28), 6, fill=(20, 20, 20), outline=col, width=2)
        d.text((x + 7, y + 1), tid, font=ftag, fill=col)

    sheet = Image.new("RGB", (w + LEGEND_W, max(h, 400)), (28, 29, 31))
    sheet.paste(img.convert("RGB"), (0, 0))
    ld = ImageDraw.Draw(sheet)
    fh, fb, fs = font(26, True), font(19, True), font(16)
    x0, y = w + 22, 18
    ld.text((x0, y), "Mood parts and light map", font=fh, fill=(240, 240, 240))
    y += 40
    ld.text((x0, y), "orange part   green glows itself   yellow light lands   blue lightbox", font=fs, fill=(170, 170, 170))
    y += 30
    for p in parts:
        col = KIND_COLOUR.get(p.get("kind", "part"), KIND_COLOUR["part"])
        ld.text((x0, y), f"{p.get('id', '?')}  {p.get('label', '')}", font=fb, fill=col)
        if p.get("colour"):
            ld.rectangle((w + LEGEND_W - 46, y + 2, w + LEGEND_W - 22, y + 22), fill=hex_rgb(p["colour"], (128, 128, 128)),
                         outline=(200, 200, 200))
        y += 26
        details = "; ".join(str(p[k]) for k in ("material", "size", "light", "ratio", "note") if p.get(k))
        for line in textwrap.wrap(details, 64)[:4]:
            ld.text((x0 + 14, y), line, font=fs, fill=(215, 215, 215))
            y += 21
        y += 8
        if y > sheet.height - 80:
            ld.text((x0, y), "... more parts in mood-annotations.json", font=fs, fill=(170, 170, 170))
            break
    if data.get("ratios") and y < sheet.height - 60:
        y += 6
        ld.text((x0, y), "Proportions", font=fb, fill=(240, 240, 240))
        y += 26
        for r in data["ratios"]:
            for line in textwrap.wrap("- " + str(r), 66)[:2]:
                if y < sheet.height - 24:
                    ld.text((x0 + 6, y), line, font=fs, fill=(215, 215, 215))
                    y += 21
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(json.dumps({"out": str(out), "parts": len(parts), "drawn": len(tags)}))


if __name__ == "__main__":
    main()
