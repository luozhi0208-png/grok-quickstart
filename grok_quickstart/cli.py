"""Command-line interface for grok-quickstart."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .client import DEFAULT_MODEL, GrokClient, GrokError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-quickstart",
        description="Send a prompt to the xAI Grok API from the terminal.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    chat = subparsers.add_parser("chat", help="send one prompt and print the reply")
    chat.add_argument("prompt", help="the prompt to send")
    chat.add_argument(
        "-m",
        "--model",
        default=None,
        help=f"model name (default: ${DEFAULT_MODEL} or XAI_MODEL)",
    )
    chat.add_argument(
        "-s",
        "--stream",
        action="store_true",
        help="print tokens as they arrive",
    )
    chat.add_argument("--system", default=None, help="optional system prompt")
    chat.add_argument(
        "--temperature", type=float, default=None, help="sampling temperature"
    )
    chat.add_argument(
        "--base-url", default=None, help="override the API base URL"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = GrokClient(base_url=args.base_url)

    try:
        reply = client.chat(
            args.prompt,
            model=args.model,
            system=args.system,
            temperature=args.temperature,
            stream=args.stream,
        )
        if args.stream:
            for fragment in reply:
                print(fragment, end="", flush=True)
            print()
        else:
            print(reply)
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    return 0
