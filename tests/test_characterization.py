import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

import agent
import log_server
import network_server
import requests
from projetmcp.config import Settings
from projetmcp.errors import ConfigurationError, OllamaError


class AgentScenarioCharacterizationTests(unittest.TestCase):
    def test_network_tool_uses_initialized_mcp_stdio_session(self):
        result = agent.run_network_tool("get_network_stats", {})

        self.assertFalse(result["isError"])
        payload = json.loads(result["content"][0]["text"])
        self.assertTrue(payload["success"])
        self.assertIn("bytes_sent", payload)

    def test_log_tool_uses_initialized_mcp_stdio_session(self):
        with tempfile.TemporaryDirectory() as directory:
            original_cwd = Path.cwd()
            try:
                os.chdir(directory)
                result = agent.run_log_tool("get_failed_logins", {})
            finally:
                os.chdir(original_cwd)

        self.assertFalse(result["isError"])
        payload = json.loads(result["content"][0]["text"])
        self.assertTrue(payload["success"])
        self.assertIn("failed_users", payload)

    def test_bruteforce_scenario_calls_log_tool_and_configured_model(self):
        result = {"suspects": {"192.0.2.1": 3}}
        with patch.object(agent, "load_settings", return_value=Settings.from_mapping({})):
            with patch.object(agent, "run_log_tool", return_value=result) as tool:
                with patch.object(agent, "ask_model", return_value="Analyse") as model:
                    output = agent.scenario_bruteforce()

        self.assertEqual(output, "Analyse")
        tool.assert_called_once_with("detect_bruteforce", {"threshold": 3})
        self.assertIn("192.0.2.1", model.call_args.args[0])

    def test_ports_scenario_scans_loopback_and_analyzes_result(self):
        result = {"open_ports": []}
        with patch.object(agent, "run_network_tool", return_value=result) as tool:
            with patch.object(agent, "ask_model", return_value="Analyse") as model:
                output = agent.scenario_ports()

        self.assertEqual(output, "Analyse")
        tool.assert_called_once_with(
            "scan_ports", {"host": "127.0.0.1", "port_range": "1-10000"}
        )
        self.assertIn("open_ports", model.call_args.args[0])

    def test_connections_scenario_checks_network_and_analyzes_result(self):
        result = {"connections": []}
        with patch.object(agent, "run_network_tool", return_value=result) as tool:
            with patch.object(agent, "ask_model", return_value="Analyse") as model:
                output = agent.scenario_connexions()

        self.assertEqual(output, "Analyse")
        tool.assert_called_once_with("check_connections", {})
        self.assertIn("connections", model.call_args.args[0])

    def test_report_scenario_collects_all_three_data_sources(self):
        settings = Settings.from_mapping({})
        with patch.object(agent, "load_settings", return_value=settings):
            self._assert_report_scenario()

    def _assert_report_scenario(self):
        with patch.object(
            agent, "run_log_tool", side_effect=[{"attempts": 2}, {"users": 1}]
        ) as logs:
            with patch.object(
                agent, "run_network_tool", return_value={"bytes_sent": 10}
            ) as network:
                with patch.object(
                    agent, "ask_model", return_value="Rapport"
                ) as model:
                    output = agent.scenario_rapport()

        self.assertEqual(output, "Rapport")
        self.assertEqual(
            logs.call_args_list,
            [
                call("detect_bruteforce", {"threshold": 3}),
                call("get_failed_logins", {}),
            ],
        )
        network.assert_called_once_with("get_network_stats", {})
        prompt = model.call_args.args[0]
        self.assertIn("attempts", prompt)
        self.assertIn("users", prompt)
        self.assertIn("bytes_sent", prompt)

    def test_menu_dispatches_each_existing_scenario(self):
        with patch("builtins.input", side_effect=["1", "2", "3", "4", "q"]):
            with patch.object(agent, "scenario_bruteforce") as bruteforce:
                with patch.object(agent, "scenario_ports") as ports:
                    with patch.object(agent, "scenario_connexions") as connections:
                        with patch.object(agent, "scenario_rapport") as report:
                            with contextlib.redirect_stdout(io.StringIO()):
                                agent.main()

        bruteforce.assert_called_once_with()
        ports.assert_called_once_with()
        connections.assert_called_once_with()
        report.assert_called_once_with()


