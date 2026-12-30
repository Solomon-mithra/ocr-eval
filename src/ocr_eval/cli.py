"""Command line entry point."""

import argparse
import math
import os
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path

from .benchmark import CORE, collect, load_suite, replay, resume
from .ollama import DEFAULT_MODELS, Ollama
from .report import render
from .review import packet, read_reviews


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ocr-eval", description="Compare document transcriptions with known text."
    )
    actions = parser.add_subparsers(dest="command", required=True)
    run = actions.add_parser("run", help="Run one or more models on an Ollama server")
    continuation = actions.add_parser(
        "resume", help="Finish an interrupted run without repeating completed requests"
    )
    continuation.add_argument(
        "--retry-errors",
        action="store_true",
        help="Retry failures once, preserving the original errors",
    )
    for cmd in (run, continuation):
        cmd.add_argument(
            "--repeat-penalty",
            type=float,
            help="Override the model repetition penalty for a separate experiment",
        )
        cmd.add_argument(
            "--url",
            default=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"),
            help="Ollama base URL (or set OLLAMA_URL)",
        )
        cmd.add_argument(
            "--long-pages",
            action="store_true",
            help="Allow 1536 output tokens with a 6144-token context for dense pages",
        )
        cmd.add_argument(
            "--timeout",
            type=int,
            default=300,
            help="Socket timeout in seconds (default 300)",
        )
    run.add_argument(
        "--model",
        action="append",
        help="Repeat to compare models. Defaults to " + ", ".join(DEFAULT_MODELS),
    )
    run.add_argument(
        "--case", action="append", help="Case ID, repeatable. Default is all cases"
    )
    run.add_argument(
        "--out", type=Path, help="New directory (default runs/<UTC timestamp>)"
    )
    report = actions.add_parser("report", help="Rescore a saved run offline")
    report.add_argument(
        "--reviews", type=Path, help="Completed reviews.json from a blind review"
    )
    report.add_argument("--out", type=Path, help="Defaults to the run directory")
    review = actions.add_parser(
        "review", help="Prepare a model-blind review packet offline"
    )
    review.add_argument("--out", type=Path, required=True, help="New packet directory")
    for cmd in (review, report, continuation):
        cmd.add_argument("file", type=Path, help="Path to run.json")
    for cmd in (run, review, report, continuation):
        cmd.add_argument(
            "--manifest",
            type=Path,
            default=CORE,
            help=f"Suite manifest (default {CORE})",
        )
    args = parser.parse_args()
    try:
        reviews = None
        if args.command in ("run", "resume"):
            if args.timeout <= 0:
                parser.error("--timeout must be positive")
            client = Ollama(args.url, args.timeout, long_pages=args.long_pages)
            if args.repeat_penalty is not None:
                if not math.isfinite(args.repeat_penalty) or args.repeat_penalty <= 0:
                    parser.error("--repeat-penalty must be positive")
                client.options["repeat_penalty"] = args.repeat_penalty
            if args.command == "resume":
                out = args.file.parent
                data, suite = resume(
                    client, args.file, args.manifest, retry_errors=args.retry_errors
                )
            else:
                suite = load_suite(args.manifest, args.case)
                out = args.out or Path("runs") / datetime.now(UTC).strftime(
                    "%Y%m%dT%H%M%SZ"
                )
                data = collect(client, args.model or list(DEFAULT_MODELS), suite, out)
        else:
            data, suite = replay(args.file, args.manifest)
            if args.command == "review":
                packet(data, suite, args.out)
                print(args.out / "README.md")
                return
            if args.reviews:
                reviews = read_reviews(args.reviews, data)
            out = args.out or args.file.parent
        render(data, suite, out, reviews)
        if any("error" in row for row in data["rows"]):
            raise SystemExit(1)
    except (ValueError, KeyError, OSError, HTTPException) as error:
        parser.error(str(error))
