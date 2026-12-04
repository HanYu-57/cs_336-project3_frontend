"""Offline only: replace the SSH and inference boundaries, not answer_question."""
import csv
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import paramiko
import streamlit as st
from streamlit.testing.v1 import AppTest

from backend import database_llm as db
from backend import ilab_script
from frontend.live_connection import LiveConnection, open_live
from frontend.query_service import run_question

APP = Path(__file__).resolve().parents[1] / "app.py"
RESULT = {"ok": True, "columns": ["applications", "applications", "applications (2)"],
          "rows": [[str(i), "12", "001"] for i in range(80)], "row_count": 80}


def options():
    return SimpleNamespace(retries=2, remote_dir="/remote/project3", debug=False,
                           user="test", host="example.invalid", model=db.DEFAULT_MODEL)


class BackendTests(unittest.TestCase):
    def test_retry_final_sql_full_result_and_summary_sample(self):
        replies = ["SELECT 1", "SELECT 2", "Answer from sample"]
        with patch.object(db, "generate", side_effect=replies) as model, patch.object(
                db, "execute_sql", side_effect=[{"ok": False, "error": "query error"}, RESULT]):
            response = db.answer_question("Q", object(), options(), "schema", "summarize")
        self.assertEqual(response, dict(question="Q", sql="SELECT 2", result=RESULT, answer=replies[-1]))
        self.assertIn("query error", model.call_args_list[1].args[0])
        sample = json.loads(model.call_args.args[0].splitlines()[1])
        self.assertEqual(sample["result"]["rows"], RESULT["rows"][:50])
        self.assertEqual(sample["result"]["row_count"], 80)
        self.assertTrue(sample["result"]["truncated"])
        self.assertNotIn("truncated", response["result"])

    def test_final_response_through_ssh_and_ollama_protocols(self):
        ssh = MagicMock()
        stdin, stdout, stderr = MagicMock(), MagicMock(), MagicMock()
        ssh.exec_command.return_value = stdin, stdout, stderr
        stdout.read.return_value = json.dumps(RESULT).encode()
        stderr.read.return_value = b""
        stdout.channel.recv_exit_status.return_value = 0
        args = options()
        args.ollama = "http://127.0.0.1:11434"
        replies = [io.BytesIO(json.dumps({"response": reply}).encode())
                   for reply in ("SELECT 1;", "Offline answer")]
        with patch.object(db.urllib.request, "urlopen", side_effect=replies) as inference:
            response = db.answer_question("Q", ssh, args, "schema", "summary")
        ssh.exec_command.assert_called_once()
        stdin.write.assert_called_once_with("SELECT 1;")
        stdin.channel.shutdown_write.assert_called_once()
        self.assertEqual(response["result"], RESULT)
        self.assertEqual(len(response["result"]["rows"]), 80)
        payload = json.loads(inference.call_args.args[0].data)
        self.assertEqual(payload["model"], db.DEFAULT_MODEL)
        sample = json.loads(payload["prompt"].splitlines()[1])["result"]
        self.assertEqual(sample["rows"], RESULT["rows"][:50])

    def test_readonly_checks(self):
        for sql in ("SELECT 1", "WITH totals AS (SELECT 1) SELECT * FROM totals",
                    "SELECT 'update this'"):
            self.assertEqual(db.extract_sql(sql), sql)
        for sql in ("DELETE FROM sample", "SELECT 1; SELECT 2", "SELECT * INTO tmp FROM sample",
                    "WITH changed AS (DELETE FROM sample RETURNING id) SELECT * FROM changed"):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                ilab_script.read_only_select(sql)

    def test_remote_runner_uses_readonly_session(self):
        driver = MagicMock()
        connect = driver.connect
        with patch.dict(sys.modules, {"psycopg2": driver}), patch("sys.argv", ["ilab_script.py","--json","SELECT 1"]), redirect_stdout(io.StringIO()):
            cur = connect.return_value.cursor.return_value.__enter__.return_value
            cur.description = [SimpleNamespace(name="count")]
            cur.fetchall.return_value = [(1,)]
            self.assertEqual(ilab_script.main(), 0)
            self.assertIn("default_transaction_read_only=on", connect.call_args.kwargs["options"])
            connect.return_value.set_session.assert_called_once_with(readonly=True, autocommit=False)
            connect.return_value.close.assert_called_once()

    def test_cli_prints_answer_then_exits(self):
        with patch("builtins.input", side_effect=["q","exit"]), patch.object(db, "generate", side_effect=["SELECT 1","worked"]), patch.object(db, "execute_sql", return_value=RESULT), redirect_stdout(io.StringIO()) as output:
            db.run(object(), options())
        self.assertIn("Answer: worked", output.getvalue())

    def test_host_policy_timeouts_and_credential_cleanup(self):
        # Exercise the real client's default missing-key policy without a socket.
        ssh = paramiko.SSHClient()
        transport = MagicMock()
        with patch.object(db.paramiko, "SSHClient", return_value=ssh), patch.object(ssh, "load_system_host_keys") as load, patch.object(ssh, "connect") as connect, patch.object(ssh, "get_transport", return_value=transport):
            with patch.object(db.getpass, "getpass", return_value="test-only") as prompt:
                self.assertIs(db.connect_ilab(options()), ssh)
            prompt.assert_called_once()
            load.assert_called_once()
            self.assertIsInstance(ssh._policy, paramiko.RejectPolicy)
            self.assertEqual(connect.call_args.kwargs["auth_timeout"], 30)
            self.assertIsNone(transport.auth_handler.password)
            transport.set_keepalive.assert_called_once_with(30)

    def test_auth_and_unknown_host_fail_closed_without_details(self):
        for exc in [paramiko.AuthenticationException("private detail"), paramiko.SSHException("private detail"), TimeoutError("private detail")]:
            ssh = MagicMock()
            ssh.connect.side_effect = exc
            with patch.object(db.paramiko,"SSHClient",return_value=ssh), self.assertRaisesRegex(RuntimeError,"SSH") as error:
                open_live("test", "test-only")
            self.assertNotIn("private detail", str(error.exception))
            ssh.close.assert_called_once()


