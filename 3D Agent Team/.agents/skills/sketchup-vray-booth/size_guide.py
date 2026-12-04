"""Mood size guide in SketchUp (stage 2, replaces Blender --mode massing; Nina 2026-12-01).

Two steps around one live SketchUp export:
  1. build (headless, SketchUp need not be open):
     python -I size_guide.py build --booth 6000x6000x4490 --open front --view low-left \
         --out "<project>/Booth/00 Preview/guides" --version vNN [--aspect 4:3] [--fill 0.6] [--wall 2500]
     Writes <out>/vNN/size-guide-<view>.json (scale-cue spec) and, through build_skp.py,
     <out>/vNN/sketchup/size-guide-<view>.skp with a "Hero" scene framed like the reference view.
  2. live export (sketchup MCP, SketchUp open with the MCP server started):
     eval_ruby: load ".../vray_setup.rb"; ClaudeBooth.open("<skp>"); ClaudeBooth.export_view("Hero", "<out>/vNN/size-guide-<view>-raw.png", width: 1448, aspect: "4:3", lens_mm: 28)
  3. finish (headless): python -I size_guide.py finish --out "<project>/Booth/00 Preview/guides" --version vNN --view low-left
     Adds the caption band (sizes, height limit, open sides) and writes size-guide-<view>.png + .md.
Never overwrites existing files.
"""
from pathlib import Path
import json
import math
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LENS = 28.0


def parse(argv):
    out = {"cmd": argv[0] if argv else "", "version": "v01", "open": "front", "view": "low-left",
           "aspect": "4:3", "fill": "0.6", "wall": "2500"}
    key = None
    for a in argv[1:]:
        if a.startswith("--"):
            key = a[2:]
            out[key] = True
        elif key:
            out[key] = a
            key = None
    if out["cmd"] not in ("build", "finish") or not out.get("out"):
        raise SystemExit(__doc__)
    if out["cmd"] == "build" and not out.get("booth"):
        raise SystemExit("build needs --booth WxDxH (mm)")
    return out


