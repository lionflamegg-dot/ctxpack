"""Git integration helpers for identifying changed or staged repository files."""

from __future__ import annotations

import subprocess
from pathlib import Path


def get_changed_files(root: str | Path = ".") -> set[str]:
    """Return POSIX relative paths of modified, staged, or untracked files.

    Falls back to an empty set if *root* is not a git repository or ``git`` is
    unavailable.
    """
    root_path = Path(root).resolve()
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain", "-uall"],
            cwd=root_path,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()

    if proc.returncode != 0:
        return set()

    changed: set[str] = set()
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        raw_path = line[3:].strip()
        # Handle rename entries like "old.py -> new.py"
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1].strip()
        raw_path = raw_path.strip('"').replace("\\", "/")
        if raw_path:
            changed.add(raw_path)
    return changed
