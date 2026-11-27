"""Shared helpers for the browser checks (Python Playwright; run with ~/.local/bin/pwpy or any Python with playwright).

Every check takes the game's directory: it starts the game's own server (node server/server.js) on a free port,
drives Chromium against it and exits non-zero on the first failure. Screenshots go to ~/tmp/e2e/<game>/.
"""
import contextlib
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

NODE = shutil.which('node') or str(pathlib.Path.home() / '.local/node/bin/node')
SHOTS = pathlib.Path.home() / 'tmp' / 'e2e'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def serve(game):
    game = pathlib.Path(game).resolve()
    port = free_port()
    proc = subprocess.Popen([NODE, 'server/server.js'], cwd=game, env={**os.environ, 'PORT': str(port)},
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    base = f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(base + '/healthz', timeout=1)
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise SystemExit('the server did not start: ' + proc.stderr.read().decode()[-500:])
        yield base
    finally:
        proc.terminate()
        proc.wait(5)


def app_of(game):
    return json.loads((pathlib.Path(game) / 'package.json').read_text())['name'].removesuffix('-game')


def shots(game):
    d = SHOTS / app_of(game)
    d.mkdir(parents=True, exist_ok=True)
    return d


class Check:
    """Collects failures; `ok(cond, what)` prints and remembers, `done()` exits with the verdict."""

    def __init__(self, name):
        self.name, self.failed = name, []

    def ok(self, cond, what):
        print(('  ok   ' if cond else '  FAIL ') + what)
        if not cond:
            self.failed.append(what)
        return cond

    def done(self):
        print(f'{self.name}: ' + ('passed' if not self.failed else f'FAILED ({len(self.failed)})'))
        sys.exit(1 if self.failed else 0)


def watch_errors(page):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    return errors


def wait_controlled(page, timeout=10000):
    """Wait until the service worker is active, then reload so that it controls the page."""
    page.wait_for_function('navigator.serviceWorker && navigator.serviceWorker.ready.then(() => true)', timeout=timeout)
    page.evaluate('navigator.serviceWorker.ready')
    if not page.evaluate('!!navigator.serviceWorker.controller'):
        page.reload()
        page.wait_for_function('!!navigator.serviceWorker.controller', timeout=timeout)
