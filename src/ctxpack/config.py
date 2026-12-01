"""Project configuration loader for .ctxpack.toml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]


@dataclass(frozen=True)
class ContextConfig:
    """Configuration loaded from ``.ctxpack.toml`` if present."""

    budget: int | None = None
    format: str = "xml"
    redact: bool = True
    fail_on_secrets: bool = False
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    extra_secret_patterns: dict[str, str] = field(default_factory=dict)


def _parse_simple_toml(text: str) -> dict[str, Any]:
    """Minimal fallback parser for flat key=value TOML on Python 3.10."""
    data: dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("["):
            continue
        if "=" not in line:
            continue
        key, val = (part.strip() for part in line.split("=", 1))
        if val in ("true", "false"):
            data[key] = val == "true"
        elif val.isdigit():
            data[key] = int(val)
        elif (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            data[key] = val[1:-1]
    return data


def load_config(root: str | Path = ".") -> ContextConfig:
    """Load ``.ctxpack.toml`` from *root* if it exists, otherwise return defaults."""
    cfg_path = Path(root).resolve() / ".ctxpack.toml"
    if not cfg_path.is_file():
        return ContextConfig()

    raw_bytes = cfg_path.read_bytes()
    if tomllib is not None:
        parsed = tomllib.loads(raw_bytes.decode("utf-8", errors="replace"))
    else:
        parsed = _parse_simple_toml(raw_bytes.decode("utf-8", errors="replace"))

    section = parsed.get("ctxpack", parsed)
    if not isinstance(section, dict):
        return ContextConfig()

    budget = section.get("budget")
    if budget is not None and not isinstance(budget, int):
        budget = None

    fmt = str(section.get("format", "xml")).lower()
    if fmt not in ("xml", "markdown", "json"):
        fmt = "xml"

    include = [str(p) for p in section.get("include", [])] if isinstance(section.get("include"), list) else []
    exclude = [str(p) for p in section.get("exclude", [])] if isinstance(section.get("exclude"), list) else []
    extra = (
        {str(k): str(v) for k, v in section.get("extra_secret_patterns", {}).items()}
        if isinstance(section.get("extra_secret_patterns"), dict)
        else {}
    )

    return ContextConfig(
        budget=budget,
        format=fmt,
        redact=bool(section.get("redact", True)),
        fail_on_secrets=bool(section.get("fail_on_secrets", False)),
        include=include,
        exclude=exclude,
        extra_secret_patterns=extra,
    )
