# Codex review handoff: 20261211-d13-label-code-contract, round 3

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
| API-001 | P1 | `sql/postgres/gld_srv_serve.pg.sql:40` | Nếu API mới deploy khi Copy Job mới ghi lại một phần dữ liệu, serving có thể trộn label cũ với code mới hoặc thiếu amenity. | Trước khi deploy API, bắt buộc ba cặp gold/apps có `row_count` và ordered `md5` giống hệt; nếu lệch, full reload bảng lệch hoặc khôi phục `_bak_20261211`, rồi kiểm tra lại. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| API-001 | P1 | (mở, chờ evidence runtime) | Review vòng 2 (`EVIDENCE_REQUIRED`): GATE-001..005 resolved, không còn P0/P1 trong code. Còn thiếu bằng chứng runtime: trước deploy API, ba cặp gold/`apps` (info, multi_lang, amenity) trùng `n` và md5 có thứ tự trên khoá + mọi cột mã/nhãn D-13 + `row_hash`. Runbook bước 10.5 R11-D13 đã mở rộng md5 amenity đủ cột; lệch thì full reload hoặc khôi phục `_bak_20261211`. Đóng khi `r05_phase_b.txt` đạt. | |

### Files changed since round 2

- notebooks/NB_CREATE_DDL.ipynb | modified
- notebooks/NB_SETUP_INITIAL_DDL.ipynb | modified
- tests/test_gld_init_legacy_poi_sandbox_contract.py | modified
- tests/test_gld_srv_poi_contract.py | modified
- tests/test_initial_ddl_contract.py | modified
- tests/test_poi_media_amenity_contract.py | modified
- tests/test_srv_poi_serving_contract.py | modified
