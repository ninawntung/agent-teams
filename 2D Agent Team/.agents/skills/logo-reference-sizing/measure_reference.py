"""Measure logo boxes on a reference image for the Logo agent.

Usage:
  python -I measure_reference.py <reference image> [--page x0,y0,x1,y1] [--white 12] [--merge 0.012] [--min 0.002]
         [--out boxes.json] [--preview boxes.png]

--page   the page/artboard edges in reference pixels (default: the whole image)
--white  how close to white (0-255) still counts as empty background (same idea as the tool's white tolerance)
--merge  gap, as a fraction of page width, that still joins ink into one logo (raise it if a logo splits in two)
--min    smallest box kept, as a fraction of page width (drops specks)

It prints and saves every ink box as fractions of the page: w = box width / page width, h = box height / page height.
Headings, rules and text also show up as boxes, so read the preview and keep only the logos.
"""
import argparse
import json

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--page")
    ap.add_argument("--white", type=int, default=12)
    ap.add_argument("--merge", type=float, default=0.012)
    ap.add_argument("--min", type=float, default=0.002)
    ap.add_argument("--out")
    ap.add_argument("--preview")
    a = ap.parse_args()

    im = Image.open(a.image).convert("RGBA")
    W, H = im.size
    x0, y0, x1, y1 = (0, 0, W, H) if not a.page else [int(round(float(v))) for v in a.page.split(",")]
    crop = np.asarray(im.crop((x0, y0, x1, y1))).astype(np.int16)
    pw, ph = x1 - x0, y1 - y0
    rgb, alpha = crop[..., :3], crop[..., 3]
    ink = (alpha > 16) & (rgb.min(axis=2) < 255 - a.white)

    r = max(1, int(round(a.merge * pw / 2)))
    joined = ndimage.binary_dilation(ink, structure=np.ones((2 * r + 1, 2 * r + 1), bool))
    labels, n = ndimage.label(joined)
    boxes = []
    for i, sl in enumerate(ndimage.find_objects(labels), 1):
        if sl is None:
            continue
        sub = ink[sl] & (labels[sl] == i)          # tight to the real ink, not the dilated blob
        ys, xs = np.nonzero(sub)
        if not len(xs):
            continue
        bx0, by0 = sl[1].start + xs.min(), sl[0].start + ys.min()
        bx1, by1 = sl[1].start + xs.max() + 1, sl[0].start + ys.max() + 1
        if max(bx1 - bx0, by1 - by0) < a.min * pw:
            continue
        boxes.append({"px": [int(bx0 + x0), int(by0 + y0), int(bx1 + x0), int(by1 + y0)],
                      "w": round((bx1 - bx0) / pw, 5), "h": round((by1 - by0) / ph, 5),
                      "cx": round((bx0 + bx1) / 2 / pw, 4), "cy": round((by0 + by1) / 2 / ph, 4)})
    boxes.sort(key=lambda b: (round(b["cy"], 2), b["cx"]))
    for n, b in enumerate(boxes, 1):
        b["n"] = n

    result = {"image": a.image, "page_px": [x0, y0, x1, y1], "page_aspect_w_over_h": round(pw / ph, 5), "boxes": boxes}
    text = json.dumps(result, indent=1)
    print(text)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    if a.preview:
        pv = im.convert("RGB")
        d = ImageDraw.Draw(pv)
        d.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(0, 160, 220), width=max(1, W // 500))
        for b in boxes:
            d.rectangle(b["px"], outline=(224, 33, 138), width=max(1, W // 600))
            d.text((b["px"][0] + 2, b["px"][1] + 2), str(b["n"]), fill=(224, 33, 138))
        pv.save(a.preview)


if __name__ == "__main__":
    main()
