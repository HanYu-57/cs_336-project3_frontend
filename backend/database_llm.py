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
import sqlparse
from sqlparse import tokens

if __package__:
    from .ilab_script import read_only_select
else:
    from ilab_script import read_only_select

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = 'nemotron-3-nano:4b'


class OllamaError(RuntimeError):
    pass


class DatabaseQueryError(RuntimeError):
    def __init__(self, message, attempts=()):
        super().__init__(message)
        self.attempts = tuple(attempts)


def diagnostic_sql(sql, user):
    if not re.match(r'(?i)^\s*(SELECT|WITH)\b', sql):
        return None
    parts = []
    for kind, value in sqlparse.lexer.tokenize(sql):
        if kind in tokens.Comment:
            continue
        if kind in tokens.Literal.String or value.startswith('$') or kind in tokens.Error:
            value = '?'
        parts.append(value)
    display = ''.join(parts)
    if user:
        display = re.sub(r'\b' + re.escape(user) + r'\b', '[redacted]', display, flags=re.I)
    return display[:4000]


def database_diagnostic(result):
    messages = {
        '42883': 'Undefined function or unsupported argument types.',
        '42703': 'Undefined column.', '42P01': 'Undefined table or missing FROM entry.',
        '42702': 'Ambiguous column.', '42601': 'Syntax error.',
        '42803': 'Invalid grouping.', '42501': 'Insufficient privileges.',
        '57014': 'Query canceled or timed out.', '25006': 'Read-only transaction.',
    }
    code = result.get('sqlstate')
    if isinstance(code, str) and re.fullmatch('[0-9A-Z]{5}', code):
        return f"PostgreSQL {code}: {messages.get(code, 'Query failed.')}"
    return 'Database runner returned an error.'


def scalar_count_answer(sql, result):
    # Only recognize a single, ungrouped COUNT over simple identifiers.
    # Expressions, windows, set operations and multi-column results stay on the model path.
    name = r'[A-Za-z_][A-Za-z0-9_]*'
    column = rf'(?:{name}\.)?{name}'
    argument = rf'(?:\*|(?:DISTINCT\s+)?{column}|DISTINCT\s*\(\s*{column}(?:\s*,\s*{column})+\s*\))'
    match = re.match(rf'^SELECT\s+COUNT\s*\(\s*({argument})\s*\)\s+(?:(?:AS\s+)?{name}\s+)?FROM\s+', sql, re.I)
    if not match or re.search(r'\b(GROUP|HAVING|UNION|INTERSECT|EXCEPT)\b', sql, re.I):
        return None
    rows = result['rows']
    if len(result['columns']) != 1 or len(rows) != 1 or len(rows[0]) != 1:
        return None
    value = rows[0][0]
    if type(value) is not int or value < 0:
        return None
    table = re.fullmatch(rf'({name})\s*;?', sql[match.end():], re.I)
    if table and match[1] == '*':
        return f"The {table[1]} table contains {value:,} {'row' if value == 1 else 'rows'}."
    return f"The count is {value:,}."


def missing_group_counts(sql, result):
    """Spell out a missing grouping key rather than treating it as another named entity."""
    name = r'[A-Za-z_][A-Za-z0-9_]*'
    key = rf'(?:{name}\.)?{name}'
    projection = rf'^SELECT\s+{key}(?:\s*,\s*{key})*\s*,\s*COUNT\s*\(\s*\*\s*\)(?:\s+(?:AS\s+)?{name})?\s+FROM\b'
    rows, columns = result['rows'], result['columns']
    if (len(columns) < 2 or len(rows) > 50 or not re.match(projection, sql, re.I)
            or not re.search(r'\bGROUP\s+BY\b', sql, re.I)
            or re.search(r'\b(UNION|INTERSECT|EXCEPT)\b', sql, re.I)
            or not any(None in row[:-1] for row in rows)):
        return None
    lines = []
    for row in rows:
        keys = ', '.join(f"{col}={value if value is not None else 'unknown'}"
                         for col, value in zip(columns[:-1], row[:-1]))
        lines.append(f'{keys}: {row[-1]:,}')
    return '\n'.join(lines)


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


def sql_candidate(raw):
    raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.S | re.I).strip()
    fenced = re.search(r'```(?:sql|postgresql)?\s*\n?(.*?)```', raw, re.S | re.I)
    if fenced:
        raw = fenced.group(1).strip()
    raw = re.sub(r'^SQL\s*:\s*', '', raw, flags=re.I)
    return raw


def extract_sql(raw):
    sql = read_only_select(sql_candidate(raw))
    # PostgreSQL takes one row expression for a composite DISTINCT count.
    # Start only on an actual, unqualified COUNT token, never inside quoted text.
    if 'distinct' not in sql.lower():
        return sql
    ident = r'[A-Za-z_][A-Za-z0-9_]*'
    col = rf'(?:{ident}\.)?{ident}'
    pattern = re.compile(rf'count\s*\(\s*distinct\s+({col}(?:\s*,\s*{col})+)\s*\)', re.I)
    offset = 0
    insertions = []
    previous = None
    for kind, value in sqlparse.lexer.tokenize(sql):
        if value.lower() == 'count' and previous != '.':
            match = pattern.match(sql, offset)
            if match:
                insertions.append(match.span(1))
        offset += len(value)
        if not (kind in tokens.Whitespace or kind in tokens.Comment):
            previous = value
    for start, end in reversed(insertions):
        sql = sql[:start] + '(' + sql[start:end] + ')' + sql[end:]
    return sql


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


