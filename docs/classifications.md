# Classifications

- `canonical`: the primary checkout returned by Git.
- `linked`: another registered worktree.
- `detached`: no local branch owns HEAD.
- `tool-managed/protected`: path conventions indicate lifecycle ownership by another tool.
- `dirty/unique`: changed or untracked paths exist; contents are never read.
- `clean-unmerged`: checkout is clean but HEAD is not verified at upstream.
- `merged/remotely-backed`: HEAD exactly matches its resolved upstream.
- `active-process`: an open handle was detected beneath the checkout.
- `missing-volume`: configured root is unavailable.
- `stale-registration`: registered checkout path is unavailable.
- `unknown`: evidence could not support a safer conclusion.

Classifications are observations, never deletion authorization.

