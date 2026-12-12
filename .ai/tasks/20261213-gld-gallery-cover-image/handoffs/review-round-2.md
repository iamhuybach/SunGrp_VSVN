# Codex review handoff: 20261213-gld-gallery-cover-image, round 2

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

- `STATE-001` — P1 — `.ai/tasks/20261213-gld-gallery-cover-image/runtime-runbook.md:75`: rollback can overwrite a shared-key `LEGACY_INIT` cover with silver’s old value while the current verification excludes that takeover key. Fix: block takeover cover drift before writing, or snapshot, restore, and verify every takeover key.
- `SPARK-001` — P1 — `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb:67`: `COVER_SQL` ignores `is_active`, so an inactive image can win while a live image remains without a live cover. Fix: make cover eligibility live-aware, force inactive rows to non-cover, and add live-only checks and an inactive-row regression test.
- `SQL-001` — P1 — `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb:67`: source-key uniqueness and non-nullness are unproven, so duplicate `(media_id, poi_id)` rows can make Delta MERGE fail or reruns become nondeterministic. Fix: prove zero null and duplicate keys for the pinned input, or deterministically remediate them before MERGE.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| STATE-001 | P1 | fixed | Đúng: dòng `LEGACY_INIT` mà silver cũng phát sẽ bị ghi theo silver, và kiểm tra rollback bỏ sót nhóm này. p02 `BEFORE` đếm `takeover_cover_drift_n`, `takeover_content_drift_n`, `takeover_revived_n`; khác 0 thì runbook dừng trước khi ghi. `AFTER`, `ROLLBACK` kiểm riêng nhóm này. | |
| SPARK-001 | P1 | fixed | `slv_poi_media_info` ghi hằng `is_active = true` và `ctx.input` đã bỏ dòng xoá mềm, nên hiện không có dòng inactive. Vẫn sửa để quy tắc không phụ thuộc điều đó: `ELIGIBLE` xét `is_active`, thêm `cover_inactive` và ca test. | |
| SQL-001 | P1 | rejected-false-positive | `quality_gate` của `NB_LIB_TRANSFORM_SLV_GLD` đã chặn `pk_null` và `pk_duplicate` theo `SPEC.pk` trước `ensure_target` và MERGE, ở cả `DRY_RUN` và `RUN`; trùng khoá thì node `FAILED`, không ghi. `slv_poi_media_info` cũng qua cùng kiểm tra khi ghi. Vẫn thêm `null_key_n`, `duplicate_key_group_n` vào p02 theo probe reviewer yêu cầu. | |

### Files changed since round 1

- docs/context/mapping_poi_media_info.md | modified
- notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb | modified
- tests/test_poi_media_amenity_contract.py | modified
