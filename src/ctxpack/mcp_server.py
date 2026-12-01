"""Zero-dependency stdio MCP (Model Context Protocol) server for ctxpack."""

from __future__ import annotations

import json
import sys
from typing import Any

from ctxpack import __version__, pack_repo
from ctxpack.secrets import redact_secrets

_TOOLS = [
    {
        "name": "pack_repository",
        "description": (
            "Pack a local repository into a token-budgeted, secret-redacted "
            "XML, Markdown, or JSON context bundle."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "root": {"type": "string", "default": "."},
                "budget": {"type": "integer", "minimum": 1},
                "format": {"type": "string", "enum": ["xml", "markdown", "json"], "default": "xml"},
                "diff_only": {"type": "boolean", "default": False},
                "tree_only": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "scan_secrets",
        "description": "Scan text for API keys, tokens, private keys, and high-entropy secrets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
            },
            "required": ["text"],
        },
    },
]


def handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 MCP request and return a response dict (or None for notifications)."""
    req_id = request.get("id")
    method = request.get("method", "")
    params = request.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ctxpack", "version": __version__},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "pack_repository":
                rendered, result = pack_repo(
                    args.get("root", "."),
                    budget=args.get("budget"),
                    fmt=args.get("format", "xml"),
                    diff_only=bool(args.get("diff_only", False)),
                    tree_only=bool(args.get("tree_only", False)),
                )
                text = (
                    f"Packed {len(result.files)} files (~{result.total_tokens} tokens, "
                    f"{result.total_redactions} redactions).\n\n{rendered}"
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": text}]},
                }
            if name == "scan_secrets":
                redacted, findings = redact_secrets(str(args.get("text", "")))
                summary = {
                    "redactions": len(findings),
                    "findings": [
                        {"rule": f.rule_name, "line": f.line_number, "preview": f.masked_preview}
                        for f in findings
                    ],
                    "redacted_text": redacted,
                }
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(summary, indent=2)}]},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"error: {exc}"}],
                },
            }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> int:
    """Run the stdio JSON-RPC loop until EOF."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0
