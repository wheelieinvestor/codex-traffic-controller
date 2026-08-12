from codex_traffic.model import Board, Checkout
from codex_traffic.privacy import redact, redact_value
from codex_traffic.report import cleanup_manifest, event, markdown
from codex_traffic.reviews import map_threads


def test_duplicate_review_detection() -> None:
    threads = map_threads(
        [
            {"id": "a", "parent_id": "p", "task": "Review the final diff for security"},
            {"id": "b", "parent_id": "p", "task": "Review final diff for security!"},
        ]
    )
    assert threads[1].duplicate_of == "a"


def test_manifest_is_hashed_and_never_executable() -> None:
    board = Board(
        "now",
        [
            Checkout(
                "r",
                "p",
                "p",
                classifications=["dirty/unique"],
                unmet_cleanup_prerequisites=["dirty"],
            )
        ],
    )
    manifest = cleanup_manifest(board)
    assert len(manifest["sha256"]) == 64
    assert manifest["execute_supported"] is False
    assert manifest["candidates"][0]["eligible"] is False
    assert "command" not in str(manifest).lower()
    assert "Blocked" in markdown(board)
    assert event(board)["schema"] == "codex-ops-event/v1"


def test_toctou_manifest_records_state_not_commands() -> None:
    checkout = Checkout("r", "p", "p", unmet_cleanup_prerequisites=[])
    before = cleanup_manifest(Board("first", [checkout]))
    checkout.unmet_cleanup_prerequisites.append("working tree changed after scan")
    after = cleanup_manifest(Board("second", [checkout]))
    assert before["sha256"] != after["sha256"]
    assert after["candidates"][0]["eligible"] is False


def test_review_export_variants_are_mapped_redacted_and_bounded() -> None:
    threads = map_threads(
        [
            {
                "threadId": "child",
                "parentThreadId": "parent",
                "first_user_message": "Review API_KEY=very-secret-value " + "x" * 300,
                "git_sha": "abc123",
            }
        ]
    )
    assert threads[0].id == "child"
    assert threads[0].parent_id == "parent"
    assert "very-secret-value" not in threads[0].task
    assert len(threads[0].task) <= 160


def test_recursive_redaction() -> None:
    result = redact_value({"title": "token=private", "nested": ["gho_abcdefghijk"]})
    assert "private" not in str(result)
    assert "abcdefghijk" not in str(result)
    assert redact("https://user:pass@example.test/repo") == "[REDACTED]"
