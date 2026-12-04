"""Incremental, request-scoped observations of actual Codex account rate limits.

No token conversion or project cost attribution. Raw sessions/token reports are untouched.
Only top-level team sessions are ingested; forked agent snapshots are not independent usage.
"""
import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from token_usage import CODEX_ROOT, REQUEST_RE, TEAM, _text

HK = timezone(timedelta(hours=8))
LOCK = threading.Lock()
SCANS = {}
NOTE = ('帳戶層面的任務期間觀察，並非此專案或代理的精確用量；其他對話／裝置可能同時使用。'
        '時間為香港時間；經過時間包含等待，並非實際運算時間。百分比不變不代表零用量。'
        '不同額度視窗或任務不可相加；首末快照未必恰好對應任務邊界。')


def epoch(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.timestamp() if parsed.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None


def hk(value):
    return datetime.fromtimestamp(value, HK).strftime('%Y-%m-%d %H:%M:%S') if value is not None else None


def project_key(value):
    return str(value or '').replace('\\', '/').rstrip('/').casefold()


def number(value, low=0, high=float('inf')):
    return (float(value) if isinstance(value, (float, int)) and not isinstance(value, bool)
            and math.isfinite(value) and low <= value <= high else None)


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE IF NOT EXISTS files (
          path TEXT PRIMARY KEY, offset INTEGER, size INTEGER, modified INTEGER,
          state TEXT, head TEXT);
        CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, source TEXT, request TEXT, start REAL, end REAL);
        CREATE TABLE IF NOT EXISTS snapshots (
          task TEXT, stamp REAL, slot TEXT, limit_id TEXT, used REAL, minutes REAL, reset REAL,
          UNIQUE(task,stamp,slot,limit_id,used,minutes,reset));
        CREATE INDEX IF NOT EXISTS snapshot_task ON snapshots(task);
    ''')
    return db


def user_request(d):
    p = d.get('payload') or {}
    content = None
    if d.get('type') == 'response_item' and p.get('type') == 'message' and p.get('role') == 'user':
        content = p.get('content')
    elif d.get('type') == 'event_msg' and p.get('type') == 'item_completed':
        item = p.get('item') or {}
        if item.get('type') == 'UserMessage':
            content = item.get('content')
    found = set(REQUEST_RE.findall(_text(content)))
    # Multiple requests in quoted/context material are not a reliable task switch.
    return next(iter(found)) if len(found) == 1 else None


def ingest(db, path, team):
    """Read only newly appended complete lines. Truncation/replacement rebuilds this source."""
    source = str(path)
    stat = path.stat()
    old = db.execute('SELECT * FROM files WHERE path=?', (source,)).fetchone()
    if old and old['size'] == stat.st_size and old['modified'] == stat.st_mtime_ns:
        return 0
    with path.open('rb') as handle:
        first = handle.readline()
        head = hashlib.sha256(first).hexdigest()
        try:
            meta = json.loads(first).get('payload') or {}
        except (ValueError, AttributeError):
            return 0
        eligible = (project_key(meta.get('cwd')) == project_key(team)
                    and meta.get('thread_source', 'user') == 'user'
                    and not isinstance(meta.get('source'), dict))
        reset = old is None or old['head'] != head or stat.st_size < old['offset']
        if reset:
            db.execute('DELETE FROM snapshots WHERE task IN (SELECT id FROM tasks WHERE source=?)', (source,))
            db.execute('DELETE FROM tasks WHERE source=?', (source,))
        state = {} if reset else json.loads(old['state'])
        offset = 0 if reset else old['offset']
        count = 0
        if eligible:
            handle.seek(offset)
            while True:
                line = handle.readline()
                if not line or not line.endswith(b'\n'):
                    break  # partial writer line: leave its byte offset for the next refresh
                offset = handle.tell()
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                count += 1
                stamp = epoch(d.get('timestamp'))
                if stamp is None:
                    continue
                request = user_request(d)
                if request and request != state.get('request'):
                    state['request'] = request
                    state['sequence'] = state.get('sequence', 0) + 1
                    state['task'] = hashlib.sha256(f'{source}:{state["sequence"]}'.encode()).hexdigest()
                    db.execute('INSERT OR IGNORE INTO tasks VALUES (?,?,?,?,?)',
                               (state['task'], source, request, stamp, stamp))
                task = state.get('task')
                if not task:
                    continue
                p = d.get('payload') or {}
                activity = (d.get('type') == 'token_usage_record'
                            or (d.get('type') == 'response_item' and p.get('role') == 'assistant')
                            or (d.get('type') == 'event_msg' and p.get('type') in
                                ('token_count', 'task_complete', 'task_started')))
                if activity:
                    db.execute('UPDATE tasks SET end=MAX(end,?) WHERE id=?', (stamp, task))
                if d.get('type') != 'event_msg' or p.get('type') != 'token_count':
                    continue
                limits = p.get('rate_limits') or {}
                for slot in ('primary', 'secondary'):
                    window = limits.get(slot) or {}
                    used = number(window.get('used_percent'), high=100)
                    if used is None:
                        continue
                    record = (task, stamp, slot, str(limits.get('limit_id') or 'unknown'), used,
                              number(window.get('window_minutes')), number(window.get('resets_at')))
                    # SQLite NULLs are not unique: explicit null-safe duplicate lookup.
                    if not db.execute('SELECT 1 FROM snapshots WHERE task=? AND stamp=? AND slot=? AND limit_id=? '
                                      'AND used=? AND minutes IS ? AND reset IS ?', record).fetchone():
                        db.execute('INSERT INTO snapshots VALUES (?,?,?,?,?,?,?)', record)
        else:
            offset = stat.st_size
        db.execute('INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?)',
                   (source, offset, stat.st_size, stat.st_mtime_ns, json.dumps(state), head))
        return count


def segment_snapshots(samples):
    """Split on window changes (>1s reset jitter) or unexplained percentage decreases."""
    segments = []
    seen = set()
    for item in sorted(samples, key=lambda s: s['stamp']):
        s = dict(item)
        identity = tuple(s.get(k) for k in ('stamp', 'used', 'minutes', 'reset'))
        if identity in seen:
            continue
        seen.add(identity)
        reason = 'first'
        if segments:
            first, last = segments[-1]['samples'][0], segments[-1]['samples'][-1]
            a, b = first['reset'], s['reset']
            if first['minutes'] != s['minutes'] or ((a is None) != (b is None)) or (a is not None and abs(a-b) > 1):
                reason = 'window_changed'
            elif s['used'] < last['used']:
                reason = 'decrease_uncertain'
            else:
                segments[-1]['samples'].append(s)
                continue
        segments.append({'reason': reason, 'samples': [s]})
    return segments


def request_metadata(team):
    result = {}
    for path in (team / 'Requests').glob('*/request.json'):
        try:
            d = json.loads(path.read_text(encoding='utf-8-sig'))
            result[path.parent.name] = {'project': d.get('project_path') or '', 'agent': d.get('agent') or '',
                                       'task': str(d.get('request') or '').strip().split('\n')[0][:120],
                                       'engine': d.get('engine') or ''}
        except (OSError, ValueError, IndexError):
            continue
    return result


def report(db, metadata, project=''):
    rows, observed = [], set()
    for task in db.execute('SELECT * FROM tasks ORDER BY start DESC'):
        meta = metadata.get(task['request'])
        if not meta or (project and project_key(meta['project']) != project_key(project)):
            continue  # no attribution by timestamps, folders or borrowed project context
        observed.add(task['request'])
        base = {**meta, 'request': task['request'], 'task_start': hk(task['start']), 'task_end': hk(task['end']),
                'elapsed_minutes': round((task['end']-task['start'])/60, 1), 'active_compute_minutes': None,
                'session': Path(task['source']).stem, 'source': task['source']}
        samples = db.execute('SELECT * FROM snapshots WHERE task=? ORDER BY stamp', (task['id'],)).fetchall()
        groups = {}
        for sample in samples:
            groups.setdefault((sample['slot'], sample['limit_id']), []).append(sample)
        if not groups:
            rows.append({**base, 'slot': None, 'window_minutes': None, 'used_start': None, 'used_end': None,
                         'delta_pp': None, 'observation_start': None, 'observation_end': None, 'status': 'missing'})
        for (slot, limit), values in groups.items():
            for i, segment in enumerate(segment_snapshots(values), 1):
                first, last = segment['samples'][0], segment['samples'][-1]
                delta = round(last['used']-first['used'], 6) if len(segment['samples']) > 1 else None
                rows.append({**base, 'slot': slot, 'limit_id': limit, 'segment': i,
                             'window_minutes': first['minutes'], 'reset_at': hk(first['reset']),
                             'used_start': first['used'], 'used_end': last['used'], 'delta_pp': delta,
                             'observation_start': hk(first['stamp']), 'observation_end': hk(last['stamp']),
                             'samples': len(segment['samples']), 'boundary': segment['reason'],
                             'status': 'single_sample' if delta is None else ('unchanged' if delta == 0 else 'observed')})
    for request, meta in metadata.items():
        if request not in observed and (not project or project_key(meta['project']) == project_key(project)):
            rows.append({**meta, 'request': request, 'task_start': None, 'task_end': None, 'elapsed_minutes': None,
                         'active_compute_minutes': None, 'slot': None, 'window_minutes': None,
                         'used_start': None, 'used_end': None, 'delta_pp': None, 'observation_start': None,
                         'observation_end': None, 'status': 'missing'})
    rows.sort(key=lambda r: (r['request'], r['task_start'] or '', r.get('slot') or '', r.get('segment', 0)), reverse=True)
    return rows


def top3_groups(rows):
    """Rank individual observed segments, never totals or unlike allowance windows."""
    groups = {}
    for row in rows:
        if (row.get('status') != 'observed' or row.get('boundary') == 'decrease_uncertain'
                or row.get('delta_pp') is None or row['delta_pp'] <= 0
                or not row.get('reset_at') or not row.get('window_minutes')
                or not row.get('slot') or not row.get('limit_id')):
            continue
        key = (row.get('engine', ''), row['limit_id'], row['slot'], row['window_minutes'])
        groups.setdefault(key, []).append(row)
    result = []
    for (engine, limit, slot, minutes), candidates in sorted(groups.items()):
        candidates.sort(key=lambda r: (-r['delta_pp'], r['observation_start'], r['request'],
                                       r.get('session', ''), r.get('segment', 0)))
        winners = []
        for row in candidates[:3]:
            rank = 1 + sum(r['delta_pp'] > row['delta_pp'] for r in candidates)
            ties = sum(r['delta_pp'] == row['delta_pp'] for r in candidates)
            winners.append({**row, 'rank': rank, 'tie_count': ties})
        result.append({'engine': engine, 'limit_id': limit, 'slot': slot, 'window_minutes': minutes,
                       'eligible_segments': len(candidates), 'rows': winners})
    return result


def refresh(team=TEAM, project='', codex_root=CODEX_ROOT, cache=None, force=False):
    team, codex_root = Path(team), Path(codex_root)
    cache = Path(cache) if cache else team / 'Logs/quota-cache.sqlite3'
    key = str(cache.resolve())
    with LOCK:
        db = connect(cache)
        try:
            count = 0
            if force or time.monotonic()-SCANS.get(key, -1e9) >= 30:
                for path in codex_root.glob('*/*/*/*.jsonl'):
                    try:
                        count += ingest(db, path, team)
                    except OSError:
                        continue
                db.commit()
                SCANS[key] = time.monotonic()
            rows = report(db, request_metadata(team), project)
            return {'rows': rows, 'top3_groups': top3_groups(rows),
                    'observed_through': max((r['observation_end'] for r in rows if r.get('observation_end')), default=None),
                    'project': project, 'updated': hk(time.time()), 'timezone': 'Asia/Hong_Kong',
                    'note': NOTE, 'read_lines': count, 'source': 'actual rate_limits snapshots',
                    'scope': 'account-level observations during request intervals; not additive'}
        finally:
            db.close()
