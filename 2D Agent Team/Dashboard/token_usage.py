"""Token usage per Astra request, read from the session files Codex and Claude Code already save.

Agents never record their own usage. This script scans:
  Codex:  ~/.codex/sessions/**/rollout-*.jsonl whose session folder (cwd) is this team folder
  Claude: ~/.claude/projects/<team folder name>/**/*.jsonl
Each request is found by its "Requests/<id>/request.json" path in the user message the dashboard
sends; usage after that message (until the next request) belongs to that request.

Writes Requests/<id>/usage.json per run and rewrites Logs/usage.csv (derived data, safe to delete).
Run:  python Dashboard/token_usage.py
"""
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
import csv
import json
import os
import re

TEAM = Path(__file__).resolve().parent.parent
CODEX_ROOT = Path.home() / ".codex" / "sessions"
CLAUDE_ROOT = Path.home() / ".claude" / "projects"
PRICES = Path(__file__).with_name("prices.json")
REQUEST_RE = re.compile(r"Requests[/\\]+(\d{8}-\d{6}-[0-9a-f]{8})[/\\]+request\.json")
KINDS = ("fresh_input", "cache_read", "cache_write", "output", "reasoning")
NO_REQUEST = "(no request)"
HEAVY_FACTOR = 2


def _lines(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def _local(ts):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except (AttributeError, ValueError):
        return None


def _text(content):
    """Typed text only: tool results and file reads that mention request paths are ignored."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content
                        if isinstance(b, dict) and b.get("type") in ("text", "input_text"))
    return ""


def _request_in(content):
    found = REQUEST_RE.findall(_text(content))
    return found[-1] if found else None


# ---------- Codex ----------

def codex_files(team=TEAM, root=CODEX_ROOT):
    wanted = os.path.normcase(str(team))
    for path in sorted(root.glob("*/*/*/*.jsonl")):
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                first = json.loads(handle.readline())
        except (OSError, ValueError):
            continue
        if first.get("type") == "session_meta" and \
                os.path.normcase((first.get("payload") or {}).get("cwd", "")) == wanted:
            yield path


def parse_codex(path):
    """Yield (time, request id or None, model, session id, usage dict) per model response."""
    current = model = session = None
    seen = set()
    for d in _lines(path):
        kind, p = d.get("type"), d.get("payload") or {}
        if kind == "session_meta":
            session = p.get("id")
        elif kind == "event_msg" and p.get("type") == "thread_settings_applied":
            model = (p.get("thread_settings") or {}).get("model") or model
        elif kind == "turn_context":
            model = p.get("model") or model
        elif kind == "response_item" and p.get("type") == "message" and p.get("role") == "user":
            current = _request_in(p.get("content")) or current
        elif kind == "event_msg" and p.get("type") == "item_completed" and \
                (p.get("item") or {}).get("type") == "UserMessage":
            current = _request_in(p["item"].get("content")) or current
        elif kind == "token_usage_record":
            key = p.get("response_id") or (p.get("turn_id"), d.get("ordinal"))
            u = p.get("usage") or {}
            if key in seen or not u:
                continue
            seen.add(key)
            cached, written = u.get("cached_input_tokens", 0), u.get("cache_write_input_tokens", 0)
            # OpenAI counts cached tokens inside input_tokens; split them out.
            yield _local(d.get("timestamp")), current, model or "codex", session, {
                "fresh_input": max(u.get("input_tokens", 0) - cached - written, 0),
                "cache_read": cached, "cache_write": written,
                "output": u.get("output_tokens", 0), "reasoning": u.get("reasoning_output_tokens", 0)}


# ---------- Claude ----------

def claude_dir(team=TEAM, root=CLAUDE_ROOT):
    return root / re.sub(r"[^A-Za-z0-9]", "-", str(team))


def parse_claude(path, inherited=None):
    """Yield (time, request id or None, model, session id, usage dict) per API response.

    inherited: callable(time) -> request id, used by subagent files whose prompt has no request path.
    """
    current, first = None, True
    responses = {}
    for d in _lines(path):
        when = _local(d.get("timestamp"))
        if first and inherited and when:
            current, first = inherited(when), False
        message = d.get("message") or {}
        if d.get("type") == "user" and not d.get("isMeta"):
            current = _request_in(message.get("content")) or current
        elif d.get("type") == "assistant" and message.get("usage") and message.get("model") != "<synthetic>":
            u = message["usage"]
            # One response is split over several lines that repeat its usage: keep the last copy.
            responses[message.get("id") or d.get("uuid")] = (when, current, message.get("model"), d.get("sessionId"), {
                "fresh_input": u.get("input_tokens", 0) or 0,
                "cache_read": u.get("cache_read_input_tokens", 0) or 0,
                "cache_write": u.get("cache_creation_input_tokens", 0) or 0,
                "output": u.get("output_tokens", 0) or 0,
                "reasoning": (u.get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0})
    yield from responses.values()


def claude_records(team=TEAM, root=CLAUDE_ROOT):
    folder = claude_dir(team, root)
    if not folder.is_dir():
        return
    timelines = {}
    for path in sorted(folder.glob("*.jsonl")):
        records = list(parse_claude(path))
        timelines[path.stem] = sorted((r[0], r[1]) for r in records if r[0] and r[1])
        yield from records
    for path in sorted(folder.glob("*/subagents/*.jsonl")):
        timeline = timelines.get(path.parent.parent.name, [])

        def inherited(when, timeline=timeline):
            earlier = [req for t, req in timeline if t <= when]
            return earlier[-1] if earlier else None
        yield from parse_claude(path, inherited)


# ---------- Totals ----------

def load_prices(path=PRICES):
    try:
        return {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}


def estimate(model_tokens, prices):
    """model_tokens: {model: {kind: n}}. Returns USD or None when any used model has no price."""
    total = 0.0
    for model, tokens in model_tokens.items():
        rate = prices.get(model) or {}
        parts = [("fresh_input", "input"), ("cache_read", "cache_read"), ("cache_write", "cache_write"), ("output", "output")]
        for kind, price_key in parts:
            if tokens.get(kind):
                if rate.get(price_key) is None:
                    return None
                total += tokens[kind] * rate[price_key] / 1_000_000
    return round(total, 4)


def collect(team=TEAM, codex_root=CODEX_ROOT, claude_root=CLAUDE_ROOT, prices=None):
    prices = load_prices() if prices is None else prices
    runs = {}

    def add(engine, record):
        when, request, model, session, usage = record
        if request:
            key = request
        else:  # unattributed usage is grouped per day and engine
            key = f"{NO_REQUEST} {when:%Y-%m-%d} {engine}" if when else f"{NO_REQUEST} {engine}"
        run = runs.setdefault(key, {"request": request or NO_REQUEST, "engine": engine, "start": None,
                                    "end": None, "calls": 0, "sessions": set(),
                                    "by_model": defaultdict(lambda: dict.fromkeys(KINDS, 0)),
                                    "first_call_input": None})
        run["calls"] += 1
        run["sessions"].add(session)
        for kind in KINDS:
            run["by_model"][model][kind] += usage[kind]
        # Context loaded by the earliest call = instructions + memory read at start-up.
        if when and (run["start"] is None or when < run["start"]):
            run["start"] = when
            run["first_call_input"] = usage["fresh_input"] + usage["cache_read"] + usage["cache_write"]
        if when and (run["end"] is None or when > run["end"]):
            run["end"] = when

    for path in codex_files(team, codex_root):
        for record in parse_codex(path):
            add("codex", record)
    for record in claude_records(team, claude_root):
        add("claude", record)

    rows = []
    for run in runs.values():
        tokens = dict.fromkeys(KINDS, 0)
        for per_model in run["by_model"].values():
            for kind in KINDS:
                tokens[kind] += per_model[kind]
        request_file = team / "Requests" / run["request"] / "request.json"
        agent = ""
        if run["request"] != NO_REQUEST:
            try:
                agent = json.loads(request_file.read_text(encoding="utf-8")).get("agent", "")
            except (OSError, ValueError):
                agent = ""
        input_total = tokens["fresh_input"] + tokens["cache_read"] + tokens["cache_write"]
        rows.append({
            "date": run["start"].strftime("%Y-%m-%d %H:%M") if run["start"] else "",
            "end": run["end"].strftime("%Y-%m-%d %H:%M") if run["end"] else "",
            # Time from the first to the last model response: the agent's working time for this request.
            "minutes": round((run["end"] - run["start"]).total_seconds() / 60, 1) if run["start"] and run["end"] else 0.0,
            "request": run["request"], "agent": agent, "engine": run["engine"],
            "models": ", ".join(sorted(run["by_model"])), "calls": run["calls"],
            "sessions": len(run["sessions"] - {None}),
            **tokens,
            "total": input_total + tokens["output"],
            "new_tokens": tokens["fresh_input"] + tokens["cache_write"] + tokens["output"],
            "cache_hit_pct": round(100 * tokens["cache_read"] / input_total, 1) if input_total else 0.0,
            "first_call_input": run["first_call_input"] or 0,
            "est_cost_usd": estimate(run["by_model"], prices),
            "heavy": False,
        })
    rows.sort(key=lambda r: r["date"], reverse=True)
    flag_heavy(rows)
    return rows


def flag_heavy(rows):
    by_agent = defaultdict(list)
    for row in rows:
        if row["agent"]:
            by_agent[row["agent"]].append(row["total"])
    for row in rows:
        totals = by_agent.get(row["agent"], [])
        row["heavy"] = len(totals) >= 3 and row["total"] > HEAVY_FACTOR * median(totals)


def summarize(rows, days=7, now=None):
    since = ((now or datetime.now()) - timedelta(days=days)).strftime("%Y-%m-%d")
    groups = defaultdict(lambda: {"runs": 0, "minutes": 0.0, "total": 0, "new_tokens": 0, "cache_read": 0, "input": 0, "cost": 0.0, "cost_known": True})
    for row in rows:
        if row["date"][:10] < since:
            continue
        g = groups[row["agent"] or NO_REQUEST, row["engine"]]
        g["runs"] += 1
        g["total"] += row["total"]
        g["minutes"] += row.get("minutes", 0.0)
        g["new_tokens"] += row["new_tokens"]
        g["cache_read"] += row["cache_read"]
        g["input"] += row["fresh_input"] + row["cache_read"] + row["cache_write"]
        if row["est_cost_usd"] is None:
            g["cost_known"] = False
        else:
            g["cost"] += row["est_cost_usd"]
    return [{"agent": agent, "engine": engine, "runs": g["runs"], "minutes": round(g["minutes"], 1), "total": g["total"], "new_tokens": g["new_tokens"],
             "avg_per_run": round(g["total"] / g["runs"]) if g["runs"] else 0,
             "cache_hit_pct": round(100 * g["cache_read"] / g["input"], 1) if g["input"] else 0.0,
             "est_cost_usd": round(g["cost"], 2) if g["cost_known"] else None}
            for (agent, engine), g in sorted(groups.items(), key=lambda item: -item[1]["total"])]


def percentage_report(rows, days=7, now=None):
    """Rank agents and runs by their share of all recorded usage in one time window."""
    now = now or datetime.now()
    since = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M")
    until = now.strftime("%Y-%m-%d %H:%M")
    recent = [dict(row) for row in rows if since <= row["date"] <= until]
    total = sum(row["total"] for row in recent)
    groups = {}
    for row in recent:
        row["usage_pct"] = round(100 * row["total"] / total, 2) if total else 0.0
        agent = row["agent"] or NO_REQUEST
        group = groups.setdefault(agent, {"agent": agent, "runs": 0, "total": 0, "minutes": 0.0})
        group["runs"] += 1
        group["total"] += row["total"]
        group["minutes"] += row.get("minutes", 0.0)
    ranking = sorted(groups.values(), key=lambda group: (-group["total"], group["agent"]))
    for position, group in enumerate(ranking, 1):
        group["rank"] = position
        group["usage_pct"] = round(100 * group["total"] / total, 2) if total else 0.0
        group["minutes"] = round(group["minutes"], 1)
    recent.sort(key=lambda row: row["date"], reverse=True)
    return {"ranking": ranking, "recent_runs": recent}


CSV_FIELDS = ["date", "end", "minutes", "request", "agent", "engine", "models", "calls", "sessions", *KINDS, "total", "new_tokens",
              "cache_hit_pct", "first_call_input", "est_cost_usd", "heavy"]


def save(rows, team=TEAM):
    for row in rows:
        folder = team / "Requests" / row["request"]
        if row["request"] != NO_REQUEST and folder.is_dir():
            text = json.dumps(row, ensure_ascii=False, indent=2) + "\n"
            target = folder / "usage.json"
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                target.write_text(text, encoding="utf-8")
    logs = team / "Logs"
    logs.mkdir(exist_ok=True)
    temp = logs / "usage.csv.tmp"
    with open(temp, "w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp, logs / "usage.csv")


def refresh(team=TEAM):
    rows = collect(team)
    save(rows, team)
    return {"runs": rows, "summary": summarize(rows), **percentage_report(rows),
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M")}


if __name__ == "__main__":
    result = refresh()
    print(f"{len(result['runs'])} runs. Saved Logs/usage.csv and Requests/<id>/usage.json.")
    for s in result["summary"]:
        cost = "n/a" if s["est_cost_usd"] is None else f"${s['est_cost_usd']}"
        print(f"  {s['agent']:<20} {s['engine']:<6} runs {s['runs']:>3}  tokens {s['total']:>10,}  "
              f"avg {s['avg_per_run']:>9,}  cache {s['cache_hit_pct']:>5}%  cost {cost}")
