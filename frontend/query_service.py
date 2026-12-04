"""Single entry point for the frontend query provider."""
from copy import deepcopy

from frontend.mock_data import EXAMPLES


def _normalize(question):
    return " ".join(question.casefold().split()).rstrip("?.")


def run_question(question):
    for example, (sql, columns, rows, answer) in EXAMPLES.items():
        if _normalize(question) == _normalize(example):
            return {
                "question": question,
                "sql": sql,
                "result": {"ok": True, "columns": columns.copy(),
                           "rows": deepcopy(rows), "row_count": len(rows)},
                "answer": answer,
            }
    raise ValueError("This question is unavailable in mock mode. Try a suggested question.")
