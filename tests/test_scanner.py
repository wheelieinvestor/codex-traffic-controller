import subprocess
from pathlib import Path

import pytest

from codex_traffic.scanner import (
    COMMAND_ALLOWLIST,
    discover_repositories,
    has_open_handles,
    physical,
    run_readonly,
    scan,
)


def git(path: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=path, check=True, capture_output=True)


def repository(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / "README").write_text("one\n")
    git(repo, "add", "README")
    git(repo, "commit", "-m", "initial")
    return repo


def test_dirty_untracked_stash_detached_and_worktree(tmp_path: Path) -> None:
    repo = repository(tmp_path)
    linked = tmp_path / "linked"
    git(repo, "worktree", "add", "--detach", str(linked))
    (linked / "untracked").write_text("do not read")
    board = scan([repo])
    target = next(item for item in board.checkouts if item.physical_path == str(linked.resolve()))
    assert "detached" in target.classifications
    assert "dirty/unique" in target.classifications
    assert "working tree has changed or untracked files" in target.unmet_cleanup_prerequisites


def test_missing_volume_symlink_and_active_handle_fixture(tmp_path: Path) -> None:
    repo = repository(tmp_path)
    link = tmp_path / "alias"
    link.symlink_to(repo)
    repos, warnings = discover_repositories([link, tmp_path / "unavailable"])
    assert repo.resolve() in repos
    assert warnings and warnings[0].startswith("missing-volume")
    assert physical(link) == repo.resolve()
    assert has_open_handles(repo, f"123 process {repo.resolve()}/README")


def test_allowlist_has_no_destructive_commands(tmp_path: Path) -> None:
    serialized = " ".join(word for verbs in COMMAND_ALLOWLIST.values() for word in verbs)
    for forbidden in ("remove", "delete", "clean", "reset", "checkout", "prune", "drop", "kill"):
        assert forbidden not in serialized
    with pytest.raises(ValueError):
        run_readonly(["git", "reset", "--hard"], tmp_path)

