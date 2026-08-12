# Codex Traffic Controller

A strictly read-only traffic board for Git repositories, linked worktrees, GitHub pull requests, and exported Codex parent/child review graphs. It explains why a checkout is active, blocked, remotely backed, or merely a possible cleanup candidate. Version 1 cannot delete anything.

## Quick start

Python 3.12+ is required.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/codex-traffic --root /absolute/development/root scan
.venv/bin/codex-traffic --root /absolute/development/root export --format json --output board.json
.venv/bin/codex-traffic --root /absolute/development/root serve
```

The local interface binds to `127.0.0.1:8765` by default. Its `/api/board` endpoint exposes deterministic JSON for a personal dashboard.

## Commands

- `scan`: render the whole traffic board.
- `repo PATH`: inspect one repository plus read-only GitHub PR/check/review state.
- `reviews THREADS.json`: map exported Codex parent/child threads and flag near-duplicate reviews.
- `worktrees`: focus on checkout classifications.
- `plan-cleanup`: write a SHA-256-hashed, non-executable manifest with every unmet prerequisite. Version 1 always emits `eligible: false`; `advisory_candidate` is informational only.
- `export`: emit deterministic JSON, Markdown, or a `codex-ops-event/v1` event.
- `serve`: host the compact read-only board locally.

Use `--event-input events.jsonl` to ingest existing `codex-ops-event/v1` context; invalid or incompatible entries become warnings and never trigger actions.

## Safety guarantee

The executable allowlist contains only read operations. There is no cleanup executor and no command path for worktree removal, stash dropping, branch reset, PR closure, process termination, or thread archival. The controller protects dirty/untracked state, stashes, unique or unverified commits, missing upstreams, tool-managed roots, unavailable volumes, and ambiguous state.

See [the safety model](docs/safety-model.md), [architecture](docs/architecture.md), and [classification reference](docs/classifications.md).

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/ruff check .
.venv/bin/mypy src
.venv/bin/pytest
.venv/bin/python -m build
```
