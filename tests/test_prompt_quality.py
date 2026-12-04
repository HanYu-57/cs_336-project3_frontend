"""Guard the production prompt inputs; inference quality is tested separately on iLab."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend import database_llm as db


class PromptQualityTests(unittest.TestCase):
    def response(self, question, rows):
        schema = (db.ROOT / 'sql_prompt.txt').read_text()
        summary = (db.ROOT / 'summary_prompt.txt').read_text()
        result = dict(ok=True, columns=['value'], rows=rows, row_count=len(rows))
        with patch.object(db, 'generate', side_effect=['SELECT 1', 'reply']) as generate, \
                patch.object(db, 'execute_sql', return_value=result):
            response = db.answer_question(question, None, SimpleNamespace(retries=0, debug=False),
                                          schema, summary)
        self.assertEqual(response['result'], result)
        query_prompt, summary_prompt = [call.args[0] for call in generate.call_args_list]
        rules, payload = summary_prompt.rsplit('\nAnswer:', 1)[0].rsplit('\n', 1)
        return query_prompt, rules, json.loads(payload)['result']

    def test_sql_prompt_supplies_population_and_category_rules(self):
        prompt, _, _ = self.response('Count the records.', [[17]])
        for phrase in ('one mortgage application', 'unrequested', 'actual codebook label'):
            self.assertIn(phrase, prompt)

    def test_summary_inputs_at_sample_boundary(self):
        for size in (0, 1, 50, 51, 78):
            with self.subTest(size=size):
                rows = [[str(7000 + i)] for i in range(size)]
                _, rules, payload = self.response('Show values.', rows)
                self.assertEqual(payload['rows'], rows[:50])
                self.assertEqual(payload['row_count'], size)
                self.assertEqual(payload['truncated'], size > 50)
                self.assertIn('Required response format for truncated=true', rules)
                self.assertIn('This answer is based on a sample.', rules)
                self.assertIn('View the full results in the interactive table or download the CSV.', rules)
