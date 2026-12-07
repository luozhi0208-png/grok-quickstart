"""Tests for the command-line interface."""

from __future__ import annotations

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from grok_quickstart.cli import main
from grok_quickstart.client import GrokError


class CliTests(unittest.TestCase):
    @patch("grok_quickstart.cli.GrokClient")
    def test_chat_prints_reply(self, client_cls) -> None:
        client_cls.return_value.chat.return_value = "pong"
        stdout = io.StringIO()

        with redirect_stdout(stdout):
            code = main(["chat", "ping"])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), "pong\n")
        client_cls.return_value.chat.assert_called_once_with(
            "ping", model=None, system=None, temperature=None, stream=False
        )

    @patch("grok_quickstart.cli.GrokClient")
    def test_stream_prints_fragments(self, client_cls) -> None:
        client_cls.return_value.chat.return_value = iter(["He", "llo"])
        stdout = io.StringIO()

        with redirect_stdout(stdout):
            code = main(["chat", "hi", "--stream"])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), "Hello\n")

    @patch("grok_quickstart.cli.GrokClient")
    def test_api_error_exits_nonzero(self, client_cls) -> None:
        client_cls.return_value.chat.side_effect = GrokError("boom")
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            code = main(["chat", "hi"])

        self.assertEqual(code, 1)
        self.assertIn("error: boom", stderr.getvalue())

    @patch("grok_quickstart.client.requests.post")
    def test_missing_key_has_clear_message(self, post) -> None:
        stderr = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(stderr):
            code = main(["chat", "hi"])

        self.assertEqual(code, 1)
        self.assertIn("XAI_API_KEY is not set", stderr.getvalue())
        post.assert_not_called()

    def test_model_and_system_flags_are_forwarded(self) -> None:
        with patch("grok_quickstart.cli.GrokClient") as client_cls:
            client_cls.return_value.chat.return_value = "ok"
            with redirect_stdout(io.StringIO()):
                main(
                    [
                        "chat",
                        "hi",
                        "--model",
                        "grok-test",
                        "--system",
                        "be terse",
                        "--temperature",
                        "0.1",
                    ]
                )

            client_cls.return_value.chat.assert_called_once_with(
                "hi",
                model="grok-test",
                system="be terse",
                temperature=0.1,
                stream=False,
            )


if __name__ == "__main__":
    unittest.main()
