from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .scanner import run_readonly


def pull_requests(repo: Path) -> list[dict[str, Any]]:
    result = run_readonly([
        "gh", "pr", "list", "--state", "open", "--json",
        "number,title,headRefName,baseRefName,isDraft,mergeStateStatus,reviewDecision,statusCheckRollup,url",
    ], repo)
    if result.returncode != 0:
        return [{"error": result.stderr.strip() or "GitHub query failed"}]
    parsed = json.loads(result.stdout or "[]")
    return parsed if isinstance(parsed, list) else []

