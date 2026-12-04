#!/usr/bin/env python3
"""Local Ollama/SSH client for CS336 Project 3."""
import argparse
import getpass
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shlex
import urllib.request

# Enable terminal cursor editing on macOS/Linux when available.
try:
    import readline
except ImportError:
    readline = None

import paramiko

if __package__:
    from .ilab_script import read_only_select
else:
    from ilab_script import read_only_select

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = 'nemotron-3-nano:4b'


class OllamaError(RuntimeError):
    pass


class DatabaseQueryError(RuntimeError):
    pass


def generate(prompt, args):
    payload = {'model': args.model, 'prompt': prompt, 'stream': False,
               'options': {'temperature': 0, 'num_ctx': 8192, 'num_predict': 2048}}
    try:
        request = urllib.request.Request(
            args.ollama.rstrip('/') + '/api/generate',
            data=json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.load(response)
        if result.get('error') or not isinstance(result.get('response'), str):
            raise OllamaError('Ollama returned an invalid response.')
        return result['response']
    except (OSError, HTTPException, ValueError, AttributeError) as exc:
        raise OllamaError('Ollama request failed.') from exc


def extract_sql(raw):
    raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.S | re.I).strip()
    fenced = re.search(r'```(?:sql|postgresql)?\s*\n?(.*?)```', raw, re.S | re.I)
    if fenced:
        raw = fenced.group(1).strip()
    raw = re.sub(r'^SQL\s*:\s*', '', raw, flags=re.I)
    return read_only_select(raw)


def execute_sql(ssh, sql, args):
    base = args.remote_dir
    command = ' '.join(shlex.quote(s) for s in [base + '/.venv/bin/python', base + '/ilab_script.py', '--json'])
    # SQL is transported through stdin, never interpolated into a shell command.
    stdin, stdout, stderr = ssh.exec_command(command, timeout=60)
    stdin.write(sql)
    stdin.flush()
    stdin.channel.shutdown_write()
    # Drain both streams concurrently to avoid SSH channel flow-control deadlocks.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        out = pool.submit(stdout.read)
        err = pool.submit(stderr.read)
        output, errors = out.result().decode(), err.result().decode()
    status = stdout.channel.recv_exit_status()
    try:
        result = json.loads(output)
    except json.JSONDecodeError as exc:
        raise DatabaseQueryError(f'Remote exit {status}: {errors or output}') from exc
    if status and result.get('ok'):
        raise DatabaseQueryError(f'Unexpected remote exit {status}')
    return result


def answer_question(question, ssh, args, schema, summary):
    feedback = ''
    for attempt in range(args.retries + 1):
        raw = generate(schema + '\nQuestion: ' + question + feedback + '\nSQL:', args)
        if args.debug:
            print('\n[Raw model output]', raw)
        try:
            sql = extract_sql(raw)
        except ValueError as exc:
            feedback = '\nPrevious output: ' + raw + '\nError: ' + str(exc) + '\nGenerate a new query from the schema and relationship rules. Do not merely rename tables. Check every column and JOIN.'
            continue
        if args.debug:
            print('[SQL]', sql)
        result = execute_sql(ssh, sql, args)
        if result.get('ok'):
            if args.debug:
                print('[Database result]', json.dumps(result, ensure_ascii=False))
            sample = dict(result, rows=result['rows'][:50], truncated=len(result['rows']) > 50)
            prompt = summary + '\n' + json.dumps({'question': question, 'sql': sql, 'result': sample}, ensure_ascii=False) + '\nAnswer:'
            answer = generate(prompt, args).strip()
            if not answer:
                raise OllamaError('Model returned no English answer.')
            return {
                "question": question,
                "sql": sql,
                "result": result,
                "answer": answer,
            }
        if args.debug:
            print('[Database error]', result.get('error', 'Unknown error'))
        feedback = '\nPrevious SQL: ' + sql + '\nDatabase error: ' + result.get('error', 'Unknown error') + '\nGenerate a new query from the schema and relationship rules. Do not merely rename tables. Check every column and JOIN.'
    raise DatabaseQueryError('SQL generation failed after retries: ' + feedback)


def connect_ilab(args, password=None):
    ssh = paramiko.SSHClient()
    ssh.load_system_host_keys()
    if password is None:
        password = getpass.getpass('iLab password: ')
    try:
        ssh.connect(args.host, username=args.user, password=password,
                    look_for_keys=False, allow_agent=False, timeout=15,
                    auth_timeout=30, banner_timeout=30)
        ssh.get_transport().set_keepalive(30)
        if not args.remote_dir:
            _, stdout, stderr = ssh.exec_command('printf "%s" "$HOME"', timeout=15)
            home = stdout.read().decode().strip()
            if not home.startswith('/') or stdout.channel.recv_exit_status():
                raise RuntimeError('Could not determine remote home directory.')
            args.remote_dir = home + '/cs336/project3'
        return ssh
    except BaseException:
        ssh.close()
        raise
    finally:
        # Paramiko retains its authentication input on the live transport.
        transport = ssh.get_transport()
        handler = getattr(transport, 'auth_handler', None)
        if handler is not None:
            handler.password = None
            handler.interactive_handler = None
        del password


def run(ssh, args):
    schema = (ROOT / 'sql_prompt.txt').read_text()
    summary = (ROOT / 'summary_prompt.txt').read_text()
    print('Connected. Model:', args.model)
    while True:
        try:
            question = input('\nQuestion: ').strip()
            if question == 'exit':
                break
            if question:
                response = answer_question(question, ssh, args, schema, summary)
                print('Answer:', response['answer'])
        except (EOFError, KeyboardInterrupt):
            break
        except (paramiko.SSHException, OSError):
            raise
        except Exception as exc:
            print('Error:', exc)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host', default='ilab1.cs.rutgers.edu')
    p.add_argument('--user')
    p.add_argument('--remote-dir', help='Absolute remote project path; defaults to remote home/cs336/project3')
    p.add_argument('--model', default=DEFAULT_MODEL)
    p.add_argument('--ollama', default=os.getenv('OLLAMA_HOST', 'http://127.0.0.1:11434'))
    p.add_argument('--retries', type=int, choices=range(4), default=2)
    p.add_argument('--debug', action='store_true')
    args = p.parse_args()
    if '://' not in args.ollama:
        args.ollama = 'http://' + args.ollama
    args.user = args.user or input('Rutgers NetID: ').strip()
    with connect_ilab(args) as ssh:
        run(ssh, args)
    print('SSH connection closed.')


if __name__ == '__main__':
    main()