class ConfigurationAndModelProviderTests(unittest.TestCase):
    def test_settings_use_defaults_and_accept_environment_overrides(self):
        settings = Settings.from_mapping(
            {
                "OLLAMA_URL": "http://ollama.local:11434/api/chat",
                "OLLAMA_MODEL": "mistral",
                "OLLAMA_TIMEOUT": "45",
                "AUTH_LOG_PATH": "logs/auth.log",
                "AGENT_BRUTE_FORCE_THRESHOLD": "4",
                "LOG_SUMMARY_BRUTE_FORCE_THRESHOLD": "6",
                "LOG_LEVEL": "DEBUG",
            }
        )

        self.assertEqual(settings.ollama_url, "http://ollama.local:11434/api/chat")
        self.assertEqual(settings.ollama_timeout, 45)
        self.assertEqual(settings.auth_log_path, Path("logs/auth.log"))
        self.assertEqual(settings.agent_brute_force_threshold, 4)
        self.assertEqual(settings.log_summary_brute_force_threshold, 6)
        self.assertEqual(settings.log_level, "DEBUG")

    def test_settings_reject_invalid_values(self):
        for invalid in (
            {"OLLAMA_URL": "file:///tmp/ollama"},
            {"OLLAMA_MODEL": " "},
            {"OLLAMA_TIMEOUT": "0"},
            {"MODEL_PROVIDER": "unknown"},
            {"AGENT_BRUTE_FORCE_THRESHOLD": "-1"},
            {"LOG_LEVEL": "NOPE"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ConfigurationError):
                    Settings.from_mapping(invalid)

    def test_ollama_request_uses_configured_endpoint_and_model(self):
        settings = Settings.from_mapping(
            {
                "OLLAMA_URL": "http://localhost:11435/api/chat",
                "OLLAMA_MODEL": "mistral-test",
                "OLLAMA_TIMEOUT": "30",
            }
        )
        response = SimpleNamespace(
            status_code=200,
            raise_for_status=lambda: None,
            json=lambda: {"message": {"content": "Réponse"}},
        )
        with patch.object(agent, "load_settings", return_value=settings):
            with patch.object(agent.requests, "post", return_value=response) as post:
                result = agent.ask_ollama("prompt")

        self.assertEqual(result, "Réponse")
        self.assertEqual(post.call_args.args[0], settings.ollama_url)
        self.assertEqual(post.call_args.kwargs["json"]["model"], "mistral-test")
        self.assertEqual(post.call_args.kwargs["timeout"], 30)

    def test_gemini_request_uses_provider_key_and_response_text(self):
        settings = Settings.from_mapping(
            {
                "MODEL_PROVIDER": "gemini",
                "GEMINI_API_KEY": "test-key",
                "MODEL_NAME": "gemini-test",
            }
        )
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "candidates": [
                    {"content": {"parts": [{"text": "Réponse Gemini"}]}}
                ]
            },
        )
        with patch.object(agent, "load_settings", return_value=settings):
            with patch.object(agent.requests, "post", return_value=response) as post:
                result = agent.ask_model("prompt")

        self.assertEqual(result, "Réponse Gemini")
        self.assertEqual(
            post.call_args.args[0],
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"],
            {"x-goog-api-key": "test-key"},
        )

    def test_mistral_request_uses_bearer_authentication(self):
        settings = Settings.from_mapping(
            {
                "MODEL_PROVIDER": "mistral",
                "MISTRAL_API_KEY": "test-key",
                "MODEL_NAME": "mistral-test",
            }
        )
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": "Réponse Mistral"}}]},
        )
        with patch.object(agent, "load_settings", return_value=settings):
            with patch.object(agent.requests, "post", return_value=response) as post:
                result = agent.ask_model("prompt")

        self.assertEqual(result, "Réponse Mistral")
        self.assertEqual(
            post.call_args.kwargs["headers"],
            {"Authorization": "Bearer test-key"},
        )
        self.assertEqual(post.call_args.kwargs["json"]["model"], "mistral-test")

    def test_api_provider_requires_key_before_request(self):
        settings = Settings.from_mapping({"MODEL_PROVIDER": "gemini"})
        with patch.object(agent, "load_settings", return_value=settings):
            with patch.object(agent.requests, "post") as post:
                with self.assertRaisesRegex(ConfigurationError, "GEMINI_API_KEY"):
                    agent.ask_model("prompt")

        post.assert_not_called()

    def test_ollama_timeout_is_reported_as_actionable_error(self):
        with patch.object(agent, "load_settings", return_value=Settings.from_mapping({})):
            with patch.object(
                agent.requests, "post", side_effect=requests.Timeout("late")
            ):
                with self.assertRaisesRegex(OllamaError, "délai"):
                    agent.ask_ollama("prompt")

    def test_missing_ollama_model_reports_404(self):
        response = SimpleNamespace(
            status_code=404,
            raise_for_status=lambda: (_ for _ in ()).throw(
                requests.HTTPError("not found")
            ),
        )
        with patch.object(agent, "load_settings", return_value=Settings.from_mapping({})):
            with patch.object(agent.requests, "post", return_value=response):
                with self.assertRaisesRegex(OllamaError, "mistral"):
                    agent.ask_ollama("prompt")

    def test_custom_missing_auth_log_is_not_replaced_by_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            missing_path = Path(directory) / "missing-auth.log"
            settings = SimpleNamespace(auth_log_path=missing_path)
            with patch.object(log_server, "load_settings", return_value=settings):
                with self.assertRaises(FileNotFoundError):
                    log_server.ensure_log_exists()


