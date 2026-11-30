# Codex review handoff: 20261130-enr-ml-poi-name-review-summary, round 2

You are the VSVN Review Coordinator. Use the project agents in `.codex/agents/`.

Confirm the active model is `gpt-5.6-sol` with `medium` reasoning. Stop and report a model mismatch instead of silently substituting.

Read `architecture.md` when it exists, the open items in `decision.md`, and the implementation diff. Do not read the rest of the repository, past reviews, or evidence files unless one finding depends on a named path.

For round 1, invoke every reviewer named in `review_plan.required_reviewers` independently. Spawn each project custom agent without a full-history fork and without another specialist's findings. For round 2, use the generated round-1 carry-over at the end of this prompt: pass each specialist only the round-1 P0/P1 findings it owns, their dispositions, and the diff of the files listed as changed since round 1 (`git diff -- <path>`, or the file itself when untracked). Invoke `risk-gate` after the specialist results when task state requires it. Risk-gate reads those findings and the diff, not the whole repository.

Specialists are read-only. Do not edit repository files.

Return one short consolidated Markdown report:

1. Model and reviewer manifest.
2. Gate verdict: `PASS`, `FIX_REQUIRED`, `EVIDENCE_REQUIRED`, or `USER_DECISION`.
3. Deduplicated P0/P1 findings: ID, severity, `file:line`, one-sentence failure, one-sentence fix.
4. P2/P3 as a count.
5. One probe line when evidence is missing.

Do not promote style issues to P0/P1. Do not write a repository tour.

## Round 1 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-1 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 1 P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| SQL-001 | P1 | `notebooks/NB_CREATE_DDL.ipynb:7475` | `_no_tuple` chỉ kiểm tra `_src_version`, nên row thiếu `_event_processed_at` hoặc `_event_id` vẫn có thể được backfill bằng null-safe match, trái invariant “Null-tuple rows are never backfilled”. | Định nghĩa `_no_tuple` là OR của `isNull()` trên cả `_src_version`, `_event_processed_at`, `_event_id`, đồng thời giữ guard trước mọi write. |
| SQL-002 | P1 | `notebooks/NB_CREATE_DDL.ipynb:7490` | `countDistinct("poi_id", "lang")` bỏ qua row có `lang IS NULL`, khiến uniqueness guard dừng nhầm trên grain nullable `(poi_id, lang)`. | Dùng `countDistinct(struct("poi_id", "lang"))` hoặc đếm `select("poi_id", "lang").distinct()`; nếu giữ code hiện tại thì phải chứng minh `lang` không null. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SQL-001 | P1 | fixed | `_no_tuple` là null trên `_src_version`, `_event_processed_at` hoặc `_event_id`. Guard trước khi ghi giữ nguyên. | |
| SQL-002 | P1 | fixed | `key_n` dùng `countDistinct(struct(poi_id, lang))` để đếm cả `lang` null. | |

### Files changed since round 1

- notebooks/NB_CREATE_DDL.ipynb | modified
- tests/test_enr_poi_contract.py | modified
