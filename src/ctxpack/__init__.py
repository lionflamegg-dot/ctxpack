"""ctxpack: Token-budgeted, secret-safe codebase packager for LLMs and AI agents."""

from ctxpack.budget import BudgetPlanner, PackedFile, PackResult, estimate_tokens
from ctxpack.config import ContextConfig, load_config
from ctxpack.formatter import format_bundle
from ctxpack.git_utils import get_changed_files
from ctxpack.scanner import FileEntry, scan_repository
from ctxpack.secrets import SecretFinding, SecretScanner, redact_secrets

__version__ = "0.3.0"

__all__ = [
    "__version__",
    "BudgetPlanner",
    "ContextConfig",
    "FileEntry",
    "PackResult",
    "PackedFile",
    "SecretFinding",
    "SecretScanner",
    "estimate_tokens",
    "format_bundle",
    "get_changed_files",
    "load_config",
    "pack_repo",
    "redact_secrets",
    "scan_repository",
]


def pack_repo(
    root: str = ".",
    *,
    budget: int | None = None,
    fmt: str = "xml",
    redact: bool = True,
    diff_only: bool = False,
    tree_only: bool = False,
    include_patterns: list[str] | None = None,
    exclude_patterns: list[str] | None = None,
    extra_secret_patterns: dict[str, str] | None = None,
) -> tuple[str, PackResult]:
    """Scan, redact, budget-plan, and format a repository into an LLM-ready bundle.

    Args:
        root: Path to the repository root directory.
        budget: Optional maximum token budget for the packed output.
        fmt: Output format ('xml', 'markdown', or 'json').
        redact: Whether to scan and redact detected secrets/credentials.
        diff_only: If True, prioritize/filter to git-changed files.
        tree_only: If True, emit only the directory tree without file contents.
        include_patterns: Optional glob patterns to include.
        exclude_patterns: Optional glob patterns to exclude.

    Returns:
        A tuple of (formatted_output, PackResult).
    """
    changed = get_changed_files(root) if diff_only else set()
    entries = scan_repository(
        root,
        include_patterns=include_patterns,
        exclude_patterns=exclude_patterns,
        only_paths=changed if diff_only and changed else None,
    )

    scanner = SecretScanner(extra_patterns=extra_secret_patterns) if redact else None
    planner = BudgetPlanner(token_budget=budget)
    result = planner.pack(
        entries,
        root=root,
        scanner=scanner,
        changed_paths=changed,
        tree_only=tree_only,
    )
    rendered = format_bundle(result, fmt=fmt)
    return rendered, result
