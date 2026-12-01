# ctxpack

**Token-budgeted, secret-safe codebase packager for Claude and LLM coding workflows.**

[![CI](https://github.com/lionflamegg-dot/ctxpack/actions/workflows/ci.yml/badge.svg)](https://github.com/lionflamegg-dot/ctxpack/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

`ctxpack` turns any local repository into a clean, single-bundle context prompt optimized for Claude (`<repository>` XML), Markdown, or JSON — while automatically redacting leaked credentials and fitting your exact token budget.

## Why `ctxpack`?

Developers sharing code with AI assistants hit three recurring problems:
1. **Context overflow** — dumping an entire repo blows past token limits or wastes context on build artifacts and lockfiles.
2. **Accidental secret leaks** — `.env` values, API keys, PATs, and private keys slip into prompts.
3. **Manual copy-paste friction** — assembling changed files and directory trees by hand slows down debugging and code review.

`ctxpack` solves all three in a **single zero-dependency Python package**.

## Features

- **Zero runtime dependencies** — pure Python 3.10+ standard library; works identically on Linux, macOS, and Windows.
- **Claude-optimized XML, Markdown, and JSON** — emits clean `<repository><directory_tree>...</directory_tree><files>...</files></repository>` structure by default.
- **Automatic secret redaction** — detects and redacts Anthropic keys (`sk-ant-...`), OpenAI keys, GitHub PATs (`ghp_...`, `github_pat_...`), AWS access keys, Slack tokens, Bearer tokens, PEM private keys, and high-entropy `SECRET`/`TOKEN`/`PASSWORD` env assignments.
- **Smart token budgeting** — `--budget N` prioritizes git-changed files, entrypoints (`README.md`, `pyproject.toml`, `package.json`, `main.py`), and core source files before tests, truncating or skipping overflow cleanly.
- **Ignore-aware** — respects `.gitignore`, `.ctxignore`, and common build/cache directories, and skips binary files automatically.
- **Git diff mode** — `--diff` packs only modified, staged, or untracked working-tree files.

## Installation

```bash
pip install git+https://github.com/lionflamegg-dot/ctxpack.git
```

Or from a local clone:

```bash
pip install .
```

Or run directly without installing:

```bash
PYTHONPATH=src python -m ctxpack .
```

## Quick Start

```bash
# Pack current repo as Claude-friendly XML with secret redaction enabled
ctxpack . -o context.xml

# Stay within an 80,000-token budget
ctxpack . --budget 80000 --format xml

# Pack only git-changed files as Markdown
ctxpack . --diff --format markdown

# Print only the directory tree
ctxpack . --tree-only

# Emit JSON with per-file token counts and redaction findings
ctxpack . --format json
```

## Python API

```python
from ctxpack import pack_repo

bundle, result = pack_repo(
    ".",
    budget=60_000,
    fmt="xml",
    redact=True,
)
print(f"Packed {len(result.files)} files (~{result.total_tokens} tokens)")
print(f"Redacted {result.total_redactions} potential secrets")
```

## MCP Server (Claude Desktop / Claude Code)

`ctxpack` includes a zero-dependency stdio MCP server exposing `pack_repository` and `scan_secrets`:

```json
{
  "mcpServers": {
    "ctxpack": {
      "command": "ctxpack",
      "args": ["--mcp"]
    }
  }
}
```

## GitHub Action

Use `ctxpack` in CI to fail builds if credentials leak into tracked files:

```yaml
- uses: lionflamegg-dot/ctxpack@v0.2.0
  with:
    fail-on-secrets: "true"
```

## Roadmap

- [ ] Tree-sitter / AST symbol-outline fallback for oversized files
- [ ] Custom redaction rules via `.ctxpack.toml`
- [ ] Token-counter adapters for exact model tokenizers
- [ ] PyPI release automation & pre-commit hook

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## Security

If you discover a secret-detection bypass or security issue, please see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Landon LaPierre
