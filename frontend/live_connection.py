"""One SSH client per browser session. Its timer never touches Streamlit state."""
import os
import re
from threading import RLock, Timer
from types import SimpleNamespace

import paramiko

from backend import database_llm as backend


class LiveConnection:
    def __init__(self, ssh, args, schema, summary, idle_seconds=900):
        self._ssh = ssh
        self._args = args
        self._schema = schema
        self._summary = summary
        self._idle_seconds = idle_seconds
        self._lock = RLock()
        self._timer = None
        self._arm_timer()

    def _arm_timer(self):
        # A cancelled timer may already be waiting on the lock. Only the current
        # timer may expire this client, including after a long in-flight query.
        def expire():
            with self._lock:
                if self._timer is timer:
                    self.close()

        timer = Timer(self._idle_seconds, expire)
        timer.daemon = True
        self._timer = timer
        timer.start()

    def close(self):
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            if self._ssh is not None:
                self._ssh.close()
                self._ssh = None

    @property
    def connected(self):
        with self._lock:
            transport = self._ssh.get_transport() if self._ssh is not None else None
            if transport is None or not transport.is_active():
                self.close()
                return False
            return True

    def ask(self, question):
        with self._lock:
            if not self.connected:
                raise RuntimeError("SSH connection closed. Connect to iLab again.")
            self._timer.cancel()
            self._timer = None
            try:
                return backend.answer_question(question, self._ssh, self._args, self._schema, self._summary)
            except backend.OllamaError as exc:
                error = backend.OllamaError("Ollama request failed. Check the local server and model.")
                error.attempts = getattr(exc, "attempts", ())
                raise error from None
            except backend.DatabaseQueryError as exc:
                raise backend.DatabaseQueryError("Database query failed. Check the query or iLab setup.", exc.attempts) from None
            except (paramiko.SSHException, EOFError, OSError) as exc:
                self.close()
                error = RuntimeError("SSH connection interrupted. Connect to iLab again.")
                error.attempts = getattr(exc, "attempts", ())
                raise error from None
            finally:
                if self._ssh is not None:
                    self._arm_timer()


def open_live(user, password):
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]*', user) or not password:
        raise ValueError("Enter a valid Rutgers NetID and password.")
    url = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    args = SimpleNamespace(host="ilab1.cs.rutgers.edu", user=user, remote_dir=None,
                           ollama=url if "://" in url else "http://" + url,
                           model=backend.DEFAULT_MODEL, retries=2, debug=False)
    schema = (backend.ROOT / "sql_prompt.txt").read_text()
    summary = (backend.ROOT / "summary_prompt.txt").read_text()
    try:
        ssh = backend.connect_ilab(args, password=password)
    except paramiko.AuthenticationException:
        raise RuntimeError("SSH authentication failed. Check your NetID and password.") from None
    except (paramiko.SSHException, OSError, EOFError, RuntimeError):
        raise RuntimeError("SSH connection failed. Check the network and trusted iLab host key.") from None
    del password
    try:
        if os.getenv("MORTGAGE_LAUNCH_MODE") == "live":
            from backend.start import remote_setup
            remote_setup(ssh, args)
        return LiveConnection(ssh, args, schema, summary)
    except (OSError, EOFError, paramiko.SSHException):
        ssh.close()
        raise RuntimeError("SSH interrupted during setup. Check the connection and reconnect.") from None
    except BaseException:
        ssh.close()
        raise
