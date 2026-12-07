"""Tests for the Grok client. All HTTP calls are mocked."""

from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

from grok_quickstart.client import GrokClient, GrokError


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: dict | None = None,
        text: str | None = None,
        lines: list[str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.reason = "Error"
        self._payload = payload
        self._lines = lines or []
        self.closed = False
        self.text = text if text is not None else json.dumps(payload or {})

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300

    def json(self) -> dict:
        if self._payload is None:
            raise ValueError("response has no JSON body")
        return self._payload

    def iter_lines(self, decode_unicode: bool = False):
        yield from self._lines

    def close(self) -> None:
        self.closed = True


class GrokClientTests(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    @patch("grok_quickstart.client.requests.post")
    def test_chat_builds_openai_compatible_request(self, post) -> None:
        post.return_value = FakeResponse(
            payload={"choices": [{"message": {"content": "hello there"}}]}
        )

        reply = GrokClient(model="grok-test").chat(
            "hi", system="be brief", temperature=0.2
        )

        self.assertEqual(reply, "hello there")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["json"]["model"], "grok-test")
        self.assertEqual(
            kwargs["json"]["messages"],
            [
                {"role": "system", "content": "be brief"},
                {"role": "user", "content": "hi"},
            ],
        )
        self.assertEqual(kwargs["json"]["temperature"], 0.2)
        self.assertFalse(kwargs["json"]["stream"])
        self.assertFalse(kwargs["stream"])

    @patch("grok_quickstart.client.requests.post")
    def test_base_url_is_normalized(self, post) -> None:
        post.return_value = FakeResponse(
            payload={"choices": [{"message": {"content": "ok"}}]}
        )

        GrokClient(base_url="https://example.test/v1/").chat("hi")

        self.assertEqual(
            post.call_args.args[0], "https://example.test/v1/chat/completions"
        )

    @patch("grok_quickstart.client.requests.post")
    def test_stream_yields_text_and_closes_response(self, post) -> None:
        response = FakeResponse(
            lines=[
                'data: {"choices":[{"delta":{"content":"Hel"}}]}',
                "",
                ": keep-alive",
                'data: {"choices":[{"delta":{"content":"lo"}}]}',
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
                "data: [DONE]",
            ]
        )
        post.return_value = response

        chunks = list(GrokClient().chat("hi", stream=True))

        self.assertEqual(chunks, ["Hel", "lo"])
        self.assertTrue(response.closed)
        self.assertTrue(post.call_args.kwargs["stream"])

    @patch("grok_quickstart.client.requests.post")
    def test_http_error_includes_api_message(self, post) -> None:
        post.return_value = FakeResponse(
            status_code=401,
            payload={"error": {"message": "Invalid API key"}},
        )

        with self.assertRaisesRegex(GrokError, r"HTTP 401.*Invalid API key"):
            GrokClient().chat("hi")

    def test_missing_key_fails_before_any_request(self) -> None:
        with patch.dict(os.environ, {}, clear=True), patch(
            "grok_quickstart.client.requests.post"
        ) as post:
            with self.assertRaisesRegex(GrokError, "XAI_API_KEY is not set"):
                GrokClient().chat("hi")
            post.assert_not_called()

    @patch("grok_quickstart.client.requests.post")
    def test_malformed_response_is_reported(self, post) -> None:
        post.return_value = FakeResponse(payload={"unexpected": True})

        with self.assertRaisesRegex(GrokError, "Unexpected response"):
            GrokClient().chat("hi")

    @patch("grok_quickstart.client.requests.post")
    def test_network_error_is_wrapped(self, post) -> None:
        import requests

        post.side_effect = requests.ConnectionError("no route to host")

        with self.assertRaisesRegex(GrokError, "Could not reach the xAI API"):
            GrokClient().chat("hi")


if __name__ == "__main__":
    unittest.main()
