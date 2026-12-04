import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import agent_log
import app as dashboard
import live_status
from agent_sessions import SessionManager


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.client = dashboard.app.test_client()
        self.headers = {'Origin': dashboard.URL, 'X-Astra-Key': dashboard.TOKEN}

    def post(self, root, **data):
        with patch.object(dashboard, 'TEAM', root), patch.object(dashboard, 'sessions') as sessions, \
                patch.object(dashboard.shutil, 'which', return_value='codex.exe'):
            sessions.next_number.return_value = '02'
            sessions.create.return_value = {'id': 'a' * 32}
            response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                                        data={'agent': 'coordinator', 'engine': 'codex', 'new_agent': 'true', **data})
            return response, sessions

    def test_new_coordinator_gets_next_number_and_workflow(self):
        with tempfile.TemporaryDirectory() as folder:
            response, sessions = self.post(Path(folder), request='Banner options', workflow='image_separation')
            self.assertEqual(response.status_code, 200, response.json)
            self.assertEqual(response.json['name'], 'Team Coordinator 02')
            sessions.create.assert_called_once_with('codex', 'coordinator', 'Team Coordinator 02', '02')
            saved = json.loads((Path(response.json['folder']) / 'request.json').read_text(encoding='utf-8'))
            self.assertEqual((saved['coordinator_id'], saved['workflow']), ('coordinator_02', 'image_separation'))
            prompt = sessions.send.call_args.args[3][-1]
            for text in ('Team Coordinator 02', '--by coordinator_02', 'Image separation', 'three option images',
                         'Affinity Designer', 'SVG Designer', 'Info Provider', 'font'):
                self.assertIn(text, prompt)

    def test_logo_workflow_prompt_and_unknown_workflow(self):
        with tempfile.TemporaryDirectory() as folder:
            response, sessions = self.post(Path(folder), request='New logos', workflow='logo_update')
            prompt = sessions.send.call_args.args[3][-1]
            for text in ('Excel Records', 'logo-filing-adjustments.json', 'Logo Filing files logos only', 'ask Nina for it',
                         'new logo output', 'total size', 'logos per row', 'Logo Agent pops up', 'final check in the HTML'):
                self.assertIn(text, prompt)
            response, _ = self.post(Path(folder), request='x', workflow='other')
            self.assertEqual(response.status_code, 400)

    def test_specialists_ignore_workflow(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.codex/agents').mkdir(parents=True)
            (root / '.codex/agents/info_provider.toml').write_text('name="info_provider"', encoding='utf-8')
            response, sessions = self.post(root, agent='info_provider', request='Update font', workflow='logo_update')
            self.assertEqual(response.status_code, 200, response.json)
            saved = json.loads((Path(response.json['folder']) / 'request.json').read_text(encoding='utf-8'))
            self.assertNotIn('workflow', saved)
            sessions.create.assert_called_once_with('codex', 'info_provider', 'Info Provider')

    def test_next_number_fills_gaps(self):
        manager = SessionManager(Path(tempfile.gettempdir()))
        with patch.object(manager, 'list', return_value=[{'agent': 'coordinator', 'number': '01'},
                                                         {'agent': 'coordinator', 'number': '03'},
                                                         {'agent': 'svg_designer'}]):
            self.assertEqual(manager.next_number('coordinator'), '02')

    def test_board_shows_each_coordinator_and_agent_per_coordinator(self):
        with tempfile.TemporaryDirectory() as folder:
            team = Path(folder)
            (team / '.codex').mkdir()
            (team / '.codex/role-policy.json').write_text(json.dumps({
                'image_generator': {'name': 'Image Generator'}, 'svg_designer': {'name': 'SVG Designer'}}), encoding='utf-8')
            now = datetime(2026, 12, 3, 10, 0)
            with patch.object(agent_log, 'TEAM', team):
                agent_log.write_status('coordinator_01', 'waiting', 'waiting for Nina to pick', 'pick',
                                       workflow='image_separation', now=now)
                agent_log.write_status('image_generator', 'working', 'banner options', 'options',
                                       by='coordinator_01', now=now)
                agent_log.write_status('image_generator', 'working', 'poster options', 'options',
                                       by='coordinator_02', now=now)
                with self.assertRaises(ValueError):
                    agent_log.write_status('image_generator', 'working', stage='mood')
            data = live_status.board(team, {'coordinator_02': 1}, ['coordinator_02'], now=now)
            cards = data['cards']
            self.assertEqual([c['name'] for c in cards if c['coordinator']], ['Coordinator 01', 'Coordinator 02'])
            generator = [c for c in cards if c['agent'] == 'image_generator']
            self.assertEqual(sorted(c['by_name'] for c in generator), ['Coordinator 01', 'Coordinator 02'])
            first = next(c for c in cards if c['agent'] == 'coordinator_01')
            self.assertEqual([s['state'] for s in first['steps']], ['done', 'current', 'todo', 'todo', 'todo'])
            self.assertEqual(next(c for c in cards if c['agent'] == 'svg_designer')['state'], 'idle')


if __name__ == '__main__':
    unittest.main()
