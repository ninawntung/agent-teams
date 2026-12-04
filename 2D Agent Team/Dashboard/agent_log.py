"""Append 2D team run-log lines, project-log lines and live status in the agreed format.

Event line (per finished step, error or decision):
  python Dashboard/agent_log.py event --agent affinity_designer --act "saved layered master" \
      --result ok --files "C:\\path\\banner-v03.af" --next "export review PDF" --folder "<request folder>"

Project line (once per run, when a project is supplied):
  python Dashboard/agent_log.py project --project "C:\\Clients\\Harbour" --agent affinity_designer \
      --summary "banner v03 saved, review PDF exported" --handoff "<request folder>\\handoff.md"

Live status (shown on the dashboard board; set when work starts, waits, is blocked or ends):
  python Dashboard/agent_log.py status --agent image_generator --state working --task "three banner options" \
      --stage options --workflow image_separation --project "C:\\Clients\\Harbour" --by coordinator_01
  A Coordinator uses its numbered id (coordinator_01, coordinator_02 ...) for its own status and for --by,
  so two Coordinators running at the same time each keep their own card for the same agent.

Without --folder, the event goes to Logs/YYYY-MM/YYYY-MM-DD-<agent>.jsonl in the team folder.
"""
from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
import json
import os
import sys
import uuid

TEAM = Path(__file__).resolve().parent.parent
RESULTS = ("ok", "fail", "blocked", "pending")
STATES = ("working", "waiting", "blocked", "done", "idle")
STAGES = ("options", "pick", "standards", "separation", "assembly", "review",
          "checklist", "filing", "readback", "output", "release", "team")
WORKFLOWS = ("image_separation", "logo_update", "general")
MAX_TASK_WORDS = 20
MAX_EVENT_WORDS = 40
MAX_PROJECT_WORDS = 30

def words(*parts):
    return sum(len(str(p).split()) for p in parts if p)


def _role_id(value, label):
    if not value or not value.replace("_", "").isalnum():
        raise ValueError(f"{label} must be a role id such as affinity_designer or coordinator_01")


def status_path(agent, by=""):
    """Live/<agent>.json, or Live/<agent>--<by>.json when a Coordinator runs the agent."""
    name = agent if not by or by == agent else f"{agent}--{by}"
    return TEAM / "Live" / f"{name}.json"


def write_status(agent, state, task="", stage="", project="", by="", workflow="", now=None):
    """Overwrite the agent's current state for the dashboard board."""
    if state not in STATES:
        raise ValueError(f"state must be one of {', '.join(STATES)}")
    if stage and stage not in STAGES:
        raise ValueError(f"stage must be one of {', '.join(STAGES)}")
    if workflow and workflow not in WORKFLOWS:
        raise ValueError(f"workflow must be one of {', '.join(WORKFLOWS)}")
    if words(task) > MAX_TASK_WORDS:
        raise ValueError(f"Keep the task to {MAX_TASK_WORDS} words.")
    _role_id(agent, "agent")
    if by:
        _role_id(by, "by")
    now = now or datetime.now()
    data = {"agent": agent, "state": state, "task": task, "stage": stage, "workflow": workflow,
            "project": project, "by": by, "updated": now.strftime("%Y-%m-%dT%H:%M:%S")}
    path = status_path(agent, by)
    path.parent.mkdir(exist_ok=True)
    temp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)
    return path


def event_path(agent, folder=None, now=None):
    if folder:
        return Path(folder) / "log.jsonl"
    now = now or datetime.now()
    return TEAM / "Logs" / now.strftime("%Y-%m") / f"{now:%Y-%m-%d}-{agent}.jsonl"


def write_event(agent, act, result, files=(), next_step="", folder=None, now=None):
    if result not in RESULTS:
        raise ValueError(f"result must be one of {', '.join(RESULTS)}")
    if words(act, next_step) > MAX_EVENT_WORDS:
        raise ValueError(f"Keep act + next to {MAX_EVENT_WORDS} words; put detail in handoff.md.")
    now = now or datetime.now()
    line = {"t": now.strftime("%Y-%m-%dT%H:%M"), "agent": agent, "act": act, "result": result,
            "files": list(files), "next": next_step}
    path = event_path(agent, folder, now)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(line, ensure_ascii=False) + "\n")
    return path


def write_project_line(project, agent, summary, handoff="", now=None):
    project = Path(project)
    if not project.is_dir():
        raise ValueError("Project folder does not exist.")
    if words(summary) > MAX_PROJECT_WORDS:
        raise ValueError(f"Keep the project summary to {MAX_PROJECT_WORDS} words.")
    now = now or datetime.now()
    if (project / "project-log.md").exists():
        raise ValueError("Legacy project-log.md is still at the project root; migrate it to AI Agent Info before appending.")
    info = project / "AI Agent Info"
    info.mkdir(exist_ok=True)
    path = info / "project-log.md"
    new = not path.exists()
    with path.open("a", encoding="utf-8") as out:
        if new:
            out.write("# Project log\n\nOne line per agent run, newest last. Details are in each handoff.\n\n")
        out.write(f"- {now:%Y-%m-%d %H:%M} | {agent} | {summary} | {handoff}\n")
    return path


def main(argv=None):
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="kind", required=True)
    ev = sub.add_parser("event")
    ev.add_argument("--agent", required=True)
    ev.add_argument("--act", required=True)
    ev.add_argument("--result", required=True, choices=RESULTS)
    ev.add_argument("--files", nargs="*", default=[])
    ev.add_argument("--next", default="")
    ev.add_argument("--folder")
    pr = sub.add_parser("project")
    pr.add_argument("--project", required=True)
    pr.add_argument("--agent", required=True)
    pr.add_argument("--summary", required=True)
    pr.add_argument("--handoff", default="")
    st = sub.add_parser("status")
    st.add_argument("--agent", required=True)
    st.add_argument("--state", required=True, choices=STATES)
    st.add_argument("--task", default="")
    st.add_argument("--stage", default="", choices=("",) + STAGES)
    st.add_argument("--workflow", default="", choices=("",) + WORKFLOWS)
    st.add_argument("--project", default="")
    st.add_argument("--by", default="")
    args = parser.parse_args(argv)
    try:
        if args.kind == "event":
            path = write_event(args.agent, args.act, args.result, args.files, args.next, args.folder)
        elif args.kind == "status":
            path = write_status(args.agent, args.state, args.task, args.stage, args.project, args.by, args.workflow)
        else:
            path = write_project_line(args.project, args.agent, args.summary, args.handoff)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
