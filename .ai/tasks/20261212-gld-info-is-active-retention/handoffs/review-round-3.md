# Codex review handoff: 20261212-gld-info-is-active-retention, round 3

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

- `GATE-001` — P1 — `notebooks/NB_CREATE_DDL.ipynb:9640`; `tests/test_gld_srv_poi_contract.py:1357`: G3 dùng `count(DISTINCT poi_id) > 1`, nên bỏ qua NULL và không fail-closed với mapping `OK` dạng NULL-only hoặc `{P1, NULL}`. Fix: từ chối mọi `poi_id IS NULL`, yêu cầu đúng một `poi_id` non-NULL phân biệt cho mỗi source key, và thêm hai ca NULL vào test.
- `GATE-002` — P1 — `notebooks/NB_GLD_SRV_POI_INFO.ipynb:275,333-335`; `notebooks/NB_CREATE_DDL.ipynb:9837-9838`: broadcast/candidate scoping đã loại thiết kế cũ nhưng hiệu năng F16, repeated scans và two-version reads vẫn chưa được chứng minh trong giới hạn cadence/lease. Fix: cung cấp runtime proof theo probe; chỉ materialize/reuse key set hoặc tối ưu version scans nếu metrics vượt ngưỡng.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed (bản sửa sau vòng 2 chưa được review) | G3 dừng trước khi ghi khi một `(source_id, legacy_ingestion_source)` không ứng với đúng một `poi_id` khác NULL. Vòng 2 chỉ ra bản đầu bỏ qua `poi_id` NULL; đã sửa, thêm hai ca NULL vào `test_actkeep_map_fanout_guard`. | |
| GATE-002 | P1 | còn mở, chờ bằng chứng runtime | Broadcast tập `false` nhỏ ở node; hậu kiểm APPLY chỉ so trên tập khoá nhỏ; cell in `elapsed_s`. Thời gian chạy trên F16 chưa đo: runbook đặt ngưỡng node dưới 30 phút, APPLY dưới 90 phút. | |

### Files changed since round 2

- notebooks/NB_CREATE_DDL.ipynb | modified
- tests/test_gld_srv_poi_contract.py | modified
