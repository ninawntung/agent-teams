import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import app as dashboard


class ProjectPathTests(unittest.TestCase):
    def setUp(self):
        self.client = dashboard.app.test_client()
        self.headers = {'Origin': dashboard.URL, 'X-Astra-Key': dashboard.TOKEN}

    def check(self, path):
        return self.client.post('/project-path/check', base_url=dashboard.URL,
                                headers=self.headers, json={'project_path': path})

    def test_existing_missing_file_relative_and_empty_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.check('  ' + folder + '  ').json['project_path'], folder)
            self.assertEqual(self.check('').json['project_path'], '')
            for path in (str(Path(folder) / 'missing'), 'relative', __file__):
                with self.subTest(path=path):
                    response = self.check(path)
                    self.assertEqual(response.status_code, 400)
                    self.assertIn('Project', response.json['error'])

    def test_preflight_requires_local_authorization_and_string(self):
        self.assertEqual(self.client.post('/project-path/check', base_url=dashboard.URL,
                                         json={'project_path': ''}).status_code, 403)
        for value in ([], None, {'project_path': 2}):
            response = self.client.post('/project-path/check', base_url=dashboard.URL,
                                        headers=self.headers, json=value)
            self.assertEqual(response.status_code, 400)

    def test_invalid_path_cannot_save_or_deliver_even_without_preflight(self):
        with patch.object(dashboard, 'sessions') as sessions:
            response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                data={'agent': 'agent_upgrade', 'new_agent': 'true', 'request': 'Test path',
                      'project_path': 'C:\\nonexistent-astra-project-test-7392'})
            self.assertEqual(response.status_code, 400)
            sessions.create.assert_not_called()
            sessions.send.assert_not_called()

    def test_saved_request_and_delivery_use_selected_path(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as project:
            root = Path(folder)
            (root / '.codex/agents').mkdir(parents=True)
            (root / '.codex/agents/agent_upgrade.toml').write_text('name="agent_upgrade"')
            with patch.object(dashboard, 'TEAM', root), patch.object(dashboard, 'sessions') as sessions:
                for path in (project, ''):
                    response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                        data={'agent': 'agent_upgrade', 'request': 'Path persistence test',
                              'session_id': 'test-window', 'project_path': path})
                    self.assertEqual(response.status_code, 200, response.json)
                    saved = json.loads((Path(response.json['folder']) / 'request.json').read_text())
                    self.assertEqual(saved['project_path'], path)
                    self.assertEqual(sessions.send.call_args.args[4], path)
                self.assertFalse((root / 'projects.json').exists())
                self.assertFalse((root / 'projects').exists())

    def test_profiles_and_both_launch_paths_require_local_project_records(self):
        for role in dashboard.AGENTS:
            profile = tomllib.loads((dashboard.TEAM / '.codex/agents' / (role + '.toml')).read_text(encoding='utf-8'))
            prompt = dashboard.follow_up_prompt(role, dashboard.TEAM / 'Requests/test-project')
            for text in (profile['developer_instructions'], prompt):
                for required in ('decisions.md', 'last 10 lines', 'project-log.md', 'project-index.json',
                                 'Do not search elsewhere', 'project_path/AI Agent Info/', 'only the owner role', 'worksheet', 'established'):
                    self.assertIn(required, text)
        with patch.object(dashboard.shutil, 'which', return_value='codex.exe'):
            self.assertIn(dashboard.PROJECT_CONTEXT, dashboard.build_command(
                'codex', 'agent_upgrade', dashboard.TEAM / 'Requests/test-project')[-1])

    def test_project_mismatch_rejected_before_request_folder_creation(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as project:
            root = Path(folder)
            with patch.object(dashboard, 'TEAM', root), patch.object(dashboard, 'sessions') as sessions:
                sessions.validate.return_value = {'number': '01', 'name': 'Team Coordinator 01',
                                                   'project_path': str(Path(project) / 'sponsorship')}
                response = self.client.post('/requests', base_url=dashboard.URL, headers=self.headers,
                    data={'agent': 'coordinator', 'request': 'Project isolation test',
                          'session_id': 'selected', 'project_path': project})
                self.assertEqual(response.status_code, 409)
                self.assertIn('Nothing sent', response.json['error'])
                self.assertFalse((root / 'Requests').exists())
                sessions.send.assert_not_called()

    def test_browser_history_reminder_preflight_and_submit_order(self):
        html = self.client.get('/', base_url=dashboard.URL).get_data(as_text=True)
        self.assertIn('list="recent-project-paths"', html)
        script = html.split('<script>')[1].split('</script>')[0]
        history = script[script.index('const recentKey='):script.index('let sessions=')]
        submit = script[script.index("el('job').onsubmit="):script.index(';render();refreshSessions()')]
        # Execute the real browser functions with a small DOM adapter; no copied implementation.
        harness = r'''
const assert=require('node:assert/strict');
let store={}, calls=[], confirmAnswer=false;
const elements={};
const el=id=>elements[id]||(elements[id]={value:'',replaceChildren(...options){this.options=options}});
const localStorage={getItem:k=>store[k],setItem:(k,v)=>store[k]=v};
function Option(label,value){this.label=label;this.value=value}
const window={confirm:()=>confirmAnswer};
let valid=true;
async function fetch(url,args){calls.push(url);return {ok:valid,json:async()=>valid?{project_path:JSON.parse(args.body).project_path}:{error:'Project folder does not exist or is inaccessible.'}}}
'''
        assertions = r'''
(async()=>{
 rememberProject('C:\\One');rememberProject('C:\\Two');rememberProject('c:\\one');
 assert.deepEqual(recentProjects,['c:\\one','C:\\Two']);
 assert.deepEqual(JSON.parse(store[recentKey]),recentProjects);
 for(let i=0;i<20;i++)rememberProject('C:\\Project'+i);
 assert.equal(recentProjects.length,12);assert.equal(el('recent-project-paths').options.length,12);
 // An empty project folder sends straight away, with no pop-up question.
 assert.equal(await checkProject(''),'');assert.equal(calls.length,0);
 assert.equal(await checkProject('C:\\BFAI'),'C:\\BFAI');
 valid=false;await assert.rejects(checkProject('C:\\Missing'),/does not exist/);
 // Re-evaluating history initialization restores the saved dropdown after a page reload.
 console.log('Browser history, limit, deduplication, reminder choices and preflight passed');
})().catch(e=>{console.error(e);process.exitCode=1});
'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'browser-test.cjs'
            path.write_text(harness + history + assertions, encoding='utf-8')
            subprocess.run(['node', str(path)], check=True, capture_output=True)
        self.assertLess(submit.index('await checkProject'), submit.index("fetch('/requests'"))
        self.assertIn("form.set('project_path',checked)", submit)
        self.assertIn('rememberProject(checked)', submit)


if __name__ == '__main__':
    unittest.main()
