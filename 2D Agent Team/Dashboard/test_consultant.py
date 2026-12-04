import json
from datetime import datetime
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import app as dashboard
import consult_digest
import token_usage

REQ = '20261120-090000-aaaaaaaa'


def row(request=REQ, agent='excel_records', date='2026-11-20 09:00', minutes=12.5, total=5000, heavy=False):
    return {'request': request, 'agent': agent, 'engine': 'codex', 'date': date, 'minutes': minutes,
            'total': total, 'new_tokens': 900, 'fresh_input': 400, 'cache_read': 4100, 'cache_write': 0,
            'first_call_input': 3000, 'est_cost_usd': None, 'heavy': heavy}


class ConsultantRoleTests(unittest.TestCase):
    def test_profile_is_read_only_reader(self):
        role = dashboard.load_roles()['consultant']
        self.assertEqual(role['name'], 'Consultant')
        self.assertNotIn('team memory writing and consolidation', role['tools'])
        text = tomllib.loads((dashboard.TEAM / '.codex/agents/consultant.toml').read_text(encoding='utf-8'))['developer_instructions']
        self.assertIn('You are read-only', text)
        self.assertIn('sole write exception', text)
        self.assertTrue(any('update own role-tagged team memory' in t for t in role['tools']))
        self.assertIn('consult_digest.py', text)
        self.assertNotIn('End every run with a 100-200 word handoff.md', text)

    def test_launch_prompt_does_not_ask_consultant_to_write_records(self):
        with patch.object(dashboard, 'find_claude', return_value='claude.exe'):
            prompt = dashboard.build_command('claude', 'consultant', dashboard.TEAM / 'Requests/x')[-1]
            writer = dashboard.build_command('claude', 'excel_records', dashboard.TEAM / 'Requests/x')[-1]
        self.assertIn('consult_digest.py', prompt)
        self.assertIn('When Nina requests a memory update', prompt)
        self.assertNotIn('handoff.md (100-200 words)', prompt)
        self.assertIn('handoff.md (100-200 words)', writer)

    def test_dashboard_lists_consultant(self):
        html = dashboard.app.test_client().get('/', base_url=dashboard.URL).get_data(as_text=True)
        self.assertIn("['consultant','Consultant'", html)
        self.assertIn('Time (min)', html)


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.team = Path(self.tmp.name)
        folder = self.team / 'Requests' / REQ
        folder.mkdir(parents=True)
        (folder / 'request.json').write_text(json.dumps({'agent': 'excel_records', 'request': 'Update rows for Harbour',
                                                         'project_path': 'C:\\Clients\\Harbour'}), encoding='utf-8')
        (folder / 'handoff.md').write_text('## 2026-11-20 — excel_records — rows\nDone: updated 4 rows\nOpen: row 12 missing logo\nNext: recheck\n', encoding='utf-8')
        (folder / 'log.jsonl').write_text('\n'.join(json.dumps(l) for l in [
            {'t': '2026-11-20T09:01', 'act': 'read workbook', 'result': 'ok'},
            {'t': '2026-11-20T09:05', 'act': 'row 12 match', 'result': 'blocked'}]) + '\n', encoding='utf-8')
        (self.team / 'Memory').mkdir()
        (self.team / 'Memory/MEMORY.md').write_text('# index\n## all\n- [Save direct](save.md) — no routine asks\n'
                                                    '## excel_records\n- [Colours](colours.md) — status colours\n'
                                                    '## svg_designer\n- [Fonts](fonts.md) — svg fonts\n', encoding='utf-8')
        self.patch = patch.object(consult_digest, 'TEAM', self.team)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_digest_combines_usage_time_handoff_log_and_memory(self):
        rows = [row(), row(request='20261101-090000-bbbbbbbb', date='2026-11-01 09:00')]
        text = consult_digest.build(agent='excel_records', days=7, rows=rows, now=datetime(2026, 11, 21))
        self.assertIn('12.5 min', text)
        self.assertIn('Asked: Update rows for Harbour', text)
        self.assertIn('Done: updated 4 rows', text)
        self.assertIn('Open: row 12 missing logo', text)
        self.assertIn('2 log steps, 1 failed/blocked', text)
        self.assertIn('[excel_records] [Colours]', text)
        self.assertIn('[all] [Save direct]', text)
        self.assertNotIn('svg fonts', text)
        self.assertNotIn('20261101-090000-bbbbbbbb', text)  # older than 7 days

    def test_digest_filters_by_project_and_request(self):
        rows = [row()]
        self.assertIn(REQ, consult_digest.build(project='C:\\Clients\\Harbour', rows=rows, now=datetime(2026, 11, 21)))
        self.assertNotIn(REQ, consult_digest.build(project='C:\\Clients\\Other', rows=rows, now=datetime(2026, 11, 21)))
        self.assertIn('Done: updated 4 rows', consult_digest.build(request=REQ, rows=rows))

    def test_missing_records_are_stated(self):
        rows = [row(request=token_usage.NO_REQUEST, agent='')]
        text = consult_digest.build(rows=rows, now=datetime(2026, 11, 21))
        self.assertIn('Log: none recorded', text)


if __name__ == '__main__':
    unittest.main()
