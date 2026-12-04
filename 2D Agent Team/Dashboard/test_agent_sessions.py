import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from agent_sessions import SessionManager, atomic_json


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.manager = SessionManager(self.temp.name)
        self.id = 'a' * 32
        self.folder = self.manager._path(self.id)
        (self.folder / 'inbox').mkdir(parents=True)
        atomic_json(self.folder / 'session.json', dict(id=self.id, agent='agent_upgrade',
            name='Agent Upgrade', engine='codex', project_path='', pid=123, process_started=1))
        self.alive = patch.object(SessionManager, '_alive', return_value=True)
        self.alive.start()
        self.addCleanup(self.alive.stop)

    def test_two_instructions_reuse_inbox_without_spawning(self):
        with patch('agent_sessions.subprocess.Popen') as process:
            self.manager.send(self.id, 'codex', 'agent_upgrade', ['codex', 'full first'], '', follow_up='short first')
            self.manager.send(self.id, 'codex', 'agent_upgrade', ['codex', 'full second'], '', follow_up='short second')
            process.assert_not_called()
        items = sorted((self.folder / 'inbox').glob('*.json'))
        self.assertEqual([json.loads(p.read_text())['command'][-1] for p in items], ['full first', 'short second'])
        delivered = self.folder / 'delivered'
        delivered.mkdir()
        for item in items:
            item.replace(delivered / item.name)
        def receipt(*args, **kwargs):
            item = next((self.folder / 'pending').glob('*.json'))
            (self.folder / 'receipts').mkdir(exist_ok=True)
            atomic_json(self.folder / 'receipts' / item.name, {'state': 'submitted', 'message': 'Submitted'})
        with patch('agent_sessions.subprocess.run', side_effect=receipt):
            self.manager.send(self.id, 'codex', 'agent_upgrade', ['codex', 'full third'], '', follow_up='short third')
        third = next((self.folder / 'pending').glob('*.json'))
        self.assertEqual(json.loads(third.read_text())['command'][-1], 'short third')
        self.assertEqual(len(SessionManager(self.temp.name).list()), 1)

    def test_role_engine_and_project_isolation(self):
        for engine, agent in [('claude', 'agent_upgrade'), ('codex', 'image_generator')]:
            with self.assertRaises(ValueError):
                self.manager.send(self.id, engine, agent, ['bad'], '')
        self.manager.send(self.id, 'codex', 'agent_upgrade', ['ok'], 'C:/ClientA')
        with self.assertRaises(ValueError):
            self.manager.send(self.id, 'codex', 'agent_upgrade', ['bad'], 'C:/ClientB')
        self.assertEqual(len(list((self.folder / 'inbox').glob('*.json'))), 1)

    def test_closed_or_unsafe_sessions_never_spawn(self):
        with patch('agent_sessions.subprocess.Popen') as process:
            for session_id in ('../outside', ''):
                with self.assertRaises(ValueError):
                    self.manager.send(session_id, 'codex', 'agent_upgrade', ['bad'], '')
            with patch.object(SessionManager, '_alive', return_value=False):
                with self.assertRaises(ValueError):
                    self.manager.send(self.id, 'codex', 'agent_upgrade', ['bad'], '')
            process.assert_not_called()

    def test_new_agent_launches_named_console_runner(self):
        with patch('agent_sessions.subprocess.Popen', return_value=Mock(pid=456)) as process, \
                patch('agent_sessions.psutil.Process') as pid:
            pid.return_value.create_time.return_value = 2
            result = self.manager.create('codex', 'agent_upgrade', 'Agent Upgrade')
        self.assertEqual(result['name'], 'Agent Upgrade')
        self.assertIn('agent_console.py', process.call_args.args[0][1])
        self.assertEqual(result['pid'], 456)

    def test_agent_window_does_not_inherit_agent_host_terminal_settings(self):
        host = {'TERM': 'dumb', 'NO_COLOR': '1', 'CLAUDECODE': '1', 'CLAUDE_CODE_ENTRYPOINT': 'x',
                'CODEX_SANDBOX': 'seatbelt', 'PATH': 'C:/bin', 'USERPROFILE': 'C:/Users/n', 'CODEX_HOME': 'C:/c'}
        with patch.dict('agent_sessions.os.environ', host, clear=True), \
                patch('agent_sessions.subprocess.Popen', return_value=Mock(pid=456)) as process, \
                patch('agent_sessions.psutil.Process') as pid:
            pid.return_value.create_time.return_value = 2
            self.manager.create('codex', 'agent_upgrade', 'Agent Upgrade')
        env = process.call_args.kwargs['env']
        self.assertEqual(env, {'PATH': 'C:/bin', 'USERPROFILE': 'C:/Users/n', 'CODEX_HOME': 'C:/c'})


if __name__ == '__main__':
    unittest.main()
