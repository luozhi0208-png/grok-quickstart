"""Example: function calling via GrokClient.chat_raw."""

from __future__ import annotations

import json
import sys

from grok_quickstart import GrokClient, GrokError


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_service_status",
            "description": "Check the health status of an internal service.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Service name"},
                },
                "required": ["service"],
            },
        },
    }
]


def main() -> int:
    client = GrokClient()
    try:
        data = client.chat_raw(
            [{"role": "user", "content": "Check the status of billing-api."}],
            tools=TOOLS,
            tool_choice="auto",
        )
        message = data["choices"][0]["message"]
        print(json.dumps(message, indent=2, ensure_ascii=False))
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