class ConnectionTests(unittest.TestCase):
    def test_reuse_and_session_isolation(self):
        one, two = MagicMock(), MagicMock()
        with patch.object(db,"connect_ilab",side_effect=[one,two]) as login, patch.object(db,"generate",side_effect=["SELECT 1","one"]*3), patch.object(db,"execute_sql",return_value=RESULT) as query:
            first = open_live("one","test-only")
            second = open_live("two","test-only")
            self.addCleanup(first.close)
            self.addCleanup(second.close)
            for connection in [first,first,second]:
                run_question("q",mode="Live",connection=connection)
            self.assertEqual(login.call_count,2)
            self.assertEqual([c.args[0] for c in query.call_args_list],[one,one,two])
            first.close()
            self.assertFalse(first.connected)
            self.assertTrue(second.connected)

    def test_idle_expiry_waits_for_active_query_and_closes_without_rerun(self):
        client = MagicMock()
        closed, started, finish = Event(),Event(),Event()
        client.close.side_effect = closed.set
        def query(*_):
            started.set()
            finish.wait(2)
            return RESULT
        with patch.object(db,"answer_question",side_effect=query):
            connection = LiveConnection(client,options(),"schema","summary",idle_seconds=.12)
            self.addCleanup(connection.close)
            thread = Thread(target=connection.ask,args=("q",))
            thread.start()
            self.assertTrue(started.wait(1))
            self.assertFalse(closed.wait(.25))
            finish.set()
            thread.join(2)
            self.assertTrue(closed.wait(2))
            self.assertFalse(connection.connected)
            with self.assertRaisesRegex(RuntimeError,"SSH"):
                connection.ask("q")

    def test_error_categories_and_transport_health(self):
        for error, category, active in [(db.DatabaseQueryError("secret"),"Database",True),
                                        (db.OllamaError("secret"),"Ollama",True),
                                        (TimeoutError("secret"),"SSH",False)]:
            connection = LiveConnection(MagicMock(),options(),"schema","summary")
            self.addCleanup(connection.close)
            with patch.object(db,"answer_question",side_effect=error), self.assertRaisesRegex(RuntimeError,category) as caught:
                connection.ask("q")
            self.assertNotIn("secret",str(caught.exception))
            self.assertEqual(active,connection.connected)
        client = MagicMock()
        connection = LiveConnection(client,options(),"schema","summary")
        client.get_transport.return_value.is_active.return_value=False
        self.assertFalse(connection.connected)
        client.close.assert_called_once()

    def test_ollama_timeout_is_not_ssh_failure(self):
        with patch.object(db.urllib.request,"urlopen",side_effect=TimeoutError("detail")), self.assertRaises(db.OllamaError):
            args=options()
            args.ollama="http://localhost:11434"
            db.generate("prompt",args)


