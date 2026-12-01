"""Output formatters for XML (Claude-optimized), Markdown, and JSON."""

from __future__ import annotations

import json
from xml.sax.saxutils import escape

from ctxpack.budget import PackResult


def format_bundle(result: PackResult, fmt: str = "xml") -> str:
    """Render a :class:`PackResult` into ``xml``, ``markdown``, or ``json``."""
    fmt_lower = fmt.lower()
    if fmt_lower == "xml":
        return _format_xml(result)
    if fmt_lower in ("md", "markdown"):
        return _format_markdown(result)
    if fmt_lower == "json":
        return _format_json(result)
    raise ValueError(f"Unsupported output format: {fmt!r}. Use xml, markdown, or json.")


def _format_xml(result: PackResult) -> str:
    lines: list[str] = [
        f'<repository total_tokens="{result.total_tokens}" '
        f'files="{len(result.files)}" redactions="{result.total_redactions}">',
        "  <directory_tree>",
        escape(result.tree),
        "  </directory_tree>",
        "  <files>",
    ]
    for pf in result.files:
        attrs = (
            f'path="{escape(pf.rel_path)}" '
            f'language="{escape(pf.language)}" '
            f'tokens="{pf.tokens}"'
        )
        if pf.truncated:
            attrs += ' truncated="true"'
        if pf.redactions:
            attrs += f' redactions="{pf.redactions}"'
        lines.append(f"    <file {attrs}>")
        lines.append(escape(pf.content))
        lines.append("    </file>")
    lines.append("  </files>")
    if result.skipped_files:
        lines.append("  <skipped_files>")
        for path in result.skipped_files:
            lines.append(f"    <path>{escape(path)}</path>")
        lines.append("  </skipped_files>")
    lines.append("</repository>")
    return "\n".join(lines)


def _format_markdown(result: PackResult) -> str:
    lines: list[str] = [
        "# Repository Context Bundle",
        "",
        f"- **Estimated tokens**: {result.total_tokens}",
        f"- **Files included**: {len(result.files)}",
        f"- **Secrets redacted**: {result.total_redactions}",
        "",
        "## Directory Tree",
        "",
        "```text",
        result.tree,
        "```",
        "",
        "## Files",
        "",
    ]
    for pf in result.files:
        note = " (truncated)" if pf.truncated else ""
        lines.append(f"### `{pf.rel_path}`{note}")
        lines.append("")
        fence = "````" if "```" in pf.content else "```"
        lines.append(f"{fence}{pf.language}")
        lines.append(pf.content)
        lines.append(fence)
        lines.append("")
    if result.skipped_files:
        lines.append("## Skipped Files (Over Budget)")
        lines.append("")
        for path in result.skipped_files:
            lines.append(f"- `{path}`")
        lines.append("")
    return "\n".join(lines)


def _format_json(result: PackResult) -> str:
    payload = {
        "root": result.root,
        "total_tokens": result.total_tokens,
        "budget": result.budget,
        "total_redactions": result.total_redactions,
        "tree": result.tree,
        "files": [
            {
                "path": pf.rel_path,
                "language": pf.language,
                "tokens": pf.tokens,
                "truncated": pf.truncated,
                "redactions": pf.redactions,
                "content": pf.content,
            }
            for pf in result.files
        ],
        "skipped_files": result.skipped_files,
        "findings": [
            {
                "file": path,
                "rule": finding.rule_name,
                "line": finding.line_number,
                "preview": finding.masked_preview,
            }
            for path, finding in result.findings
        ],
    }
    return json.dumps(payload, indent=2)
