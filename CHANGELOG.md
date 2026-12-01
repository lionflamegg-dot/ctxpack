# Changelog

All notable changes to this project will be documented in this file.

## [0.3.0] - 2026-11-30

### Added
- `.ctxpack.toml` project configuration support (`budget`, `format`, `redact`, `fail_on_secrets`, `include`, `exclude`, and `extra_secret_patterns`).
- Custom regex secret rules via `SecretScanner(extra_patterns=...)` and `pack_repo(..., extra_secret_patterns=...)`.
- `--stats` CLI flag for per-language file and token breakdowns.
- CI package-build verification job (`python -m build`) in `.github/workflows/ci.yml`.

## [0.2.0] - 2026-11-30

### Added
- Built-in zero-dependency stdio **MCP Server** (`ctxpack --mcp`) exposing `pack_repository` and `scan_secrets` tools for Claude Desktop / Claude Code.
- `--fail-on-secrets` CLI flag (exits with code `3` when potential credentials are detected).
- Composite **GitHub Action** (`action.yml`) for running `ctxpack` as a CI secret gate and context generator.

## [0.1.0] - 2026-11-30

### Added
- Initial release of `ctxpack` with zero runtime dependencies.
- Repository scanner respecting `.gitignore`, `.ctxignore`, and binary file detection.
- `SecretScanner` for redacting Anthropic, OpenAI, GitHub, AWS, Slack, Bearer, PEM private keys, and high-entropy env secrets.
- `BudgetPlanner` with priority-based token budgeting and graceful truncation.
- `--diff` git working-tree mode and `--tree-only` mode.
- XML (Claude-optimized), Markdown, and JSON formatters.
- Cross-platform GitHub Actions CI matrix (Ubuntu & Windows, Python 3.10–3.13).
