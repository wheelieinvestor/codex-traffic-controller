from __future__ import annotations

import hashlib
import json
from typing import Any

from .model import Board, Checkout


def stable_payload(board: Board) -> str:
    return json.dumps(board.dict(), indent=2, sort_keys=True) + "\n"


def cleanup_manifest(board: Board) -> dict[str, Any]:
    candidates = [
        {
            "path": item.physical_path,
            "classification": item.classifications,
            "unmet_prerequisites": item.unmet_cleanup_prerequisites,
            "eligible": False,
            "advisory_candidate": "linked" in item.classifications
            and not item.unmet_cleanup_prerequisites,
        }
        for item in board.checkouts
    ]
    body: dict[str, Any] = {
        "schema": "codex-cleanup-plan/v1",
        "execute_supported": False,
        "candidates": candidates,
    }
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def markdown(board: Board) -> str:
    lanes: dict[str, list[Checkout]] = {
        name: []
        for name in (
            "Build",
            "Review",
            "Ready to land",
            "Merged",
            "Local cleanup candidate",
            "Blocked",
        )
    }
    for checkout in board.checkouts:
        if checkout.unmet_cleanup_prerequisites:
            lane = "Blocked"
        elif "upstream-synchronized" in checkout.classifications:
            lane = "Local cleanup candidate"
        elif "clean-unmerged" in checkout.classifications:
            lane = "Ready to land"
        else:
            lane = "Build"
        lanes[lane].append(checkout)
    output = ["# Codex Traffic Board", ""]
    for lane, items in lanes.items():
        output.extend([f"## {lane}", ""])
        if not items:
            output.append("_None._")
        for item in items:
            output.append(f"- `{item.physical_path}` — {', '.join(item.classifications)}")
            for evidence in item.evidence:
                output.append(f"  - Evidence ({evidence.kind}): {evidence.value}")
            for unmet in item.unmet_cleanup_prerequisites:
                output.append(f"  - Unmet prerequisite: {unmet}")
        output.append("")
    return "\n".join(output)


def event(board: Board) -> dict[str, Any]:
    return {
        "schema": "codex-ops-event/v1",
        "event": "scan",
        "kind": "traffic.scan.completed",
        "timestamp": board.generated_at,
        "counts": {
            "checkouts": len(board.checkouts),
            "reviews": len(board.reviews),
            "warnings": len(board.warnings),
        },
    }
