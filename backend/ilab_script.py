#!/usr/bin/env python3
"""CS336 Project 3: read-only PostgreSQL query runner on iLab."""
import argparse
import getpass
import json
import os
import sys

import sqlparse
from sqlparse import tokens


def read_only_select(sql):
    """Reject extra statements, SELECT INTO and modifying subqueries before execution."""
    statements = sqlparse.parse(sql)
    if len(statements) != 1 or statements[0].get_type() != 'SELECT':
        raise ValueError('Expected exactly one SELECT query (optionally WITH).')
    for token in statements[0].flatten():
        if token.ttype in tokens.Keyword and (
            token.ttype in tokens.Keyword.DDL
            or (token.ttype in tokens.Keyword.DML and token.normalized != 'SELECT')
            or token.normalized == 'INTO'
        ):
            raise ValueError('Only read-only SELECT queries are allowed.')
    return str(statements[0]).strip()



def print_table(columns, rows):
    def cell(value):
        return 'NULL' if value is None else str(value).replace('\n', '\\n').replace('\r', '\\r')
    data = [[cell(v) for v in row] for row in rows]
    widths = [max([len(name)] + [len(row[i]) for row in data]) for i, name in enumerate(columns)]
    def line(row):
        return ' | '.join(v.ljust(w) for v, w in zip(row, widths))
    print(line(columns))
    print('-+-'.join('-' * w for w in widths))
    for row in data:
        print(line(row))
    print(f'({len(rows)} rows)')


def main():
    import psycopg2

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sql', nargs='?', help='SELECT query; reads stdin if omitted')
    parser.add_argument('--json', action='store_true', help='Return structured JSON')
    parser.add_argument('--dbname', default=os.getenv('PGDATABASE', getpass.getuser()))
    parser.add_argument('--user', default=os.getenv('PGUSER', getpass.getuser()))
    args = parser.parse_args()
    sql = (args.sql if args.sql is not None else sys.stdin.read()).strip()
    if not sql:
        parser.error('No SQL supplied')
    conn = None
    try:
        sql = read_only_select(sql)
        conn = psycopg2.connect(host='postgres.cs.rutgers.edu', dbname=args.dbname,
                                user=args.user, connect_timeout=10,
                                options='-c statement_timeout=30000 -c default_transaction_read_only=on')
        conn.set_session(readonly=True, autocommit=False)
        with conn.cursor() as cur:
            cur.execute(sql)
            if cur.description is None:
                raise ValueError('Query did not return a result set')
            columns = [d.name for d in cur.description]
            rows = cur.fetchall()
        if args.json:
            print(json.dumps({'ok': True, 'columns': columns, 'rows': rows,
                              'row_count': len(rows)}, default=str, ensure_ascii=False))
        else:
            print_table(columns, rows)
        return 0
    except (psycopg2.Error, ValueError) as exc:
        message = str(exc).strip()
        if args.json:
            print(json.dumps({'ok': False, 'error': message, 'sqlstate': getattr(exc, 'pgcode', None)}))
        else:
            print(f'Error: {message}', file=sys.stderr)
        return 1
    finally:
        if conn is not None:
            conn.close()


if __name__ == '__main__':
    sys.exit(main())
