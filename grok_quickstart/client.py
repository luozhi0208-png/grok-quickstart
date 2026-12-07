"""Minimal client for the xAI Grok API.

The xAI API exposes an OpenAI-compatible ``/chat/completions`` endpoint, so a
small amount of plain ``requests`` code is enough for most builder projects.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import requests

DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"
DEFAULT_TIMEOUT = 60.0


class GrokError(RuntimeError):
    """Raised when a Grok request cannot be built, sent, or parsed."""


class GrokClient:
    """A thin, synchronous wrapper around the Grok chat completions endpoint."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.api_key = api_key or os.environ.get("XAI_API_KEY")
        self.base_url = (
            base_url or os.environ.get("XAI_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.model = model or os.environ.get("GROK_MODEL") or DEFAULT_MODEL
        self.timeout = timeout

    def chat(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system: str | None = None,
        temperature: float | None = None,
        stream: bool = False,
    ) -> str | Iterator[str]:
        """Send a single user prompt and return the reply (or a token iterator)."""
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat_messages(
            messages, model=model, temperature=temperature, stream=stream
        )

    def chat_messages(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        stream: bool = False,
    ) -> str | Iterator[str]:
        """Send a chat message list and return the reply.

        When ``stream`` is true, the HTTP request is performed eagerly and an
        iterator over response text fragments is returned.
        """
        headers = self._request_headers()
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": list(messages),
            "stream": stream,
        }
        if temperature is not None:
            payload["temperature"] = temperature

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=self.timeout,
                stream=stream,
            )
        except requests.RequestException as exc:
            raise GrokError(f"Could not reach the xAI API: {exc}") from exc

        if not response.ok:
            raise GrokError(self._format_api_error(response))

        if stream:
            return self._iter_text(response)
        return self._extract_text(response)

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
    def _extract_text(response: requests.Response) -> str:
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
    def _iter_text(response: requests.Response) -> Iterator[str]:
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

    @staticmethod
    def _format_api_error(response: requests.Response) -> str:
        detail: Any = response.text.strip() or response.reason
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
