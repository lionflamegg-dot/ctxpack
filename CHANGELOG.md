# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-11-30

### Added
- Initial release of `ctxpack` with zero runtime dependencies.
- Repository scanner respecting `.gitignore`, `.ctxignore`, and binary file detection.
- `SecretScanner` for redacting Anthropic, OpenAI, GitHub, AWS, Slack, Bearer, PEM private keys, and high-entropy env secrets.
- `BudgetPlanner` with priority-based token budgeting and graceful truncation.
- `--diff` git working-tree mode and `--tree-only` mode.
- XML (Claude-optimized), Markdown, and JSON formatters.
- Cross-platform GitHub Actions CI matrix (Ubuntu & Windows, Python 3.10–3.13).
