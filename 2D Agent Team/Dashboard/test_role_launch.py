import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import app as dashboard


class SelectedRoleTests(unittest.TestCase):
    def setUp(self):
        self.client = dashboard.app.test_client()
        self.headers = {'Origin': dashboard.URL, 'X-Astra-Key': dashboard.TOKEN}

    def test_each_role_renders_and_has_valid_profile(self):
        response = self.client.get('/', base_url=dashboard.URL)
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for role_id, role in dashboard.load_roles().items():
            self.assertIn(role_id, html)
            self.assertIn(role['name'], html)
            self.assertIn(f"['{role_id}',", html)
            profile = tomllib.loads((dashboard.TEAM / '.codex/agents' / (role_id + '.toml')).read_text(encoding='utf-8'))
            self.assertEqual(profile['name'], role_id)
            self.assertIn('permitted tool purposes', profile['developer_instructions'])
            self.assertIn("Nina's default for all agents: proceed with authorized work", profile['developer_instructions'])
            self.assertIn('Do not bypass host security or approval controls', profile['developer_instructions'])
        with tempfile.TemporaryDirectory(prefix='astra-js-') as folder:
            script = Path(folder) / 'dashboard.js'
            script.write_text(html.split('<script>')[1].split('</script>')[0], encoding='utf-8')
            subprocess.run(['node', '--check', str(script)], check=True, capture_output=True)

    def test_all_codex_roles_and_coordinator_default_to_astra6_medium(self):
        folder = dashboard.TEAM / 'Requests/test-role-models'
        for role_id in [*dashboard.load_roles(), dashboard.COORDINATOR]:
            with self.subTest(role=role_id), patch.object(dashboard.shutil, 'which', return_value='codex.exe'), patch.object(dashboard, 'find_claude', return_value='claude.exe'):
                codex = dashboard.build_command('codex', role_id, folder)
                expected = 'gpt-6-astra'
                self.assertEqual(codex[codex.index('--model') + 1], expected)
                self.assertIn('model_reasoning_effort="medium"', codex)
                claude = dashboard.build_command('claude', role_id, folder)
                self.assertEqual(claude[claude.index('--model') + 1], dashboard.CLAUDE_MODEL)

    def test_new_role_request_saves_selection_and_policy(self):
        with tempfile.TemporaryDirectory(prefix='astra-request-') as folder:
            test_root = Path(folder)
            (test_root / '.codex/agents').mkdir(parents=True)
            (test_root / '.codex/agents/agent_upgrade.toml').write_text('name="agent_upgrade"', encoding='utf-8')
            with patch.object(dashboard, 'TEAM', test_root), patch.object(dashboard, 'sessions') as sessions:
                response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                    data={'agent': 'agent_upgrade', 'engine': 'codex', 'request': 'Review role boundaries'})
                self.assertEqual(response.status_code, 200)
                saved = json.loads((Path(response.json['folder']) / 'request.json').read_text(encoding='utf-8'))
                self.assertEqual(saved['agent'], 'agent_upgrade')
                self.assertEqual(saved['role_policy']['name'], 'Agent Upgrade')
                sessions.send.assert_called_once()

    def test_invalid_role_is_rejected(self):
        response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
            data={'agent': 'general_coordinator', 'request': 'Do everything'})
        self.assertEqual(response.status_code, 400)

    def test_both_launchers_bind_the_selected_role(self):
        folder = dashboard.TEAM / 'Requests/test-role-launch'
        for engine in ('codex', 'claude'):
            with self.subTest(engine=engine), patch.object(dashboard.shutil, 'which', return_value='codex.exe'), \
                    patch.object(dashboard, 'find_claude', return_value='claude.exe'), \
                    patch.object(dashboard.subprocess, 'Popen') as process:
                command = dashboard.build_command(engine, 'image_generator', folder)
                if engine == 'codex':
                    self.assertEqual(command[command.index('--model') + 1], 'gpt-6-astra')
                    self.assertIn('model_reasoning_effort="medium"', command)
                    self.assertIn('--approve-for-me', command)
                    self.assertNotIn('--dangerously-bypass-approvals-and-sandbox', command)
                prompt = command[-1]
                process.assert_not_called()
                self.assertIn('this specialist for this entire conversation', prompt)
                self.assertIn('Do not act as the Team Coordinator', prompt)
                self.assertIn('even if other tools are visible', prompt)
                self.assertIn('.codex/agents/image_generator.toml', prompt)
                self.assertIn('without routine permission questions or repeated confirmation', prompt)
                self.assertIn('Do not bypass host security or approval controls', prompt)
                self.assertNotIn('Use the project agent image_generator,', prompt)

    def test_logo_agent_launchers_bind_both_tool_workflows(self):
        folder = dashboard.TEAM / 'Requests/test-logo-agent'
        for engine in ('codex', 'claude'):
            with self.subTest(engine=engine), patch.object(dashboard.shutil, 'which', return_value='codex.exe'), \
                    patch.object(dashboard, 'find_claude', return_value='claude.exe'):
                command = dashboard.build_command(engine, 'logo_agent', folder)
                self.assertIn('Nina selected Logo Agent (logo_agent)', command[-1])
                self.assertIn('Open Logo Tool launcher', command[-1])
                self.assertIn('without required MCP or browser-extension setup', command[-1])
                self.assertIn('live HTML synchronization', command[-1])
                self.assertIn('headless API/CLI calls', command[-1])
                self.assertIn('supported connected-browser API operation', command[-1])
                self.assertIn('No computer use unless Nina explicitly requests it', command[-1])
                if engine == 'codex':
                    self.assertEqual(command[command.index('--add-dir') + 1], str(dashboard.LOGO_TOOL_ROOT))
                    self.assertEqual(command[command.index('--model') + 1], 'gpt-6-astra')
                    self.assertIn('model_reasoning_effort="medium"', command)
                    self.assertIn('--approve-for-me', command)
        with patch.object(dashboard.shutil, 'which', return_value='codex.exe'):
            for role_id in dashboard.load_roles():
                if role_id != 'logo_agent':
                    command = dashboard.build_command('codex', role_id, folder)
                    self.assertNotIn('--add-dir', command)

    def test_logo_agent_request_is_saved_and_sent_with_its_policy(self):
        with tempfile.TemporaryDirectory(prefix='astra-logo-agent-') as folder:
            root = Path(folder)
            (root / '.codex/agents').mkdir(parents=True)
            (root / '.codex/agents/logo_agent.toml').write_text('name="logo_agent"', encoding='utf-8')
            with patch.object(dashboard, 'TEAM', root), patch.object(dashboard, 'sessions') as sessions:
                sessions.create.return_value = {'id': 'logo-agent-window'}
                response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                    data={'agent': 'logo_agent', 'engine': 'codex', 'request': 'Update the HTML spacing controls',
                          'new_agent': 'true'})
                self.assertEqual(response.status_code, 200)
                saved = json.loads((Path(response.json['folder']) / 'request.json').read_text(encoding='utf-8'))
                self.assertEqual(saved['agent'], 'logo_agent')
                self.assertEqual(saved['role_policy']['name'], 'Logo Agent')
                self.assertIn('logo-layout-tool.html', saved['role_policy']['scope'])
                sessions.create.assert_called_once_with('codex', 'logo_agent', 'Logo Agent')
                self.assertEqual(sessions.send.call_args.args[2], 'logo_agent')

    def test_send_without_session_does_not_open_window(self):
        with patch.object(dashboard.subprocess, 'Popen') as process:
            response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                data={'agent': 'agent_upgrade', 'request': 'Continue'})
            self.assertEqual(response.status_code, 409)
            process.assert_not_called()

    def test_session_endpoint_cannot_open_window(self):
        with patch.object(dashboard, 'sessions') as sessions:
            response = self.client.post('/sessions', base_url=dashboard.URL, headers=self.headers,
                data={'agent': 'agent_upgrade', 'engine': 'codex'})
            self.assertEqual(response.status_code, 405)
            sessions.create.assert_not_called()

    def test_checkbox_controls_creation_and_delivery(self):
        for checked in (True, False):
            with self.subTest(checked=checked), tempfile.TemporaryDirectory(prefix='astra-send-') as folder:
                root = Path(folder)
                (root / '.codex/agents').mkdir(parents=True)
                (root / '.codex/agents/agent_upgrade.toml').write_text('name="agent_upgrade"')
                with patch.object(dashboard, 'TEAM', root), patch.object(dashboard, 'sessions') as sessions, \
                        patch.object(dashboard, 'build_command', return_value=['codex', 'instruction']):
                    sessions.create.return_value = {'id': 'new-window'}
                    response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                        data={'agent': 'agent_upgrade', 'request': 'Review roles', 'session_id': 'current-window',
                              'new_agent': str(checked).lower()})
                    self.assertEqual(response.status_code, 200)
                    expected = 'new-window' if checked else 'current-window'
                    self.assertEqual(response.json['session_id'], expected)
                    args, kwargs = sessions.send.call_args
                    self.assertEqual(args, (expected, 'codex', 'agent_upgrade', ['codex', 'instruction'], ''))
                    follow_up = kwargs['follow_up']
                    relative = Path(response.json['folder']).relative_to(root).as_posix()
                    for filename in ('request.json', 'log.jsonl', 'handoff.md'):
                        self.assertIn(f'{relative}/{filename}', follow_up)
                    self.assertNotIn('Permitted tool purposes', follow_up)
                    if checked:
                        sessions.create.assert_called_once_with('codex', 'agent_upgrade', 'Agent Upgrade')
                        sessions.validate.assert_not_called()
                    else:
                        sessions.create.assert_not_called()
                        sessions.validate.assert_called_once_with(expected, 'codex', 'agent_upgrade')

    def test_invalid_instruction_never_opens_window(self):
        with patch.object(dashboard, 'sessions') as sessions:
            response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                data={'agent': 'agent_upgrade', 'request': '', 'new_agent': 'true'})
            self.assertEqual(response.status_code, 400)
            sessions.create.assert_not_called()


if __name__ == '__main__':
    unittest.main()
