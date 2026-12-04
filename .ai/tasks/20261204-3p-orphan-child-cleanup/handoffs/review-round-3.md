# Codex review handoff: 20261204-3p-orphan-child-cleanup, round 3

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
| GATE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:219,224,228`; `docs/context/03_OPERATOR_GUIDE.md:560-563` | Finding cũ phải mở lại vì tài liệu không ghi Delta version của `ctrl_cdc_state`, và rollback chèn snapshot cũ mà không loại bỏ state mới do lần `full_reload` lỗi tạo ra. | Ghi version cùng key/count của state theo `src_tbl`; rollback bằng cách xoá đúng scope, kiểm tra bằng 0, chèn snapshot `AS OF` version đã ghi và đối chiếu chính xác nội dung/count; không `RESTORE` bảng dùng chung. |
| SQL-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:201-208` | `LEFT ANTI JOIN` giữ dòng có `poi_id IS NULL`, nhưng `COUNT(DISTINCT c.poi_id)` bỏ qua NULL nên orphan check có thể trả 0 giả. | Dùng `COUNT(*)` trên kết quả anti join hoặc kiểm tra NULL riêng và yêu cầu cả hai count bằng 0. |
| PIPE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:211`; `docs/context/03_OPERATOR_GUIDE.md:558` | Điều kiện chỉ kiểm tra không còn run `RUNNING`, nên run queued/pending/submitted có thể bắt đầu trong lúc xoá và làm sai snapshot/rollback boundary. | Yêu cầu mọi run liên quan ở trạng thái terminal, huỷ hoặc chờ run chưa terminal và kiểm tra lại quiescence ngay trước mutation đầu tiên. |

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Vòng 2 mở lại: mốc `ctrl_cdc_state` nay gồm version Delta, count và tập (`trg_tbl`, `entity_key`) theo `src_tbl`. Rollback xoá đúng `src_tbl` về 0 (kể cả dòng `full_reload` lỗi), chèn snapshot `VERSION AS OF`, rồi đối chiếu count và anti-join hai chiều. Không `RESTORE` bảng ctrl. | |
| SQL-001 | P1 | fixed | Câu mồ côi đổi từ `COUNT(DISTINCT poi_id)` sang `orphan_rows = COUNT(*)` và `null_poi_id`. Cả hai phải bằng 0. `COUNT(DISTINCT)` bỏ qua `poi_id` NULL nên có thể ra 0 giả. | |
| PIPE-001 | P1 | fixed | Trước khi xoá, mọi run FL_00, ENR_15M, GLD_30M, GLD_1H phải đã kết thúc, gồm queued, pending và submitted. Kiểm tra lại ngay trước `DELETE` đầu tiên. | |

### Files changed since round 2

- docs/context/03_OPERATOR_GUIDE.md | modified
- docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md | modified
