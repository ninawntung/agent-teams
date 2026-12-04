"""Mood-left / render-right compare image for the SketchUp trial combination (same layout as Blender's -compare.png).

Run: python compose_compare.py <mood.png> <render.png> <out.png>
Never overwrites an existing file.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    mood, render, out = (Path(p) for p in sys.argv[1:])
    if out.exists():
        raise SystemExit(f"{out} already exists")
    a, b = Image.open(mood).convert("RGB"), Image.open(render).convert("RGB")
    h = min(a.height, b.height, 1200)
    a = a.resize((round(a.width * h / a.height), h))
    b = b.resize((round(b.width * h / b.height), h))
    gap, label = 16, 36
    sheet = Image.new("RGB", (a.width + b.width + gap, h + label), "white")
    sheet.paste(a, (0, label))
    sheet.paste(b, (a.width + gap, label))
    d = ImageDraw.Draw(sheet)
    d.text((8, 10), "Mood (not to scale)", fill="black")
    d.text((a.width + gap + 8, 10), "SketchUp + V-Ray concept (to scale)", fill="black")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
