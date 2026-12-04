"""Rank library references for a brief and write the G1 shortlist sheet (Design Consultant, Workflow v2 stage 2).

python .agents/skills/booth-reference-shortlist/scripts/shortlist.py --type inline|corner|peninsula|island
    --keywords "water wave curved blue light lines" [--palette "#087F8C,#78C8D1"] [--count 9]
    [--out "<project>/Booth/00 Mood/vNN"] [--exclude id1,id2] [--include-unclear] [--candidates 30]

Without --out it prints the ranked candidates (use --candidates to see more) so Design can inspect them
before choosing the final set; with --out it writes references-shortlist.md, .html and .jpg.
Use --pick id1,id2,... with --out to write exactly the ids Design chose (in that order).
"""
import argparse
import html
import json
import re
from pathlib import Path

TEAM = Path(__file__).resolve().parents[4]
NEAR = {
    "inline": {"inline": 6, "corner": 3, "peninsula": 1},
    "corner": {"corner": 6, "inline": 3, "peninsula": 2, "island": 1},
    "peninsula": {"peninsula": 6, "corner": 3, "island": 3},
    "island": {"island": 6, "peninsula": 4, "corner": 1},
}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else None


def colour_score(palette, colours):
    if not palette or not colours:
        return 0.0
    best = []
    for p in palette:
        pr = rgb(p)
        ds = [sum((x - y) ** 2 for x, y in zip(pr, rgb(c))) ** 0.5 for c in colours if rgb(c)]
        if pr and ds:
            best.append(min(ds))
    if not best:
        return 0.0
    return max(0.0, 2.0 * (1 - (sum(best) / len(best)) / 200.0))


def score(e, a, kws, palette):
    s = NEAR[a.type].get(e["booth_type"], 0)
    reasons = [f"{e['booth_type']} booth"] if NEAR[a.type].get(e["booth_type"]) else []
    tags = set(e["style"]) | set(e["colour_family"]) | {t.replace("-", " ") for t in e["features"]}
    text = f"{e['observation']} {e['lesson']}".lower()
    hits = []
    for k in kws:
        if any(k == t or k in t.split() for t in tags):
            s += 2
            hits.append(k)
        elif re.search(r"\b" + re.escape(k), text):
            s += 1
            hits.append(k)
    if hits:
        reasons.append("matches " + ", ".join(hits))
    c = colour_score(palette, e.get("colours_hex"))
    if c >= 1:
        reasons.append("palette close")
    s += c
    if e["size_px"][0] and e["size_px"][0] < 500:
        s -= 1  # small source images are poorer mood references
    gap = size_gap(a, e)
    if gap is not None:
        s += {0: 2, 1: 0, 2: -2}[gap]
        if gap == 0:
            reasons.append("similar size")
    return round(s, 2), "; ".join(reasons)


SIZES = ["compact", "medium", "large"]


def brief_size(a):
    if not a.front:
        return None
    return "compact" if a.front <= 8000 else ("medium" if a.front <= 12000 else "large")


def size_gap(a, e):
    b, r = brief_size(a), e.get("size_class")
    if b is None or r not in SIZES:
        return None
    return abs(SIZES.index(r) - SIZES.index(b))


