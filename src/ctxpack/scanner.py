"""Repository file discovery, ignore-rule matching, and tree rendering."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_IGNORES: tuple[str, ...] = (
    ".git",
    ".git/**",
    "__pycache__",
    "__pycache__/**",
    "*.pyc",
    "*.pyo",
    ".venv",
    ".venv/**",
    "venv",
    "venv/**",
    "node_modules",
    "node_modules/**",
    "dist",
    "dist/**",
    "build",
    "build/**",
    ".pytest_cache",
    ".pytest_cache/**",
    ".mypy_cache",
    ".mypy_cache/**",
    ".ruff_cache",
    ".ruff_cache/**",
    "*.egg-info",
    "*.egg-info/**",
    ".DS_Store",
    "Thumbs.db",
)

_EXT_TO_LANG: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".kt": "kotlin",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".sh": "bash",
    ".ps1": "powershell",
    ".sql": "sql",
    ".md": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".xml": "xml",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
}


@dataclass(frozen=True)
class FileEntry:
    """Metadata for a single non-binary source file discovered in a repository."""

    rel_path: str
    abs_path: Path
    size_bytes: int
    language: str


def detect_language(path: Path) -> str:
    """Infer a syntax-highlighting language tag from file extension or name."""
    name = path.name.lower()
    if name == "dockerfile":
        return "dockerfile"
    if name == "makefile":
        return "makefile"
    return _EXT_TO_LANG.get(path.suffix.lower(), "text")


def is_binary_file(path: Path, sample_bytes: int = 4096) -> bool:
    """Return True if *path* appears to be binary (contains NUL bytes)."""
    try:
        with path.open("rb") as fh:
            chunk = fh.read(sample_bytes)
        return b"\x00" in chunk
    except OSError:
        return True


def _load_ignore_patterns(root_path: Path) -> list[str]:
    """Load ignore patterns from .gitignore and .ctxignore if present."""
    patterns: list[str] = list(DEFAULT_IGNORES)
    for filename in (".gitignore", ".ctxignore"):
        ignore_file = root_path / filename
        if not ignore_file.is_file():
            continue
        try:
            lines = ignore_file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            patterns.append(line.rstrip("/"))
    return patterns


def _matches_any(rel_posix: str, patterns: list[str]) -> bool:
    """Check whether *rel_posix* matches any glob/gitignore-style pattern."""
    parts = rel_posix.split("/")
    name = parts[-1]
    for pattern in patterns:
        clean = pattern.lstrip("/")
        if fnmatch.fnmatch(rel_posix, clean) or fnmatch.fnmatch(name, clean):
            return True
        # Match directory prefix (e.g. "node_modules" or "dist")
        if any(fnmatch.fnmatch(part, clean) for part in parts[:-1]):
            return True
        if clean.endswith("/**") and rel_posix.startswith(clean[:-3] + "/"):
            return True
    return False


def scan_repository(
    root: str | Path = ".",
    *,
    include_patterns: list[str] | None = None,
    exclude_patterns: list[str] | None = None,
    only_paths: set[str] | None = None,
    max_file_bytes: int = 512_000,
) -> list[FileEntry]:
    """Walk *root* and return sorted :class:`FileEntry` records for text files."""
    root_path = Path(root).resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(f"Repository root does not exist: {root_path}")

    ignores = _load_ignore_patterns(root_path)
    if exclude_patterns:
        ignores.extend(exclude_patterns)

    entries: list[FileEntry] = []
    for dirpath, dirnames, filenames in os.walk(root_path, followlinks=False):
        rel_dir = Path(dirpath).relative_to(root_path).as_posix()
        # Prune ignored directories in-place for speed
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            rel_d = d if rel_dir == "." else f"{rel_dir}/{d}"
            if not _matches_any(rel_d, ignores):
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            rel_file = fname if rel_dir == "." else f"{rel_dir}/{fname}"
            if _matches_any(rel_file, ignores):
                continue
            if only_paths is not None and rel_file not in only_paths:
                continue
            if include_patterns and not _matches_any(rel_file, include_patterns):
                continue

            abs_file = Path(dirpath) / fname
            try:
                size = abs_file.stat().st_size
            except OSError:
                continue
            if size > max_file_bytes or is_binary_file(abs_file):
                continue

            entries.append(
                FileEntry(
                    rel_path=rel_file,
                    abs_path=abs_file,
                    size_bytes=size,
                    language=detect_language(abs_file),
                )
            )

    return entries


def build_tree_text(rel_paths: list[str]) -> str:
    """Render a sorted list of POSIX relative paths as an ASCII directory tree."""
    if not rel_paths:
        return "(empty)"

    tree: dict[str, dict] = {}
    for path in sorted(rel_paths):
        node = tree
        for part in path.split("/"):
            node = node.setdefault(part, {})

    lines: list[str] = ["."]

    def _walk(node: dict[str, dict], prefix: str) -> None:
        items = list(node.items())
        for idx, (name, children) in enumerate(items):
            is_last = idx == len(items) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{name}")
            if children:
                extension = "    " if is_last else "│   "
                _walk(children, prefix + extension)

    _walk(tree, "")
    return "\n".join(lines)
