from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from .model import Board, Checkout, Evidence

# Auditable executable allowlist. No mutating git/filesystem verbs are present.
COMMAND_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "git": ("status", "worktree list", "rev-parse", "stash list", "ls-remote"),
    "lsof": ("+D",),
    "gh": ("pr list",),
}


def _valid_command(command: list[str]) -> bool:
    if not command:
        return False
    executable = Path(command[0]).name
    args = command[1:]
    if executable == "git":
        if args == ["status", "--porcelain=v1", "--untracked-files=normal"]:
            return True
        if args in (["worktree", "list", "--porcelain"], ["stash", "list"]):
            return True
        if args[:1] == ["rev-parse"]:
            return tuple(args[1:]) == ("--abbrev-ref", "--symbolic-full-name", "@{upstream}") or (
                len(args) == 2 and not args[1].startswith("-") and ".." not in args[1]
            )
        if args[:2] == ["ls-remote", "--exit-code"] and len(args) == 4:
            return not args[2].startswith("-") and args[3].startswith("refs/heads/")
        return False
    if executable == "lsof":
        return len(args) == 2 and args[0] == "+D" and bool(args[1])
    if executable == "gh":
        return (
            args[:3] == ["pr", "list", "--state"]
            and args[3:5] == ["open", "--json"]
            and len(args) == 6
        )
    return False


def run_readonly(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    if not _valid_command(command):
        raise ValueError("command shape is not on the read-only allowlist")
    try:
        return subprocess.run(
            command, cwd=cwd, text=True, capture_output=True, timeout=15, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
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
            for directory, names, files in os.walk(root, followlinks=False):
                current = Path(directory)
                relative_depth = len(current.relative_to(root).parts)
                has_git_marker = ".git" in names or ".git" in files
                names[:] = [
                    name
                    for name in names
                    if name not in {".git", ".venv", "node_modules", "dist", "build"}
                    and relative_depth < 4
                ]
                if has_git_marker:
                    candidates.append(current)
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
    cls, evidence, blockers = (
        checkout.classifications,
        checkout.evidence,
        checkout.unmet_cleanup_prerequisites,
    )
    is_canonical = path.resolve() == repo.resolve()
    cls.append("canonical" if is_canonical else "linked")
    if is_canonical:
        blockers.append("canonical checkout is a protected repository root")
    if branch is None:
        cls.append("detached")
        evidence.append(Evidence("git", "worktree has detached HEAD"))
    if any(
        part in {".gstack", ".codex", ".worktrees"} for part in path.parts
    ) or path.name.startswith("codex-"):
        cls.append("tool-managed/protected")
        blockers.append("tool-managed checkout requires tool-specific review")
    status_result = run_readonly(
        ["git", "status", "--porcelain=v1", "--untracked-files=normal"], path
    )
    status = status_result.stdout.strip()
    if status_result.returncode != 0:
        cls.append("unknown")
        blockers.append("git status could not be verified")
    if status:
        cls.append("dirty/unique")
        counts = len(status.splitlines())
        evidence.append(
            Evidence("git-status", f"{counts} changed or untracked path(s); contents not read")
        )
        blockers.append("working tree has changed or untracked files")
    stash_result = run_readonly(["git", "stash", "list"], path)
    stash = stash_result.stdout.strip()
    if stash_result.returncode != 0:
        cls.append("unknown")
        blockers.append("stash state could not be verified")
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
            cls.append("upstream-synchronized")
            evidence.append(Evidence("upstream", f"HEAD matches reachable {upstream}"))
            if not is_canonical:
                blockers.append("base-branch merge status is not verified")
        else:
            cls.append("clean-unmerged")
            blockers.append("HEAD is not verified at a reachable upstream")
    if not path.exists():
        cls.append("stale-registration")
        blockers.append("registered path is unavailable")
    else:
        handle_state = open_handle_state(path)
        if handle_state is None:
            cls.append("unknown")
            blockers.append("open process handles could not be verified")
        elif handle_state:
            cls.append("active-process")
            blockers.append("open process handle detected beneath checkout")
    if not cls:
        cls.append("unknown")
    return checkout


def scan(roots: list[Path]) -> Board:
    repos, warnings = discover_repositories(roots)
    checkouts: list[Checkout] = []
    seen_paths: set[str] = set()
    for repo in repos:
        entries = worktree_paths(repo)
        if not entries:
            warnings.append(f"unknown: could not inventory {repo}")
        for path, head, branch in entries:
            physical_path = str(path.resolve())
            if physical_path not in seen_paths:
                checkouts.append(classify(repo, path, head, branch))
                seen_paths.add(physical_path)
    return Board(datetime.now(UTC).isoformat(), checkouts, warnings=warnings)


def has_open_handles(path: Path, process_text: str | None = None) -> bool:
    if process_text is not None:
        return str(path.resolve()) in process_text
    return open_handle_state(path) is True


def open_handle_state(path: Path) -> bool | None:
    result = run_readonly(["lsof", "+D", str(path)], path.parent)
    if result.returncode == 127:
        return None
    return result.returncode == 0 and bool(result.stdout.strip())


def physical(path: Path) -> Path:
    return Path(os.path.realpath(path))
