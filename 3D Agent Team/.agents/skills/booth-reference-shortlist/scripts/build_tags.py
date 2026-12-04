"""Build or refresh References/booth-library/tags.json (owner: Reference Agent; helper: Agent Upgrade).

python .agents/skills/booth-reference-shortlist/scripts/build_tags.py [--team <team folder>]

Merges, per retained library image:
  - images.json                       (path, size, subject classification)
  - Knowledge/design/booth-library-full-r1/records.jsonl   (observation, lesson, feature tags)
  - References/booth-library/booth-type-visual-*.json       (booth type + colour/background stats; newest wins per id)
  - References/booth-library/tags-overrides.json (optional) (manual corrections: {"<id>": {"booth_type": "corner", ...}})
Writes tags.json and prints a summary. Never edits the source files.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

OPEN_SIDES = {"inline": 1, "corner": 2, "peninsula": 3, "island": 4, "unclear": None}

STYLE_WORDS = {
    "curved": ["curve", "curved", "arc", "round", "circular", "ring", "sweep", "wave", "ribbon", "swoop"],
    "angular": ["angled", "angular", "diagonal", "zigzag", "chevron", "folded", "wedge", "slanted", "triangular", "faceted"],
    "portal": ["portal", "arch", "gate", "frame"],
    "ribs": ["rib", "ribs", "fins", "repeated", "louvre", "slats"],
    "canopy": ["canopy", "roof", "overhead", "header", "fascia", "ceiling", "membrane", "tensile"],
    "tower": ["tower", "column", "pylon", "blade", "totem", "mast"],
    "two_storey": ["two-storey", "double-deck", "upper deck", "mezzanine", "stair", "second level"],
    "light_lines": ["light line", "lightline", "illuminated", "glow", "led", "luminous", "lit"],
    "timber": ["timber", "wood", "wooden", "bamboo"],
    "classical": ["classical", "column capital", "pediment", "european", "arches", "villa"],
    "truss": ["truss"],
    "themed": ["tree", "house", "castle", "ship", "pagoda", "cartoon", "toy"],
}
COLOUR_WORDS = {
    "blue": ["blue", "cyan", "navy", "aqua", "teal", "turquoise"], "green": ["green", "mint", "lime"],
    "red": ["red", "crimson"], "orange": ["orange", "amber", "yellow", "gold"], "pink": ["pink", "magenta", "purple", "violet"],
    "white": ["white", "pale", "silver", "grey", "gray"], "black": ["black", "dark", "charcoal"], "brown": ["brown", "timber", "wood", "beige", "cream"],
}


def words_hit(text, table):
    t = text.lower()
    return sorted(k for k, ws in table.items() if any(re.search(r"\b" + re.escape(w) + r"(s|es|ed|ing)?\b", t) for w in ws))


def background(stats):
    b = (stats or {}).get("border_luma")
    if b is None:
        return "unknown"
    return "dark" if b < 60 else ("pale" if b > 170 else "mid")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", default=str(Path(__file__).resolve().parents[4]))
    a = ap.parse_args()
    team = Path(a.team)
    lib = team / "References" / "booth-library"
    images = {r["id"]: r for r in json.loads((lib / "images.json").read_text(encoding="utf-8"))}
    recs = {}
    rec_file = team / "Knowledge/design/booth-library-full-r1/records.jsonl"
    for line in rec_file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r["id"]] = r
    types, stats, sources = {}, {}, {}
    for f in sorted(lib.glob("booth-type-visual-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for k, v in d.get("types", {}).items():
            types[k], sources[k] = v, f.name
        stats.update(d.get("image_stats", {}))
    sizes = {}
    for f in sorted(lib.glob("booth-size-visual-*.json")):
        sizes.update(json.loads(f.read_text(encoding="utf-8")).get("sizes", {}))
    overrides_file = lib / "tags-overrides.json"
    overrides = json.loads(overrides_file.read_text(encoding="utf-8")) if overrides_file.exists() else {}

    entries = []
    for iid, img in images.items():
        rec = recs.get(iid, {})
        text = " ".join([rec.get("observation", ""), rec.get("lesson", ""), " ".join(rec.get("tags", []))]).replace("-", " ")
        bt = types.get(iid, "unknown")
        e = {
            "id": iid,
            "image": str(Path(img["path"]).relative_to(team)).replace("\\", "/") if img.get("path") else "",
            "thumb": f"References/booth-library/thumbs/{img['sha256']}.jpg",
            "booth_type": bt,
            "open_sides": OPEN_SIDES.get(bt),
            "booth_type_source": sources.get(iid, "none"),
            "size_class": sizes.get(iid, "unrated"),
            "features": rec.get("tags", []),
            "style": words_hit(text, STYLE_WORDS),
            "colour_family": words_hit(text, COLOUR_WORDS),
            "colours_hex": (stats.get(iid) or {}).get("colours", []),
            "background": background(stats.get(iid)),
            "observation": rec.get("observation", ""),
            "lesson": rec.get("lesson", ""),
            "size_px": [img.get("width"), img.get("height")],
            "in_design_learning": bool(rec),
        }
        e.update(overrides.get(iid, {}))
        if "booth_type" in overrides.get(iid, {}):
            e["open_sides"] = OPEN_SIDES.get(e["booth_type"])
            e["booth_type_source"] = "tags-overrides.json"
        entries.append(e)
    entries.sort(key=lambda e: e["id"])
    out = {
        "about": "Library tags for reference shortlisting (Workflow v2). Owner: Reference Agent. Visual booth type is a thumbnail-level judgement; correct via tags-overrides.json and re-run build_tags.py.",
        "vocabulary": {"booth_type": list(OPEN_SIDES), "size_class": ["compact", "medium", "large", "unrated"], "style": list(STYLE_WORDS), "colour_family": list(COLOUR_WORDS), "background": ["dark", "mid", "pale", "unknown"]},
        "count": len(entries),
        "entries": entries,
    }
    (lib / "tags.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"count": len(entries),
                      "booth_type": Counter(e["booth_type"] for e in entries),
                      "size_class": Counter(e["size_class"] for e in entries),
                      "background": Counter(e["background"] for e in entries),
                      "style_top": Counter(s for e in entries for s in e["style"]).most_common(8)}, default=dict))


if __name__ == "__main__":
    main()
