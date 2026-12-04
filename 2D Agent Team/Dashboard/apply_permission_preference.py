"""Apply Nina's default permission preference to all local team agents."""
from pathlib import Path
import json
import tomllib

ROOT = Path(__file__).resolve().parent.parent
PREFERENCE = (
    "Nina's default for all agents: proceed with authorized work without asking for routine permission or repeated confirmation. "
    "Treat the request, established destination and prior authorization as permission for necessary in-scope reads, edits, saves and technical checks. "
    "Make reasonable reversible implementation choices and save directly. Ask only when missing information materially changes the deliverable, "
    "an action exceeds the authorized scope, or explicit approval is required for publishing, client contact or by the host/tool. "
    "Do not bypass host security or approval controls. This preference does not expand the selected role's scope."
)


def apply():
    policy = json.loads((ROOT / '.codex/role-policy.json').read_text(encoding='utf-8'))
    for role_id in policy:
        path = ROOT / '.codex/agents' / f'{role_id}.toml'
        data = tomllib.loads(path.read_text(encoding='utf-8'))
        if PREFERENCE not in data['developer_instructions']:
            data['developer_instructions'] += ' ' + PREFERENCE
            path.write_text('\n'.join(f'{key} = {json.dumps(value, ensure_ascii=False)}' for key, value in data.items()) + '\n', encoding='utf-8')

    for name in ['AGENTS.md', 'START HERE.md']:
        path = ROOT / name
        text = path.read_text(encoding='utf-8')
        if '## Default permission preference' not in text:
            text += '\n## Default permission preference\n\n' + PREFERENCE + '\n'
            path.write_text(text, encoding='utf-8')

    path = ROOT / 'CLAUDE.md'
    text = path.read_text(encoding='utf-8')
    text = text.replace('- Ask Nina before saving outside this team folder, unless the request names the destination.',
                        '- Use the requested or established output destination without asking again. Follow the default permission preference in AGENTS.md; required host/tool approvals still apply.')
    path.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    apply()
    print('Saved default permission preference for all six agents and team instructions.')
