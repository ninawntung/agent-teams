"""Read-only live view of the team: who is working now, recent activity, and a project's pipeline.

Sources (all written by agents, never by this module):
  Live/<agent>.json          current state set with `agent_log.py status`
  Logs/**/*.jsonl, Requests/*/log.jsonl   finished steps (`agent_log.py event`)
  <project>/Booth/...        stage files and Reviews/ verdicts
  python Dashboard/live_status.py [--project "C:\\Clients\\Harbour"]   prints the same data as JSON
"""
from argparse import ArgumentParser
from datetime import datetime, timedelta
from pathlib import Path
import json
import re
import sys

TEAM = Path(__file__).resolve().parent.parent
COORDINATOR = "coordinator"
STALE_MINUTES = 30          # a "working" status older than this is shown as stale
ACTIVE_MINUTES = 10         # a log event this recent counts as activity
FEED_SIZE = 20

# The pipeline in AGENTS.md: (key, label, owner, output files, Nina gate after this stage)
STAGES = [
    ("brief", "1 Brief", "planner", "Booth/01 Brief/brief.md", ""),
    ("references", "2 Reference (Nina supplies)", "design_consultant", "Booth/00 Mood/v*/references-selected.md", "G1 give a reference"),
    ("mood", "3 Mood from reference", "mood_image_generator", "Booth/00 Mood/*/*.png", "G2 pick a mood"),
    ("layout", "3L Layout plan (SketchUp)", "sketchup_drafter", "Booth/02 Plan/layouts/v*/*-layout-v*.png", "GL approve the layout"),
    ("advice", "4-5 Fit to booth + construction", "consultants", None, ""),
    ("preview", "6-7 SketchUp 3D concept + V-Ray", "sketchup_builder", "Booth/00 Preview/sketchup/v*/*.skp", "G3 render in V-Ray and approve"),
    ("plan", "8 Plan", "planner", "Booth/02 Plan/build-script.md", ""),
    ("cad", "9 2D drawing", "autocad_drafter", "Booth/03 CAD/*.dwg", ""),
    ("check", "10 2D check", "spec_check", None, "G4 approve 2D"),
]


def review_stage(stage, reviewer):
    """Review file stage names (booth-review skill) mapped to pipeline rows."""
    if stage == "cad" and reviewer == "spec_check":
        return "check"
    if stage == "render":
        return "qc"
    return stage


REVIEW = re.compile(r"^(?P<stage>[a-z]+)-(?P<reviewer>[a-z][a-z0-9_]*)-r(?P<round>\d+)\.md$")
VERDICT = re.compile(r"^\s*Verdict:\s*\**\s*(PASS|REVISE|BLOCKED)", re.IGNORECASE | re.MULTILINE)


def visible_roles(policy):
    """Default dashboard roles; historical profiles remain available on disk."""
    return {key: value for key, value in policy.items() if value.get("dashboard_visible", True)}


def roles(team=TEAM):
    return json.loads((team / ".codex" / "role-policy.json").read_text(encoding="utf-8"))


def _parse_time(text):
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except (TypeError, ValueError):
            continue
    return None


def _minutes(then, now):
    return None if then is None else max(0, round((now - then).total_seconds() / 60, 1))


def recent_events(team=TEAM, now=None, days=2):
    """Log events from recently modified log files, newest first."""
    now = now or datetime.now()
    cutoff = (now - timedelta(days=days)).timestamp()
    files = [*team.glob("Logs/*/*.jsonl"), *team.glob("Requests/*/log.jsonl")]
    events = []
    for path in files:
        try:
            if path.stat().st_mtime < cutoff:
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    item = json.loads(line)
                    if isinstance(item, dict) and item.get("agent"):
                        events.append(item)
        except (OSError, ValueError):
            continue
    events.sort(key=lambda e: e.get("t", ""), reverse=True)
    return events


def live_states(team=TEAM):
    out = {}
    for path in (team / "Live").glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("agent"):
                out[data["agent"]] = data
        except (OSError, ValueError):
            continue
    return out


def board(team=TEAM, windows=None, now=None):
    """One card per role (plus the Coordinator): state, task, stage, last step, open windows."""
    now = now or datetime.now()
    policy = visible_roles(roles(team))
    names = {COORDINATOR: "Coordinator", **{k: v["name"] for k, v in policy.items()}}
    states = live_states(team)
    events = recent_events(team, now)
    last = {}
    for event in events:
        last.setdefault(event["agent"], event)
    windows = windows or {}
    cards = []
    for agent, name in names.items():
        status = states.get(agent, {})
        event = last.get(agent)
        updated = _parse_time(status.get("updated"))
        age = _minutes(updated, now)
        state = status.get("state", "idle")
        if state == "working" and age is not None and age > STALE_MINUTES:
            state = "stale"
        event_age = _minutes(_parse_time(event.get("t")) if event else None, now)
        if state in ("idle", "done") and event_age is not None and event_age <= ACTIVE_MINUTES:
            state = "active"
        cards.append({
            "agent": agent, "name": name, "state": state, "task": status.get("task", ""),
            "stage": status.get("stage", ""), "project": status.get("project", ""), "by": status.get("by", ""),
            "updated": status.get("updated", ""), "age_min": age, "windows": windows.get(agent, 0),
            "last_event": {k: event.get(k, "") for k in ("t", "act", "result")} if event else None,
        })
    order = {"working": 0, "blocked": 1, "waiting": 2, "active": 3, "stale": 4, "done": 5, "idle": 6}
    cards.sort(key=lambda c: (order.get(c["state"], 9), c["agent"] != COORDINATOR, c["name"]))
    feed = [{"t": e.get("t", ""), "agent": e["agent"], "name": names.get(e["agent"], e["agent"]),
             "act": e.get("act", ""), "result": e.get("result", "")} for e in events[:FEED_SIZE]]
    return {"updated": now.strftime("%Y-%m-%dT%H:%M:%S"), "cards": cards, "feed": feed}


