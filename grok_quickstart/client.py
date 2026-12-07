"""Minimal client for the xAI Grok API.

Supports both xAI's recommended Responses API (``/v1/responses``) and the
OpenAI-compatible Chat Completions endpoint (``/v1/chat/completions``) using
only ``requests`` as a runtime dependency.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import requests

DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_RETRIES = 2
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class GrokError(RuntimeError):
    """Base error raised when a Grok request cannot be built, sent, or parsed."""


class GrokNetworkError(GrokError):
    """Raised when the HTTP transport fails to reach the xAI API."""


class GrokAPIError(GrokError):
    """Raised when the xAI API returns a non-2xx HTTP status code."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(message)


class GrokAuthError(GrokAPIError):
    """Raised on HTTP 401/403 authentication or authorization failures."""


class GrokRateLimitError(GrokAPIError):
    """Raised on HTTP 429 rate limits, preserving ``retry_after`` if provided."""

    def __init__(
        self, status_code: int, message: str, retry_after: float | None = None
    ) -> None:
        self.retry_after = retry_after
        super().__init__(status_code, message)


@dataclass
class StreamMetrics:
    """Timing metrics recorded while streaming a Grok response."""

    model: str
    ttft_seconds: float | None = None
    total_seconds: float = 0.0
    chunk_count: int = 0
    char_count: int = 0


