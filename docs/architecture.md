# Architecture

The scanner resolves physical roots, discovers repositories, reads `git worktree --porcelain`, and collects metadata without opening user file contents. The classifier attaches plain-language evidence and cleanup blockers. Optional adapters query GitHub through read-only `gh pr list` and ingest explicitly exported Codex thread graphs or event JSONL. Reporters produce deterministic JSON, Markdown, dashboard events, and hashed cleanup plans. The local web server renders the already-built board and exposes it at `/api/board`.

No component executes a cleanup plan. A future execution agent must start from `goals/future-cleanup-goal.md`, revalidate every fact, and obtain explicit approval.

