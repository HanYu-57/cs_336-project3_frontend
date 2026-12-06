"""Launcher routing, connection ownership and remote setup regression checks."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import unittest
from unittest.mock import MagicMock, patch

import start
from backend import setup_env, start as setup
from frontend import live_connection as live


class LauncherTests(unittest.TestCase):
    def test_flags_menu_exit_and_help(self):
        for flag in ('mock', 'live', 'cli'):
            self.assertEqual(start.choose(['--' + flag]), flag)
        with redirect_stdout(StringIO()), patch('builtins.input', side_effect=['bad', '4']):
            self.assertEqual(start.main([]), 0)
        with redirect_stdout(StringIO()), self.assertRaises(SystemExit) as exit_code:
            start.choose(['--help'])
        self.assertEqual(exit_code.exception.code, 0)

    def test_cli_executes_original_entrypoint(self):
        with patch.object(os, 'execv', side_effect=SystemExit) as execute, self.assertRaises(SystemExit):
            start.main(['--cli'])
        self.assertEqual(Path(execute.call_args.args[1][1]), setup.ROOT / 'start.py')

    def test_mock_skips_ollama_and_cleans_server_on_interrupt(self):
        with patch.object(setup, 'local_setup', return_value='python') as local, \
                patch.object(setup, 'ollama_setup') as model, patch.object(subprocess, 'Popen') as popen:
            process = popen.return_value
            process.wait.side_effect = [KeyboardInterrupt, 0]
            process.poll.return_value = None
            with self.assertRaises(KeyboardInterrupt):
                start.main(['--mock'])
        model.assert_not_called()
        self.assertEqual(local.call_args.args[1].name, 'requirements-frontend.txt')
        self.assertIn('--server.address=127.0.0.1', popen.call_args.args[0])
        self.assertTrue(popen.call_args.kwargs['start_new_session'])
        process.terminate.assert_called_once()

    def test_remote_existing_mismatch_prevents_writes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'requirements.txt').write_text('team version')
            with self.assertRaisesRegex(ValueError, 'requirements.txt differs'):
                setup_env.provision(root, {'ilab_script.py':'new', 'requirements.txt':'current'}, '')
            self.assertFalse((root / 'ilab_script.py').exists())
            self.assertEqual((root / 'requirements.txt').read_text(), 'team version')

    def test_live_connection_owns_setup_and_queries(self):
        client = MagicMock()
        with patch.dict(os.environ, MORTGAGE_LAUNCH_MODE='live'), \
                patch.object(live.backend, 'connect_ilab', return_value=client) as login, \
                patch.object(setup, 'remote_setup') as provision, \
                patch.object(live.backend, 'answer_question', return_value={}) as query:
            connection = live.open_live('sample', 'fixture')
            try:
                connection.ask('first')
                connection.ask('second')
                login.assert_called_once()
                provision.assert_called_once()
                self.assertIs(provision.call_args.args[0], client)
                self.assertTrue(all(call.args[1] is client for call in query.call_args_list))
            finally:
                connection.close()
        client.close.assert_called_once()

    def test_setup_error_closes_authenticated_client(self):
        client = MagicMock()
        with patch.dict(os.environ, MORTGAGE_LAUNCH_MODE='live'), \
                patch.object(live.backend, 'connect_ilab', return_value=client), \
                patch.object(setup, 'remote_setup', side_effect=RuntimeError('runner differs')), \
                self.assertRaisesRegex(RuntimeError, 'differs'):
            live.open_live('sample', 'fixture')
        client.close.assert_called_once()

    def test_existing_ollama_is_preserved(self):
        tags = {'models':[{'name':'installed'}]}
        with patch.object(setup, 'ready', return_value=tags), patch('shutil.which', return_value='ollama'), \
                patch.object(subprocess, 'Popen') as spawn, patch.object(setup, 'run') as install, ExitStack() as scope:
            setup.ollama_setup('installed', scope)
        spawn.assert_not_called()
        install.assert_not_called()

    def test_owned_ollama_stops_after_pull_failure(self):
        with TemporaryDirectory() as tmp, patch.object(setup, 'ROOT', Path(tmp)), \
                patch.object(setup, 'ready', side_effect=[None, {}, {'models':[]}]), \
                patch('shutil.which', return_value='ollama'), patch.object(subprocess, 'Popen') as spawn, \
                patch.object(setup, 'run', side_effect=RuntimeError('pull failed')), \
                self.assertRaisesRegex(RuntimeError, 'pull failed'), ExitStack() as scope:
            spawn.return_value.poll.return_value = None
            setup.ollama_setup('missing', scope)
        spawn.return_value.terminate.assert_called_once()
