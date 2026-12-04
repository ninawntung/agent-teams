import json
from datetime import datetime
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import agent_log
import app as dashboard

NOW = datetime(2026, 11, 20, 14, 5)


class AgentLogTests(unittest.TestCase):
    def test_event_goes_to_request_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            path = agent_log.write_event('affinity_designer', 'saved layered master', 'ok',
                                         ['C:\\x\\banner-v03.af'], 'export review PDF', folder, NOW)
            self.assertEqual(path, Path(folder) / 'log.jsonl')
            line = json.loads(path.read_text(encoding='utf-8').strip())
            self.assertEqual(line['t'], '2026-11-20T14:05')
            self.assertEqual(line['result'], 'ok')

    def test_event_without_folder_goes_to_monthly_logs(self):
        with tempfile.TemporaryDirectory() as root, patch.object(agent_log, 'TEAM', Path(root)):
            path = agent_log.write_event('svg_designer', 'rebuilt headline', 'ok', now=NOW)
            self.assertEqual(path, Path(root) / 'Logs/2026-11/2026-11-20-svg_designer.jsonl')

    def test_rejects_long_or_invalid_events(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                agent_log.write_event('x', ' '.join(['word'] * 41), 'ok', folder=folder)
            with self.assertRaises(ValueError):
                agent_log.write_event('x', 'act', 'done', folder=folder)

    def test_project_line_appends_with_header_once(self):
        with tempfile.TemporaryDirectory() as project:
            agent_log.write_project_line(project, 'excel_records', 'updated 4 rows', 'h1.md', NOW)
            path = agent_log.write_project_line(project, 'logo_filing', 'filed 3 logos', 'h2.md', NOW)
            self.assertEqual(path, Path(project) / 'AI Agent Info/project-log.md')
            self.assertFalse((Path(project) / 'project-log.md').exists())
            text = path.read_text(encoding='utf-8')
            self.assertEqual(text.count('# Project log'), 1)
            self.assertIn('- 2026-11-20 14:05 | logo_filing | filed 3 logos | h2.md', text)


    def test_root_legacy_log_requires_migration_without_forking_history(self):
        with tempfile.TemporaryDirectory() as project:
            legacy = Path(project) / 'project-log.md'
            legacy.write_text('Existing client history', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'migrate'):
                agent_log.write_project_line(project, 'agent_upgrade', 'test')
            self.assertEqual(legacy.read_text(), 'Existing client history')
            self.assertFalse((Path(project) / 'AI Agent Info/project-log.md').exists())


class ProtocolWiringTests(unittest.TestCase):
    def test_every_profile_and_policy_has_protocol(self):
        for role_id, role in dashboard.load_roles().items():
            profile = tomllib.loads((dashboard.TEAM / '.codex/agents' / f'{role_id}.toml').read_text(encoding='utf-8'))
            text = profile['developer_instructions']
            self.assertEqual(text.count('Follow the Log and memory protocol in AGENTS.md'), 1)
            self.assertTrue(text.rstrip().endswith("does not expand the selected role's scope."))
            self.assertTrue(any('Log and memory protocol' in t for t in role['tools']))
            writes_memory = 'team memory writing and consolidation' in role['tools']
            self.assertEqual(writes_memory, role_id == 'agent_upgrade')
            self.assertTrue(any('update own role-tagged team memory' in t for t in role['tools']))
            self.assertIn('maintain your own role-tagged Memory/ entry', text)
            self.assertNotIn('do not write Memory/ yourself', text)
            self.assertNotIn('only writer of Memory/', text)

    def test_launch_prompt_mentions_log_and_handoff(self):
        with patch.object(dashboard, 'find_claude', return_value='claude.exe'):
            prompt = dashboard.build_command('claude', 'excel_records', dashboard.TEAM / 'Requests/x')[-1]
        self.assertIn('Memory/MEMORY.md', prompt)
        self.assertIn('Requests/x/handoff.md', prompt)


if __name__ == '__main__':
    unittest.main()
