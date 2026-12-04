"""Read-only live view of the 2D team: who is working now, for which Coordinator, and recent steps.

Sources (all written by agents, never by this module):
  Live/<agent>.json, Live/<agent>--<coordinator_NN>.json   current state (`agent_log.py status`)
  Logs/**/*.jsonl, Requests/*/log.jsonl                   finished steps (`agent_log.py event`)
  python Dashboard/live_status.py   prints the same data as JSON
"""
from datetime import datetime, timedelta
from pathlib import Path
import json
import re
import sys

TEAM = Path(__file__).resolve().parent.parent
COORDINATOR = "coordinator"
COORDINATOR_ID = re.compile(r"^coordinator_(\d{2,3})$")
STALE_MINUTES = 30          # a "working" status older than this is shown as stale
ACTIVE_MINUTES = 10         # a log event this recent counts as activity
OLD_EXTRA_MINUTES = 60      # extra done/idle cards for the same agent disappear after this
FEED_SIZE = 20

# Steps of the two checkbox workflows, shown on each Coordinator card.
WORKFLOWS = {
    "image_separation": [
        ("options", "1 Three options", "image_generator"),
        ("pick", "2 Nina picks (or more options)", "nina"),
        ("standards", "3 Info Provider brief", "info_provider"),
        ("separation", "4 Affinity / SVG separation", "affinity_designer|svg_designer"),
        ("review", "5 Nina review", "nina"),
    ],
    "logo_update": [
        ("checklist", "1 Excel Records reads checklist", "excel_records"),
        ("filing", "2 Logo Filing files logos", "logo_filing"),
        ("readback", "3 Excel Records updates status", "excel_records"),
        ("output", "4 Logo output (Logo Agent, live HTML)", "logo_agent"),
        ("review", "5 Nina final check in HTML", "nina"),
    ],
}


def coordinator_name(agent):
    match = COORDINATOR_ID.match(agent or "")
    return f"Coordinator {match.group(1)}" if match else ("Coordinator" if agent == COORDINATOR else "")


def visible_roles(policy):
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
    events = []
    for path in [*team.glob("Logs/*/*.jsonl"), *team.glob("Requests/*/log.jsonl")]:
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
    """All status files, grouped by agent id."""
    out = {}
    for path in (team / "Live").glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("agent"):
                out.setdefault(data["agent"], []).append(data)
        except (OSError, ValueError):
            continue
    return out


def _card(agent, name, status, event, windows, now):
    updated = _parse_time(status.get("updated"))
    age = _minutes(updated, now)
    state = status.get("state", "idle")
    if state == "working" and age is not None and age > STALE_MINUTES:
        state = "stale"
    event_age = _minutes(_parse_time(event.get("t")) if event else None, now)
    if state in ("idle", "done") and event_age is not None and event_age <= ACTIVE_MINUTES:
        state = "active"
    by = status.get("by", "")
    card = {
        "agent": agent, "name": name, "state": state, "task": status.get("task", ""),
        "stage": status.get("stage", ""), "workflow": status.get("workflow", ""),
        "project": status.get("project", ""), "by": by, "by_name": coordinator_name(by) or by,
        "updated": status.get("updated", ""), "age_min": age, "windows": windows,
        "coordinator": bool(coordinator_name(agent)),
        "last_event": {k: event.get(k, "") for k in ("t", "act", "result")} if event else None,
    }
    if card["coordinator"] and card["workflow"] in WORKFLOWS:
        steps = WORKFLOWS[card["workflow"]]
        keys = [key for key, _, _ in steps]
        current = keys.index(card["stage"]) if card["stage"] in keys else -1
        card["steps"] = [{"key": key, "label": label, "owner": owner,
                          "state": "done" if i < current else "current" if i == current else "todo"}
                         for i, (key, label, owner) in enumerate(steps)]
    return card


def board(team=TEAM, windows=None, coordinators=(), now=None):
    """Cards for every role, one per open or reporting Coordinator, and one per Coordinator an agent works for."""
    now = now or datetime.now()
    policy = visible_roles(roles(team))
    windows = windows or {}
    states = live_states(team)
    events = recent_events(team, now)
    last = {}
    for event in events:
        last.setdefault(event["agent"], event)
    coordinator_ids = sorted({*coordinators, *(a for a in states if COORDINATOR_ID.match(a))})
    names = {cid: coordinator_name(cid) for cid in coordinator_ids}
    names.update({k: v["name"] for k, v in policy.items()})
    cards = []
    for agent, name in names.items():
        entries = states.get(agent) or [{}]
        if len(entries) > 1:
            fresh = [s for s in entries if s.get("state") not in ("done", "idle") or
                     (_minutes(_parse_time(s.get("updated")), now) or 0) <= OLD_EXTRA_MINUTES]
            entries = fresh or sorted(entries, key=lambda s: s.get("updated", ""))[-1:]
        for status in entries:
            cards.append(_card(agent, name, status, last.get(agent), windows.get(agent, 0), now))
    order = {"working": 0, "blocked": 1, "waiting": 2, "active": 3, "stale": 4, "done": 5, "idle": 6}
    cards.sort(key=lambda c: (not c["coordinator"], order.get(c["state"], 9), c["name"], c["by"]))
    feed = [{"t": e.get("t", ""), "agent": e["agent"], "name": names.get(e["agent"], coordinator_name(e["agent"]) or e["agent"]),
             "act": e.get("act", ""), "result": e.get("result", "")} for e in events[:FEED_SIZE]]
    return {"updated": now.strftime("%Y-%m-%dT%H:%M:%S"), "cards": cards, "feed": feed}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(board(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
