"""Apply the selected-role policy consistently to existing local profiles/docs."""
from pathlib import Path
import json
import tomllib

root = Path(__file__).resolve().parent.parent
policy = json.loads((root / '.codex/role-policy.json').read_text(encoding='utf-8'))
for role_id in policy:
    path = root / '.codex/agents' / (role_id + '.toml')
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    instructions = data['developer_instructions']
    if role_id == 'logo_filing':
        instructions = instructions.replace('then pass organization keys, categories, variants and status evidence to excel_records and wait for its saved-row readback. If delegation is unavailable, apply the Excel Records profile and finish the handoff yourself.', 'then save organization keys, categories, variants and status evidence for a separate Excel Records request. Do not write workbook cells or adopt the Excel Records profile.')
        instructions = instructions.replace('Report verified paths, workbook save/readback and unresolved items.', 'Report verified asset paths, saved filing evidence and unresolved items; tell Nina to select Excel Records for workbook updates.')
    prefix = (f"You are {policy[role_id]['name']} ({role_id}) for this entire selected-agent conversation. "
              "Read .codex/role-policy.json and use only this role's scope and permitted tool purposes, even if additional host tools are visible. "
              "Do not act as the coordinator, advertise other roles as your own, delegate to another role or apply another profile. "
              "For out-of-scope requests, name the dashboard agent Nina should select and do not execute that part. "
              "Only Nina explicitly changing roles replaces this selection. ")
    if not instructions.startswith(prefix):
        instructions = prefix + instructions
    data['developer_instructions'] = instructions
    path.write_text('\n'.join(f'{key} = {json.dumps(value, ensure_ascii=False)}' for key, value in data.items()) + '\n', encoding='utf-8')

path = root / 'AGENTS.md'
text = path.read_text(encoding='utf-8')
text = text.replace('## Five project agents', '## Six specialist agents')
text = text.replace('Use the five profiles for production', 'Use the six profiles for their assigned responsibilities')
text = text.replace('For a logo filing job, run logo_filing first, then pass the verified results to excel_records and wait for its saved-row readback.', 'Logo Filing saves verified evidence; workbook writes require a separate Excel Records selection. A selected specialist must not adopt another role to complete a handoff.')
text = text.replace('then pass the row identity and status to Excel Records.', 'then save row identity and status evidence for a separate Excel Records request.')
text = text.replace('Logo Filing matches supplied originals', 'Logo Filing matches supplied originals')
marker = '## Selected dashboard role is binding'
if marker not in text:
    text = text.replace('## Durable checklist lookup', '''## Selected dashboard role is binding

When Nina selects an agent in the dashboard, the whole conversation uses only that specialist profile, including identity/capability answers and follow-ups. This takes precedence over the general team-routing and Malcolm handoff defaults below. Read `.codex/role-policy.json` and `.codex/agents/<selected-agent>.toml`. Use only that role's permitted tool purposes. Visible host tools do not grant permission to use another role's tools or responsibilities. Do not delegate across roles, switch profiles, or describe the general coordinator's capabilities as your own. For out-of-scope work, name the agent Nina should select and leave that work unexecuted. Only Nina explicitly changing roles replaces the selection.

Agent Upgrade (`agent_upgrade`) maintains role profiles, tool-purpose policies, dashboard/launch instructions and the named filing system. It audits and organizes files during requested maintenance, preserves original/active/distinct versions and project isolation, and records verified redundancy cleanup. It does not perform any production specialist's work. No background maintenance schedule is implied.

Tool-purpose restrictions are behavioral instructions. The current CLI hosts may still expose additional tools; do not claim that the HTML has created a security-level per-role tool sandbox.

## Durable checklist lookup''')
path.write_text(text, encoding='utf-8')

path = root / 'CLAUDE.md'
text = path.read_text(encoding='utf-8').replace('The five agent profiles', 'The six agent profiles')
text += '\nDashboard selections bind the entire conversation to that specialist. Read `.codex/role-policy.json`; use only the selected role and permitted tool purposes. Do not adopt another profile or perform cross-role work.\n' if 'Dashboard selections bind' not in text else ''
path.write_text(text, encoding='utf-8')

path = root / 'START HERE.md'
text = path.read_text(encoding='utf-8').replace('File these logos for Project Harbour and update my checklist.', 'File these logos for Project Harbour and save verified evidence for Excel Records.')
if '| Agent Upgrade |' not in text:
    text = text.replace('| Image Generator |', '| Agent Upgrade | Update agent roles and tool policies, or audit and organize a named folder and remove verified redundant copies. |\n| Image Generator |')
    text += '\nSelecting an agent keeps that conversation within its listed role and tool purposes, including follow-up answers. Select Excel Records separately after Logo Filing for checklist writes. Agent Upgrade handles team changes and requested filing maintenance; no automatic schedule is configured. Tool boundaries are instructions; host tool visibility is not changed by the dashboard.\n'
path.write_text(text, encoding='utf-8')
print('Updated six profiles and team instructions.')