class GrokClient:
    """Thin synchronous client for xAI's Grok API endpoints."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key or os.environ.get("XAI_API_KEY")
        self.base_url = (
            base_url or os.environ.get("XAI_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.model = model or os.environ.get("GROK_MODEL") or DEFAULT_MODEL
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self._sleep = sleep_fn

    def chat(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system: str | None = None,
        temperature: float | None = None,
        stream: bool = False,
        tools: Sequence[Mapping[str, Any]] | None = None,
        tool_choice: str | Mapping[str, Any] | None = None,
        response_format: Mapping[str, Any] | None = None,
    ) -> str | Iterator[str]:
        """Send a single user prompt to ``/chat/completions``."""
        messages: list[dict[str, Any]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat_messages(
            messages,
            model=model,
            temperature=temperature,
            stream=stream,
            tools=tools,
            tool_choice=tool_choice,
            response_format=response_format,
        )

    def chat_messages(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        stream: bool = False,
        tools: Sequence[Mapping[str, Any]] | None = None,
        tool_choice: str | Mapping[str, Any] | None = None,
        response_format: Mapping[str, Any] | None = None,
    ) -> str | Iterator[str]:
        """Send a chat message list to ``/chat/completions``.

        When ``stream`` is true, the HTTP request is performed eagerly and an
        iterator over response text fragments is returned.
        """
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": [dict(m) for m in messages],
            "stream": stream,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if tools is not None:
            payload["tools"] = list(tools)
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        if response_format is not None:
            payload["response_format"] = dict(response_format)

        response = self._post("/chat/completions", payload=payload, stream=stream)
        if stream:
            return self._iter_chat_text(response)
        return self._extract_chat_text(response)

    def chat_raw(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        tools: Sequence[Mapping[str, Any]] | None = None,
        tool_choice: str | Mapping[str, Any] | None = None,
        response_format: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a non-streaming ``/chat/completions`` call and return raw JSON."""
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": [dict(m) for m in messages],
            "stream": False,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if tools is not None:
            payload["tools"] = list(tools)
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        if response_format is not None:
            payload["response_format"] = dict(response_format)

        response = self._post("/chat/completions", payload=payload, stream=False)
        return self._parse_json_object(response)

    def respond(
        self,
        input_data: str | Sequence[Mapping[str, Any]],
        *,
        model: str | None = None,
        instructions: str | None = None,
        temperature: float | None = None,
        tools: Sequence[Mapping[str, Any]] | None = None,
        json_schema: Mapping[str, Any] | None = None,
        schema_name: str = "structured_response",
        previous_response_id: str | None = None,
        raw: bool = False,
    ) -> str | dict[str, Any]:
        """Call xAI's recommended Responses API (``POST /v1/responses``).

        Supports multi-turn state via ``previous_response_id``, tool schemas,
        and strict JSON Schema structured outputs via ``json_schema``.
        """
        payload: dict[str, Any] = {
            "model": model or self.model,
            "input": (
                input_data
                if isinstance(input_data, str)
                else [dict(item) for item in input_data]
            ),
        }
        if instructions is not None:
            payload["instructions"] = instructions
        if temperature is not None:
            payload["temperature"] = temperature
        if tools is not None:
            payload["tools"] = list(tools)
        if previous_response_id is not None:
            payload["previous_response_id"] = previous_response_id
        if json_schema is not None:
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "strict": True,
                    "schema": dict(json_schema),
                }
            }

        response = self._post("/responses", payload=payload, stream=False)
        data = self._parse_json_object(response)
        if raw:
            return data
        return self._extract_responses_text(data, response)

    def stream_with_metrics(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system: str | None = None,
        temperature: float | None = None,
    ) -> tuple[str, StreamMetrics]:
        """Stream a prompt and collect TTFT and throughput timing metrics."""
        chosen_model = model or self.model
        metrics = StreamMetrics(model=chosen_model)
        started = time.perf_counter()
        fragments: list[str] = []

        stream_iter = self.chat(
            prompt,
            model=chosen_model,
            system=system,
            temperature=temperature,
            stream=True,
        )
        assert not isinstance(stream_iter, str)
        for chunk in stream_iter:
            if metrics.ttft_seconds is None:
                metrics.ttft_seconds = time.perf_counter() - started
            metrics.chunk_count += 1
            metrics.char_count += len(chunk)
            fragments.append(chunk)

        metrics.total_seconds = time.perf_counter() - started
        return "".join(fragments), metrics

    def list_models(self) -> list[dict[str, Any]]:
        """Return available models from ``GET /v1/models``."""
        headers = self._request_headers()
        try:
            response = requests.get(
                f"{self.base_url}/models",
                headers=headers,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise GrokNetworkError(f"Could not reach the xAI API: {exc}") from exc

        if not response.ok:
            raise self._build_api_error(response)

        data = self._parse_json_object(response)
        models = data.get("data")
        if not isinstance(models, list):
            raise GrokError(f"Unexpected /models payload: {data!r}")
        return [m for m in models if isinstance(m, dict)]

    def _post(
        self, path: str, *, payload: Mapping[str, Any], stream: bool
    ) -> requests.Response:
        headers = self._request_headers()
        url = f"{self.base_url}{path}"

        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout,
                    stream=stream,
                )
            except requests.RequestException as exc:
                if attempt < self.max_retries:
                    self._sleep(self._backoff_delay(attempt, None))
                    continue
                raise GrokNetworkError(f"Could not reach the xAI API: {exc}") from exc

            if response.ok:
                return response

            err = self._build_api_error(response)
            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < self.max_retries
            ):
                retry_after = (
                    err.retry_after if isinstance(err, GrokRateLimitError) else None
                )
                response.close()
                self._sleep(self._backoff_delay(attempt, retry_after))
                continue
            raise err

        raise GrokError("Exhausted request attempts unexpectedly")  # pragma: no cover

    @staticmethod
    def _backoff_delay(attempt: int, retry_after: float | None) -> float:
        if retry_after is not None and retry_after >= 0:
            return min(retry_after, 30.0)
        return min(0.5 * (2**attempt), 8.0)

    def _request_headers(self) -> dict[str, str]:
        api_key = self.api_key or os.environ.get("XAI_API_KEY")
        if not api_key:
            raise GrokError(
                "XAI_API_KEY is not set. Create a key at https://console.x.ai/ "
                "and export it before running:\n\n"
                '    export XAI_API_KEY="xai-..."\n'
            )
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _parse_json_object(response: requests.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            snippet = (response.text or "")[:500]
            raise GrokError(
                f"Unexpected non-JSON response from the xAI API: {snippet!r}"
            ) from exc
        if not isinstance(data, dict):
            raise GrokError(f"Unexpected response structure: {data!r}")
        return data

    @staticmethod
    def _extract_chat_text(response: requests.Response) -> str:
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            snippet = (response.text or "")[:500]
            raise GrokError(
                f"Unexpected response from the xAI API: {snippet!r}"
            ) from exc
        return content or ""

    @staticmethod
    def _extract_responses_text(
        data: Mapping[str, Any], response: requests.Response
    ) -> str:
        output_text = data.get("output_text")
        if isinstance(output_text, str):
            return output_text

        output_items = data.get("output")
        if isinstance(output_items, list):
            parts: list[str] = []
            for item in output_items:
                if not isinstance(item, Mapping):
                    continue
                content = item.get("content")
                if not isinstance(content, list):
                    continue
                for block in content:
                    if not isinstance(block, Mapping):
                        continue
                    text = block.get("text")
                    if isinstance(text, str):
                        parts.append(text)
            if parts:
                return "".join(parts)

        snippet = (response.text or "")[:500]
        raise GrokError(
            f"Unexpected /responses payload from the xAI API: {snippet!r}"
        )

    @staticmethod
    def _iter_chat_text(response: requests.Response) -> Iterator[str]:
        try:
            for raw_line in response.iter_lines(decode_unicode=True):
                if not raw_line or not raw_line.startswith("data:"):
                    continue
                data = raw_line[len("data:") :].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                text = delta.get("content")
                if text:
                    yield text
        finally:
            response.close()

    @classmethod
    def _build_api_error(cls, response: requests.Response) -> GrokAPIError:
        message = cls._format_api_error(response)
        if response.status_code in (401, 403):
            return GrokAuthError(response.status_code, message)
        if response.status_code == 429:
            retry_after = cls._parse_retry_after(response)
            return GrokRateLimitError(
                response.status_code, message, retry_after=retry_after
            )
        return GrokAPIError(response.status_code, message)

    @staticmethod
    def _parse_retry_after(response: requests.Response) -> float | None:
        headers = getattr(response, "headers", None) or {}
        raw = headers.get("Retry-After") or headers.get("retry-after")
        if raw is None:
            return None
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _format_api_error(response: requests.Response) -> str:
        detail: Any = (response.text or "").strip() or response.reason
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict):
            error = body.get("error", body)
            if isinstance(error, dict):
                error = error.get("message") or error
            if isinstance(error, (dict, list)):
                detail = json.dumps(error, ensure_ascii=False)
            elif error:
                detail = str(error)
        snippet = str(detail)[:500]
        return f"xAI API returned HTTP {response.status_code}: {snippet}"
