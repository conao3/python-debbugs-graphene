import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

import requests
from test_client import LOG, STATUS, response

from debbugs_graphene.cli import cli
from debbugs_graphene.client import DebbugsClient
from debbugs_graphene.graphene.schema import schema


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock(spec=requests.Session)
        self.context = {
            "client": DebbugsClient("https://example.invalid", session=self.session)
        }

    def test_existing_fields_are_mounted_and_offline_without_arguments(self):
        result = schema.execute(
            "{ bug { bugNum } bugLog { msgNum header body attachments } }"
        )
        self.assertIsNone(result.errors)
        self.assertEqual(
            result.data,
            {
                "bug": None,
                "bugLog": {
                    "msgNum": 1,
                    "header": "header",
                    "body": "body",
                    "attachments": [],
                },
            },
        )

    def test_bug_lookup_through_graphql_variable(self):
        self.session.post.return_value = response("get_status", STATUS)
        result = schema.execute(
            "query ($id: Int!) { bug(bugNum: $id) { bugNum subject tags pending } }",
            variable_values={"id": 42},
            context_value=self.context,
        )
        self.assertIsNone(result.errors)
        self.assertEqual(
            result.data,
            {
                "bug": {
                    "bugNum": 42,
                    "subject": "Résumé & issue",
                    "tags": ["patch", "help"],
                    "pending": "DONE",
                }
            },
        )

    def test_first_log_and_all_logs(self):
        self.session.post.return_value = response("get_bug_log", LOG)
        result = schema.execute(
            "{ bugLog(bugNum: 42) { msgNum } bugLogs(bugNum: 42) { msgNum } }",
            context_value=self.context,
        )
        self.assertIsNone(result.errors)
        self.assertEqual(
            result.data,
            {
                "bugLog": {"msgNum": 7},
                "bugLogs": [{"msgNum": 7}, {"msgNum": None}, {"msgNum": 2}],
            },
        )

    def test_absent_bug_and_empty_logs(self):
        self.session.post.side_effect = [
            response("get_status", "<map/>"),
            response("get_bug_log", "<enc:Array/>"),
            response("get_bug_log", "<enc:Array/>"),
        ]
        result = schema.execute(
            "{ bug(bugNum: 42) { bugNum } bugLog(bugNum: 42) { msgNum } "
            "bugLogs(bugNum: 42) { msgNum } }",
            context_value=self.context,
        )
        self.assertIsNone(result.errors)
        self.assertEqual(result.data, {"bug": None, "bugLog": None, "bugLogs": []})

    def test_missing_client_and_invalid_bug_number_are_graphql_errors(self):
        result = schema.execute("{ bug(bugNum: 42) { bugNum } bugLog { msgNum } }")
        self.assertEqual(result.data, {"bug": None, "bugLog": {"msgNum": 1}})
        self.assertIn("Configure a Debbugs client", result.errors[0].message)
        result = schema.execute(
            "{ bugLogs(bugNum: -5) { msgNum } }", context_value=self.context
        )
        self.assertEqual(result.data, {"bugLogs": None})
        self.assertIn("positive 32-bit integers", result.errors[0].message)
        self.session.post.assert_not_called()

    def test_soap_failure_only_nulls_the_affected_field(self):
        self.session.post.side_effect = requests.Timeout()
        result = schema.execute(
            "{ bug(bugNum: 42) { bugNum } bugLog { msgNum } }",
            context_value=self.context,
        )
        self.assertEqual(result.data, {"bug": None, "bugLog": {"msgNum": 1}})
        self.assertEqual(result.errors[0].path, ["bug"])
        self.assertEqual(result.errors[0].message, "Debbugs get_status request failed")


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            status = cli(args)
        return status, output.getvalue()

    def test_default_invocation(self):
        self.assertEqual(self.run_cli(), (0, "hello world\n"))

    @patch("debbugs_graphene.client.client.requests.post")
    def test_query_with_endpoint_and_variables(self, post):
        post.return_value = response("get_status", STATUS)
        status, output = self.run_cli(
            "--query",
            "query ($id: Int!) { bug(bugNum: $id) { subject } }",
            "--variables",
            '{"id":42}',
            "--endpoint",
            "https://example.invalid",
        )
        self.assertEqual(status, 0)
        self.assertEqual(
            json.loads(output), {"data": {"bug": {"subject": "Résumé & issue"}}}
        )
        post.assert_called_once()

    def test_graphql_errors_are_json_and_return_nonzero(self):
        status, output = self.run_cli("--query", "{ unknownField }")
        self.assertEqual(status, 1)
        self.assertIn("Cannot query field", json.loads(output)["errors"][0]["message"])

    def test_invalid_cli_arguments_return_usage_error(self):
        for args in (
            ("--endpoint", "https://example.invalid"),
            ("--query", "{ bug { bugNum } }", "--variables", "[42]"),
            ("--query", "{ bug { bugNum } }", "--variables", "{"),
        ):
            with (
                self.subTest(args=args),
                redirect_stderr(StringIO()),
                self.assertRaises(
                    SystemExit,
                ) as caught,
            ):
                cli(args)
            self.assertEqual(caught.exception.code, 2)
