"""Token estimation and priority-based budget allocation."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from ctxpack.scanner import FileEntry, build_tree_text
from ctxpack.secrets import SecretFinding, SecretScanner

_HIGH_PRIORITY_NAMES = {
    "readme.md",
    "pyproject.toml",
    "package.json",
    "cargo.toml",
    "go.mod",
    "main.py",
    "__init__.py",
    "app.py",
    "index.ts",
    "index.js",
}


def estimate_tokens(text: str) -> int:
    """Estimate LLM token count using a fast ~3.8 chars/token heuristic."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 3.8))


@dataclass(frozen=True)
class PackedFile:
    """A single file included in the packed output."""

    rel_path: str
    language: str
    content: str
    tokens: int
    truncated: bool = False
    redactions: int = 0


@dataclass
class PackResult:
    """Complete result of packing a repository."""

    root: str
    tree: str
    files: list[PackedFile] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    findings: list[tuple[str, SecretFinding]] = field(default_factory=list)
    total_tokens: int = 0
    budget: int | None = None

    @property
    def total_redactions(self) -> int:
        return len(self.findings)


def _score_entry(entry: FileEntry, changed_paths: set[str]) -> tuple[int, int, str]:
    """Return sort key (lower = higher priority) for budget allocation."""
    name = Path(entry.rel_path).name.lower()
    is_changed = 0 if entry.rel_path in changed_paths else 1
    is_key_file = 0 if name in _HIGH_PRIORITY_NAMES else 1
    is_test = 1 if ("test" in entry.rel_path.lower()) else 0
    return (is_changed, is_key_file, is_test, entry.size_bytes, entry.rel_path)


class BudgetPlanner:
    """Selects and optionally truncates files to fit within a token budget."""

    def __init__(self, token_budget: int | None = None) -> None:
        if token_budget is not None and token_budget <= 0:
            raise ValueError("token_budget must be a positive integer")
        self.token_budget = token_budget

    def pack(
        self,
        entries: list[FileEntry],
        *,
        root: str | Path = ".",
        scanner: SecretScanner | None = None,
        changed_paths: set[str] | None = None,
        tree_only: bool = False,
    ) -> PackResult:
        """Read, redact, and pack *entries* within ``self.token_budget``."""
        changed = changed_paths or set()
        tree_text = build_tree_text([e.rel_path for e in entries])
        tree_tokens = estimate_tokens(tree_text)

        result = PackResult(
            root=str(Path(root).resolve()),
            tree=tree_text,
            total_tokens=tree_tokens,
            budget=self.token_budget,
        )

        if tree_only:
            return result

        ordered = sorted(entries, key=lambda e: _score_entry(e, changed))
        remaining = (
            max(0, self.token_budget - tree_tokens)
            if self.token_budget is not None
            else None
        )

        for entry in ordered:
            try:
                raw_text = entry.abs_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                result.skipped_files.append(entry.rel_path)
                continue

            redacted_count = 0
            if scanner is not None:
                raw_text, file_findings = scanner.scan_and_redact(raw_text)
                redacted_count = len(file_findings)
                for finding in file_findings:
                    result.findings.append((entry.rel_path, finding))

            file_tokens = estimate_tokens(raw_text)
            if remaining is None:
                result.files.append(
                    PackedFile(
                        rel_path=entry.rel_path,
                        language=entry.language,
                        content=raw_text,
                        tokens=file_tokens,
                        redactions=redacted_count,
                    )
                )
                result.total_tokens += file_tokens
                continue

            if file_tokens <= remaining:
                result.files.append(
                    PackedFile(
                        rel_path=entry.rel_path,
                        language=entry.language,
                        content=raw_text,
                        tokens=file_tokens,
                        redactions=redacted_count,
                    )
                )
                result.total_tokens += file_tokens
                remaining -= file_tokens
            elif remaining >= 64:
                char_limit = int(remaining * 3.8)
                truncated_text = (
                    raw_text[:char_limit].rstrip()
                    + "\n... [truncated due to token budget]"
                )
                trunc_tokens = estimate_tokens(truncated_text)
                result.files.append(
                    PackedFile(
                        rel_path=entry.rel_path,
                        language=entry.language,
                        content=truncated_text,
                        tokens=trunc_tokens,
                        truncated=True,
                        redactions=redacted_count,
                    )
                )
                result.total_tokens += trunc_tokens
                remaining = 0
            else:
                result.skipped_files.append(entry.rel_path)

        return result
