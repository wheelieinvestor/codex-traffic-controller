# Safety model

Discovery is read-only. `COMMAND_ALLOWLIST` is small, inspectable, and tested against destructive verbs. File status is counted without reading file contents. Errors and unreachable remotes fail closed as blockers.

A cleanup manifest is an advisory snapshot, includes `execute_supported: false`, records all unmet prerequisites, and is SHA-256 hashed. The hash detects changed inputs but is not a cryptographic signature or authorization. Time-of-check/time-of-use drift invalidates eligibility: any future executor must perform a new scan immediately before an explicitly approved operation.

Protected states include `.gstack`, tool-managed names, dirty or untracked paths, stashes, missing upstreams, unverified remote commits, active handles, missing volumes, stale registrations, detached heads, and unknown results.

