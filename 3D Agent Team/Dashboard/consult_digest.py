"""Compact read-only digest of 3D team runs for the Consultant: tokens, time, logs, handoffs and memory.

Reading this digest costs far fewer tokens than opening every log, handoff and session file.
  python Dashboard/consult_digest.py                       last 7 days, all agents
  python Dashboard/consult_digest.py --agent autocad_drafter --days 30
  python Dashboard/consult_digest.py --request 20261120-124702-aab2551d
  python Dashboard/consult_digest.py --project "C:\\Clients\\Harbour"
Writes nothing (token figures are read fresh from the session files).
"""
from argparse import ArgumentParser
from datetime import datetime, timedelta
from pathlib import Path
import json
import os
import re
import sys

import token_usage

TEAM = token_usage.TEAM
MAX_RUNS = 20
SNIPPET = 90


def _short(text, limit=SNIPPET):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def handoff_lines(folder):
    """Return the Done/Open/Next lines of handoff.md, the 100-200 word run summary."""
    try:
        text = (folder / "handoff.md").read_text(encoding="utf-8")
    except OSError:
        return {}
    found = {}
    for key in ("Done", "Open", "Decisions", "Next", "Memory candidates"):
        match = re.search(rf"^\s*[-*]?\s*\**{key}:?\**:?\s*(.*)$", text, re.MULTILINE | re.IGNORECASE)
        if match and match.group(1).strip():
            found[key] = _short(match.group(1))
    return found


def log_summary(folder):
    """Count log.jsonl events and report failures/blocks and the last step."""
    try:
        lines = [json.loads(l) for l in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        return ""
    if not lines:
        return ""
    problems = sum(1 for l in lines if l.get("result") in ("fail", "blocked"))
    last = lines[-1]
    return f"{len(lines)} log steps, {problems} failed/blocked; last: {_short(last.get('act', ''), 50)} ({last.get('result', '')})"


def memory_lines(agent=None):
    """Index lines from Memory/MEMORY.md for the agent (or all agents)."""
    try:
        text = (TEAM / "Memory" / "MEMORY.md").read_text(encoding="utf-8")
    except OSError:
        return []
    out, section = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.strip().startswith("- ") and section and (agent is None or section in (agent, "all")):
            out.append(f"[{section}] {line.strip()[2:]}")
    return out


def build(agent=None, days=7, request=None, project=None, rows=None, now=None):
    rows = token_usage.collect() if rows is None else rows
    since = ((now or datetime.now()) - timedelta(days=days)).strftime("%Y-%m-%d")
    picked = []
    for row in rows:
        if request and row["request"] != request:
            continue
        if not request and row["date"][:10] < since:
            continue
        if agent and row["agent"] != agent:
            continue
        info = _read_json(TEAM / "Requests" / row["request"] / "request.json") if row["request"] != token_usage.NO_REQUEST else {}
        if project and os.path.normcase(info.get("project_path", "")) != os.path.normcase(project):
            continue
        picked.append((row, info))

    scope = request or f"last {days} days" + (f", {agent}" if agent else "") + (f", project {project}" if project else "")
    out = [f"# 3D team consult digest ({scope})", ""]
    summary = token_usage.summarize([r for r, _ in picked], days=days if not request else 36500, now=now)
    out += ["## Totals by agent", "",
            "| Agent | Engine | Runs | Minutes | New tokens | Total incl. cached | Cache hit | Est. cost |",
            "|---|---|---|---|---|---|---|---|"]
    for s in summary:
        cost = "" if s["est_cost_usd"] is None else f"${s['est_cost_usd']:.2f}"
        out.append(f"| {s['agent']} | {s['engine']} | {s['runs']} | {s['minutes']} | {s['new_tokens']:,} | "
                   f"{s['total']:,} | {s['cache_hit_pct']}% | {cost} |")
    if not summary:
        out.append("| (none) | | | | | | | |")

    out += ["", f"## Runs (newest first, up to {MAX_RUNS})", ""]
    for row, info in picked[:MAX_RUNS]:
        flag = " ⚠ heavy" if row.get("heavy") else ""
        out.append(f"- {row['date']} | {row['agent'] or token_usage.NO_REQUEST} | {row['engine']} | "
                   f"{row.get('minutes', 0)} min | {row['new_tokens']:,} new / {row['total']:,} total tokens | "
                   f"start-up {row['first_call_input']:,}{flag} | {row['request']}")
        if info.get("request"):
            out.append(f"  - Asked: {_short(info['request'])}")
        if info.get("project_path"):
            out.append(f"  - Project: {info['project_path']}")
        folder = TEAM / "Requests" / row["request"]
        for key, value in handoff_lines(folder).items():
            out.append(f"  - {key}: {value}")
        log = log_summary(folder)
        out.append(f"  - Log: {log}" if log else "  - Log: none recorded (run predates the log protocol or wrote none)")
    if len(picked) > MAX_RUNS:
        out.append(f"- …{len(picked) - MAX_RUNS} older runs not shown; narrow with --agent, --days or --request.")

    mem = memory_lines(agent)
    out += ["", "## Team memory index" + (f" ({agent} + all)" if agent else ""), ""]
    out += [f"- {m}" for m in mem] or ["- (no entries yet)"]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--request")
    parser.add_argument("--project")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    print(build(args.agent, args.days, args.request, args.project), end="")


if __name__ == "__main__":
    main()
