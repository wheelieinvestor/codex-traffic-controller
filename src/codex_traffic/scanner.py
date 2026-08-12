from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from .model import Board, Checkout, Evidence

# Auditable executable allowlist. No mutating git/filesystem verbs are present.
COMMAND_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "git": ("status", "worktree", "branch", "rev-parse", "merge-base", "stash", "for-each-ref", "ls-remote"),
    "lsof": (),
    "gh": ("pr", "api"),
}


def run_readonly(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    executable = Path(command[0]).name
    if executable not in COMMAND_ALLOWLIST:
        raise ValueError(f"executable not allowed: {executable}")
    if executable == "git":
        verb = next((part for part in command[1:] if not part.startswith("-")), "")
        if verb not in COMMAND_ALLOWLIST[executable]:
            raise ValueError(f"git verb not allowed: {verb}")
    try:
        return subprocess.run(command, cwd=cwd, text=True, capture_output=True, timeout=15, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(command, 127, "", exc.__class__.__name__)


def _git(repo: Path, *args: str) -> str:
    result = run_readonly(["git", *args], repo)
    return result.stdout.strip() if result.returncode == 0 else ""


def discover_repositories(roots: list[Path]) -> tuple[list[Path], list[str]]:
    repositories: list[Path] = []
    warnings: list[str] = []
    for root in roots:
        if not root.exists():
            warnings.append(f"missing-volume: {root}")
            continue
        candidates = [root] if (root / ".git").exists() else []
        try:
            candidates += [path.parent for path in root.glob("*/.git")]
        except OSError as exc:
            warnings.append(f"unreadable-root: {root}: {exc.__class__.__name__}")
        repositories.extend(candidates)
    unique = {str(path.resolve()): path.resolve() for path in repositories}
    return list(unique.values()), warnings


def worktree_paths(repo: Path) -> list[tuple[Path, str | None, str | None]]:
    raw = _git(repo, "worktree", "list", "--porcelain")
    found: list[tuple[Path, str | None, str | None]] = []
    path: Path | None = None
    head: str | None = None
    branch: str | None = None
    for line in raw.splitlines() + [""]:
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree "))
        elif line.startswith("HEAD "):
            head = line.removeprefix("HEAD ")
        elif line.startswith("branch "):
            branch = line.removeprefix("branch refs/heads/")
        elif not line and path:
            found.append((path, head, branch))
            path, head, branch = None, None, None
    return found


def classify(repo: Path, path: Path, head: str | None, branch: str | None) -> Checkout:
    checkout = Checkout(str(repo), str(path), str(path.resolve()), branch, head)
    cls, evidence, blockers = checkout.classifications, checkout.evidence, checkout.unmet_cleanup_prerequisites
    cls.append("canonical" if path.resolve() == repo.resolve() else "linked")
    if branch is None:
        cls.append("detached")
        evidence.append(Evidence("git", "worktree has detached HEAD"))
    if ".gstack" in path.parts or path.name.startswith("codex-"):
        cls.append("tool-managed/protected")
        blockers.append("tool-managed checkout requires tool-specific review")
    status = _git(path, "status", "--porcelain=v1", "--untracked-files=normal")
    if status:
        cls.append("dirty/unique")
        counts = len(status.splitlines())
        evidence.append(Evidence("git-status", f"{counts} changed or untracked path(s); contents not read"))
        blockers.append("working tree has changed or untracked files")
    stash = _git(path, "stash", "list")
    if stash:
        evidence.append(Evidence("stash", f"{len(stash.splitlines())} local stash(es)"))
        blockers.append("local stash exists")
    upstream = _git(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    checkout.upstream = upstream or None
    if not upstream:
        blockers.append("no verified upstream")
    elif head:
        remote_head = _git(path, "rev-parse", upstream)
        remote, _, remote_branch = upstream.partition("/")
        reachable = _git(path, "ls-remote", "--exit-code", remote, f"refs/heads/{remote_branch}")
        reachable_head = reachable.split()[0] if reachable else ""
        if remote_head == head and reachable_head == head:
            cls.append("merged/remotely-backed")
            evidence.append(Evidence("upstream", f"HEAD matches reachable {upstream}"))
        else:
            cls.append("clean-unmerged")
            blockers.append("HEAD is not verified at a reachable upstream")
    if not path.exists():
        cls.append("stale-registration")
        blockers.append("registered path is unavailable")
    elif has_open_handles(path):
        cls.append("active-process")
        blockers.append("open process handle detected beneath checkout")
    if not cls:
        cls.append("unknown")
    return checkout


def scan(roots: list[Path]) -> Board:
    repos, warnings = discover_repositories(roots)
    checkouts: list[Checkout] = []
    for repo in repos:
        entries = worktree_paths(repo)
        if not entries:
            warnings.append(f"unknown: could not inventory {repo}")
        for path, head, branch in entries:
            checkouts.append(classify(repo, path, head, branch))
    return Board(datetime.now(UTC).isoformat(), checkouts, warnings=warnings)


def has_open_handles(path: Path, process_text: str | None = None) -> bool:
    if process_text is not None:
        return str(path.resolve()) in process_text
    result = run_readonly(["lsof", "+D", str(path)], path.parent)
    return result.returncode == 0 and bool(result.stdout.strip())


def physical(path: Path) -> Path:
    return Path(os.path.realpath(path))
