"""Tests for the Grok client. All HTTP calls are mocked."""

from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

import requests

from grok_quickstart.client import (
    GrokAPIError,
    GrokAuthError,
    GrokClient,
    GrokError,
    GrokNetworkError,
    GrokRateLimitError,
)


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: dict | None = None,
        text: str | None = None,
        lines: list[str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.reason = "Error"
        self._payload = payload
        self._lines = lines or []
        self.headers = headers or {}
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

        reply = GrokClient(model="grok-test", max_retries=0).chat(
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

        GrokClient(base_url="https://example.test/v1/", max_retries=0).chat("hi")

        self.assertEqual(
            post.call_args.args[0], "https://example.test/v1/chat/completions"
        )

    @patch("grok_quickstart.client.requests.post")
    def test_responses_endpoint_and_structured_schema(self, post) -> None:
        post.return_value = FakeResponse(
            payload={
                "id": "resp_123",
                "output_text": '{"ok": true}',
            }
        )
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }

        reply = GrokClient(max_retries=0).respond(
            "Return ok=true",
            instructions="JSON only",
            json_schema=schema,
            schema_name="ok_schema",
            previous_response_id="resp_prev",
        )

        self.assertEqual(reply, '{"ok": true}')
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.x.ai/v1/responses")
        self.assertEqual(kwargs["json"]["instructions"], "JSON only")
        self.assertEqual(kwargs["json"]["previous_response_id"], "resp_prev")
        self.assertEqual(
            kwargs["json"]["text"]["format"],
            {
                "type": "json_schema",
                "name": "ok_schema",
                "strict": True,
                "schema": schema,
            },
        )

    @patch("grok_quickstart.client.requests.post")
    def test_responses_extracts_nested_output_content(self, post) -> None:
        post.return_value = FakeResponse(
            payload={
                "output": [
                    {"type": "reasoning", "content": []},
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": "done"}],
                    },
                ]
            }
        )

        reply = GrokClient(max_retries=0).respond("hi")
        self.assertEqual(reply, "done")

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

        chunks = list(GrokClient(max_retries=0).chat("hi", stream=True))

        self.assertEqual(chunks, ["Hel", "lo"])
        self.assertTrue(response.closed)
        self.assertTrue(post.call_args.kwargs["stream"])

    @patch("grok_quickstart.client.requests.post")
    def test_stream_with_metrics_collects_counts(self, post) -> None:
        post.return_value = FakeResponse(
            lines=[
                'data: {"choices":[{"delta":{"content":"abc"}}]}',
                'data: {"choices":[{"delta":{"content":"de"}}]}',
                "data: [DONE]",
            ]
        )

        text, metrics = GrokClient(model="grok-4", max_retries=0).stream_with_metrics(
            "hi"
        )
        self.assertEqual(text, "abcde")
        self.assertEqual(metrics.model, "grok-4")
        self.assertEqual(metrics.chunk_count, 2)
        self.assertEqual(metrics.char_count, 5)
        self.assertIsNotNone(metrics.ttft_seconds)

    @patch("grok_quickstart.client.requests.post")
    def test_auth_error_does_not_retry(self, post) -> None:
        post.return_value = FakeResponse(
            status_code=401,
            payload={"error": {"message": "Invalid API key"}},
        )
        sleeps: list[float] = []

        with self.assertRaisesRegex(GrokAuthError, r"HTTP 401.*Invalid API key"):
            GrokClient(max_retries=2, sleep_fn=sleeps.append).chat("hi")

        self.assertEqual(post.call_count, 1)
        self.assertEqual(sleeps, [])

    @patch("grok_quickstart.client.requests.post")
    def test_rate_limit_retries_using_retry_after(self, post) -> None:
        post.side_effect = [
            FakeResponse(
                status_code=429,
                payload={"error": {"message": "Slow down"}},
                headers={"Retry-After": "1.5"},
            ),
            FakeResponse(payload={"choices": [{"message": {"content": "ok"}}]}),
        ]
        sleeps: list[float] = []

        reply = GrokClient(max_retries=1, sleep_fn=sleeps.append).chat("hi")
        self.assertEqual(reply, "ok")
        self.assertEqual(post.call_count, 2)
        self.assertEqual(sleeps, [1.5])

    @patch("grok_quickstart.client.requests.post")
    def test_rate_limit_exhausted_raises_typed_error(self, post) -> None:
        post.return_value = FakeResponse(
            status_code=429,
            payload={"error": {"message": "Quota exceeded"}},
            headers={"Retry-After": "2"},
        )
        with self.assertRaises(GrokRateLimitError) as ctx:
            GrokClient(max_retries=0).chat("hi")
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertEqual(ctx.exception.retry_after, 2.0)

    @patch("grok_quickstart.client.requests.get")
    def test_list_models_returns_data(self, get) -> None:
        get.return_value = FakeResponse(
            payload={"data": [{"id": "grok-4"}, {"id": "grok-3"}]}
        )
        models = GrokClient().list_models()
        self.assertEqual([m["id"] for m in models], ["grok-4", "grok-3"])

    def test_missing_key_fails_before_any_request(self) -> None:
        with patch.dict(os.environ, {}, clear=True), patch(
            "grok_quickstart.client.requests.post"
        ) as post:
            with self.assertRaisesRegex(GrokError, "XAI_API_KEY is not set"):
                GrokClient(max_retries=0).chat("hi")
            post.assert_not_called()

    @patch("grok_quickstart.client.requests.post")
    def test_malformed_response_is_reported(self, post) -> None:
        post.return_value = FakeResponse(payload={"unexpected": True})

        with self.assertRaisesRegex(GrokError, "Unexpected response"):
            GrokClient(max_retries=0).chat("hi")

    @patch("grok_quickstart.client.requests.post")
    def test_network_error_is_wrapped(self, post) -> None:
        post.side_effect = requests.ConnectionError("no route to host")

        with self.assertRaisesRegex(GrokNetworkError, "Could not reach the xAI API"):
            GrokClient(max_retries=0).chat("hi")

        self.assertTrue(issubclass(GrokAPIError, GrokError))


if __name__ == "__main__":
    unittest.main()
