"""Run from the project directory with: streamlit run app.py"""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from frontend.mock_data import SUGGESTIONS
from frontend.query_service import run_question
from frontend.result_display import USD_MEASURES, display_frame

st.set_page_config(page_title="Mortgage Explorer", page_icon=":material/home_work:", layout="wide")
st.html(Path(__file__).parent / "styles" / "forest.css")


def fill_question(value):
    st.session_state.pop("failed_query", None)
    st.session_state.draft = value
    st.session_state.error = None


def disconnect():
    connection = st.session_state.pop("connection", None)
    if connection is not None:
        connection.close()
    for key in ("response", "error", "connection_error", "show_debug", "failed_query", "show_failed_debug"):
        st.session_state.pop(key, None)


def connect():
    password = st.session_state.get("ilab_password", "")
    st.session_state.ilab_password = ""
    disconnect()
    try:
        from frontend.live_connection import open_live
        st.session_state.connection = open_live(st.session_state.netid.strip(), password)
    except ImportError:
        st.session_state.connection_error = "Install the Live dependencies from requirements.txt."
    except (ValueError, RuntimeError) as exc:
        st.session_state.connection_error = str(exc)
    finally:
        del password


@st.fragment(run_every=15)
def connection_controls():
    connection = st.session_state.get("connection")
    if connection is None or not connection.connected:
        st.session_state.pop("connection", None)
        st.session_state.connection_error = "SSH connection closed. Connect to iLab again."
        st.rerun()
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown("**Connected** · iLab", width="content")
        if st.button("Disconnect"):
            disconnect()
            st.rerun()


def submit():
    st.session_state.pop("failed_query", None)
    question = st.session_state.get("draft", "").strip()
    if not question:
        st.session_state.error = "Enter a question."
        return
    try:
        with st.spinner("Running query…"):
            if st.session_state.mode == "Live":
                response = run_question(question, mode="Live", connection=st.session_state.get("connection"))
            else:
                response = run_question(question)
    except (ValueError, RuntimeError, OSError) as exc:
        if attempts := getattr(exc, "attempts", ()):
            st.session_state.failed_query = (question, attempts)
            st.session_state.show_failed_debug = True
        st.session_state.error = str(exc)
        return
    st.session_state.response = response
    st.session_state.show_debug = True
    st.session_state.error = None


if "mode" not in st.session_state:
    st.session_state.mode = "Live" if os.getenv("MORTGAGE_LAUNCH_MODE") == "live" else "Mock"
mode = st.session_state.mode
st.html(f"""
<header class="forest-mast">
  <div class="mast-top"><span class="dataset">New Jersey · Mortgage applications · 2017</span>
    <span class="mock-pill">{mode} mode</span></div>
  <div class="mast-title">
    <span class="database-icon" aria-hidden="true"><i></i></span>
    <h1>Mortgage Explorer</h1>
    <p class="mast-subtitle">Natural Language Database Assistant</p>
  </div>
</header>
""")

with st.container(key="source_panel"):
    st.radio("Data source", ["Mock", "Live"], key="mode", horizontal=True,
             format_func=lambda name: name + " Mode", on_change=disconnect)
    connection = st.session_state.get("connection")
    ready = connection is not None and connection.connected
    if mode == "Live":
        if ready:
            connection_controls()
        else:
            st.caption("Disconnected · iLab")
            if st.session_state.get("connection_error"):
                st.error(st.session_state.connection_error)
            with st.form("login", border=False):
                user_col, password_col = st.columns(2)
                user_col.text_input("Rutgers NetID", key="netid")
                password_col.text_input("iLab password", type="password", key="ilab_password",
                                        autocomplete="off")
                st.form_submit_button("Connect", on_click=connect)

with st.container(key="composer"):
    st.html('<div class="section-heading"><h2>Ask a question</h2></div>')
    with st.form("query", border=False):
        st.text_area("Question", key="draft", label_visibility="collapsed", height=88,
                     placeholder="Ask about denial reasons, applicant income, or loan amounts…")
        st.form_submit_button("Run query", icon=":material/arrow_forward:", type="primary",
                              on_click=submit, disabled=mode == "Live" and not ready)
    with st.container(key="suggestions", horizontal=True, vertical_alignment="center", gap="small"):
        st.html('<span class="section-label">Suggested questions</span>', width="content")
        for label, question in SUGGESTIONS.items():
            st.button(label, help=question, on_click=fill_question, args=(question,))
    if st.session_state.get("error"):
        message = st.session_state.error
        if st.session_state.get("response"):
            message += " The last successful result is shown below."
        st.error(message)

if failure := st.session_state.get("failed_query"):
    with st.container(border=True):
        if st.toggle("Failed query · Debugging view", key="show_failed_debug"):
            st.text(failure[0])
            for index, (sql, reason) in enumerate(failure[1], start=1):
                st.caption(f"Attempt {index} · {reason}")
                if sql:
                    st.code(sql, language="sql", wrap_lines=True)

if response := st.session_state.get("response"):
    if failure:
        st.caption("Last successful query")
    result = response["result"]
    source = pd.DataFrame(result["rows"], columns=result["columns"], dtype=object)
    frame = display_frame(source)
    with st.container(key="answer_card"):
        st.html('<div class="section-heading"><span class="answer-symbol" aria-hidden="true">✧</span>'
                '<h2>AI-generated answer</h2></div>')
        st.caption(response["question"])
        st.text(response["answer"])
    with st.container(key="results_card"):
        n = result["row_count"]
        st.html(f'<div class="result-head"><h2>Query results</h2><span class="result-count">{n:,} '
                f'{"row" if n == 1 else "rows"}</span></div>')
        labels = {name: name.replace("_", " ").capitalize() for name in frame.columns}
        for name, display_name in zip(source.columns, frame.columns):
            if name in USD_MEASURES and pd.api.types.is_numeric_dtype(frame[display_name]):
                suffix = display_name[len(name):]
                labels[display_name] = st.column_config.NumberColumn(USD_MEASURES[name] + suffix, format="dollar")
        st.dataframe(frame, hide_index=True, width="stretch", column_config=labels)
        if frame.empty:
            st.caption("No matching records.")
        st.download_button("Download CSV", source.to_csv(index=False).encode("utf-8"),
                           "mortgage-results.csv", "text/csv", icon=":material/download:",
                           on_click="ignore", help="Download all returned rows in their original order.")
    with st.container(key="debug_card"):
        if st.toggle("Debugging view", key="show_debug"):
            for label, field in [("Original question", "question"), ("Executed SQL", "sql"),
                                 ("Database result", "result"), ("LLM answer", "answer")]:
                with st.container(key=f"detail_{field}", border=True):
                    st.markdown(f"**{label}**")
                    if field == "sql":
                        st.code(response[field], language="sql", wrap_lines=True)
                    elif field == "result":
                        st.code(json.dumps(response[field], ensure_ascii=False, indent=2), language="json", height=240)
                    else:
                        st.text(response[field])

st.html('<footer class="course-footer">Rutgers University · CS336 · Project 3</footer>')
