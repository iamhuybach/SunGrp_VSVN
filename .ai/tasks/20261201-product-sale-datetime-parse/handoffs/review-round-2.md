# Codex review handoff: 20261201-product-sale-datetime-parse, round 2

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

- `SPARK-001` — P1 — `notebooks/NB_CREATE_DDL.ipynb:7980`: `spark.conf.get(META_KEY, None)` can raise `SQL_CONF_NOT_FOUND` when the optional config is unset, after the registry update but before the first table rewrite. Fix: read it with an explicit sentinel or `try/except`, restore/unset it correctly, and test the unset-config path.
- `SPARK-002` — P1 — `notebooks/NB_CREATE_DDL.ipynb:7993`: unbounded `DESCRIBE HISTORY ... .collect()` loads the complete Delta history after every rewrite, risking driver pressure and substantial delay on shared F16 capacity. Fix: validate the current head/version gap and collect only the bounded post-`v0` history range.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SPARK-001 | P1 | fixed | `spark.conf.get(META_KEY, None)` đổi thành `_previous_meta()`: config chưa đặt trả None, lỗi khác ném tiếp. `finally` vẫn `unset` khi giá trị cũ là None. | |
| SPARK-002 | P1 | fixed | Sau khi ghi chỉ `DESCRIBE HISTORY ... LIMIT {gap}`, với `gap = head - v0` và `1 <= gap <= 20`. Không `collect()` cả lịch sử. | |

### Files changed since round 1

- notebooks/NB_CREATE_DDL.ipynb | modified
- tests/test_l1_ts_contract.py | modified