def button(app, label):
    return next(b for b in app.button if b.label==label)


class ModeTests(unittest.TestCase):
    def test_mock_live_switch_login_results_disconnect(self):
        app=AppTest.from_file(str(APP)).run()
        self.assertEqual(app.radio[0].value,"Mock")
        self.assertFalse(app.text_input)
        button(app,"Average income").click().run()
        button(app,"Run query").click().run()
        self.assertTrue(app.dataframe)
        app.radio[0].set_value("Live").run()
        self.assertFalse(app.dataframe)
        self.assertTrue(button(app,"Run query").disabled)
        with patch.object(db,"connect_ilab",side_effect=paramiko.AuthenticationException("test-only")):
            app.text_input(key="netid").set_value("sample")
            app.text_input(key="ilab_password").set_value("test-only")
            button(app,"Connect").click().run()
        self.assertFalse(app.exception)
        self.assertIn("authentication",app.error[0].value)
        self.assertNotIn("test-only",app.error[0].value)
        self.assertEqual(app.text_input(key="ilab_password").value,"")
        ssh=MagicMock()
        with patch.object(db,"connect_ilab",return_value=ssh), patch.object(db,"generate",side_effect=["SELECT 2","Eighty rows."]), patch.object(db,"execute_sql",return_value=RESULT), patch.object(st,"download_button",wraps=st.download_button) as download:
            app.text_input(key="ilab_password").set_value("test-only")
            button(app,"Connect").click().run()
            self.assertFalse(app.text_input)
            self.assertFalse(button(app,"Run query").disabled)
            app.text_area[0].set_value("Live sample")
            button(app,"Run query").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.dataframe[0].value.shape,(80,3))
            self.assertEqual(list(app.dataframe[0].value.columns),["applications","applications (3)","applications (2)"])
            rows=list(csv.reader(io.StringIO(download.call_args.args[1].decode())))
            self.assertEqual(rows,[RESULT["columns"]]+RESULT["rows"])
            app.toggle[0].set_value(True).run()
            self.assertEqual(json.loads(app.code[1].value),RESULT)
            with patch.object(db,"answer_question",side_effect=db.OllamaError("private detail")):
                button(app,"Run query").click().run()
            self.assertTrue(app.dataframe)
            self.assertIn("Ollama",app.error[0].value)
            self.assertNotIn("private detail",app.error[0].value)
            app.radio[0].set_value("Mock").run()
            self.assertFalse(app.dataframe)
            self.assertFalse(app.error)
            ssh.close.assert_called_once()

    def test_explicit_disconnect_disables_submit(self):
        app=AppTest.from_file(str(APP)).run()
        app.radio[0].set_value("Live").run()
        ssh=MagicMock()
        with patch.object(db,"connect_ilab",return_value=ssh):
            app.text_input(key="netid").set_value("sample")
            app.text_input(key="ilab_password").set_value("test-only")
            button(app,"Connect").click().run()
            button(app,"Disconnect").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(button(app,"Run query").disabled)
        ssh.close.assert_called_once()