def pipeline(project):
    """Stage-by-stage view of one project from its Booth files and review verdicts."""
    root = Path(project)
    if not (root / "Booth").is_dir():
        return {"project": str(root), "found": False, "stages": []}
    brief = root / "Booth" / "01 Brief" / "brief.md"
    brief_time = brief.stat().st_mtime if brief.exists() else 0
    reviews = {}
    for path in (root / "Booth" / "Reviews").glob("*.md"):
        match = REVIEW.match(path.name)
        if not match or match["reviewer"].endswith(("request", "response")):
            continue
        try:
            found = VERDICT.search(path.read_text(encoding="utf-8", errors="replace"))
            mtime = path.stat().st_mtime
        except OSError:
            continue
        item = {"reviewer": match["reviewer"], "round": int(match["round"]),
                "verdict": found.group(1).upper() if found else "?", "file": path.name,
                "old": mtime < brief_time}
        reviews.setdefault(review_stage(match["stage"], match["reviewer"]), []).append(item)
    rows = []
    project_stages = list(STAGES)
    for key, label, owner, pattern, gate in project_stages:
        files = sorted(root.glob(pattern)) if pattern else []
        if key == "cad":
            files += [p for p in root.glob("Booth/03 CAD/v*/*.dwg") if re.fullmatch(r"v\d+", p.parent.name)]
        latest = {}
        for item in sorted(reviews.get(key, []), key=lambda r: r["round"]):
            latest[item["reviewer"]] = item
        verdicts = list(latest.values())
        if verdicts and all(v["verdict"] == "PASS" for v in verdicts):
            state = "passed"
        elif any(v["verdict"] == "BLOCKED" for v in verdicts):
            state = "blocked"
        elif verdicts:
            state = "in review"
        elif files:
            state = "in progress"
        else:
            state = "not started"
        old = key != "brief" and brief_time and (files or verdicts) and all(
            f.stat().st_mtime < brief_time for f in files) and all(v["old"] for v in verdicts)
        rows.append({"stage": key, "label": label, "owner": owner, "state": state, "gate": gate,
                     "files": len(files), "reviews": verdicts,
                     "round": max((v["round"] for v in verdicts), default=0),
                     "note": "older than the current brief (earlier booth?)" if old else
                     ("some reviews are older than the current brief" if any(v["old"] for v in verdicts) else "")})
    started = [r["state"] != "not started" for r in rows]
    for i, row in enumerate(rows):
        later = any(started[i + 1:])
        if row["state"] == "in progress" and later and row["stage"] in ("brief", "plan", "render"):
            row["state"] = "done"
        if row["gate"] and row["state"] in ("in progress", "passed", "done") and not later:
            if row["stage"] != "mood" or not reviews.get("mood"):
                row["state"] = "waiting for Nina"
                row["note"] = (row["note"] + "; " if row["note"] else "") + "Nina: " + row["gate"]
    groups = [
        ("direction", "1 Brief / reference / mood", ("brief", "references", "mood"), "G1 reference; G2 mood"),
        ("layout", "2 SketchUp layout", ("layout",), "GL approve layout"),
        ("concept", "3 SketchUp 3D / V-Ray", ("advice", "preview"), "G3 approve concept"),
        ("cad", "4 AutoCAD / spec_check", ("plan", "cad", "check"), "Technical check; G4 drawing approval follows"),
    ]
    stages = []
    for key, label, members, gate in groups:
        parts = [row for row in rows if row["stage"] in members]
        states = [row["state"] for row in parts]
        state = next((x for x in ("blocked", "in review", "waiting for Nina", "in progress") if x in states),
                     "done" if all(x in ("passed", "done") for x in states) else "not started")
        stages.append({"stage": key, "label": label, "owner": "team", "state": state, "gate": gate,
                       "files": sum(row["files"] for row in parts),
                       "reviews": [v for row in parts for v in row["reviews"]],
                       "round": max((row["round"] for row in parts), default=0),
                       "note": "; ".join(row["note"] for row in parts if row["note"]), "steps": parts})
    check = next(row for row in rows if row["stage"] == "check")
    stages.append({"stage": "release", "label": "5 Nina approval / release", "owner": "Nina",
                   "state": "waiting for Nina" if check["state"] in ("passed", "waiting for Nina") else "not started",
                   "gate": "G4 approve drawings; G5 release", "files": 0, "reviews": [], "round": 0,
                   "note": "Nina only: consult decisions.md for approvals. No automatic post-CAD 3D/render stage."})
    return {"project": str(root), "found": True, "stages": stages}


def main(argv=None):
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project")
    args = parser.parse_args(argv)
    data = board()
    if args.project:
        data["pipeline"] = pipeline(args.project)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
