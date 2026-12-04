"""Run from the project directory with: streamlit run app.py"""
import json

import pandas as pd
import streamlit as st

from frontend.mock_data import SUGGESTIONS
from frontend.query_service import run_question

st.set_page_config(page_title="Mortgage Explorer", page_icon=":material/home_work:", layout="wide")
st.html("""
<style>
.stApp header {background:transparent; pointer-events:none}
.stApp header button {pointer-events:auto}
.stMainBlockContainer {max-width:1100px;padding:2.5rem 2rem 4rem}
.st-key-mast {background:#163c34;color:#fff;border-radius:18px;padding:27px 34px 29px;
  border-bottom:4px solid #80b59d}
.mastline,.source-pill,.result-head {display:flex;align-items:center}
.mastline,.result-head {justify-content:space-between;gap:1rem}
.source-pill {white-space:nowrap;border:1px solid #64877b;border-radius:20px;padding:4px 11px;font-size:13px;color:#eff9f3}
.dot {width:7px;height:7px;background:#a6d9b4;border-radius:50%;margin-right:7px}
.mastline .dataset {color:#caddd2;font-size:14px;letter-spacing:.025em}
.st-key-mast h1 {font:500 clamp(2.45rem,5vw,4.1rem)/1.08 Georgia,serif;
  letter-spacing:-.048em;margin:18px 0 0;padding:0;color:#fff}
.st-key-composer,.st-key-answer_card,.st-key-results_card,.st-key-debug_card {
  background:#fff;border:1px solid #d6dfd7;border-radius:16px;padding:20px 26px}
.st-key-composer h2,.st-key-answer_card h2,.st-key-results_card h2 {
  font-size:1.35rem;letter-spacing:-.035em;padding:0;line-height:1.35}
.st-key-composer textarea {background:#f9faf7;line-height:1.5}
.st-key-composer [data-testid="stButton"] button {border-radius:24px;min-height:2rem}
.st-key-composer [data-testid="stButton"] button p {font-size:.86rem}
.st-key-composer [data-testid="stForm"] {padding:0;border:none}
.st-key-answer_card {border-left:4px solid #43876c}
.section-label {font-size:.82rem;font-weight:600;color:#55695e}
.result-head span {font-size:.84rem;color:#516358}
@media(max-width:640px){.stMainBlockContainer{padding:2rem 1rem}
.st-key-composer,.st-key-answer_card,.st-key-results_card,.st-key-debug_card,.st-key-mast{padding:18px}}
</style>""")

def fill_question(value):
    st.session_state.draft = value


def submit():
    question = st.session_state.get("draft", "").strip()
    if not question:
        st.session_state.error = "Enter a question."
        return
    try:
        with st.spinner("Running query…"):
            response = run_question(question)
    except (ValueError, RuntimeError, OSError) as exc:
        st.session_state.error = str(exc)
        return
    st.session_state.response = response
    st.session_state.error = None


with st.container(key="mast"):
    st.html("""<div class="mastline"><span class="dataset">New Jersey &nbsp;/&nbsp; Mortgage applications &nbsp;/&nbsp; 2017</span>
    <span class="source-pill"><span class="dot"></span>Mock data</span></div>
    <h1>Mortgage Explorer</h1>""")

with st.container(key="composer"):
    st.subheader("Ask a question", anchor=False)
    with st.form("query", border=False):
        st.text_area("Question", key="draft", label_visibility="collapsed", height=75,
                     placeholder="Ask about denial reasons, applicant income, or loan amounts…")
        st.form_submit_button("Run query", icon=":material/arrow_forward:", type="primary",
                              on_click=submit)
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.html('<span class="section-label">Suggested questions</span>')
        for label, question in SUGGESTIONS.items():
            st.button(label, help=question, on_click=fill_question, args=(question,))
    if st.session_state.get("error"):
        message = st.session_state.error
        if st.session_state.get("response"):
            message += " The last successful result is shown below."
        st.error(message)

if response := st.session_state.get("response"):
    result = response["result"]
    frame = pd.DataFrame(result["rows"], columns=result["columns"])
    with st.container(key="answer_card"):
        st.subheader("Answer", anchor=False)
        st.caption(response["question"])
        st.text(response["answer"])
    with st.container(key="results_card"):
        n = result["row_count"]
        st.html(f'<div class="result-head"><h2>Query results</h2><span>{n:,} '
                f'{"row" if n == 1 else "rows"}</span></div>')
        labels = {name: name.replace("_", " ").capitalize() for name in frame.columns}
        if "average_income_usd" in labels:
            labels["average_income_usd"] = st.column_config.NumberColumn(
                "Average income (USD)", format="dollar")
        st.dataframe(frame, hide_index=True, width="stretch", column_config=labels)
        if frame.empty:
            st.caption("No matching records.")
        st.download_button("Download CSV", frame.to_csv(index=False).encode("utf-8"),
                           "mortgage-results.csv", "text/csv", icon=":material/download:",
                           on_click="ignore", help="Download all returned rows in their original order.")
    with st.container(key="debug_card"):
        if st.toggle("Debugging view", key="show_debug"):
            for label, field in [("Original question", "question"), ("Executed SQL", "sql"),
                                 ("Database result", "result"), ("LLM answer", "answer")]:
                with st.container(border=True):
                    st.markdown(f"**{label}**")
                    if field == "sql":
                        st.code(response[field], language="sql")
                    elif field == "result":
                        st.code(json.dumps(response[field], ensure_ascii=False, indent=2), language="json")
                    else:
                        st.text(response[field])
