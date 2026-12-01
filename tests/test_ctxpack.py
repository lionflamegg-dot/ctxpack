"""Comprehensive unit and CLI tests for ctxpack."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from ctxpack import (
    BudgetPlanner,
    SecretScanner,
    estimate_tokens,
    format_bundle,
    pack_repo,
    redact_secrets,
    scan_repository,
)
from ctxpack.cli import main as cli_main
from ctxpack.scanner import build_tree_text


class SecretScannerTests(unittest.TestCase):
    def test_redacts_known_provider_tokens(self) -> None:
        sample = "\n".join(
            [
                "ANTHROPIC_KEY=sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456",
                "GH_TOKEN=ghp_1234567890abcdefghijklmnopqr",
                "AWS_ID=AKIAIOSFODNN7EXAMPLE",
                "AUTH='Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def'",
            ]
        )
        redacted, findings = redact_secrets(sample)
        self.assertNotIn("sk-ant-api03", redacted)
        self.assertNotIn("ghp_1234567890", redacted)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", redacted)
        self.assertNotIn("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", redacted)
        self.assertGreaterEqual(len(findings), 4)

    def test_skips_low_entropy_placeholder_env_values(self) -> None:
        sample = "API_SECRET=changeme\n"
        redacted, findings = SecretScanner().scan_and_redact(sample)
        self.assertEqual(redacted, sample)
        self.assertEqual(findings, [])

    def test_redacts_private_key_block(self) -> None:
        sample = (
            "-----BEGIN RSA PRIVATE KEY-----\n"
            "MIIBOgIBAAJBALe7FakeKeyMaterial1234567890\n"
            "-----END RSA PRIVATE KEY-----\n"
        )
        redacted, findings = redact_secrets(sample)
        self.assertIn("[REDACTED:private_key_block]", redacted)
        self.assertEqual(len(findings), 1)


class ScannerAndTreeTests(unittest.TestCase):
    def test_respects_gitignore_and_skips_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".gitignore").write_text("ignored_dir/\n*.log\n", encoding="utf-8")
            (root / "ignored_dir").mkdir()
            (root / "ignored_dir" / "secret.py").write_text("x = 1\n", encoding="utf-8")
            (root / "debug.log").write_text("log line\n", encoding="utf-8")
            (root / "binary.bin").write_bytes(b"\x00\x01\x02\x03")
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")

            entries = scan_repository(root)
            rel_paths = [e.rel_path for e in entries]
            self.assertIn("src/app.py", rel_paths)
            self.assertNotIn("ignored_dir/secret.py", rel_paths)
            self.assertNotIn("debug.log", rel_paths)
            self.assertNotIn("binary.bin", rel_paths)

    def test_build_tree_text(self) -> None:
        tree = build_tree_text(["README.md", "src/a.py", "src/b.py"])
        self.assertIn("├── README.md", tree)
        self.assertIn("└── src", tree)
        self.assertIn("    ├── a.py", tree)
        self.assertIn("    └── b.py", tree)


class BudgetAndFormatterTests(unittest.TestCase):
    def test_budget_limits_total_tokens_and_formats_valid_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n" * 10, encoding="utf-8")
            (root / "main.py").write_text("def run():\n    return 42\n", encoding="utf-8")
            (root / "large.py").write_text("x = 'hello world'\n" * 500, encoding="utf-8")

            xml_out, result = pack_repo(root, budget=250, fmt="xml")
            self.assertLessEqual(result.total_tokens, 260)
            parsed = ET.fromstring(xml_out)
            self.assertEqual(parsed.tag, "repository")

            md_out = format_bundle(result, fmt="markdown")
            self.assertIn("# Repository Context Bundle", md_out)

            json_out = format_bundle(result, fmt="json")
            data = json.loads(json_out)
            self.assertEqual(data["budget"], 250)
            self.assertGreaterEqual(len(data["files"]), 1)

    def test_estimate_tokens_empty_and_nonempty(self) -> None:
        self.assertEqual(estimate_tokens(""), 0)
        self.assertGreater(estimate_tokens("hello world"), 0)

    def test_invalid_budget_raises(self) -> None:
        with self.assertRaises(ValueError):
            BudgetPlanner(token_budget=0)


class CLITests(unittest.TestCase):
    def test_cli_writes_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hello.py").write_text("print('hi')\n", encoding="utf-8")
            out_file = root / "bundle.json"

            code = cli_main([str(root), "--format", "json", "-o", str(out_file)])
            self.assertEqual(code, 0)
            self.assertTrue(out_file.is_file())
            payload = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(payload["files"][0]["path"], "hello.py")

    def test_cli_missing_directory_returns_nonzero(self) -> None:
        code = cli_main(["/nonexistent_ctxpack_path_12345"])
        self.assertEqual(code, 2)

    def test_git_diff_mode_detects_modified_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test User"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            (root / "committed.py").write_text("a = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True, capture_output=True)

            (root / "changed.py").write_text("b = 2\n", encoding="utf-8")
            _, result = pack_repo(root, diff_only=True, fmt="json")
            paths = [pf.rel_path for pf in result.files]
            self.assertEqual(paths, ["changed.py"])

    def test_cli_fail_on_secrets_exits_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "leak.py").write_text(
                'KEY = "sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456"\n',
                encoding="utf-8",
            )
            code = cli_main([str(root), "--fail-on-secrets", "--format", "json"])
            self.assertEqual(code, 3)

    def test_cli_stats_and_include_exclude_filters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.py").write_text("print(1)\n", encoding="utf-8")
            (root / "skip.md").write_text("# skip\n", encoding="utf-8")
            (root / "secret.py").write_text(
                'KEY = "sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456"\n',
                encoding="utf-8",
            )
            _, result = pack_repo(
                root,
                include_patterns=["*.py"],
                exclude_patterns=["secret.py"],
                redact=False,
            )
            self.assertEqual([f.rel_path for f in result.files], ["keep.py"])
            code = cli_main([str(root), "--stats", "--tree-only"])
            self.assertEqual(code, 0)

    def test_ctxpack_toml_config_and_custom_secret_pattern(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".ctxpack.toml").write_text(
                '[ctxpack]\nformat = "json"\nbudget = 5000\n'
                'exclude = ["ignored.txt"]\n\n'
                '[ctxpack.extra_secret_patterns]\n'
                'internal_token = "INT_[A-Za-z0-9]{12}"\n',
                encoding="utf-8",
            )
            (root / "ignored.txt").write_text("skip me\n", encoding="utf-8")
            (root / "app.py").write_text('TOKEN = "INT_AbCdEf123456"\n', encoding="utf-8")
            out = root / "out.json"
            code = cli_main([str(root), "-o", str(out)])
            self.assertEqual(code, 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["budget"], 5000)
            self.assertGreaterEqual(payload["total_redactions"], 1)
            self.assertNotIn("INT_AbCdEf123456", payload["files"][0]["content"])
            paths = [f["path"] for f in payload["files"]]
            self.assertNotIn("ignored.txt", paths)

    def test_xml_and_markdown_escaping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "notes.md").write_text("```python\nprint('<ok & done>')\n```\n", encoding="utf-8")
            xml_out, res = pack_repo(root, fmt="xml")
            ET.fromstring(xml_out)
            md_out = format_bundle(res, fmt="markdown")
            self.assertIn("````markdown", md_out)


class MCPServerTests(unittest.TestCase):
    def test_mcp_initialize_list_and_call(self) -> None:
        from ctxpack.mcp_server import handle_request

        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "ctxpack")

        list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(tool_names, ["pack_repository", "scan_secrets"])

        scan_resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "scan_secrets",
                    "arguments": {"text": "TOKEN=ghp_1234567890abcdefghijklmnopqr"},
                },
            }
        )
        payload = json.loads(scan_resp["result"]["content"][0]["text"])
        self.assertGreaterEqual(payload["redactions"], 1)
        self.assertNotIn("ghp_1234567890", payload["redacted_text"])

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "app.py").write_text("x = 1\n", encoding="utf-8")
            pack_resp = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "pack_repository",
                        "arguments": {"root": tmp, "format": "xml"},
                    },
                }
            )
            self.assertIn("Packed 1 files", pack_resp["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
