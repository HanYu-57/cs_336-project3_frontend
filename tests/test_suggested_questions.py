import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from frontend.mock_data import DENIALS, INCOME
from frontend.query_service import run_question


class SuggestedQuestionsTest(unittest.TestCase):
    def test_suggestion_clears_error_and_keeps_last_success(self):
        path = Path(__file__).resolve().parents[1] / "app.py"
        with patch("frontend.query_service.run_question", wraps=run_question) as service:
            app = AppTest.from_file(str(path)).run()
            app.text_area[0].set_value(DENIALS)
            app.button[0].click().run()
            success = app.session_state.response
            for invalid in ("   ", "unsupported question"):
                with self.subTest(invalid=invalid):
                    app.text_area[0].set_value(invalid)
                    app.button[0].click().run()
                    self.assertTrue(app.error)
                    before = service.call_count
                    next(b for b in app.button if b.label == "Average income").click().run()
                    self.assertFalse(app.error)
                    self.assertEqual(app.text_area[0].value, INCOME)
                    self.assertEqual(app.session_state.response, success)
                    self.assertEqual(app.dataframe[0].value.values.tolist(), success["result"]["rows"])
                    self.assertEqual(service.call_count, before)
            app.button[0].click().run()
            self.assertEqual(app.session_state.response["question"], INCOME)
            self.assertFalse(app.exception)
