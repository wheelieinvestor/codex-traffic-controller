# Safety model

Discovery is read-only. `COMMAND_ALLOWLIST` is small and the validator matches complete argument shapes, not merely executable or subcommand names. This matters because otherwise read-capable verbs such as `git stash`, `git branch`, and `git worktree` also expose destructive modes. File status is counted without reading file contents. Errors and unreachable remotes fail closed as blockers.

A cleanup manifest is an advisory snapshot, includes `execute_supported: false`, records all unmet prerequisites, and is SHA-256 hashed. The hash detects changed inputs but is not a cryptographic signature or authorization. Time-of-check/time-of-use drift invalidates eligibility: any future executor must perform a new scan immediately before an explicitly approved operation.

Protected states include canonical roots, `.gstack`, `.codex`, `.worktrees`, tool-managed names, dirty or untracked paths, stashes, missing upstreams, unverified remote commits, active handles, missing volumes, stale registrations, detached heads, and unknown results.

Remote branch backup is not merge proof. A linked checkout whose HEAD matches its reachable upstream remains blocked until base-branch or merged-PR evidence is integrated. If `lsof` is unavailable, process-handle state is unknown and blocks the checkout. The web board accepts numeric loopback bind addresses only.

`eligible` is always false in v1. A linked checkout with no observed blockers may be labeled `advisory_candidate`, but that is not authorization and the manifest contains no command or executor field.
