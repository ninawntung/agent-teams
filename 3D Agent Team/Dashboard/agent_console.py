"""Own one named console and deliver its saved instructions to its CLI input."""
from pathlib import Path
import ctypes
import json
import subprocess
import sys
import time

from agent_sessions import atomic_json


def write_console_text(text):
    # Write only to our inherited console input buffer. No foreground-window typing.
    import win32console
    import win32con
    handle = win32console.GetStdHandle(win32console.STD_INPUT_HANDLE)
    events = []
    # INPUT_RECORD stores one UTF-16 unit. Preserve non-BMP characters as surrogates.
    units = text.encode('utf-16-le', errors='surrogatepass')
    for offset in range(0, len(units), 2):
        char = chr(int.from_bytes(units[offset:offset + 2], 'little'))
        for down in (True, False):
            record = win32console.PyINPUT_RECORDType(win32console.KEY_EVENT)
            record.KeyDown = down
            record.RepeatCount = 1
            record.Char = char
            record.VirtualKeyCode = 0
            record.ControlKeyState = 0
            events.append(record)
    for start in range(0, len(events), 256):
        handle.WriteConsoleInput(events[start:start + 256])
    time.sleep(.2)
    for down in (True, False):
        record = win32console.PyINPUT_RECORDType(win32console.KEY_EVENT)
        record.KeyDown = down
        record.RepeatCount = 1
        record.Char = '\r'
        record.VirtualKeyCode = win32con.VK_RETURN
        handle.WriteConsoleInput([record])


def run(folder):
    folder = Path(folder).resolve()
    data = json.loads((folder / 'session.json').read_text(encoding='utf-8'))
    title = data['name']
    ctypes.windll.kernel32.SetConsoleTitleW(title)
    print(f"{title} — {data['engine']}\nWaiting for instructions from the 3D booth team dashboard.\n", flush=True)
    child = None
    started_at = 0
    atomic_json(folder / 'status.json', {'state': 'waiting'})
    try:
        while True:
            ctypes.windll.kernel32.SetConsoleTitleW(title)
            if child is not None and child.poll() is not None:
                atomic_json(folder / 'status.json', {'state': 'closed', 'message': 'Agent CLI exited. Check New Agent, then click Send Instruction.'})
                return
            for item in sorted((folder / 'inbox').glob('*.json')):
                message = json.loads(item.read_text(encoding='utf-8'))
                if child is None:
                    child = subprocess.Popen(message['command'], cwd=folder.parent.parent)
                    started_at = time.monotonic()
                else:
                    # Let the interactive CLI initialize its console before follow-ups.
                    if time.monotonic() - started_at < 3:
                        break
                    write_console_text(message['command'][-1])
                done = folder / 'delivered'
                done.mkdir(exist_ok=True)
                item.replace(done / item.name)
                atomic_json(folder / 'status.json', {'state': 'running'})
            time.sleep(.5)
    except Exception as error:
        atomic_json(folder / 'status.json', {'state': 'error', 'message': f'Console delivery failed: {error}. Check New Agent, then click Send Instruction.'})
        print(f'Console delivery failed: {error}', flush=True)
    finally:
        if child is not None and child.poll() is None:
            child.wait()


if __name__ == '__main__':
    run(sys.argv[1])
