import subprocess
from pathlib import Path

import pytest

from codex_traffic.scanner import (
    COMMAND_ALLOWLIST,
    discover_repositories,
    has_open_handles,
    open_handle_state,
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


@pytest.mark.parametrize(
    "command",
    [
        ["git", "branch", "-D", "feature"],
        ["git", "stash", "clear"],
        ["git", "worktree", "remove", "linked"],
        ["gh", "repo", "delete", "owner/repo"],
        ["lsof", "-t", "/tmp"],
    ],
)
def test_complete_command_shapes_reject_destructive_or_unbounded_modes(
    tmp_path: Path, command: list[str]
) -> None:
    with pytest.raises(ValueError):
        run_readonly(command, tmp_path)


def test_canonical_root_is_always_protected(tmp_path: Path) -> None:
    repo = repository(tmp_path)
    board = scan([repo])
    canonical = next(item for item in board.checkouts if "canonical" in item.classifications)
    assert (
        "canonical checkout is a protected repository root" in canonical.unmet_cleanup_prerequisites
    )


def test_nested_repo_discovery_is_bounded_and_deduplicated(tmp_path: Path) -> None:
    nested = tmp_path / "group" / "project"
    nested.parent.mkdir()
    nested.mkdir()
    git(nested, "init", "-b", "main")
    git(nested, "config", "user.email", "test@example.com")
    git(nested, "config", "user.name", "Test")
    (nested / "README").write_text("one\n")
    git(nested, "add", "README")
    git(nested, "commit", "-m", "initial")
    repos, _ = discover_repositories([tmp_path])
    assert nested.resolve() in repos
    board = scan([tmp_path])
    assert len({item.physical_path for item in board.checkouts}) == len(board.checkouts)


def test_missing_lsof_is_unknown_not_clean(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "codex_traffic.scanner.run_readonly",
        lambda command, cwd: subprocess.CompletedProcess(command, 127, "", "missing"),
    )
    assert open_handle_state(tmp_path) is None
