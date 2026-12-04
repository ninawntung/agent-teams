# Astra team rules for Claude

This team was written for Codex. When Claude runs it, follow the same rules:

@AGENTS.md

## Notes for Claude
- The nine agent profiles are in `.codex/agents/*.toml`. Read the profile named in the request and apply its `developer_instructions` yourself in this chat.
- Team skills are in `.agents/skills/<name>/SKILL.md`. Read them when a profile points to them.
- The Affinity skills listed in AGENTS.md are also installed as Claude skills. Use the Affinity connection for native Affinity saves.
- Follow the Log and memory protocol in AGENTS.md. Claude Code's own auto-memory is personal to this machine; team knowledge goes in `Memory/` (each agent updates its own role-tagged entries and index listing when Nina asks; Agent Upgrade handles shared rules and consolidation) and client decisions in the project's `decisions.md`.
- Use the requested or established output destination without asking again. Follow the default permission preference in AGENTS.md; required host/tool approvals still apply.

Dashboard selections bind the entire conversation to that specialist. Read `.codex/role-policy.json`; use only the selected role and permitted tool purposes. Do not adopt another profile or perform cross-role work.