class NetworkToolCharacterizationTests(unittest.TestCase):
    def test_scan_ports_returns_open_port_and_service(self):
        class FakeSocket:
            def settimeout(self, timeout):
                self.timeout = timeout

            def connect_ex(self, address):
                return 0

            def close(self):
                pass

        with patch.object(network_server.socket, "socket", return_value=FakeSocket()):
            result = network_server.scan_ports("127.0.0.1", "80-80")

        self.assertTrue(result["success"])
        self.assertEqual(result["open_ports"], [{"port": 80, "service": "HTTP"}])

    def test_scan_ports_rejects_malformed_range(self):
        result = network_server.scan_ports("127.0.0.1", "invalid")

        self.assertFalse(result["success"])
        self.assertEqual(result["error"], "Invalid port range format")

    def test_ping_host_uses_platform_specific_argument(self):
        with patch.object(network_server.platform, "system", return_value="Windows"):
            with patch.object(
                network_server.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0),
            ) as run:
                result = network_server.ping_host("localhost", count=2)

        self.assertTrue(result["success"])
        self.assertTrue(result["reachable"])
        self.assertEqual(run.call_args.args[0], ["ping", "-n", "2", "localhost"])
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_check_connections_returns_established_connections_and_flags_ports(self):
        local = SimpleNamespace(ip="127.0.0.1", port=50000)
        remote = SimpleNamespace(ip="192.0.2.10", port=4444)
        connection = SimpleNamespace(
            status="ESTABLISHED", raddr=remote, laddr=local, pid=123
        )
        process = SimpleNamespace(name=lambda: "example")

        with patch.object(
            network_server.psutil, "net_connections", return_value=[connection]
        ):
            with patch.object(network_server.psutil, "Process", return_value=process):
                result = network_server.check_connections()

        self.assertTrue(result["success"])
        self.assertEqual(result["connections_count"], 1)
        self.assertTrue(result["connections"][0]["suspicious"])
        self.assertEqual(result["connections"][0]["process"], "example")

    def test_get_network_stats_returns_psutil_counters(self):
        counters = SimpleNamespace(
            bytes_sent=1, bytes_recv=2, packets_sent=3, packets_recv=4
        )
        with patch.object(network_server.psutil, "net_io_counters", return_value=counters):
            result = network_server.get_network_stats()

        self.assertEqual(
            result,
            {
                "success": True,
                "bytes_sent": 1,
                "bytes_received": 2,
                "packets_sent": 3,
                "packets_received": 4,
            },
        )

    def test_network_summary_combines_tool_results(self):
        with patch.object(network_server, "scan_ports", return_value={"scan": True}):
            with patch.object(
                network_server, "check_connections", return_value={"connections": True}
            ):
                with patch.object(
                    network_server, "get_network_stats", return_value={"stats": True}
                ):
                    result = network_server.network_security_summary()

        self.assertTrue(result["success"])
        self.assertEqual(result["localhost_scan"], {"scan": True})
        self.assertEqual(result["active_connections"], {"connections": True})
        self.assertEqual(result["network_statistics"], {"stats": True})


