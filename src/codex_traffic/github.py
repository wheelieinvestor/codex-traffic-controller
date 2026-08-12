from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .privacy import redact, redact_value
from .scanner import run_readonly


def pull_requests(repo: Path) -> list[dict[str, Any]]:
    result = run_readonly(
        [
            "gh",
            "pr",
            "list",
            "--state",
            "open",
            "--json",
            "number,title,headRefName,baseRefName,isDraft,mergeStateStatus,reviewDecision,statusCheckRollup,url",
        ],
        repo,
    )
    if result.returncode != 0:
        return [{"error": redact(result.stderr.strip() or "GitHub query failed", limit=240)}]
    try:
        parsed = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return [{"error": "GitHub returned malformed JSON"}]
    return redact_value(parsed) if isinstance(parsed, list) else []
