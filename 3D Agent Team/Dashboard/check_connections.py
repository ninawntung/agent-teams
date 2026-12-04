"""Quick check of the app connections the team needs: AutoCAD, FreeCAD, Blender and Revit.

  python Dashboard/check_connections.py                       check all apps
  python Dashboard/check_connections.py --apps autocad,blender --by coordinator
  python Dashboard/check_connections.py --record blender ready "protocol 16 via MCP" --by agent_upgrade

Looks only from the outside (is the app open, is its connection server listening, is the
add-on on disk the expected version, does OmniBridge see AutoCAD). It never sends commands
to an app. Results go to Live/connections.json for the dashboard. Agent Upgrade adds deeper
checks through the MCP tools and records them with --record.
"""
from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import uuid

import psutil

TEAM = Path(__file__).resolve().parent.parent
CONFIG = Path(__file__).with_name("connections.json")
RESULT = TEAM / "Live" / "connections.json"
STATES = ("ready", "app closed", "server off", "update needed", "not found", "unknown")


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))["apps"]


def started(names):
    """Earliest start time of the app's processes, or None when it is not running."""
    wanted = {n.lower() for n in names}
    times = []
    for proc in psutil.process_iter(["name", "create_time"]):
        try:
            if (proc.info["name"] or "").lower() in wanted:
                times.append(proc.info["create_time"])
        except psutil.Error:
            continue
    return min(times) if times else None


def listening(port):
    try:
        return any(c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN
                   for c in psutil.net_connections(kind="tcp"))
    except (psutil.Error, OSError):
        return None


def addon_version(spec):
    path = Path(os.path.expandvars(spec["addon_version_file"]))
    try:
        match = re.search(spec["addon_version_pattern"], path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None, path
    return (match.group(1) if match else None), path


def omnibridge_sees(app_id):
    exe = shutil.which("omnibridge")
    if not exe:
        return None, "OmniBridge is not installed"
    try:
        out = subprocess.run([exe, "apps"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"omnibridge apps failed: {error}"
    for line in out.splitlines():
        parts = line.split(None, 1)
        if parts and parts[0] == app_id:
            return (len(parts) > 1 and parts[1].strip().startswith("running")), parts[1].strip() if len(parts) > 1 else ""
    return None, f"{app_id} not listed by OmniBridge"


def check(app_id, spec):
    item = {"app": app_id, "name": spec["name"], "connection": spec["connection"], "used_by": spec.get("used_by", []),
            "state": "unknown", "detail": "", "action": ""}
    if "executable" in spec:
        exe = Path(os.path.expandvars(spec["executable"]))
        if exe.is_file():
            item.update(state="ready", detail=f"{exe.name} found; runs headless, the app need not be open.")
        else:
            item.update(state="not found", detail=f"Not found: {exe}", action=spec.get("action_missing", ""))
        return item
    since = started(spec["process"])
    is_open = since is not None
    version, version_path = (None, None)
    if "addon_version_file" in spec:
        version, version_path = addon_version(spec)
        item["addon"] = version or "missing"
        item["expected"] = spec["expected"]
    if version_path is not None and version is None:
        item.update(state="not found", detail=f"Add-on not found at {version_path}", action=spec.get("update_hint", ""))
        return item
    outdated = version is not None and version != spec["expected"]
    if not is_open:
        item.update(state="app closed", detail=f"{spec['name']} is not open.", action=f"Open {spec['name']}.")
    elif "omnibridge_id" in spec:
        seen, text = omnibridge_sees(spec["omnibridge_id"])
        if seen:
            item.update(state="ready", detail="OmniBridge sees AutoCAD running. A drawing must be open and AutoCAD idle.")
        else:
            item.update(state="server off" if seen is False else "unknown", detail=text,
                        action="Wait until AutoCAD finishes loading, open a drawing, press Esc if a command is active.")
    elif "port" in spec:
        port_open = listening(spec["port"])
        if port_open:
            item.update(state="ready", detail=f"Connection server listening on port {spec['port']}.")
        elif port_open is False:
            item.update(state="server off", detail=f"Nothing listening on port {spec['port']}.", action=spec.get("start_hint", ""))
        else:
            item.update(state="unknown", detail="Could not read open ports.")
    else:
        item.update(state="ready", detail=f"{spec['name']} is open. Agent Upgrade confirms the MCP link with its diagnostics tool.")
    try:
        restart_due = is_open and version_path is not None and version_path.stat().st_mtime > since
    except OSError:
        restart_due = False
    if restart_due and not outdated and item["state"] == "ready":
        item.update(state="update needed",
                    detail=f"The add-on was updated after {spec['name']} started, so the old one is still loaded.",
                    action=f"Restart {spec['name']}.")
    if outdated and item["state"] in ("ready", "app closed"):
        item.update(state="update needed",
                    detail=f"Add-on protocol {version}, expected {spec['expected']}. " + item["detail"],
                    action=spec.get("update_hint", ""))
    return item


def save(result):
    RESULT.parent.mkdir(exist_ok=True)
    temp = RESULT.with_name(f"{RESULT.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, RESULT)


def previous():
    try:
        return json.loads(RESULT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"apps": []}


def run(apps=None, by=""):
    config = load_config()
    chosen = [a for a in (apps or config) if a in config]
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    fresh = {a: dict(check(a, config[a]), checked=now, by=by or "dashboard") for a in chosen}
    merged = [fresh.get(item["app"], item) for item in previous().get("apps", []) if item.get("app") in config]
    merged += [item for app, item in fresh.items() if app not in {m["app"] for m in merged}]
    merged.sort(key=lambda i: list(config).index(i["app"]))
    result = {"checked": now, "apps": merged}
    save(result)
    return result


def record(app, state, detail, by):
    config = load_config()
    if app not in config or state not in STATES:
        raise ValueError(f"app must be one of {', '.join(config)}; state one of {', '.join(STATES)}")
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    data = previous()
    apps = [i for i in data.get("apps", []) if i.get("app") != app]
    apps.append({"app": app, "name": config[app]["name"], "connection": config[app]["connection"],
                 "used_by": config[app].get("used_by", []), "state": state, "detail": detail, "action": "",
                 "checked": now, "by": by or "agent_upgrade"})
    apps.sort(key=lambda i: list(config).index(i["app"]))
    result = {"checked": now, "apps": apps}
    save(result)
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apps", help="comma-separated: autocad,blender_headless,blender,freecad,revit")
    parser.add_argument("--by", default="")
    parser.add_argument("--record", nargs=3, metavar=("APP", "STATE", "DETAIL"))
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.record:
            result = record(*args.record, args.by)
        else:
            result = run([a.strip() for a in args.apps.split(",")] if args.apps else None, args.by)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    for item in result["apps"]:
        line = f"{item['name']:8} {item['state']:13} {item['detail']}"
        print(line + (f"  -> {item['action']}" if item.get("action") else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
