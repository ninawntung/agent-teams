import json
import tempfile
import unittest
from pathlib import Path

import quota_usage as q


R1 = '20261202-100000-12345678'
R2 = '20261202-110000-abcdef12'


class QuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.team = Path(self.temp.name)
        self.db = q.connect(self.team / 'cache.sqlite3')
        self.addCleanup(self.db.close)
        self.path = self.team / 'session.jsonl'
        self.write({'type': 'session_meta', 'payload': {'cwd': str(self.team), 'thread_source': 'user'}})
        self.user(R1, '2026-12-02T02:00:00Z')

    def write(self, *events):
        with self.path.open('a', encoding='utf-8') as f:
            for event in events:
                f.write(json.dumps(event)+'\n')

    def user(self, request, stamp):
        self.write({'timestamp': stamp, 'type': 'response_item', 'payload': {
            'type': 'message', 'role': 'user', 'content': f'Read Requests/{request}/request.json'}})

    def snapshot(self, stamp, used=20, reset=1800000000, secondary=None):
        d = {'timestamp': stamp, 'type': 'event_msg', 'payload': {'type': 'token_count', 'rate_limits': {
            'limit_id': 'codex', 'primary': {'used_percent': used, 'window_minutes': 10080, 'resets_at': reset},
            'secondary': secondary}}}
        self.write(d)
        return d

    def rows(self, project='P1'):
        q.ingest(self.db, self.path, self.team)
        return q.report(self.db, {
            R1: {'project': 'P1', 'agent': 'coordinator', 'task': 'One', 'engine': 'codex'},
            R2: {'project': 'P2', 'agent': 'planner', 'task': 'Two', 'engine': 'codex'}}, project)

    def test_hong_kong_time_and_elapsed_not_compute(self):
        self.snapshot('2026-12-02T02:10:00Z')
        row = self.rows()[0]
        self.assertEqual(row['task_start'], '2026-12-02 10:00:00')
        self.assertEqual(row['task_end'], '2026-12-02 10:10:00')
        self.assertEqual(row['elapsed_minutes'], 10)
        self.assertIsNone(row['active_compute_minutes'])

    def test_missing_is_not_zero(self):
        row = self.rows()[0]
        self.assertIsNone(row['used_start'])
        self.assertIsNone(row['delta_pp'])
        self.assertEqual(row['status'], 'missing')

    def test_duplicate_and_single_sample(self):
        d = self.snapshot('2026-12-02T02:01:00Z')
        self.write(d)
        row = self.rows()[0]
        self.assertEqual(row['samples'], 1)
        self.assertIsNone(row['delta_pp'])

    def test_same_percentage_is_unchanged_not_zero_usage(self):
        self.snapshot('2026-12-02T02:01:00Z')
        self.snapshot('2026-12-02T02:02:00Z')
        row = self.rows()[0]
        self.assertEqual(row['delta_pp'], 0)
        self.assertEqual(row['status'], 'unchanged')

    def test_reset_splits_but_one_second_jitter_does_not(self):
        self.snapshot('2026-12-02T02:01:00Z', 65)
        self.snapshot('2026-12-02T02:02:00Z', 68, 1800000001)
        self.snapshot('2026-12-02T02:03:00Z', 0, 1800600000)
        self.snapshot('2026-12-02T02:04:00Z', 4, 1800600001)
        rows = sorted(self.rows(), key=lambda r: r['segment'])
        self.assertEqual(len(rows), 2)
        self.assertEqual([r['delta_pp'] for r in rows], [3, 4])
        self.assertEqual(rows[1]['boundary'], 'window_changed')

    def test_unexplained_decrease_not_negative_usage(self):
        self.snapshot('2026-12-02T02:01:00Z', 20, None)
        self.snapshot('2026-12-02T02:02:00Z', 10, None)
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r['delta_pp'] is None for r in rows))
        self.assertIn('decrease_uncertain', [r['boundary'] for r in rows])

    def test_primary_secondary_not_combined(self):
        self.snapshot('2026-12-02T02:01:00Z', secondary={
            'used_percent': 50, 'window_minutes': 300, 'resets_at': 1800000000})
        rows = self.rows()
        self.assertEqual({r['slot'] for r in rows}, {'primary', 'secondary'})
        self.assertEqual({r['window_minutes'] for r in rows}, {300, 10080})

    def test_project_switch_has_no_borrowed_baseline(self):
        self.snapshot('2026-12-02T02:01:00Z', 20)
        self.user(R2, '2026-12-02T03:00:00Z')
        self.snapshot('2026-12-02T03:01:00Z', 25)
        one, two = self.rows('P1'), self.rows('P2')
        self.assertEqual(one[0]['used_end'], 20)
        self.assertEqual(two[0]['used_start'], 25)
        self.assertIsNone(two[0]['delta_pp'])
        self.assertTrue(all(r['project']=='P2' for r in two))

    def test_incremental_no_rescan_and_partial_line(self):
        self.snapshot('2026-12-02T02:01:00Z', 20)
        self.assertGreater(q.ingest(self.db, self.path, self.team), 0)
        self.assertEqual(q.ingest(self.db, self.path, self.team), 0)
        with self.path.open('ab') as f:
            f.write(b'{"type":')
        self.assertEqual(q.ingest(self.db, self.path, self.team), 0)
        with self.path.open('ab') as f:
            f.write(b'"noop"}\n')
        self.assertEqual(q.ingest(self.db, self.path, self.team), 1)
        self.assertEqual(len(self.rows()), 1)

    def test_child_sessions_ignored(self):
        self.path.write_text(json.dumps({'type':'session_meta','payload':{
            'cwd':str(self.team),'source':{'subagent':{}},'thread_source':'subagent'}})+'\n')
        self.user(R1, '2026-12-02T02:00:00Z')
        self.snapshot('2026-12-02T02:01:00Z')
        row = self.rows()[0]
        self.assertIsNone(row['used_start'])

    def ranked_row(self, request, delta, **extra):
        return {'request': request, 'delta_pp': delta, 'used_start': 10, 'used_end': 10+delta,
                'engine': 'codex', 'status': 'observed', 'boundary': 'first', 'slot': 'primary',
                'window_minutes': 10080, 'limit_id': 'codex', 'reset_at': '2026-12-09 10:00:00',
                'observation_start': '2026-12-02 10:00:00', 'segment': 1, **extra}

    def test_ranking_ties_deterministic_and_no_reset_sum(self):
        rows = [self.ranked_row('d', 4), self.ranked_row('b', 5), self.ranked_row('a', 5),
                self.ranked_row('a', 3, segment=2, boundary='window_changed'), self.ranked_row('c', 7)]
        ranked = q.top3_groups(rows)[0]['rows']
        self.assertEqual([r['request'] for r in ranked], ['c', 'a', 'b'])
        self.assertEqual([r['rank'] for r in ranked], [1, 2, 2])
        self.assertEqual([r['delta_pp'] for r in ranked], [7, 5, 5])
        self.assertEqual(ranked[1]['tie_count'], 2)

    def test_ranking_does_not_mix_windows_or_types(self):
        rows = [self.ranked_row('a', 5), self.ranked_row('b', 8, slot='secondary'),
                self.ranked_row('c', 9, window_minutes=300), self.ranked_row('d', 10, limit_id='other')]
        self.assertEqual(len(q.top3_groups(rows)), 4)
        self.assertTrue(all(len(g['rows'])==1 for g in q.top3_groups(rows)))

    def test_ranking_excludes_missing_single_uncertain_zero_and_unknown_window(self):
        rows = [self.ranked_row('good', 3), self.ranked_row('drop', 20, boundary='decrease_uncertain'),
                self.ranked_row('single', 8, status='single_sample'), self.ranked_row('missing', 9, status='missing'),
                self.ranked_row('zero', 0, status='unchanged'), self.ranked_row('unknown', 10, reset_at=None)]
        self.assertEqual([r['request'] for r in q.top3_groups(rows)[0]['rows']], ['good'])


if __name__ == '__main__':
    unittest.main()