class LogToolCharacterizationTests(unittest.TestCase):
    def test_parse_auth_logs_extracts_failed_user_and_ipv4(self):
        lines = [
            "May 9 10:01:23 host sshd[1]: Failed password for root from 192.0.2.1 port 22 ssh2",
            "May 9 10:01:24 host sshd[2]: Accepted password for alice from 192.0.2.2 port 22 ssh2",
        ]
        with patch.object(log_server, "read_log_lines", return_value=lines):
            result = log_server.parse_auth_logs()

        self.assertTrue(result["success"])
        self.assertEqual(result["failed_attempts"], 1)
        self.assertEqual(result["details"][0]["user"], "root")
        self.assertEqual(result["details"][0]["ip"], "192.0.2.1")

    def test_detect_bruteforce_counts_attempts_per_ip(self):
        lines = [
            "Failed password for root from 192.0.2.1 port 22 ssh2",
            "Failed password for admin from 192.0.2.1 port 22 ssh2",
            "Failed password for root from 192.0.2.2 port 22 ssh2",
        ]
        with patch.object(log_server, "read_log_lines", return_value=lines):
            result = log_server.detect_bruteforce(threshold=2)

        self.assertTrue(result["success"])
        self.assertEqual(result["suspects"], {"192.0.2.1": 2})
        self.assertEqual(result["all_counts"]["192.0.2.2"], 1)

    def test_get_failed_logins_counts_users(self):
        lines = [
            "Failed password for root from 192.0.2.1 port 22 ssh2",
            "Failed password for root from 192.0.2.2 port 22 ssh2",
            "Failed password for admin from 192.0.2.3 port 22 ssh2",
        ]
        with patch.object(log_server, "read_log_lines", return_value=lines):
            result = log_server.get_failed_logins()

        self.assertTrue(result["success"])
        self.assertEqual(result["failed_users"], {"root": 2, "admin": 1})
        self.assertEqual(result["total_unique_users"], 2)

    def test_search_log_pattern_returns_matching_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            logfile = Path(directory) / "auth.log"
            logfile.write_text("login failed\nlogin accepted\n", encoding="utf-8")
            with patch.object(log_server, "ensure_log_exists", return_value=logfile):
                result = log_server.search_log_pattern("failed")

        self.assertTrue(result["success"])
        self.assertEqual(result["total_matches"], 1)
        self.assertEqual(result["matches"][0]["line"], 1)

    def test_search_log_pattern_reports_invalid_regex(self):
        with tempfile.TemporaryDirectory() as directory:
            logfile = Path(directory) / "auth.log"
            logfile.touch()
            with patch.object(log_server, "ensure_log_exists", return_value=logfile):
                result = log_server.search_log_pattern("[")

        self.assertFalse(result["success"])
        self.assertIn("Invalid regex", result["error"])

    def test_log_security_summary_combines_tool_results(self):
        with patch.object(log_server, "parse_auth_logs", return_value={"parsed": True}):
            with patch.object(
                log_server, "detect_bruteforce", return_value={"bruteforce": True}
            ):
                with patch.object(
                    log_server, "get_failed_logins", return_value={"users": True}
                ):
                    result = log_server.log_security_summary()

        self.assertTrue(result["success"])
        self.assertEqual(
            result["summary"],
            {
                "parsed_logs": {"parsed": True},
                "bruteforce_detection": {"bruteforce": True},
                "failed_users": {"users": True},
            },
        )


if __name__ == "__main__":
    unittest.main()
