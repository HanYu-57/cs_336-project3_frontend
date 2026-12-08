import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from backend import database_llm as db


class QueryGroundingTests(unittest.TestCase):
    def test_scalar_count_uses_cell_even_when_cardinality_is_one(self):
        for value in [0, 1, 349563]:
            result = dict(ok=True, columns=['count'], rows=[[value]], row_count=1)
            with patch.object(db, 'generate', return_value='SELECT COUNT(*) FROM parcels;') as model, \
                    patch.object(db, 'execute_sql', return_value=result):
                response = db.answer_question('How many?', None, SimpleNamespace(debug=False, retries=0), '', '')
            self.assertIn(f'parcels table contains {value:,} ', response['answer'])
            model.assert_called_once()
            self.assertEqual(response['result'], result)

    def test_inventory_uses_declared_entity_and_retries_wrong_source(self):
        schema = 'CREATE TABLE agency (id integer);'
        q = 'How many distinct agencies are in the database?'
        self.assertIsNone(db.entity_scope(q.replace('agencies', 'widgets'), schema))
        self.assertIsNone(db.entity_scope(q.replace('agencies', 'agencies with loans'), schema))
        result = dict(ok=True, columns=['count'], rows=[[4]], row_count=1)
        with patch.object(db, 'generate', side_effect=['SELECT COUNT(*) FROM location',
                                                      'SELECT COUNT(*) FROM agency']) as model, \
                patch.object(db, 'execute_sql', return_value=result) as execute:
            response = db.answer_question(q, None, SimpleNamespace(debug=False, retries=1), schema, '')
        self.assertEqual(execute.call_count, 1)
        self.assertIn('agency table contains 4 rows', response['answer'])
        self.assertIn('Scope:', model.call_args.args[0])

    def test_postgresql_composite_distinct(self):
        query = "SELECT Count (DISTINCT c.a, c.b, c.d) AS n FROM county c"
        self.assertEqual(db.extract_sql(query), query.replace('c.a, c.b, c.d', '(c.a, c.b, c.d)'))
        for query in ["SELECT 'COUNT(DISTINCT x,y)'", "SELECT count(DISTINCT (x,y)) FROM t",
                      "SELECT ext.count(DISTINCT a,b) FROM t", "SELECT count(DISTINCT x) FROM t"]:
            self.assertEqual(db.extract_sql(query), query)
        with self.assertRaises(ValueError):
            db.extract_sql("SELECT COUNT(DISTINCT x,y) FROM t; DELETE FROM t")

    def test_group_count_with_missing_key(self):
        sql = 'SELECT t.region, COUNT(*) AS n FROM t GROUP BY t.region'
        result = dict(columns=['region', 'n'], rows=[['North', 10], [None, 3]])
        self.assertEqual(db.missing_group_counts(sql, result), 'region=North: 10\nregion=unknown: 3')
        self.assertIsNone(db.missing_group_counts(sql.replace('COUNT(*)','AVG(amount)'), result))
        self.assertIsNone(db.missing_group_counts(sql, dict(result, rows=result['rows']*26)))

    def test_single_count_scope(self):
        result = dict(columns=['total'], rows=[[5]])
        for sql in ['SELECT count(distinct (x, y)) AS n FROM t',
                    'SELECT count(distinct a.id) FROM t a WHERE a.active']:
            self.assertEqual(db.scalar_count_answer(sql, result), 'The count is 5.')
        for sql in ['SELECT count(*) FROM t GROUP BY x', 'SELECT avg(x) AS count FROM t',
                    'SELECT count(*) + 2 FROM t', 'SELECT count(*) OVER () FROM t',
                    'SELECT count(*) FROM t UNION SELECT 5', 'SELECT count(*), x FROM t GROUP BY x']:
            self.assertIsNone(db.scalar_count_answer(sql, result))

    def test_retry_history_is_ordered_and_safe_to_display(self):
        replies = ['not SQL', "SELECT count(DISTINCT x,y) FROM t WHERE u='secret'",
                   'SELECT sample_user FROM t /* secret */']
        args = SimpleNamespace(debug=False, retries=2, user='sample_user')
        errors = [dict(ok=False, sqlstate=code, error='sensitive server message') for code in ('42883','42703')]
        with patch.object(db, 'generate', side_effect=replies) as model, \
                patch.object(db, 'execute_sql', side_effect=errors) as execute, \
                self.assertRaises(db.DatabaseQueryError) as caught:
            db.answer_question('Question', None, args, 'schema', 'summary')
        attempts = caught.exception.attempts
        self.assertEqual(len(attempts), 3)
        self.assertIsNone(attempts[0][0])
        self.assertIn('42883', attempts[1][1])
        self.assertIn('42703', attempts[2][1])
        for private in ['secret', 'sensitive', 'sample_user']:
            self.assertNotIn(private, str(attempts))
        self.assertIn(replies[0], model.call_args.args[0])
        self.assertEqual(execute.call_count, 2)

    def test_summary_failure_is_distinct_from_database_failure(self):
        result = dict(ok=True, columns=['value'], rows=[[2]], row_count=1)
        with patch.object(db, 'generate', side_effect=['SELECT 2', db.OllamaError('private')]), \
                patch.object(db, 'execute_sql', return_value=result), self.assertRaises(db.OllamaError) as error:
            db.answer_question('Q', None, SimpleNamespace(debug=False, retries=0), '', '')
        self.assertEqual(error.exception.attempts, (('SELECT 2', 'SQL succeeded; Ollama could not summarize the result.'),))

    def test_failed_debug_is_independent_of_last_success(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run()
        def click(label):
            next(b for b in app.button if b.label == label).click().run()
        app.radio[0].set_value('Live').run()
        connection = MagicMock()
        error = db.DatabaseQueryError('Database query failed.', [('SELECT bad', 'Undefined column.')])
        result = dict(ok=True, columns=['count'], rows=[[5]], row_count=1)
        success = dict(question='Prior success', sql='SELECT COUNT(*) FROM t', answer='5 rows', result=result)
        connection.ask.side_effect = [error, success, error, success]
        with patch('frontend.live_connection.open_live', return_value=connection):
            click('Connect')
        for q, failed in [('First failure', True), ('Prior success', False), ('Next failure', True)]:
            app.text_area[0].set_value(q)
            click('Run query')
            self.assertFalse(app.exception)
            self.assertEqual(bool(app.error), failed)
            if failed:
                self.assertTrue(app.toggle(key='show_failed_debug').value)
                self.assertIn('SELECT bad', [c.value for c in app.code])
        self.assertEqual(json.loads(app.code[-1].value), result)
        for state in [False, True]:
            app.toggle(key='show_failed_debug').set_value(state).run()
            self.assertEqual(connection.ask.call_count, 3)
        click('Run query')
        self.assertFalse(app.error)
        self.assertEqual(len(app.toggle), 1)
