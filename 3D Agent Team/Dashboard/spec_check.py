"""Stage 5 automatic 2D check (owner: Agent Upgrade; run by the Coordinator as the gate).

Compares the AutoCAD Drafter's as-drawn spec with the Planner's planned spec, checks
venue height and footprint bounds, and (when the latest DXF exists) checks that every
element id is in the drawing and that plan rectangles match their spec size and position.
Writes Booth/Reviews/cad-spec_check-r<n>.md in the booth-review format (PASS / REVISE /
BLOCKED). The file is script output: never edit it by hand.

  python Dashboard/spec_check.py "<project_path>"            # gate: writes the review file
  python Dashboard/spec_check.py "<project_path>" --dry-run  # self-check: prints only
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

TOL = 1.0  # mm
KEYS = ("x", "y", "z", "w", "d", "h", "rot")
GKEYS = ("on", "visible_w", "visible_h", "bleed")
RECT_TYPES = {"wall", "column", "counter", "plinth", "storage", "floor", "raised_floor", "shelf",
              "screen", "led_wall", "lightbox", "furniture", "header", "fascia"}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def differs(a, b):
    na, nb = num(a), num(b)
    if na is not None and nb is not None:
        return abs(na - nb) > TOL
    return a != b


def fmt(v):
    n = num(v)
    return str(int(n)) if n is not None and n == int(n) else str(v)


def compare(planned, drawn):
    changes = []
    pf, df = planned.get("footprint", {}), drawn.get("footprint", {})
    for k in ("width", "depth"):
        if differs(pf.get(k), df.get(k)):
            changes.append(f"[footprint] Problem: {k} drawn {fmt(df.get(k))}, planned {fmt(pf.get(k))}. "
                           f"Fix: draw footprint {k} {fmt(pf.get(k))}. Dimension: {fmt(pf.get(k))}.")
    pe = {e["id"]: e for e in planned.get("elements", [])}
    de = {e["id"]: e for e in drawn.get("elements", [])}
    for eid, p in pe.items():
        d = de.get(eid)
        if d is None:
            changes.append(f"[{eid}] Problem: planned {p.get('type')} missing from as-drawn spec. "
                           f"Fix: draw it per build script. Dimension: {fmt(p.get('w'))} x {fmt(p.get('d'))} x {fmt(p.get('h'))}.")
            continue
        if p.get("type") != d.get("type"):
            changes.append(f"[{eid}] Problem: type drawn {d.get('type')}, planned {p.get('type')}. Fix: match the plan.")
        bad = [k for k in KEYS if differs(p.get(k, 0), d.get(k, 0))]
        if bad:
            diff = ", ".join(f"{k} {fmt(d.get(k, 0))} (planned {fmt(p.get(k, 0))})" for k in bad)
            changes.append(f"[{eid}] Problem: as-drawn differs from plan: {diff}. "
                           f"Fix: redraw to the planned values, or send to the Planner if the plan cannot be drawn. "
                           f"Dimension: " + ", ".join(f"{k}={fmt(p.get(k, 0))}" for k in bad) + ".")
    for eid in de.keys() - pe.keys():
        changes.append(f"[{eid}] Problem: element in as-drawn spec but not in the plan. "
                       f"Fix: remove it, or send it to the Planner (design-intent).")
    pg = {g["id"]: g for g in planned.get("graphics", [])}
    dg = {g["id"]: g for g in drawn.get("graphics", [])}
    for gid, p in pg.items():
        d = dg.get(gid)
        if d is None:
            changes.append(f"[{gid}] Problem: planned graphic missing from as-drawn spec. Fix: add it per build script.")
            continue
        bad = [k for k in GKEYS if differs(p.get(k), d.get(k))]
        if bad:
            changes.append(f"[{gid}] Problem: graphic differs: " +
                           ", ".join(f"{k} {fmt(d.get(k))} (planned {fmt(p.get(k))})" for k in bad) +
                           ". Fix: match the plan.")
    for gid in dg.keys() - pg.keys():
        changes.append(f"[{gid}] Problem: graphic not in the plan. Fix: remove it, or send to the Planner (design-intent).")
    return changes


def venue(drawn):
    changes = []
    vmax = num(drawn.get("venue", {}).get("max_height"))
    fw, fd = num(drawn.get("footprint", {}).get("width")), num(drawn.get("footprint", {}).get("depth"))
    for e in drawn.get("elements", []):
        top = (num(e.get("z")) or 0) + (num(e.get("h")) or 0)
        if vmax is not None and top > vmax + TOL:
            changes.append(f"[{e['id']}] Problem: top at {fmt(top)} exceeds venue max height {fmt(vmax)}. "
                           f"Fix: lower to {fmt(vmax)} or send to the Planner. Dimension: max {fmt(vmax)}.")
        if fw and fd and not num(e.get("rot") or 0):
            x, y = num(e.get("x")) or 0, num(e.get("y")) or 0
            w, d = num(e.get("w")) or 0, num(e.get("d")) or 0
            if x < -TOL or y < -TOL or x + w > fw + TOL or y + d > fd + TOL:
                changes.append(f"[{e['id']}] Problem: outside the {fmt(fw)} x {fmt(fd)} footprint "
                               f"(x {fmt(x)}-{fmt(x + w)}, y {fmt(y)}-{fmt(y + d)}). Fix: keep inside the footprint.")
    return changes


def read_dxf(path):
    """Return {id: {"views": set, "plan_rects": [(minx, miny, maxx, maxy)]}} from BOOTH_ID xdata."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    pairs = [(lines[i].strip(), lines[i + 1].strip()) for i in range(0, len(lines) - 1, 2)]
    found, ent = {}, None

    def flush(e):
        if not e or not e.get("id"):
            return
        item = found.setdefault(e["id"], {"views": set(), "plan_rects": []})
        item["views"].add(e.get("view", ""))
        if e["type"] == "LWPOLYLINE" and e.get("closed") and e.get("view") == "PLAN" and e["xs"]:
            item["plan_rects"].append((min(e["xs"]), min(e["ys"]), max(e["xs"]), max(e["ys"])))

    in_entities = False
    for code, val in pairs:
        if code == "2" and val == "ENTITIES":
            in_entities = True
            continue
        if not in_entities:
            continue
        if code == "0":
            flush(ent)
            if val == "ENDSEC":
                break
            ent = {"type": val, "xs": [], "ys": [], "xd": None, "vals": []}
            continue
        if ent is None:
            continue
        if ent["xd"] is None:
            if code == "70" and ent["type"] == "LWPOLYLINE":
                ent["closed"] = bool(int(val) & 1)
            elif code == "10" and ent["type"] == "LWPOLYLINE":
                ent["xs"].append(float(val))
            elif code == "20" and ent["type"] == "LWPOLYLINE":
                ent["ys"].append(float(val))
        if code == "1001":
            ent["xd"] = val
        elif code == "1000" and ent["xd"] == "BOOTH_ID":
            ent["vals"].append(val)
            if len(ent["vals"]) == 1:
                ent["id"] = val
            elif len(ent["vals"]) == 2:
                ent["view"] = val
    flush(ent)
    return found


