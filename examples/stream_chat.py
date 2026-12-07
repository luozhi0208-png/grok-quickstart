#!/usr/bin/env python3
"""Stream a Grok reply token by token."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running this file directly from a fresh checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from grok_quickstart import GrokClient, GrokError


def main() -> int:
    prompt = " ".join(sys.argv[1:]) or "写一首关于代码的四行短诗。"
    try:
        for fragment in GrokClient().chat(prompt, stream=True):
            print(fragment, end="", flush=True)
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
