#!/usr/bin/env python3
"""Bootstrap CS336 Project 3 on macOS/Linux using only the standard library."""
from contextlib import ExitStack
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent


def run(cmd, **kwargs):
    return subprocess.run([str(x) for x in cmd], check=True, **kwargs)


def step(message):
    print('\n[Setup] ' + message, flush=True)


def ready(url):
    try:
        with urllib.request.urlopen(url + '/api/tags', timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def ensure_ollama_linux_prerequisites():
    """Install missing Linux installer tools using the native package manager."""
    tools = ('curl', 'zstd', 'tar', 'gzip', 'awk', 'sed', 'grep', 'uname', 'install')
    missing = [tool for tool in tools if not shutil.which(tool)]
    # Refresh CA certificates on minimal systems as well.
    ca_paths = ('/etc/ssl/certs/ca-certificates.crt',
                '/etc/pki/tls/certs/ca-bundle.crt', '/etc/ssl/cert.pem')
    if not missing and any(Path(p).is_file() for p in ca_paths):
        return
    step('Installing Linux prerequisites for Ollama')
    prefix = [] if os.geteuid() == 0 else ['sudo']
    if prefix and not shutil.which('sudo'):
        raise RuntimeError('System packages require root or sudo. Install curl, ca-certificates, zstd, tar, gzip and core utilities first.')
    packages = ['curl', 'ca-certificates', 'zstd', 'tar', 'gzip', 'gawk', 'sed', 'grep', 'coreutils']
    if shutil.which('apt-get'):
        run(prefix + ['apt-get', 'update'])
        run(prefix + ['apt-get', 'install', '-y'] + packages)
    elif shutil.which('dnf'):
        run(prefix + ['dnf', 'install', '-y'] + packages)
    elif shutil.which('pacman'):
        run(prefix + ['pacman', '-S', '--needed', '--noconfirm'] + packages)
    else:
        raise RuntimeError('Unsupported Linux package manager. Install Ollama prerequisites manually.')
    missing = [tool for tool in tools if not shutil.which(tool)]
    if missing or not any(Path(p).is_file() for p in ca_paths):
        raise RuntimeError('Ollama prerequisites still missing: ' + ', '.join(missing or ['CA certificates']))


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def ollama_setup(model, resources):
    url = 'http://127.0.0.1:11434'
    exe = shutil.which('ollama')
    if not exe and Path('/Applications/Ollama.app/Contents/Resources/ollama').is_file():
        exe = '/Applications/Ollama.app/Contents/Resources/ollama'
    if not exe:
        step('Ollama not installed.')
        if input('Install Ollama now? [y/N] ').strip().lower() != 'y':
            raise RuntimeError('Install Ollama from https://ollama.com/download and rerun.')
        if platform.system() == 'Darwin' and shutil.which('brew'):
            run(['brew', 'install', 'ollama'])
        elif platform.system() == 'Linux':
            ensure_ollama_linux_prerequisites()
            with tempfile.TemporaryDirectory() as tmp:
                installer = Path(tmp) / 'install.sh'
                run(['curl', '-fsSL', 'https://ollama.com/install.sh', '-o', installer])
                run(['sh', installer])
        else:
            raise RuntimeError('Install Ollama from https://ollama.com/download and rerun. macOS automatic installation requires Homebrew.')
        exe = shutil.which('ollama')
        if not exe:
            raise RuntimeError('Ollama installed but not on PATH. Open a new terminal and rerun.')
    if ready(url) is None:
        step('Starting Ollama server')
        env = dict(os.environ, OLLAMA_HOST='127.0.0.1:11434')
        with (ROOT / 'ollama.log').open('a') as log:
            server = subprocess.Popen([exe, 'serve'], stdout=log, stderr=log, env=env, start_new_session=True)
        resources.callback(stop_process, server)
        for _ in range(30):
            if ready(url) is not None:
                break
            time.sleep(1)
        else:
            raise RuntimeError('Ollama failed to start; inspect ollama.log.')
    tags = ready(url)
    if tags is None:
        raise RuntimeError('Ollama API unavailable.')
    if model not in {m.get('name') for m in tags.get('models', [])}:
        step('Downloading ' + model)
        run([exe, 'pull', model], env=dict(os.environ, OLLAMA_HOST=url))
    step('Ollama and model ready')
    return url


def local_setup(venv=ROOT / '.venv', req=ROOT / 'requirements-local.txt'):
    python = venv / 'bin/python'
    if not python.is_file():
        step('Creating local virtual environment')
        run([sys.executable, '-m', 'venv', venv])
    step('Checking local Python requirements')
    if subprocess.run([python, ROOT / 'setup_env.py', req]).returncode:
        step('Installing missing or incompatible dependencies')
        run([python, '-m', 'pip', 'install', '-r', req])
    else:
        step('Reusing installed dependencies')
    run([python, '-m', 'pip', 'check'])
    return python


def remote_setup(ssh, args):
    source = (ROOT / 'setup_env.py').read_text()
    files = {name: (ROOT / name).read_text() for name in ('requirements.txt', 'ilab_script.py')}
    payload = dict(directory=args.remote_dir, files=files, check=source)
    step('Verifying iLab runner, dependencies and PostgreSQL access (SELECT 1)')
    stdin, stdout, stderr = ssh.exec_command('python3 -c ' + shlex.quote(source) + ' 2>/dev/null', timeout=300)
    try:
        stdin.write(json.dumps(payload))
        stdin.flush()
        stdin.channel.shutdown_write()
        output = ''
        for line in stdout:
            output = line.strip()
            if output.startswith('Preparing '):
                step(output)
        if stdout.channel.recv_exit_status():
            if output.startswith(('Existing ', 'Could not ', 'SELECT 1 failed.')):
                raise RuntimeError(output)
            raise RuntimeError('iLab setup failed. Check Python 3, home directory permissions and disk space.')
    finally:
        stdout.channel.close()
    step('iLab runner ready')



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='ilab1.cs.rutgers.edu')
    parser.add_argument('--user')
    parser.add_argument('--model', default='nemotron-3-nano:4b')
    parser.add_argument('--debug', action='store_true')
    parser.add_argument('--setup-only', action='store_true')
    args = parser.parse_args()
    if platform.system() not in ('Darwin', 'Linux'):
        raise RuntimeError('Use macOS or Linux (including WSL).')
    for name in ('database_llm.py', 'ilab_script.py', 'sql_prompt.txt', 'summary_prompt.txt', 'requirements.txt', 'requirements-local.txt'):
        if not (ROOT / name).is_file():
            raise RuntimeError('Missing project file: ' + name)
    python = ROOT / '.venv/bin/python'
    if Path(sys.prefix).resolve() != (ROOT / '.venv').resolve():
        if not python.is_file():
            step('Creating local virtual environment')
            run([sys.executable, '-m', 'venv', ROOT / '.venv'])
        os.execv(str(python), [str(python), str(ROOT / 'start.py'), *sys.argv[1:]])
    local_setup()
    import database_llm
    args.user = args.user or input('Rutgers NetID: ').strip()
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]*', args.user) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', args.host):
        raise RuntimeError('Invalid NetID or hostname.')
    args.remote_dir = None
    args.retries = 2
    step('Authenticating to iLab using Paramiko (one password)')
    with ExitStack() as resources, database_llm.connect_ilab(args) as ssh:
        remote_setup(ssh, args)
        args.ollama = ollama_setup(args.model, resources)
        if not args.setup_only:
            step('Launching database_llm using existing SSH connection')
            database_llm.run(ssh, args)
    print('SSH connection closed.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        print('Setup failed:', exc, file=sys.stderr)
        print('Startup stopped. No further setup or application launch will occur.', file=sys.stderr)
        sys.exit(1)