def dxf_check(drawn, dxf):
    changes = []
    found = read_dxf(dxf)
    for e in drawn.get("elements", []):
        eid = e["id"]
        if eid not in found:
            changes.append(f"[{eid}] Problem: in as-drawn spec but no entity tagged BOOTH_ID {eid} in {dxf.name}. "
                           f"Fix: draw and tag it, or correct the as-drawn spec.")
            continue
        rects = found[eid]["plan_rects"]
        shaped = (e.get("shape") or {}).get("kind", "box") != "box" or num(e.get("tilt") or 0)
        if not rects or shaped or e.get("type") not in RECT_TYPES or num(e.get("rot") or 0):
            continue
        box = (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))
        x, y = num(e.get("x")) or 0, num(e.get("y")) or 0
        want = (x, y, x + (num(e.get("w")) or 0), y + (num(e.get("d")) or 0))
        if any(abs(a - b) > TOL for a, b in zip(box, want)):
            changes.append(f"[{eid}] Problem: plan outline in drawing is x {fmt(box[0])}-{fmt(box[2])}, y {fmt(box[1])}-{fmt(box[3])}; "
                           f"spec says x {fmt(want[0])}-{fmt(want[2])}, y {fmt(want[1])}-{fmt(want[3])}. "
                           f"Fix: make drawing and as-drawn spec agree.")
    return changes, len(found)


