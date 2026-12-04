import csv
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"


class NumericDisplayTest(unittest.TestCase):
    def show(self, columns, rows):
        result = {"ok": True, "columns": columns, "rows": rows, "row_count": len(rows)}
        response = {"question": "sample", "sql": "SELECT ...", "answer": "Sample.", "result": result}
        with patch("frontend.query_service.run_question", return_value=response), patch(
            "streamlit.download_button", wraps=st.download_button
        ) as download:
            app = AppTest.from_file(str(APP)).run()
            app.text_area[0].set_value("sample")
            app.button[0].click().run()
            app.toggle[0].set_value(True).run()
            self.assertFalse(app.exception)
            self.assertEqual(json.loads(app.code[1].value), result)
            csv_rows = list(csv.reader(io.StringIO(download.call_args.args[1].decode())))
            self.assertEqual(csv_rows[1:], [["" if x is None else str(x) for x in row] for row in rows])
            return app.dataframe[0]

    def test_numeric_sort_currency_and_original_values(self):
        table = self.show(
            ["average_income_usd", "applications", "rate_spread", "agency_code", "respondent_id", "label"],
            [["100.50", "10", "-1.25", "001", "0007", "0012"],
             ["9.90", "2", "0.5", "042", "0002", "0010"],
             [None, None, None, None, None, None]],
        )
        frame = table.value
        for col in ["average_income_usd", "applications", "rate_spread"]:
            self.assertTrue(pd.api.types.is_numeric_dtype(frame[col]), col)
            self.assertTrue(pd.isna(frame[col].iloc[2]))
        self.assertEqual(frame["average_income_usd"].dropna().sort_values().tolist(), [9.9, 100.5])
        self.assertEqual(frame["applications"].dropna().sort_values().tolist(), [2, 10])
        self.assertEqual(frame.loc[0, ["agency_code", "respondent_id", "label"]].tolist(), ["001", "0007", "0012"])
        self.assertEqual(json.loads(table.proto.columns)["average_income_usd"]["type_config"]["format"], "dollar")

    def test_invalid_and_high_precision_values_remain_legible(self):
        table = self.show(["average_income_usd", "applications"],
                          [["12.20", "9007199254740993"], ["unavailable", "2"]])
        self.assertEqual(table.value.iloc[0].tolist(), ["12.20", "9007199254740993"])
        self.assertEqual(table.value.iloc[1, 0], "unavailable")
        self.assertNotEqual(json.loads(table.proto.columns)["average_income_usd"].get("type_config", {}).get("type"), "number")
