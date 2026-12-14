from __future__ import annotations

from pathlib import Path

from tools.check_invariants import (
    check_inv_006_zero_prose_comments,
    collect_invariants,
)
from tools.vsvn.archive import list_entries, search_archive, show_archive_entry

ROOT = Path(__file__).resolve().parents[1]


def test_archive_index_lists_tasks_and_legacy_notebooks() -> None:
    all_tasks = list_entries(ROOT, kind="tasks", include_superseded=True)
    active_tasks = list_entries(ROOT, kind="tasks", include_superseded=False)
    legacy = list_entries(ROOT, kind="legacy")
    assert len(all_tasks) == 95
    assert len(active_tasks) < len(all_tasks)
    assert len(legacy) == 21


def test_archive_search_and_show_work_before_and_after_git_archival() -> None:
    res = search_archive(ROOT, "d13-label-code-contract")
    assert any(hit.get("id") == "20261211-d13-label-code-contract" for hit in res["index_hits"])
    shown = show_archive_entry(ROOT, "20261211-d13-label-code-contract")
    assert "files" in shown and len(shown["files"]) > 0
    dec = show_archive_entry(ROOT, "20261211-d13-label-code-contract", subpath="decision.md")
    assert dec["total_lines"] > 0


def test_inv_006_allows_pointer_only_and_rejects_prose_and_stale_adr(tmp_path: Path) -> None:
    adr_dir = tmp_path / "knowledge" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-0001-active.md").write_text("---\nid: ADR-0001\nstatus: active\n---\n", encoding="utf-8")
    (adr_dir / "ADR-0002-old.md").write_text("---\nid: ADR-0002\nstatus: superseded\n---\n", encoding="utf-8")
    code_dir = tmp_path / "tools"
    code_dir.mkdir()
    (code_dir / "good.py").write_text(
        "# ADR-0001\n# INV-001\nx = 1  # noqa: E501\n",
        encoding="utf-8",
    )
    assert check_inv_006_zero_prose_comments(tmp_path, python_roots=[code_dir]) == []

    (code_dir / "bad_prose.py").write_text("# this explains what x does\nx = 1\n", encoding="utf-8")
    (code_dir / "bad_stale.py").write_text("# ADR-0002\nx = 2\n", encoding="utf-8")
    bad = check_inv_006_zero_prose_comments(tmp_path, python_roots=[code_dir])
    assert any("Prose/changelog comment" in f.message for f in bad)
    assert any("Stale ADR pointer" in f.message for f in bad)


def test_repo_tools_pass_zero_prose_and_hard_invariants() -> None:
    findings = collect_invariants(ROOT)
    hard_fails = [f for f in findings if f.severity == "FAIL"]
    assert hard_fails == [], f"Unexpected invariant failures: {hard_fails}"
