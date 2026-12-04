"""Local execution check using a disposable console, never a production agent."""
from pathlib import Path
import ctypes
import json
import subprocess
import sys
import tempfile
import time

from agent_sessions import SessionManager


def wait_for(path, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists():
            return json.loads(path.read_text(encoding='utf-8'))
        time.sleep(.1)
    raise RuntimeError(f'Timed out waiting for {path.name}')


if len(sys.argv) > 1 and sys.argv[1] == '--child':
    report = Path(sys.argv[2])
    report.with_suffix('.ready').write_text('{}', encoding='utf-8')
    received = input()
    title = ctypes.create_unicode_buffer(256)
    ctypes.windll.kernel32.GetConsoleTitleW(title, 256)
    report.write_text(json.dumps(dict(text=received, title=title.value), ensure_ascii=False), encoding='utf-8')
else:
    with tempfile.TemporaryDirectory(prefix='astra-console-check-') as temp:
        manager = SessionManager(temp)
        session = manager.create('codex', 'agent_upgrade', 'Agent Upgrade')
        folder = manager._path(session['id'])
        report = Path(temp) / 'receipt.json'
        manager.send(session['id'], 'codex', 'agent_upgrade',
                     [sys.executable, str(Path(__file__).resolve()), '--child', str(report)], '')
        try:
            wait_for(report.with_suffix('.ready'))
            manager.send(session['id'], 'codex', 'agent_upgrade', ['probe', 'Follow up 繁體中文'], '')
            result = wait_for(report)
            assert result == {'text': 'Follow up 繁體中文', 'title': 'Agent Upgrade'}, result
            # Wait for the runner to record child exit and close its disposable window.
            deadline = time.monotonic() + 5
            while manager._alive(session) and time.monotonic() < deadline:
                time.sleep(.1)
            assert not manager._alive(session), 'Probe console did not close'
            print('PASS: named Windows console received the follow-up and Chinese text in the same process.')
        finally:
            if manager._alive(session):
                import psutil
                parent = psutil.Process(session['pid'])
                for child in parent.children(recursive=True):
                    child.terminate()
                parent.terminate()
