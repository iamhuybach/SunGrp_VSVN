# Codex review handoff: 20261204-3p-orphan-child-cleanup, round 4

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

## Round 3 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-3 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 3 P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:219,238-240`; `docs/context/03_OPERATOR_GUIDE.md:558,560` | Rollback verifies only count and `(trg_tbl, entity_key)`, so incorrect watermark/state payload can pass and cause later CDC skips or replays. | Add a bidirectional, NULL-safe full-row comparison with the recorded snapshot, using `EXCEPT ALL` or deterministic hashes over every state column. |
| PIPE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:215,221-234`; `docs/context/03_OPERATOR_GUIDE.md:557-562` | The procedure drains runs without explicitly disabling triggers and excluding concurrent writers, allowing a new run to invalidate snapshot/delete/rollback boundaries. | Disable all four triggers before draining; verify triggers disabled, all runs terminal, and applicable locks free before capture and first write; keep concurrency excluded through validation or rollback. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Vòng 3: rollback `ctrl_cdc_state` đối chiếu cả dòng bằng `EXCEPT ALL` hai chiều trên mọi cột, lọc `src_tbl`, cả hai chiều 0 dòng. Count vẫn phải khớp mốc. Không `RESTORE` bảng ctrl. | |
| PIPE-001 | P1 | fixed | Vòng 3: tắt lịch bốn pipeline trước khi chờ run. Trước mốc và trước `DELETE`, lịch vẫn tắt, run đã kết thúc, `lock_exec_id` của `wm_flow__` và `wm_transform_brz_3rd_crawler_poi_stream` là NULL. Giữ đến khi kiểm tra sau nạp đạt hoặc rollback xong. | |

### Files changed since round 3

- docs/context/03_OPERATOR_GUIDE.md | modified
- docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md | modified
