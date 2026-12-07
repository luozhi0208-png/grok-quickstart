"""Example: strict JSON Schema structured output using xAI /v1/responses."""

from __future__ import annotations

import json
import sys

from grok_quickstart import GrokClient, GrokError


SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "steps": {
            "type": "array",
            "items": {"type": "string"},
        },
        "complexity": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": ["summary", "steps", "complexity"],
    "additionalProperties": False,
}


def main() -> int:
    prompt = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "Plan a minimal Python script to stream SSE events from an API."
    )
    client = GrokClient()
    try:
        raw = client.respond(
            prompt,
            instructions="Respond strictly matching the requested JSON schema.",
            json_schema=SCHEMA,
            schema_name="implementation_plan",
        )
        assert isinstance(raw, str)
        parsed = json.loads(raw)
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
