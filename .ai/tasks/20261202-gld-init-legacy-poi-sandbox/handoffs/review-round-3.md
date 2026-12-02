# Codex review handoff: 20261202-gld-init-legacy-poi-sandbox, round 3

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
| SPARK-001 | P1 | `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb:413-440`; `tests/test_gld_init_legacy_poi_sandbox_contract.py:168-190` | Predicate null-safe đã loại `updated_at` và bảo vệ đủ năm serving tables, nhưng test chỉ kiểm tra cấu trúc SQL nên chưa chứng minh no-op `MERGE` trên Fabric không tạo Delta version mới. | Chạy probe DEV với cùng pins hai lần; nếu version vẫn tăng thì short-circuit trước `spark.sql(MERGE)` khi không có insert/change candidate. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SPARK-001 | P1 | fixed | RUN thứ hai `gil-d0898fd9217d451398f62f477ed96219`: sáu slot `inserted=0`, `v_pre=1`, `v_post=1`, `commit=NOT_COMMITTED`. Probe sau đó giống `spark001_after_first_run.json` từng `version`, `n`, `checksum`. | |

### Files changed since round 2

none: no scoped file changed since round 2
