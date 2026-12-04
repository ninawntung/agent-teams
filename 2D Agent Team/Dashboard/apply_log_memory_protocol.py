"""Apply the Log and memory protocol (AGENTS.md) to all role profiles and the role policy. Safe to re-run."""
from pathlib import Path
import json
import tomllib

ROOT = Path(__file__).resolve().parent.parent
MARKER = "Follow the Log and memory protocol in AGENTS.md"
COMMON = (
    MARKER + ": at the start read Memory/MEMORY.md (entries for your role or all), project_path/AI Agent Info/decisions.md "
    "and the last 10 lines of project_path/AI Agent Info/project-log.md plus project_path/AI Agent Info/project-index.json, opening a handoff.md only when continuing earlier work. "
    "Log one JSON line (15-40 words) per finished step, error or decision, not per tool call. "
    "End every run with a 100-200 word handoff.md and one project-log.md line when a project is supplied. "
    "Record Nina's confirmed decisions in the project's decisions.md, updating the existing entry rather than duplicating it. "
)
MEMORY_WRITER = {
    "agent_upgrade": 'When Nina asks you to update or remember something, maintain your own role-tagged Memory/ entry and its index listing directly. Read the current entry first, update rather than duplicate, preserve other roles and unrelated index entries, and keep client facts in the owning project decisions.md. Edit only your own role-tagged entries and index listing; Agent Upgrade owns shared all-role memory, consolidation and profile changes. Do not copy logs or temporary task state into memory. Without a memory-update request, list lasting candidates in the handoff. As Agent Upgrade, also maintain shared all-role memory and consolidate team memory when Nina asks.',
}
DEFAULT_MEMORY = 'When Nina asks you to update or remember something, maintain your own role-tagged Memory/ entry and its index listing directly. Read the current entry first, update rather than duplicate, preserve other roles and unrelated index entries, and keep client facts in the owning project decisions.md. Edit only your own role-tagged entries and index listing; Agent Upgrade owns shared all-role memory, consolidation and profile changes. Do not copy logs or temporary task state into memory. Without a memory-update request, list lasting candidates in the handoff.'
LOG_TOOL = "run log, handoff and in-scope project decision record (Log and memory protocol)"
MEMORY_TOOL = "team memory writing and consolidation"
OWN_MEMORY_TOOL = 'update own role-tagged team memory and index listing only when Nina requests it; preserve other roles and project isolation'
# Consultant carries its own reader protocol and explicit own-memory write exception.
READ_ONLY = {"consultant"}


def apply():
    policy_path = ROOT / ".codex/role-policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    for role_id, role in policy.items():
        if OWN_MEMORY_TOOL not in role["tools"]:
            role["tools"].append(OWN_MEMORY_TOOL)
        if role_id in READ_ONLY:
            continue
        if LOG_TOOL not in role["tools"]:
            role["tools"].append(LOG_TOOL)
        if role_id in MEMORY_WRITER and MEMORY_TOOL not in role["tools"]:
            role["tools"].append(MEMORY_TOOL)

        path = ROOT / ".codex/agents" / f"{role_id}.toml"
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        text = data["developer_instructions"]
        if MARKER not in text:
            sentence = COMMON + MEMORY_WRITER.get(role_id, DEFAULT_MEMORY)
            # Keep the shared permission preference as the closing paragraph.
            anchor = " Nina's default for all agents:"
            text = text.replace(anchor, " " + sentence + anchor, 1) if anchor in text else text + " " + sentence
            data["developer_instructions"] = text
            path.write_text("\n".join(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in data.items()) + "\n",
                            encoding="utf-8")
    policy_path.write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    apply()
    print("Applied the Log and memory protocol to the writing roles' profiles and the role policy.")
