from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Evidence:
    kind: str
    value: str


@dataclass
class Checkout:
    repo: str
    path: str
    physical_path: str
    branch: str | None = None
    head: str | None = None
    upstream: str | None = None
    classifications: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    unmet_cleanup_prerequisites: list[str] = field(default_factory=list)


@dataclass
class ReviewThread:
    id: str
    parent_id: str | None
    task: str
    cwd: str | None = None
    commit: str | None = None
    created_at: str | None = None
    duplicate_of: str | None = None


@dataclass
class Board:
    generated_at: str
    checkouts: list[Checkout]
    reviews: list[ReviewThread] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    schema: str = "codex-traffic-board/v1"

    def dict(self) -> dict[str, Any]:
        return asdict(self)

