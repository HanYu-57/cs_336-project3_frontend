"""Shared setup checks. Executable with a fresh venv's Python, including on iLab."""
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys


def requirements(path):
    for line in path.read_text().splitlines():
        line = line.partition('#')[0].strip()
        if line.startswith('-r '):
            yield from requirements(path.parent / line[3:].strip())
        elif line:
            yield line


def satisfied(path):
    # pip is installed by venv and carries a PEP 508 parser on fresh machines.
    from pip._vendor.packaging.requirements import Requirement
    try:
        for line in requirements(path):
            req = Requirement(line)
            if not req.specifier.contains(version(req.name)):
                return False
    except PackageNotFoundError:
        return False
    return True


def provision(directory, files, check_source):
    import fcntl
    import os
    import subprocess
    import tempfile

    if directory.is_symlink() or (directory / '.venv').is_symlink():
        raise ValueError('Existing deployment path is a symbolic link. Inspect the remote directory before retrying.')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(directory / '.launcher.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for name, content in files.items():
            target = directory / name
            if target.is_symlink() or (target.exists() and
                    (not target.is_file() or target.read_bytes() != content.encode())):
                raise ValueError('Existing ' + name + ' differs. Compare the remote and local copies before retrying.')
        for name, content in files.items():
            target = directory / name
            if not target.exists():
                print("Preparing " + name, flush=True)
                with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temp:
                    path = Path(temp.name)
                try:
                    path.write_bytes(content.encode())
                    os.link(path, target)  # Atomic publication without overwriting a concurrent file.
                finally:
                    path.unlink(missing_ok=True)
        python = directory / '.venv/bin/python'
        if not python.is_file():
            stage('create the iLab virtual environment', [sys.executable, '-m', 'venv', directory / '.venv'])
        if not (directory / '.venv/pyvenv.cfg').is_file():
            raise ValueError('Existing .venv is invalid. Inspect or repair the remote virtual environment.')
        req = directory / 'requirements.txt'
        check = [python, '-c', check_source, str(req)]
        if subprocess.run(check, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            stage('install runner dependencies (check package index access)', [python, '-m', 'pip', 'install', '-r', req])
        stage('validate runner dependencies', [python, '-m', 'pip', 'check'])
        stage('verify the installed runner modules', [python, '-c', 'import psycopg2, sqlparse'])
        raw = stage('run SELECT 1 (check database access)', [python, directory / 'ilab_script.py', '--json', 'SELECT 1'])
        if json.loads(raw).get('rows') != [[1]]:
            raise ValueError('SELECT 1 failed. Check database access on iLab.')


def stage(description, argv):
    import subprocess
    print('Preparing to ' + description, flush=True)
    result = subprocess.run(argv, capture_output=True)
    if result.returncode:
        raise ValueError('Could not ' + description + '. Check the remote environment and retry.')
    return result.stdout


if __name__ == '__main__':
    if len(sys.argv) == 2:
        sys.exit(0 if satisfied(Path(sys.argv[1])) else 1)
    payload = json.load(sys.stdin)
    try:
        provision(Path(payload['directory']), payload['files'], payload['check'])
    except ValueError as exc:
        print(str(exc))
        sys.exit(1)
