from __future__ import annotations

import re
from typing import Any

PATTERNS = (
    re.compile(r"(?i)(token|password|secret|api[_-]?key)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"(?i)https?://[^\s/@:]+:[^\s/@]+@[^\s]+"),
    re.compile(r"\b(?:sk|ghp|gho|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{8,}\b"),
)


def redact(value: str, *, limit: int | None = None) -> str:
    result = value
    for pattern in PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    if limit is not None and len(result) > limit:
        return result[: limit - 1].rstrip() + "…"
    return result


def redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): redact_value(item) for key, item in value.items()}
    return value
