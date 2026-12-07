#!/usr/bin/env python3
"""Send a single prompt to Grok and print the reply."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running this file directly from a fresh checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from grok_quickstart import GrokClient, GrokError


def main() -> int:
    prompt = " ".join(sys.argv[1:]) or "用一句话介绍你自己。"
    try:
        reply = GrokClient().chat(prompt)
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(reply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
