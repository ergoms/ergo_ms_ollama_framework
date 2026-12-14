"""При перезапуске службы важен слушающий сокет конкретного экземпляра."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import psutil

from modules.ollama_framework.deployment import paths, process, start_ollama


def listener(port, pid, host='127.0.0.1'):
    return SimpleNamespace(status=psutil.CONN_LISTEN, laddr=SimpleNamespace(ip=host, port=port), pid=pid)


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.serve = Mock(pid=42)
        self.serve.name.return_value = 'ollama'
        self.serve.cmdline.return_value = ['ollama', 'serve']
        self.serve.wait.return_value = 0
        self.owner = self.enterContext(patch.object(psutil, 'Process', return_value=self.serve))
        self.sockets = self.enterContext(patch.object(psutil, 'net_connections', return_value=[]))
        self.get = self.enterContext(patch('httpx.get'))
        self.get.return_value.status_code = 200
        self.get.return_value.json.return_value = {'models': []}
        self.terminate = self.enterContext(patch.object(start_ollama, 'terminate_ollama_process'))

    def test_other_port_does_not_block_start_or_get_stopped(self):
        self.sockets.return_value = [listener(11435, 42)]
        self.get.return_value.status_code = 503
        self.assertIsNone(start_ollama._prepare_startup('127.0.0.1', '11436'))
        self.serve.wait.assert_not_called()
        self.terminate.assert_not_called()
        self.assertEqual(self.get.call_args.args[0], 'http://127.0.0.1:11436/api/tags')

    def test_waits_for_matching_serve_on_wildcard(self):
        self.sockets.return_value = [listener(11435, 17), listener(11436, 42, '::')]
        self.assertEqual(start_ollama._prepare_startup('0.0.0.0', '11436'), 0)
        self.owner.assert_called_once_with(42)
        self.serve.wait.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], 'http://127.0.0.1:11436/api/tags')

    def test_unknown_pid_is_not_the_current_process(self):
        self.sockets.return_value = [listener(11436, None)]
        self.assertIsNone(process.find_listener_process(11436))
        self.owner.assert_not_called()

    def test_unrelated_listener_or_silent_serve_is_left_alone(self):
        self.sockets.return_value = [listener(11436, 42)]
        self.get.return_value.status_code = 503
        self.assertEqual(start_ollama._prepare_startup('127.0.0.1', '11436'), 1)
        self.serve.name.return_value = 'python'
        self.get.return_value.status_code = 200
        self.assertEqual(start_ollama._prepare_startup('127.0.0.1', '11436'), 1)
        self.serve.wait.assert_not_called()
        self.terminate.assert_not_called()

    def test_stop_ignores_same_port_on_another_interface(self):
        self.sockets.return_value = [listener(11434, 42)]
        with patch.object(process, 'resolve_ollama_listen_addr', return_value=('127.0.0.2', 11434)):
            self.assertIsNone(process.find_ollama(include_wrapper=True))

    def test_external_client_url_does_not_override_explicit_port(self):
        def read(name, default=''):
            return {'OLLAMA_BASE_URL': 'http://10.0.0.5:11434'}.get(name, default)

        with patch.object(paths, 'read_env', side_effect=read):
            self.assertEqual(paths.resolve_ollama_listen_addr(override_port=11436), ('127.0.0.1', 11436))

    def test_ipv6_wildcard_uses_loopback_for_health_check(self):
        self.get.return_value.status_code = 503
        self.assertIsNone(start_ollama._prepare_startup('::', '11436'))
        self.assertEqual(self.get.call_args.args[0], 'http://[::1]:11436/api/tags')

    def test_healthy_socket_without_pid_is_left_alone(self):
        self.sockets.return_value = [listener(11436, None)]
        self.assertEqual(start_ollama._prepare_startup('127.0.0.1', '11436'), 1)
        self.owner.assert_not_called()
        self.terminate.assert_not_called()
