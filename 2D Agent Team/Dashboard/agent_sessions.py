"""Durable, role-bound inboxes for explicitly created Windows agent consoles."""
from pathlib import Path
import json
import os
import subprocess
import sys
import threading
import uuid

import psutil


def atomic_json(path, value):
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp, path)


# Settings that AI agent hosts (Codex, Claude) put in their own shells. If one of those
# shells restarts the dashboard, agent windows inherit them: TERM=dumb makes Codex stop at
# "Continue anyway? [y/N]" and CLAUDECODE blocks starting Claude inside "another" session.
HOST_ONLY_NAMES = {'TERM', 'NO_COLOR', 'GIT_TERMINAL_PROMPT', 'CLAUDECODE', 'CLAUDE_PID'}
HOST_ONLY_PREFIXES = ('CLAUDE_CODE_', 'CLAUDE_AGENT_SDK_', 'CODEX_SANDBOX', 'CODEX_THREAD_ID')


def console_environment(source=None):
    """A normal interactive environment for a new agent window."""
    source = os.environ if source is None else source
    return {name: value for name, value in source.items()
            if name.upper() not in HOST_ONLY_NAMES and not name.upper().startswith(HOST_ONLY_PREFIXES)}


class SessionManager:
    def __init__(self, team):
        self.team = Path(team)
        self.root = self.team / '.agent-sessions'
        self.lock = threading.Lock()

    def _path(self, session_id):
        if not isinstance(session_id, str) or len(session_id) != 32 or any(c not in '0123456789abcdef' for c in session_id):
            raise ValueError('Check New Agent, then click Send Instruction to open an agent window.')
        return self.root / session_id

    def _read(self, session_id):
        try:
            return json.loads((self._path(session_id) / 'session.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            raise ValueError('This agent session is unavailable. Check New Agent, then click Send Instruction.') from None

    @staticmethod
    def _alive(data):
        try:
            process = psutil.Process(data['pid'])
            return process.is_running() and abs(process.create_time() - data['process_started']) < .01
        except (psutil.Error, KeyError):
            return False

    def validate(self, session_id, engine, agent):
        data = self._read(session_id)
        if data['engine'] != engine or data['agent'] != agent:
            raise ValueError('Choose a session for this agent and engine.')
        if not self._alive(data):
            raise ValueError('This agent window has closed. Check New Agent, then click Send Instruction.')
        return data

    def list(self):
        result = []
        for path in sorted(self.root.glob('*/session.json')):
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                if self._alive(data):
                    result.append(data)
            except (OSError, ValueError):
                continue
        return result

    def next_number(self, agent):
        """Lowest free two-digit number among this agent's open windows (01, 02 ...)."""
        used = {item.get('number') for item in self.list() if item.get('agent') == agent}
        number = 1
        while f'{number:02d}' in used:
            number += 1
        return f'{number:02d}'

    def create(self, engine, agent, name, number=''):
        with self.lock:
            session_id = uuid.uuid4().hex
            folder = self._path(session_id)
            (folder / 'inbox').mkdir(parents=True)
            data = dict(id=session_id, engine=engine, agent=agent, name=name, project_path='')
            if number:
                data['number'] = number
            atomic_json(folder / 'session.json', data)
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name('agent_console.py')), str(folder)],
                cwd=self.team, env=console_environment(),
                creationflags=subprocess.CREATE_NEW_CONSOLE, close_fds=True)
            data.update(pid=process.pid, process_started=psutil.Process(process.pid).create_time())
            atomic_json(folder / 'session.json', data)
            return data

    def send(self, session_id, engine, agent, command, project_path, follow_up=None):
        with self.lock:
            data = self.validate(session_id, engine, agent)
            # Never mix explicitly different client project folders in one conversation.
            if project_path and data['project_path'] and os.path.normcase(project_path) != os.path.normcase(data['project_path']):
                raise ValueError('This session belongs to another project. Check New Agent, then send for this project.')
            folder = self._path(session_id)
            status_path = folder / 'status.json'
            if status_path.exists():
                status = json.loads(status_path.read_text(encoding='utf-8'))
                if status.get('state') in ('closed', 'error'):
                    raise ValueError(status.get('message', 'Agent stopped. Check New Agent, then click Send Instruction.'))
            if project_path and not data['project_path']:
                data['project_path'] = project_path
                atomic_json(folder / 'session.json', data)
            # A queued first request still carries the full launch prompt. Check inbox
            # before delivered because the console moves requests in that direction.
            if follow_up and (any((folder / 'inbox').glob('*.json')) or
                              any((folder / 'delivered').glob('*.json'))):
                command = [*command[:-1], follow_up]
            # Atomic publication prevents the console reading a partial instruction.
            from time import time_ns
            sequence = max(time_ns(), data.get('last_sequence', 0) + 1)
            data['last_sequence'] = sequence
            atomic_json(folder / 'session.json', data)
            message_id = f'{sequence:020d}-{uuid.uuid4().hex}.json'
            if engine == 'codex' and any((folder / 'delivered').glob('*.json')):
                # Existing consoles keep running old code. A separate attached worker
                # delivers only this message, without restarting or replacing the CLI.
                pending = folder / 'pending'
                pending.mkdir(exist_ok=True)
                item = pending / message_id
                atomic_json(item, {'command': command})
                receipt = folder / 'receipts' / message_id
                try:
                    subprocess.run([sys.executable, str(Path(__file__).with_name('console_delivery.py')),
                                    str(folder), message_id], cwd=self.team,
                                   capture_output=True, timeout=15,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                except (OSError, subprocess.TimeoutExpired) as error:
                    raise ValueError('Message saved but console delivery failed or timed out. Check the agent window before resending.') from error
                if receipt.exists():
                    outcome = json.loads(receipt.read_text(encoding='utf-8'))
                    if outcome['state'] == 'failed':
                        raise ValueError(outcome['message'])
                    return outcome
                raise ValueError('Message saved but console delivery could not be confirmed. Do not resend until checking the agent window.')
            atomic_json(folder / 'inbox' / message_id, {'command': command})
            return {'state': 'queued', 'message': 'Saved to the agent launch queue; receipt has not been confirmed.'}
