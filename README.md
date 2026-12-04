# Mortgage Explorer · Project 3 frontend

Run these commands from the extracted project directory. The mock frontend runs without iLab or Ollama.

```bash
python3 -m venv .venv-frontend
source .venv-frontend/bin/activate
python -m pip install -r requirements-frontend.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Choose a suggested question to fill the input, then select **Run query**. The three examples cover denial reasons, average income, and loan amounts. All answers and rows in mock mode are synthetic. To exercise an empty result, enter **Which denial reasons are listed on more than 1,000,000 applications?** Unsupported questions display an error and preserve the last successful result.

Click a table header to sort. **Download CSV** exports all rows in their original query order. **Debugging view** shows the submitted question, SQL, original JSON result, and answer from the same response.

For live integration, replace the mock lookup in `frontend/query_service.py` with the local backend call. Supply a session-scoped connection and return one success object containing `question`, `sql`, `result` (including columns, all rows and row count), and `answer`. Turn backend failures into a service exception. Update the data-source label in `app.py` when enabling live mode.
