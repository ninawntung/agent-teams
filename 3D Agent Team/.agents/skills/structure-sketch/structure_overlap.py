"""Did the mood keep the structure? Compares Blender's clean line drawing (<id>-lines.png, same camera as the clay
render given to the image model) with a generated mood's edges.

    python .agents/skills/structure-sketch/structure_overlap.py "<...>/<id>-lines.png" "<...>/mood-A.png" [--out overlay.png]

Prints JSON: kept = share of structure lines that have a mood edge within a few pixels (1.0 = every line kept),
grid = the same share per 4x4 cell so a moved or missing part shows where. Writes an overlay: mood dimmed,
structure lines green where kept and red where the mood lost them.
Guide (pilot, to calibrate): kept >= 0.55 good, 0.40-0.55 check the red areas, < 0.40 the mood changed the structure.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter


def main():
    argv = sys.argv[1:]
    if len(argv) < 2:
        raise SystemExit(__doc__)
    lines_p, mood_p = Path(argv[0]), Path(argv[1])
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else mood_p.with_name(mood_p.stem + "-overlap.png")
    lines = Image.open(lines_p).convert("L")
    W, H = lines.size
    mood = Image.open(mood_p).convert("RGB")
    if mood.size != (W, H):  # same aspect expected; fit by resizing
        mood = mood.resize((W, H), Image.LANCZOS)
    struct = lines.point(lambda v: 255 if v < 140 else 0)  # structure line pixels
    g = mood.convert("L").filter(ImageFilter.GaussianBlur(1.2))
    mag = g.filter(ImageFilter.FIND_EDGES)
    hist = mag.histogram()
    total, acc, thr = W * H, 0, 255
    for v in range(255, -1, -1):  # adaptive: strongest ~4% of edge pixels, so faint clay and busy moods compare fairly
        acc += hist[v]
        if acc >= total * 0.04:
            thr = max(v, 4)
            break
    edges = mag.point(lambda v: 255 if v >= thr else 0)
    tol = max(5, W // 300) | 1
    near = edges.filter(ImageFilter.MaxFilter(tol))
    kept_px = ImageChops.multiply(struct, near)
    s_hist, k_hist = struct.histogram()[255], kept_px.histogram()[255]
    raw = k_hist / s_hist if s_hist else 0.0
    chance = near.histogram()[255] / total  # share a random line would hit anyway
    kept = round(max(0.0, (raw - chance) / (1 - chance)) if chance < 1 else 0.0, 3)
    grid = []
    for r in range(4):
        row = []
        for c in range(4):
            box = (c * W // 4, r * H // 4, (c + 1) * W // 4, (r + 1) * H // 4)
            sn = struct.crop(box).histogram()[255]
            kn = kept_px.crop(box).histogram()[255]
            row.append(round(kn / sn, 2) if sn > 200 else None)
        grid.append(row)
    base = Image.blend(mood, Image.new("RGB", mood.size, (255, 255, 255)), 0.45)
    lost = ImageChops.subtract(struct, kept_px)
    red = Image.new("RGB", mood.size, (220, 30, 30))
    green = Image.new("RGB", mood.size, (20, 160, 60))
    base.paste(green, (0, 0), kept_px.filter(ImageFilter.MaxFilter(3)))
    base.paste(red, (0, 0), lost.filter(ImageFilter.MaxFilter(3)))
    base.save(out)
    verdict = "good" if kept >= 0.55 else "check red areas" if kept >= 0.40 else "structure changed"
    print(json.dumps({"lines": str(lines_p), "mood": str(mood_p), "kept": kept, "raw": round(raw, 3), "chance": round(chance, 3), "verdict": verdict, "grid": grid, "overlay": str(out)}))


if __name__ == "__main__":
    main()
