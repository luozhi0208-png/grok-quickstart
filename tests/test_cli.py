"""Tests for the grok-quickstart CLI."""

from __future__ import annotations

import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from grok_quickstart.cli import main
from tests.test_client import FakeResponse


class GrokCliTests(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    @patch("grok_quickstart.client.requests.post")
    def test_chat_command(self, post) -> None:
        post.return_value = FakeResponse(
            payload={"choices": [{"message": {"content": "pong"}}]}
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["chat", "ping"])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue().strip(), "pong")

    @patch("grok_quickstart.client.requests.post")
    def test_chat_responses_flag(self, post) -> None:
        post.return_value = FakeResponse(payload={"output_text": "resp-ok"})
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["chat", "ping", "--responses"])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue().strip(), "resp-ok")
        self.assertTrue(post.call_args.args[0].endswith("/responses"))

    @patch("grok_quickstart.client.requests.post")
    def test_bench_json_output(self, post) -> None:
        post.return_value = FakeResponse(
            lines=[
                'data: {"choices":[{"delta":{"content":"hello"}}]}',
                "data: [DONE]",
            ]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["bench", "--models", "grok-4", "--runs", "1", "--format", "json"])
        self.assertEqual(code, 0)
        rows = json.loads(buf.getvalue())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["model"], "grok-4")
        self.assertEqual(rows[0]["avg_chars"], 5.0)

    @patch("grok_quickstart.client.requests.get")
    def test_models_command(self, get) -> None:
        get.return_value = FakeResponse(payload={"data": [{"id": "grok-4"}]})
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["models"])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue().strip(), "grok-4")


if __name__ == "__main__":
    unittest.main()
