# Codex review handoff: 20261204-3p-orphan-child-cleanup, round 2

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

- `GATE-001` — P1 — `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:189`, `docs/context/03_OPERATOR_GUIDE.md:551`: Quy trình xoá tuần tự 9 bảng Delta và `ctrl_cdc_state` có thể thất bại một phần hoặc reload rỗng nhưng orphan check vẫn trả 0, khiến operator mở trigger và lan truyền dữ liệu thiếu xuống gold/PostgreSQL. Bổ sung capture version/count trước xoá, tiêu chí completeness định lượng, post-check theo từng bảng/key, xử lý partial failure, rollback/forward recovery và chỉ mở trigger sau khi mọi kiểm tra đạt.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Quy trình xoá 9 bảng trong hai tài liệu context nay ghi mốc version và count trước khi xoá, cấm mở trigger khi `slv_3p_poi` = 0, đối chiếu count từng bảng với log `full_reload`, và rollback bằng `RESTORE` từng bảng đã xoá hoặc chèn lại `ctrl_cdc_state` từ version đã ghi. Không `RESTORE` cả bảng ctrl vì partner dùng chung. | |

### Files changed since round 1

- docs/context/03_OPERATOR_GUIDE.md | modified
- docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md | modified
