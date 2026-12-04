import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app as dashboard
import token_usage as tu

REQ_A = '20261120-090000-aaaaaaaa'
REQ_B = '20261120-100000-bbbbbbbb'


def write_jsonl(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(json.dumps(i) for i in items) + '\n', encoding='utf-8')


def codex_usage(ts, rid, inp, cached, out):
    return {'timestamp': ts, 'type': 'token_usage_record', 'payload': {'response_id': rid, 'usage': {
        'input_tokens': inp, 'cached_input_tokens': cached, 'cache_write_input_tokens': 0,
        'output_tokens': out, 'reasoning_output_tokens': 5}}}


def claude_reply(ts, mid, fresh, read, write, out, session='s1'):
    return {'type': 'assistant', 'timestamp': ts, 'sessionId': session, 'message': {
        'id': mid, 'model': 'claude-opus-5-5', 'usage': {'input_tokens': fresh, 'cache_read_input_tokens': read,
        'cache_creation_input_tokens': write, 'output_tokens': out, 'output_tokens_details': {'thinking_tokens': 7}}}}


class TokenUsageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.team = root / 'Astra Team'
        for req, agent in ((REQ_A, 'affinity_designer'), (REQ_B, 'excel_records')):
            (self.team / 'Requests' / req).mkdir(parents=True)
            (self.team / 'Requests' / req / 'request.json').write_text(json.dumps({'agent': agent}), encoding='utf-8')
        self.codex = root / 'codex'
        self.claude = root / 'claude'
        meta = {'type': 'session_meta', 'payload': {'id': 'c1', 'cwd': str(self.team)}}
        write_jsonl(self.codex / '2026/11/20/rollout-a.jsonl', [
            meta,
            {'type': 'event_msg', 'payload': {'type': 'thread_settings_applied', 'thread_settings': {'model': 'gpt-6.1-sol'}}},
            {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'content': [
                {'type': 'input_text', 'text': f'Read Requests/{REQ_A}/request.json for her request.'}]}},
            codex_usage('2026-11-20T01:00:00Z', 'r1', 1000, 800, 50),
            codex_usage('2026-11-20T01:00:01Z', 'r1', 1000, 800, 50),  # duplicate response, counted once
            # A tool result that merely mentions another request must not switch attribution.
            {'type': 'response_item', 'payload': {'type': 'function_call_output', 'output': f'Requests/{REQ_B}/request.json'}},
            codex_usage('2026-11-20T01:01:00Z', 'r2', 2000, 1500, 100),
        ])
        # A Codex session from another folder is ignored.
        write_jsonl(self.codex / '2026/11/20/rollout-other.jsonl', [
            {'type': 'session_meta', 'payload': {'id': 'x', 'cwd': str(root / 'elsewhere')}},
            codex_usage('2026-11-20T01:00:00Z', 'rx', 9999, 0, 9999)])
        project = tu.claude_dir(self.team, self.claude)
        write_jsonl(project / 's1.jsonl', [
            {'type': 'user', 'timestamp': '2026-11-20T02:00:00Z', 'message': {'content': 'hello, no request'}},
            claude_reply('2026-11-20T02:00:05Z', 'm0', 10, 0, 500, 20),
            {'type': 'user', 'timestamp': '2026-11-20T02:01:00Z', 'message': {'content': f'Read Requests/{REQ_B}/request.json now'}},
            claude_reply('2026-11-20T02:01:05Z', 'm1', 5, 4000, 100, 30),
            claude_reply('2026-11-20T02:01:05Z', 'm1', 5, 4000, 100, 30),  # same response on a second line
            {'type': 'user', 'timestamp': '2026-11-20T02:02:00Z', 'message': {'content': [
                {'type': 'tool_result', 'content': f'Requests/{REQ_A}/request.json'}]}},
            claude_reply('2026-11-20T02:02:05Z', 'm2', 5, 5000, 0, 40),
        ])
        write_jsonl(project / 's1' / 'subagents' / 'agent-1.jsonl', [
            {'type': 'user', 'timestamp': '2026-11-20T02:03:00Z', 'message': {'content': 'subtask without a path'}},
            claude_reply('2026-11-20T02:03:05Z', 'm3', 100, 0, 0, 10),
        ])
        self.prices = {'claude-opus-5-5': {'input': 4.0, 'cache_write': 5.0, 'cache_read': 0.2, 'output': 20.0},
                       'gpt-6.1-sol': {'input': None, 'cache_write': None, 'cache_read': None, 'output': None}}

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        return {r['request']: r for r in tu.collect(self.team, self.codex, self.claude, self.prices) if r['request'] != tu.NO_REQUEST}

    def test_codex_run_is_attributed_and_cached_tokens_split_out(self):
        row = self.rows()[REQ_A]
        self.assertEqual((row['agent'], row['engine'], row['calls']), ('affinity_designer', 'codex', 2))
        self.assertEqual(row['fresh_input'], 200 + 500)
        self.assertEqual(row['cache_read'], 800 + 1500)
        self.assertEqual(row['total'], 3000 + 150)
        self.assertEqual(row['new_tokens'], 700 + 150)
        self.assertEqual(row['minutes'], 1.0)  # first response 01:00:00, last 01:01:00
        self.assertIsNone(row['est_cost_usd'])  # price not set for this model

    def test_claude_run_dedupes_and_includes_subagent(self):
        row = self.rows()[REQ_B]
        self.assertEqual((row['agent'], row['engine']), ('excel_records', 'claude'))
        self.assertEqual(row['calls'], 3)  # m1, m2 (tool result ignored), subagent m3
        self.assertEqual(row['fresh_input'], 5 + 5 + 100)
        self.assertEqual(row['cache_read'], 9000)
        self.assertEqual(row['first_call_input'], 5 + 4000 + 100)
        expected = (110 * 4 + 9000 * 0.2 + 100 * 5 + 80 * 20) / 1_000_000
        self.assertAlmostEqual(row['est_cost_usd'], round(expected, 4))

    def test_unattributed_usage_is_kept_separately(self):
        rows = tu.collect(self.team, self.codex, self.claude, self.prices)
        loose = [r for r in rows if r['request'] == tu.NO_REQUEST]
        self.assertEqual(len(loose), 1)
        self.assertEqual(loose[0]['cache_write'], 500)
        self.assertNotIn(9999, [r['fresh_input'] for r in rows])

    def test_save_writes_usage_json_and_csv(self):
        rows = tu.collect(self.team, self.codex, self.claude, self.prices)
        tu.save(rows, self.team)
        saved = json.loads((self.team / 'Requests' / REQ_B / 'usage.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['request'], REQ_B)
        with open(self.team / 'Logs' / 'usage.csv', encoding='utf-8-sig') as handle:
            self.assertEqual(len(list(csv.DictReader(handle))), len(rows))

    def test_heavy_flag_and_summary(self):
        rows = [{'agent': 'svg_designer', 'engine': 'codex', 'date': '2026-11-20 10:00', 'total': t, 'new_tokens': t,
                 'fresh_input': t, 'cache_read': 0, 'cache_write': 0, 'est_cost_usd': None} for t in (100, 110, 120, 500)]
        tu.flag_heavy(rows)
        self.assertEqual([r['heavy'] for r in rows], [False, False, False, True])
        summary = tu.summarize(rows, now=tu.datetime(2026, 11, 21))
        self.assertEqual((summary[0]['runs'], summary[0]['total'], summary[0]['est_cost_usd']), (4, 830, None))

    def test_percentage_report_combines_engines_and_uses_entire_period(self):
        rows = [
            {'agent': 'logo_filing', 'engine': 'codex', 'date': '2026-11-20 10:00', 'total': 100, 'minutes': 2},
            {'agent': 'logo_filing', 'engine': 'claude', 'date': '2026-11-21 10:00', 'total': 300, 'minutes': 3},
            {'agent': 'excel_records', 'engine': 'codex', 'date': '2026-11-22 10:00', 'total': 500},
            {'agent': '', 'engine': 'claude', 'date': '2026-11-23 10:00', 'total': 100},
            {'agent': 'svg_designer', 'engine': 'codex', 'date': '2026-11-16 11:59', 'total': 9000},
        ]
        result = tu.percentage_report(rows, now=tu.datetime(2026, 11, 23, 12))
        ranking = result['ranking']
        self.assertEqual([group['agent'] for group in ranking], ['excel_records', 'logo_filing', tu.NO_REQUEST])
        self.assertEqual([group['rank'] for group in ranking], [1, 2, 3])
        self.assertEqual([group['usage_pct'] for group in ranking], [50.0, 40.0, 10.0])
        self.assertEqual((ranking[1]['runs'], ranking[1]['minutes']), (2, 5))
        self.assertEqual([row['usage_pct'] for row in result['recent_runs']], [10.0, 50.0, 30.0, 10.0])
        self.assertNotIn('usage_pct', rows[0])

    def test_percentage_report_empty_zero_and_window_boundary(self):
        now = tu.datetime(2026, 11, 23, 12)
        self.assertEqual(tu.percentage_report([], now=now), {'ranking': [], 'recent_runs': []})
        rows = [{'agent': 'agent_upgrade', 'date': '2026-11-16 12:00', 'total': 0}]
        result = tu.percentage_report(rows, now=now)
        self.assertEqual(result['ranking'][0]['usage_pct'], 0.0)
        self.assertEqual(result['recent_runs'][0]['usage_pct'], 0.0)

    def test_percentage_report_denominator_includes_runs_beyond_display_limit(self):
        rows = [{'agent': 'agent_upgrade', 'date': '2026-11-23 10:00', 'total': 100} for index in range(50)]
        result = tu.percentage_report(rows, now=tu.datetime(2026, 11, 23, 12))
        self.assertEqual(result['ranking'][0]['usage_pct'], 100.0)
        self.assertEqual(sum(row['usage_pct'] for row in result['recent_runs'][:25]), 50.0)

    def test_dashboard_usage_endpoint(self):
        result = {'runs': [], 'summary': [], 'updated': '2026-11-20 10:00'}
        with patch.object(dashboard.token_usage, 'refresh', return_value=result):
            response = dashboard.app.test_client().get('/usage/tokens', base_url=dashboard.URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, result)


if __name__ == '__main__':
    unittest.main()
