from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from .model import ReviewThread


def normalize_task(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value.lower())).strip()


def map_threads(records: list[dict[str, Any]]) -> list[ReviewThread]:
    threads = [ReviewThread(
        id=str(item["id"]), parent_id=item.get("parent_id"), task=str(item.get("task", "")),
        cwd=item.get("cwd"), commit=item.get("commit"), created_at=item.get("created_at"),
    ) for item in records]
    for index, thread in enumerate(threads):
        task = normalize_task(thread.task)
        for prior in threads[:index]:
            same_context = bool(thread.parent_id and thread.parent_id == prior.parent_id) or bool(
                thread.cwd and thread.cwd == prior.cwd and thread.commit == prior.commit
            )
            if same_context and SequenceMatcher(None, task, normalize_task(prior.task)).ratio() >= 0.9:
                thread.duplicate_of = prior.id
                break
    return threads

