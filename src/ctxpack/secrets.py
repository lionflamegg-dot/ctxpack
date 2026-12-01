"""Secret and credential detection and redaction for safe LLM context sharing."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SecretFinding:
    """Represents a single secret match found in a file."""

    rule_name: str
    line_number: int
    masked_preview: str


@dataclass(frozen=True)
class _SecretRule:
    name: str
    pattern: re.Pattern[str]


_DEFAULT_RULES: tuple[_SecretRule, ...] = (
    _SecretRule(
        "anthropic_api_key",
        re.compile(r"\bsk-ant-(?:api\d{2}-)?[A-Za-z0-9_-]{20,}\b"),
    ),
    _SecretRule(
        "openai_api_key",
        re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b"),
    ),
    _SecretRule(
        "github_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    ),
    _SecretRule(
        "github_fine_grained_pat",
        re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    ),
    _SecretRule(
        "aws_access_key_id",
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ),
    _SecretRule(
        "slack_token",
        re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"),
    ),
    _SecretRule(
        "private_key_block",
        re.compile(
            r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"
            r"[\s\S]*?"
            r"-----END (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"
        ),
    ),
    _SecretRule(
        "bearer_token",
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*\b"),
    ),
    _SecretRule(
        "generic_env_secret",
        re.compile(
            r"(?im)^([A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|AUTH_KEY)[A-Z0-9_]*)"
            r"(\s*=\s*)([^\s#\"']{8,}|\"[^\"]{8,}\"|'[^']{8,}')"
        ),
    ),
)


_PLACEHOLDER_VALUES = frozenset(
    {
        "changeme",
        "replace_me",
        "replaceme",
        "placeholder",
        "example",
        "dummy",
        "your_token_here",
        "your_api_key_here",
        "xxxxxxxx",
        "12345678",
    }
)


def _shannon_entropy(value: str) -> float:
    """Compute Shannon entropy in bits per character."""
    if not value:
        return 0.0
    length = len(value)
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def _mask_value(raw: str) -> str:
    """Return a short masked preview safe for diagnostic logs."""
    if len(raw) <= 8:
        return "***"
    return f"{raw[:4]}...{raw[-4:]}"


class SecretScanner:
    """Scans text for known credential patterns and redacts them in place."""

    def __init__(
        self,
        rules: tuple[_SecretRule, ...] = _DEFAULT_RULES,
        extra_patterns: dict[str, str] | None = None,
    ) -> None:
        compiled_extra = tuple(
            _SecretRule(name, re.compile(pattern))
            for name, pattern in (extra_patterns or {}).items()
        )
        self._rules = rules + compiled_extra

    def scan_and_redact(self, text: str) -> tuple[str, list[SecretFinding]]:
        """Scan *text* for secrets and return ``(redacted_text, findings)``."""
        findings: list[SecretFinding] = []
        redacted = text

        for rule in self._rules:
            if rule.name == "generic_env_secret":
                redacted = self._redact_env_assignments(redacted, rule, findings)
            else:
                redacted = self._redact_pattern(redacted, rule, findings)

        return redacted, findings

    def _redact_pattern(
        self,
        text: str,
        rule: _SecretRule,
        findings: list[SecretFinding],
    ) -> str:
        def _replace(match: re.Match[str]) -> str:
            token = match.group(0)
            line_no = text[: match.start()].count("\n") + 1
            findings.append(
                SecretFinding(
                    rule_name=rule.name,
                    line_number=line_no,
                    masked_preview=_mask_value(token),
                )
            )
            return f"[REDACTED:{rule.name}]"

        return rule.pattern.sub(_replace, text)

    def _redact_env_assignments(
        self,
        text: str,
        rule: _SecretRule,
        findings: list[SecretFinding],
    ) -> str:
        def _replace(match: re.Match[str]) -> str:
            key, sep, val = match.group(1), match.group(2), match.group(3)
            stripped = val.strip("\"'")
            # Avoid redacting obvious placeholders like "changeme" or "your_token_here"
            if stripped.lower() in _PLACEHOLDER_VALUES or (
                _shannon_entropy(stripped) < 3.0 and len(stripped) < 16
            ):
                return match.group(0)
            line_no = text[: match.start()].count("\n") + 1
            findings.append(
                SecretFinding(
                    rule_name=rule.name,
                    line_number=line_no,
                    masked_preview=f"{key}={_mask_value(stripped)}",
                )
            )
            return f"{key}{sep}[REDACTED:{rule.name}]"

        return rule.pattern.sub(_replace, text)


def redact_secrets(text: str) -> tuple[str, list[SecretFinding]]:
    """Convenience wrapper around :class:`SecretScanner`."""
    return SecretScanner().scan_and_redact(text)
