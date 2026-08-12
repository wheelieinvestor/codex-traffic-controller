from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from .model import ReviewThread
from .privacy import redact


def normalize_task(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value.lower())).strip()


def map_threads(records: list[dict[str, Any]]) -> list[ReviewThread]:
    threads = [
        ReviewThread(
            id=str(item.get("id") or item.get("thread_id") or item.get("threadId") or ""),
            parent_id=item.get("parent_id")
            or item.get("parent_thread_id")
            or item.get("parentThreadId"),
            task=redact(
                str(
                    item.get("task")
                    or item.get("name")
                    or item.get("title")
                    or item.get("first_user_message")
                    or ""
                ),
                limit=160,
            ),
            cwd=redact(str(item["cwd"]), limit=300) if item.get("cwd") else None,
            commit=str(item.get("commit") or item.get("git_sha") or "") or None,
            created_at=str(item.get("created_at") or item.get("createdAt") or "") or None,
        )
        for item in records
    ]
    for index, thread in enumerate(threads):
        task = normalize_task(thread.task)
        for prior in threads[:index]:
            same_context = bool(thread.parent_id and thread.parent_id == prior.parent_id) or bool(
                thread.cwd and thread.cwd == prior.cwd and thread.commit == prior.commit
            )
            if (
                same_context
                and SequenceMatcher(None, task, normalize_task(prior.task)).ratio() >= 0.9
            ):
                thread.duplicate_of = prior.id
                break
    return threads
