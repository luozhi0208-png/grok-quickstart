"""Command-line interface for grok-quickstart."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .client import DEFAULT_MODEL, GrokClient, GrokError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-quickstart",
        description="Developer CLI for the xAI Grok API (chat, repl, bench, models).",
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
        help=f"model name (default: {DEFAULT_MODEL} or GROK_MODEL)",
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
        "--responses",
        action="store_true",
        help="use xAI /v1/responses instead of /v1/chat/completions",
    )
    chat.add_argument(
        "--base-url", default=None, help="override the API base URL"
    )

    repl = subparsers.add_parser(
        "repl", help="start an interactive multi-turn Grok chat session"
    )
    repl.add_argument("-m", "--model", default=None, help="initial model name")
    repl.add_argument("--system", default=None, help="initial system prompt")
    repl.add_argument(
        "--temperature", type=float, default=None, help="sampling temperature"
    )
    repl.add_argument(
        "--no-stream",
        action="store_true",
        help="disable streaming output in REPL",
    )
    repl.add_argument("--base-url", default=None, help="override the API base URL")

    bench = subparsers.add_parser(
        "bench", help="measure streaming TTFT and throughput across Grok models"
    )
    bench.add_argument(
        "--models",
        nargs="+",
        default=[DEFAULT_MODEL],
        help="one or more model IDs to benchmark",
    )
    bench.add_argument(
        "--runs", type=int, default=2, help="number of runs per model (default: 2)"
    )
    bench.add_argument(
        "--prompt",
        default="Write a concise 4-line Python function to merge two sorted lists.",
        help="prompt used for benchmarking",
    )
    bench.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="output report format",
    )
    bench.add_argument("--base-url", default=None, help="override the API base URL")

    models_cmd = subparsers.add_parser(
        "models", help="list available models from GET /v1/models"
    )
    models_cmd.add_argument(
        "--json", action="store_true", help="print raw JSON model list"
    )
    models_cmd.add_argument(
        "--base-url", default=None, help="override the API base URL"
    )

    return parser


def _run_chat(args: argparse.Namespace, client: GrokClient) -> int:
    if args.responses:
        reply = client.respond(
            args.prompt,
            model=args.model,
            instructions=args.system,
            temperature=args.temperature,
        )
        print(reply)
        return 0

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
    return 0


def _run_repl(args: argparse.Namespace, client: GrokClient) -> int:
    model = args.model or client.model
    system = args.system
    history: list[dict[str, str]] = []
    stream = not args.no_stream

    print(f"Grok REPL ({model}). Type /help for commands, /exit to quit.")
    while True:
        try:
            line = input("\nyou> ").strip()
        except EOFError:
            print()
            break
        if not line:
            continue

        if line in ("/exit", "/quit"):
            break
        if line == "/help":
            print(
                "Commands: /help, /model <name>, /system <text>, "
                "/clear, /save <file.json>, /exit"
            )
            continue
        if line == "/clear":
            history.clear()
            print("Cleared conversation history.")
            continue
        if line.startswith("/model "):
            model = line[len("/model ") :].strip() or model
            print(f"Switched model to {model}")
            continue
        if line.startswith("/system "):
            system = line[len("/system ") :].strip() or None
            print("Updated system prompt.")
            continue
        if line.startswith("/save "):
            target = Path(line[len("/save ") :].strip())
            target.write_text(
                json.dumps(
                    {"model": model, "system": system, "messages": history},
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"Saved session to {target}")
            continue

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.extend(history)
        messages.append({"role": "user", "content": line})

        print("grok> ", end="", flush=True)
        reply = client.chat_messages(
            messages,
            model=model,
            temperature=args.temperature,
            stream=stream,
        )
        if stream:
            chunks: list[str] = []
            for fragment in reply:
                print(fragment, end="", flush=True)
                chunks.append(fragment)
            print()
            assistant_text = "".join(chunks)
        else:
            assert isinstance(reply, str)
            assistant_text = reply
            print(assistant_text)

        history.append({"role": "user", "content": line})
        history.append({"role": "assistant", "content": assistant_text})
    return 0


def _run_bench(args: argparse.Namespace, client: GrokClient) -> int:
    runs = max(1, args.runs)
    results: list[dict[str, Any]] = []

    for model_name in args.models:
        ttfts: list[float] = []
        totals: list[float] = []
        chars: list[int] = []
        for _ in range(runs):
            _, metrics = client.stream_with_metrics(args.prompt, model=model_name)
            if metrics.ttft_seconds is not None:
                ttfts.append(metrics.ttft_seconds)
            totals.append(metrics.total_seconds)
            chars.append(metrics.char_count)

        avg_ttft = sum(ttfts) / len(ttfts) if ttfts else 0.0
        avg_total = sum(totals) / len(totals) if totals else 0.0
        avg_chars = sum(chars) / len(chars) if chars else 0.0
        chars_per_sec = (avg_chars / avg_total) if avg_total > 0 else 0.0
        results.append(
            {
                "model": model_name,
                "runs": runs,
                "avg_ttft_s": round(avg_ttft, 3),
                "avg_total_s": round(avg_total, 3),
                "avg_chars": round(avg_chars, 1),
                "chars_per_s": round(chars_per_sec, 1),
            }
        )

    if args.format == "json":
        print(json.dumps(results, indent=2))
        return 0

    print("| Model | Runs | Avg TTFT (s) | Avg Total (s) | Avg Chars | Chars/s |")
    print("| :--- | ---: | ---: | ---: | ---: | ---: |")
    for row in results:
        print(
            f"| {row['model']} | {row['runs']} | {row['avg_ttft_s']:.3f} | "
            f"{row['avg_total_s']:.3f} | {row['avg_chars']:.1f} | "
            f"{row['chars_per_s']:.1f} |"
        )
    return 0


def _run_models(args: argparse.Namespace, client: GrokClient) -> int:
    models = client.list_models()
    if args.json:
        print(json.dumps(models, indent=2))
        return 0
    for item in models:
        print(item.get("id", "<unknown>"))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = GrokClient(base_url=getattr(args, "base_url", None))

    try:
        if args.command == "chat":
            return _run_chat(args, client)
        if args.command == "repl":
            return _run_repl(args, client)
        if args.command == "bench":
            return _run_bench(args, client)
        if args.command == "models":
            return _run_models(args, client)
    except GrokError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    return 0
