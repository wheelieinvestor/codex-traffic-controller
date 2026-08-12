# Classifications

- `canonical`: the primary checkout returned by Git.
- `linked`: another registered worktree.
- `detached`: no local branch owns HEAD.
- `tool-managed/protected`: path conventions indicate lifecycle ownership by another tool.
- `dirty/unique`: changed or untracked paths exist; contents are never read.
- `clean-unmerged`: checkout is clean but HEAD is not verified at upstream.
- `upstream-synchronized`: HEAD exactly matches its resolved upstream. This does not prove base-branch or PR merge, so a linked checkout remains blocked until separate merge evidence exists.
- `active-process`: an open handle was detected beneath the checkout.
- `missing-volume`: configured root is unavailable.
- `stale-registration`: registered checkout path is unavailable.
- `unknown`: evidence could not support a safer conclusion.

Classifications are observations, never deletion authorization.

Canonical repository roots always carry an unmet prerequisite and cannot become advisory cleanup candidates. A linked checkout can become an advisory candidate only when every inspected prerequisite is satisfied; manifests remain non-executable and never set `eligible` to true.
