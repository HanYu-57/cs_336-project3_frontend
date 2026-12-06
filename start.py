#!/usr/bin/env python3
"""Launch Mortgage Explorer from a fresh project checkout."""
import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import signal
import subprocess
import sys

from backend import start as setup

ROOT = Path(__file__).resolve().parent


def choose(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for mode, description in [('cli', 'interactive terminal client'), ('live', 'live iLab dashboard'),
                              ('mock', 'offline mock dashboard')]:
        group.add_argument('--' + mode, dest='mode', action='store_const', const=mode, help=description)
    mode = parser.parse_args(argv).mode
    if mode:
        return mode
    options = ['cli', 'live', 'mock', 'exit']
    print('\nMortgage Explorer\n\n  1. CLI\n  2. Live Dashboard\n  3. Mock Dashboard\n  4. Exit\n')
    while True:
        try:
            choice = input('Choose [1–4]: ').strip()
        except EOFError:
            return 'exit'
        if choice in ('1', '2', '3', '4'):
            return options[int(choice) - 1]
        print('Enter a number from 1 to 4.')


def main(argv=None):
    mode = choose(argv)
    if mode == 'exit':
        return 0
    if mode == 'cli':
        os.execv(sys.executable, [sys.executable, str(ROOT / 'backend/start.py')])
    req = 'requirements.txt' if mode == 'live' else 'requirements-frontend.txt'
    python = setup.local_setup(ROOT / '.venv', ROOT / req)
    env = dict(os.environ, MORTGAGE_LAUNCH_MODE=mode)
    with ExitStack() as resources:
        if mode == 'live':
            env['OLLAMA_HOST'] = setup.ollama_setup('nemotron-3-nano:4b', resources)
        setup.step('Opening ' + mode + ' dashboard. Use the local URL below if the browser does not open.')
        server = subprocess.Popen([python, '-m', 'streamlit', 'run', 'app.py',
                                   '--server.address=127.0.0.1', '--server.headless=false',
                                   '--browser.serverAddress=127.0.0.1'], env=env, cwd=ROOT, start_new_session=True)
        resources.callback(setup.stop_process, server)
        return server.wait()


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Startup failed: {exc}. Check the setup step above and retry.')
