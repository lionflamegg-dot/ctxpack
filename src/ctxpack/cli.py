"""Command-line interface for ctxpack."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ctxpack import __version__, load_config, pack_repo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ctxpack",
        description=(
            "Pack a repository into a token-budgeted, secret-redacted bundle "
            "for Claude and other LLMs."
        ),
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Path to the repository root (default: current directory).",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=("xml", "markdown", "json"),
        default=None,
        help="Output format (default: xml or .ctxpack.toml setting).",
    )
    parser.add_argument(
        "-b",
        "--budget",
        type=int,
        default=None,
        help="Maximum token budget for the packed bundle.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Write output to a file instead of stdout.",
    )
    parser.add_argument(
        "--no-redact",
        action="store_true",
        help="Disable automatic secret/credential redaction.",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Only pack files changed in the current git working tree.",
    )
    parser.add_argument(
        "--tree-only",
        action="store_true",
        help="Output only the directory tree without file contents.",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=None,
        help="Glob pattern to include (can be specified multiple times).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=None,
        help="Glob pattern to exclude (can be specified multiple times).",
    )
    parser.add_argument(
        "--fail-on-secrets",
        action="store_true",
        help="Exit with code 3 if any potential secrets are detected.",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Run ctxpack as a stdio MCP (Model Context Protocol) server.",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print a per-language file and token breakdown to stderr.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.mcp:
        from ctxpack.mcp_server import serve_stdio

        return serve_stdio()

    try:
        cfg = load_config(args.root)
        fmt = args.format or cfg.format
        budget = args.budget if args.budget is not None else cfg.budget
        redact = False if args.no_redact else cfg.redact
        include = args.include if args.include is not None else (cfg.include or None)
        exclude = args.exclude if args.exclude is not None else (cfg.exclude or None)
        fail_on_secrets = args.fail_on_secrets or cfg.fail_on_secrets

        rendered, result = pack_repo(
            args.root,
            budget=budget,
            fmt=fmt,
            redact=redact,
            diff_only=args.diff,
            tree_only=args.tree_only,
            include_patterns=include,
            exclude_patterns=exclude,
            extra_secret_patterns=cfg.extra_secret_patterns or None,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(
            f"Wrote {len(result.files)} files (~{result.total_tokens} tokens, "
            f"{result.total_redactions} redactions) to {args.output}",
            file=sys.stderr,
        )
    else:
        print(rendered)

    if args.stats:
        by_lang: dict[str, list[int]] = {}
        for pf in result.files:
            entry = by_lang.setdefault(pf.language, [0, 0])
            entry[0] += 1
            entry[1] += pf.tokens
        print(
            f"Stats: {len(result.files)} files, ~{result.total_tokens} tokens, "
            f"{result.total_redactions} redactions",
            file=sys.stderr,
        )
        for lang, (count, tokens) in sorted(
            by_lang.items(), key=lambda item: item[1][1], reverse=True
        ):
            print(f"  - {lang}: {count} file(s), ~{tokens} tokens", file=sys.stderr)

    if fail_on_secrets and result.total_redactions > 0:
        print(
            f"error: detected {result.total_redactions} potential secret(s)",
            file=sys.stderr,
        )
        return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