def entity_scope(question, schema):
    """Resolve simple inventory requests only when the noun matches a declared table."""
    match = re.fullmatch(
        r'(?:how many|list(?: all)?)\s+(?:(?:distinct|different|unique)\s+)?([a-z]+)'
        r'(?: are)? (in (?:this|the) database|represented in the (?:mortgage )?dataset)[?.!]*',
        ' '.join(question.lower().split()),
    )
    if match:
        noun, scope = match.groups()
        for table in re.findall(r'CREATE TABLE (\w+)\s*\(', schema, re.I):
            plural = table[:-1] + 'ies' if table.endswith('y') else table + 's'
            if noun in (table, plural):
                return table, scope.startswith('represented')
    return None


def answer_question(question, ssh, args, schema, summary):
    attempts = []
    scope = entity_scope(question, schema)
    feedback = ''
    if scope:
        table, represented = scope
        if represented:
            feedback = f'\nScope: only {table} records actually referenced by application rows. Join both tables using the declared relationship path and exclude unmatched keys.'
        else:
            feedback = f'\nScope: inventory of the {table} table itself. Use {table} as the sole source. Each row represents one entity. Count its rows with COUNT(*) or list its records, as requested.'
    for attempt in range(args.retries + 1):
        try:
            raw = generate(schema + '\nQuestion: ' + question + feedback + '\nSQL:', args)
        except OllamaError as exc:
            exc.attempts = (*attempts, (None, 'Ollama could not generate the statement.'))
            raise
        if args.debug:
            print('\n[Raw model output]', raw)
        try:
            sql = extract_sql(raw)
            if scope:
                # Inspect source tokens, excluding SQL strings and comments.
                words = [v.lower() for k, v in sqlparse.lexer.tokenize(sql)
                         if k not in tokens.Whitespace and k not in tokens.Comment]
                sources = set()
                for i, word in enumerate(words[:-1]):
                    if word == 'from' or word.endswith('join'):
                        name = i + 1
                        if words[name + 1:name + 2] == ['.'] and name + 2 < len(words):
                            name += 2
                        sources.add(words[name].strip('"'))
                if table not in sources or (represented and 'application' not in sources):
                    raise ValueError('Use the entity table and population specified in Scope.')
                if not represented:
                    if sources != {table} or 'where' in words:
                        raise ValueError('Use the complete entity table for this unrestricted inventory.')
                    if question.strip().lower().startswith('how many') and words[:5] != ['select', 'count', '(', '*', ')']:
                        raise ValueError('Count rows of the entity table; a single key component may repeat.')
        except ValueError as exc:
            attempts.append((diagnostic_sql(sql_candidate(raw), getattr(args, 'user', None)),
                             'Local validation rejected the generated statement before execution.'))
            feedback += '\nPrevious output: ' + raw + '\nError: ' + str(exc) + '\nGenerate a new query from the schema and relationship rules. Do not merely rename tables. Check every column and JOIN.'
            continue
        if args.debug:
            print('[SQL]', sql)
        try:
            result = execute_sql(ssh, sql, args)
        except DatabaseQueryError:
            attempts.append((diagnostic_sql(sql, getattr(args, 'user', None)), 'Unexpected database runner response.'))
            raise DatabaseQueryError('Database query failed. Check the query or iLab setup.', attempts) from None
        except (paramiko.SSHException, EOFError, OSError) as exc:
            exc.attempts = (*attempts, (diagnostic_sql(sql, getattr(args, 'user', None)),
                                        'SSH interrupted while waiting for the database runner.'))
            raise
        if result.get('ok'):
            if args.debug:
                print('[Database result]', json.dumps(result, ensure_ascii=False))
            sample = dict(result, rows=result['rows'][:50], truncated=len(result['rows']) > 50)
            prompt = summary + '\n' + json.dumps({'question': question, 'sql': sql, 'result': sample}, ensure_ascii=False) + '\nAnswer:'
            try:
                answer = (scalar_count_answer(sql, result) or missing_group_counts(sql, result)
                          or generate(prompt, args).strip())
                if not answer:
                    raise OllamaError('Model returned no English answer.')
            except OllamaError as exc:
                exc.attempts = (*attempts, (diagnostic_sql(sql, getattr(args, 'user', None)),
                                            'SQL succeeded; Ollama could not summarize the result.'))
                raise
            return {
                "question": question,
                "sql": sql,
                "result": result,
                "answer": answer,
            }
        attempts.append((diagnostic_sql(sql, getattr(args, 'user', None)), database_diagnostic(result)))
        if args.debug:
            print('[Database error]', result.get('error', 'Unknown error'))
        feedback += '\nPrevious SQL: ' + sql + '\nDatabase error: ' + result.get('error', 'Unknown error') + '\nGenerate a new query from the schema and relationship rules. Do not merely rename tables. Check every column and JOIN.'
    raise DatabaseQueryError('Database query failed after all attempts.', attempts)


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