def size_warning(a, e):
    gap, r = size_gap(a, e), e.get("size_class", "unrated")
    if gap is None:
        return "size unrated: check proportions" if a.front else ""
    if gap == 0:
        return ""
    bigger = SIZES.index(r) > SIZES.index(brief_size(a))
    return (f"reference is {r}, brief is {brief_size(a)} ({a.front / 1000:g} m front): " +
            ("needs a shrink plan" if bigger else "needs an enlarge plan"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", required=True, choices=list(NEAR))
    ap.add_argument("--keywords", default="")
    ap.add_argument("--palette", default="")
    ap.add_argument("--count", type=int, default=9)
    ap.add_argument("--candidates", type=int, default=24)
    ap.add_argument("--out", default="")
    ap.add_argument("--exclude", default="")
    ap.add_argument("--pick", default="")
    ap.add_argument("--include-unclear", action="store_true")
    ap.add_argument("--front", type=float, default=0, help="brief front width in mm, e.g. 6000; enables size scoring and warnings")
    a = ap.parse_args()
    tags = json.loads((TEAM / "References/booth-library/tags.json").read_text(encoding="utf-8"))
    kws = [k.strip().lower() for k in re.split(r"[,\s]+", a.keywords) if k.strip()]
    palette = [p.strip() for p in a.palette.split(",") if p.strip()]
    exclude = {x.strip() for x in a.exclude.split(",") if x.strip()}
    by_id = {e["id"]: e for e in tags["entries"]}
    ranked = []
    for e in tags["entries"]:
        if e["id"] in exclude or (e["booth_type"] in ("unclear", "unknown") and not a.include_unclear):
            continue
        s, why = score(e, a, kws, palette)
        ranked.append((s, e["id"], why))
    ranked.sort(key=lambda r: (-r[0], r[1]))
    if a.pick:
        chosen = [(score(by_id[i], a, kws, palette)[0], i, score(by_id[i], a, kws, palette)[1]) for i in a.pick.split(",") if i in by_id]
    else:  # greedy diversity: avoid repeating the same style signature
        chosen, seen = [], {}
        for s, iid, why in ranked:
            sig = tuple(sorted(by_id[iid]["style"]))[:2]
            if seen.get(sig, 0) >= 2:
                continue
            seen[sig] = seen.get(sig, 0) + 1
            chosen.append((s, iid, why))
            if len(chosen) >= a.count:
                break
    if not a.out:
        for s, iid, why in ranked[:a.candidates]:
            e = by_id[iid]
            print(f"{s:5.1f}  {iid}  {e['booth_type']:9} {e.get('size_class', ''):8} {e['background']:5}  {e['thumb']}  | {e['observation'][:90]} | {why}"
                  + (f" | WARNING {size_warning(a, e)}" if size_warning(a, e) else ""))
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = ["# Reference shortlist (Workflow v2 stage 2, gate G1)", "",
            f"Brief: booth type **{a.type}**; keywords: {', '.join(kws) or 'none'}; palette: {', '.join(palette) or 'none'}.",
            "Visual references only: never reuse another client's logos, text or artwork. Booth type is a thumbnail-level tag.", "",
            "| # | id | type | size | background | signature (library note) | why it fits | size warning | image |", "|---|---|---|---|---|---|---|---|---|"]
    cards = []
    for n, (s, iid, why) in enumerate(chosen, 1):
        e = by_id[iid]
        img = TEAM / (e["image"] or e["thumb"])
        warn = size_warning(a, e)
        rows.append(f"| {n} | {iid} | {e['booth_type']} | {e.get('size_class', 'unrated')} | {e['background']} | {e['observation']} | {why} | {warn or '-'} | {img} |")
        src = img.as_uri() if img.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif") else (TEAM / e["thumb"]).as_uri()
        warn_html = f"<br><span class=w>&#9888; {html.escape(warn)}</span>" if warn else ""
        cards.append(f"<figure><div class=n>{n}</div><img src=\"{src}\" alt=\"reference {n}\"><figcaption><b>{n}. {html.escape(e['booth_type'])}, {html.escape(e.get('size_class', 'unrated'))}</b> "
                     f"&middot; {html.escape(e['observation'])}<br><small>{html.escape(why)} &middot; {iid}</small>{warn_html}</figcaption></figure>")
    rows += ["", "Nina: reply with the number(s) to use, e.g. \"G1: 3\" or \"G1: 2 with the colours of 5\"."]
    (out / "references-shortlist.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    page = ("<!DOCTYPE html><html><head><meta charset=utf-8><title>Reference shortlist</title><style>"
            "body{font-family:system-ui,sans-serif;background:#16181c;color:#eee;margin:24px}h1{font-weight:600}"
            ".g{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:18px}"
            "figure{margin:0;background:#22252b;border-radius:10px;overflow:hidden;position:relative}"
            "img{width:100%;height:260px;object-fit:contain;background:#000}figcaption{padding:10px 12px;font-size:14px;line-height:1.4}"
            "small{color:#aab}.w{color:#ffb84d}.n{position:absolute;top:8px;left:8px;background:#ffd400;color:#000;font-weight:700;padding:2px 10px;border-radius:6px}"
            "</style></head><body><h1>Reference shortlist &middot; pick for G1</h1>"
            f"<p>Booth type: <b>{html.escape(a.type)}</b> &middot; keywords: {html.escape(', '.join(kws) or 'none')}</p>"
            "<div class=g>" + "".join(cards) + "</div></body></html>")
    (out / "references-shortlist.html").write_text(page, encoding="utf-8")
    try:  # compact contact sheet for small inspection
        from PIL import Image, ImageDraw, ImageFont
        cell, cell_h = 320, 240
        cols = 3
        rows_n = (len(chosen) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell, rows_n * cell_h), "black")
        d = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.truetype("arialbd.ttf", 28)
        except OSError:
            font = ImageFont.load_default()
        for k, (_, iid, _) in enumerate(chosen):
            im = Image.open(TEAM / by_id[iid]["thumb"]).convert("RGB")
            im.thumbnail((cell - 8, cell_h - 8))
            x, y = (k % cols) * cell, (k // cols) * cell_h
            sheet.paste(im, (x + 4, y + 4))
            d.rectangle([x + 4, y + 4, x + 44, y + 38], fill="yellow")
            d.text((x + 10, y + 6), str(k + 1), fill="black", font=font)
        sheet.save(out / "references-shortlist.jpg", quality=85)
    except Exception as exc:  # noqa: BLE001
        print("contact sheet skipped:", exc)
    print(json.dumps({"written": [str(out / f) for f in ("references-shortlist.md", "references-shortlist.html", "references-shortlist.jpg")],
                      "picked": [iid for _, iid, _ in chosen]}))


if __name__ == "__main__":
    main()
