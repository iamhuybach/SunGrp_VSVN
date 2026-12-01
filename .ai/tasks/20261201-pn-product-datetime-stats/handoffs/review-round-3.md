# Codex review handoff: 20261201-pn-product-datetime-stats, round 3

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

## Round 2 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-2 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 2 P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-004 | P1 | `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:170`; `tests/test_pn_product_ts_contract.py:234` | Canary `SELECT *` dùng `toLocalIterator()` vẫn chuyển tuần tự toàn bộ full rows về Python driver, nên partition hoặc bảng lớn có thể gây nghẽn/OOM trên Fabric F16. | Giải mã rows trên executors bằng `mapPartitions`, chỉ trả count giới hạn theo partition rồi aggregate thành một scalar; cập nhật contract test để cấm `toLocalIterator()` và bắt buộc distributed bounded-result action. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-004 | P1 | fixed | Vòng 1: `collect()` cả bảng. Vòng 2 reviewer còn P1: `toLocalIterator()` vẫn stream về driver. Đã sửa sau vòng 2: canary dùng `.rdd.mapPartitions(...).sum()`, giải mã trên executor, driver chỉ nhận một số. Chưa được review xác nhận (đã hết hai vòng review). Bảng lớn nhất 450 dòng. | |

### Files changed since round 2

- notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb | modified
- tests/test_pn_product_ts_contract.py | modified