def guide_spec(a):
    w, d, h = (float(v) for v in str(a["booth"]).lower().split("x"))
    open_sides = sorted({s.strip() for s in str(a["open"]).split(",") if s.strip()})
    wall_h = min(float(a["wall"]), h)
    els = []

    def box(i, typ, x, y, z, bw, bd, bh, colour, desc="matte"):
        els.append({"id": i, "type": typ, "label": i, "x": x, "y": y, "z": z, "w": bw, "d": bd, "h": bh,
                    "finish": colour, "finish_description": desc})
    box("FLOOR", "floor", 0, 0, 0, w, d, 30, "#5E7488", "carpet")
    for i in range(1, int(w // 1000) + 1):  # 1 m grid
        if i * 1000 < w:
            box(f"GRID_x{i}", "other", i * 1000 - 6, 0, 30, 12, d, 2, "#DDE4EA")
    for j in range(1, int(d // 1000) + 1):
        if j * 1000 < d:
            box(f"GRID_y{j}", "other", 0, j * 1000 - 6, 30, w, 12, 2, "#DDE4EA")
    t = 100
    for side, (x, y, bw, bd) in {"back": (0, d - t, w, t), "left": (0, 0, t, d),
                                 "right": (w - t, 0, t, d), "front": (0, 0, w, t)}.items():
        if side not in open_sides:
            box(f"WALL_{side}", "wall", x, y, 0, bw, bd, wall_h, "#E9E7E1")
    bar, orange = 40, "#E0602A"  # height-limit frame
    for k, (x, y) in enumerate(((0, 0), (w - bar, 0), (0, d - bar), (w - bar, d - bar))):
        box(f"ENV_post_{k}", "other", x, y, 0, bar, bar, h, orange, "satin")
    box("ENV_top_front", "other", 0, 0, h - bar, w, bar, bar, orange, "satin")
    box("ENV_top_back", "other", 0, d - bar, h - bar, w, bar, bar, orange, "satin")
    box("ENV_top_left", "other", 0, 0, h - bar, bar, d, bar, orange, "satin")
    box("ENV_top_right", "other", w - bar, 0, h - bar, bar, d, bar, orange, "satin")
    for k, (px, py) in enumerate(((w * 0.88, 300), (w * 0.55, d * 0.5))):  # 1.75 m figures (inside the footprint)
        els.append({"id": f"PERSON{k}_body", "type": "furniture", "label": "person 1.75 m", "x": px - 190, "y": py - 190,
                    "z": 0, "w": 380, "d": 380, "h": 1480, "shape": {"kind": "cylinder", "radius": 190},
                    "finish": "#3A3F46", "finish_description": "matte"})
        els.append({"id": f"PERSON{k}_head", "type": "furniture", "label": "person head", "x": px - 120, "y": py - 120,
                    "z": 1510, "w": 240, "d": 240, "h": 240, "shape": {"kind": "cylinder", "radius": 120},
                    "finish": "#3A3F46", "finish_description": "matte"})

    # Camera like the Blender guide: direction per view, booth fills `fill` of the frame width.
    view = str(a["view"])
    side = -1 if "left" in view else (1 if "right" in view else 0)
    if view.startswith("low"):
        dx, dy, dz, tz = 0.42 * side, -1.0, 0.06, h * 0.42
    elif view.startswith("high"):
        dx, dy, dz, tz = 0.45 * side, -1.0, 0.75, h * 0.3
    else:
        dx, dy, dz, tz = 0.35 * side, -1.0, 0.18, h * 0.45
    n = math.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = dx / n, dy / n, dz / n
    radius = math.sqrt(w * w + d * d + h * h) / 2
    dist = radius / math.tan(math.atan(18 / LENS)) / float(a["fill"])
    target = [w / 2, d / 2, tz]
    eye = [target[0] + dx * dist, target[1] + dy * dist, max(target[2] + dz * dist, 900)]
    return {"version": a["version"], "status": "size-guide", "units": "mm",
            "footprint": {"width": w, "depth": d, "open_sides": open_sides},
            "venue": {"max_height": h}, "palette": {},
            "render": {"hero_camera_mm": [round(v) for v in eye], "hero_target_mm": [round(v) for v in target],
                       "lens_mm": LENS, "aspect": a["aspect"]},
            "size_guide": {"view": view, "wall_mm": wall_h, "fill": float(a["fill"])},
            "elements": els}


def build(a):
    out_dir = Path(a["out"]).resolve() / a["version"]
    name = f"size-guide-{a['view']}"
    spec_path = out_dir / f"{name}.json"
    if spec_path.exists():
        raise SystemExit(f"{spec_path} already exists; use the next version")
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = guide_spec(a)
    spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    # build_skp writes <out>/sketchup/<version>/<stem>-<label>-<version>.skp
    r = subprocess.run([sys.executable, "-I", str(HERE / "build_skp.py"), "--spec", str(spec_path),
                        "--out", str(out_dir), "--version", "guide", "--stem", name, "--label", "massing"],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    rep = json.loads((out_dir / "sketchup" / "guide" / "report.json").read_text(encoding="utf-8"))
    ok = not rep["missing"] and rep["bbox_mismatches"] == 0 and rep["cameras_ok"]
    aw, ah = (float(v) for v in a["aspect"].split(":"))
    print(json.dumps({"ok": ok, "skp": rep["skp"], "spec": str(spec_path),
                      "next_live": f'ClaudeBooth.open("{Path(rep["skp"]).as_posix()}"); '
                                   f'ClaudeBooth.export_view("Hero", "{(out_dir / (name + "-raw.png")).as_posix()}", '
                                   f'width: 1448, aspect: "{a["aspect"]}", lens_mm: {LENS:g})',
                      "then": f'python -I size_guide.py finish --out "{a["out"]}" --version {a["version"]} --view {a["view"]}',
                      "missing": rep["missing"], "bbox_mismatches": rep["bbox_mismatches"]}, indent=1))


def finish(a):
    from PIL import Image, ImageDraw, ImageFont
    out_dir = Path(a["out"]).resolve() / a["version"]
    name = f"size-guide-{a['view']}"
    raw, png, md = out_dir / f"{name}-raw.png", out_dir / f"{name}.png", out_dir / f"{name}.md"
    if not raw.exists():
        raise SystemExit(f"{raw} not found: export it from the live SketchUp first (ClaudeBooth.export_view)")
    for f in (png, md):
        if f.exists():
            raise SystemExit(f"{f} already exists; use the next version")
    spec = json.loads((out_dir / f"{name}.json").read_text(encoding="utf-8"))
    w, d = spec["footprint"]["width"], spec["footprint"]["depth"]
    h, opens = spec["venue"]["max_height"], spec["footprint"]["open_sides"]
    img = Image.open(raw).convert("RGB")
    band = max(40, img.height // 16)
    canvas = img.copy()  # caption inside the frame, so the image keeps the reference's aspect ratio
    ImageDraw.Draw(canvas).rectangle((0, img.height - band, img.width, img.height), fill="white")
    img = img.crop((0, 0, img.width, img.height - band))
    text = (f"{w / 1000:g} m wide (front)  |  {d / 1000:g} m deep  |  {h / 1000:g} m max height (orange frame)  |  "
            f"open: {', '.join(opens)}  |  1 m grid, figures 1.75 m")
    draw = ImageDraw.Draw(canvas)
    size = int(band * 0.45)
    while True:  # shrink until the caption fits the width with a margin
        try:
            font = ImageFont.truetype("arial.ttf", size)
        except OSError:
            font = ImageFont.load_default()
            break
        if draw.textlength(text, font=font) <= canvas.width - band * 0.8 or size <= 10:
            break
        size -= 1
    draw.text((band * 0.4, img.height + band * 0.25), text, fill="#1E2328", font=font)
    canvas.save(png)
    lines = [f"# Size guide - {name}", "",
             f"Booth {w:g} x {d:g} mm, maximum height {h:g} mm, open sides: {', '.join(opens)}; closed walls drawn at "
             f"{spec['size_guide']['wall_mm']:g} mm.",
             f"View {spec['size_guide']['view']}, aspect {spec['render']['aspect']}, booth fills about "
             f"{spec['size_guide']['fill']:.0%} of the frame width; 1 m floor grid; orange frame = height limit; figures 1.75 m.",
             "Made in SketchUp (size_guide.py + live view export). Use as an image input to mood generation for size and "
             "proportion only; Nina's supplied reference image gives the style.",
             "Not a design: walls, grid and frame are scale cues.", "", f"File: {png}"]
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "file": str(png), "size": list(canvas.size)}))


if __name__ == "__main__":
    args = parse(sys.argv[1:])
    build(args) if args["cmd"] == "build" else finish(args)