def discover_dxf(root, drawn):
    """Prefer declared current CAD; never fall back from a broken declaration."""
    root = root.resolve()
    cad = root / "Booth" / "03 CAD"
    index_path = root / "AI Agent Info" / "project-index.json"
    index = json.loads(index_path.read_text(encoding="utf-8-sig")) if index_path.exists() else {}
    declared = []
    for label, value in (("project-index CAD master", index.get("CAD master", {}).get("path")),
                         ("as-drawn drawing", drawn.get("drawing"))):
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {label} path.")
        path = Path(value)
        path = (path if path.is_absolute() else root / path).resolve()
        if not path.is_relative_to(cad.resolve()) or any(
                part.lower().startswith(("_", "archive", "backup", "failed"))
                for part in path.relative_to(cad.resolve()).parts):
            raise ValueError(f"Unsafe current CAD source in {label}: {value}")
        if path.suffix.lower() not in (".dwg", ".dxf"):
            raise ValueError(f"Expected DWG/DXF in {label}: {value}")
        if not path.is_file() or not path.with_suffix(".dxf").is_file():
            raise ValueError(f"Missing current CAD source or sibling DXF in {label}: {path}")
        declared.append(path.with_suffix(".dxf"))
    if declared:
        if len(set(declared)) != 1:
            raise ValueError("Current CAD paths disagree between project-index and as-drawn drawing.")
        return declared[0]

    # Direct children only: support/archive/backup folders are never searched.
    candidates = []
    for folder in [cad] + [p for p in cad.glob("v*") if p.is_dir() and re.fullmatch(r"v\d+", p.name)]:
        for path in folder.glob("*.dxf"):
            match = re.fullmatch(r".+-booth-v(\d+)\.dxf", path.name)
            if match and not re.search(r"(?:^|[-_])(archive|backup|failed)(?:[-_.]|$)", path.name, re.I):
                if folder == cad or int(folder.name[1:]) == int(match[1]):
                    candidates.append((int(match[1]), path))
    if not candidates:
        return None
    latest = max(version for version, _ in candidates)
    paths = [path for version, path in candidates if version == latest]
    if len(paths) != 1:
        raise ValueError("Ambiguous latest CAD DXF; specify current CAD in project-index or as-drawn drawing.")
    return paths[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--dry-run", action="store_true", help="print the result, write no review file")
    a = ap.parse_args()
    root = Path(a.project)
    plan_dir, reviews = root / "Booth" / "02 Plan", root / "Booth" / "Reviews"
    pp, dp = plan_dir / "booth-spec-planned.json", plan_dir / "booth-spec-asdrawn.json"

    checked, changes, notes = [pp.name, dp.name], [], []
    missing = [p.name for p in (pp, dp) if not p.exists()]
    if missing:
        verdict = "BLOCKED"
        notes.append("Missing: " + ", ".join(missing) + ". The AutoCAD Drafter writes the as-drawn spec after saving.")
    else:
        planned = json.loads(pp.read_text(encoding="utf-8"))
        drawn = json.loads(dp.read_text(encoding="utf-8"))
        checked = [f"{pp.name} {planned.get('version', '')}".strip(), f"{dp.name} {drawn.get('version', '')}".strip()]
        changes = compare(planned, drawn) + venue(drawn)
        source_error = None
        try:
            dxf = discover_dxf(root, drawn)
        except (ValueError, OSError) as error:
            dxf, source_error = None, str(error)
        if dxf:
            dchanges, n = dxf_check(drawn, dxf)
            changes += dchanges
            checked.append(str(dxf.relative_to(root.resolve())))
            notes.append(f"DXF: {n} tagged ids found.")
        elif source_error:
            notes.append("Drawing check blocked: " + source_error)
        else:
            notes.append("No DXF found in Booth/03 CAD: drawing contents not checked, specs only.")
        verdict = "BLOCKED" if source_error else ("REVISE" if changes else "PASS")

    rounds = [int(m.group(1)) for f in reviews.glob("cad-spec_check-r*.md")
              if (m := re.match(r"cad-spec_check-r(\d+)\.md$", f.name))] if reviews.exists() else []
    rnd = max(rounds, default=0) + (0 if a.dry_run else 1)
    body = [f"# Review: cad r{max(rnd, 1)} - spec_check (automatic)", f"Verdict: {verdict}",
            f"Checked: {', '.join(checked)}", f"Date: {date.today().isoformat()}", "",
            "Automatic Stage 5 check: as-drawn spec vs planned spec, venue height, footprint bounds, "
            "drawing ids and plan outlines. Script output, do not edit.", "", "## Required changes"]
    body += [f"{i}. {c}" for i, c in enumerate(changes, 1)] or ["None."]
    body += ["", "## Notes"] + [f"- {n}" for n in notes]
    text = "\n".join(body) + "\n"
    if a.dry_run:
        print(text)
    else:
        reviews.mkdir(parents=True, exist_ok=True)
        out = reviews / f"cad-spec_check-r{rnd}.md"
        out.write_text(text, encoding="utf-8")
        print(f"{verdict} {out}")
        if rnd > 3 and verdict != "PASS":
            print("Round limit passed: Coordinator stops and gives Nina the open items.")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
