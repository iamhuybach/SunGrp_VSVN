# Author input (`run-author --kind runbook`)

## User words, verbatim

- "Agent không chạy Fabric; tôi chạy mọi probe và notebook."
- "Trước mỗi RUN, ghi version hiện tại của các bảng đích để rollback. Phân tích từng summary trước khi cho RUN"
- "summary PLAN trước và sau tối ưu chạy cùng pin phải cho count giống hệt."
- "Evidence chỉ lưu số đếm, không lưu dữ liệu cá nhân hay danh sách tên/ID POI."
- "Chốt mục tiêu này": RUN `gld_init` <= 6 min, `gld` <= 15 min, Spark session start excluded.

## Runbook to write

Operator runs each step in Fabric DEV (`p_target_ws = sgr_visitvn_dev`) and sends the JSON to Main. Give exact parameters, exact SQL, expected values, a stop rule per step. Steps:

0. Preconditions: node schedules and Copy Job paused until D-13 (through 7.3); deploy the new `NB_SETUP_LEGACY_GOLD_POI`; no other run on the targets.
1. PLAN `gld_init` with the `pins` object of the old `gld_init` PLAN (comparison), then compare with the old summary. STOP, Main reviews.
2. PLAN `gld` with the `pins` object of the old `gld` PLAN (comparison). STOP, Main reviews. Explain `media.soft_delete_n` (226 in the old PLAN, cause not checked): give a read-only, counts-only SQL that splits the rows that would be soft deleted. STOP until the user accepts the cause.
3. Before each RUN: `DESCRIBE HISTORY <target> LIMIT 1` on the six targets of that scope; save the versions.
4. RUN 7.1 `gld_init` with the full `pins` of the PLAN accepted for it. Say which PLAN the RUN pins come from: if old pins are no longer readable or newer source data is wanted, make a new PLAN with empty `p_pin_json` and review it first.
5. RUN 7.2 `gld`, same rule (takes lock `PL_VV_TRANS_SLV_TO_GLD_30M`).
6. 7.3: RUN `gld` again with the same pins; all six stages `NOT_COMMITTED`.
7. Legacy part of step 8 of the D-13 runbook (R-D13-5, R-D13-7 legacy part) and checks for R1/U6/U1: counts only, on both scopes, `LEGACY_INIT` rows.
8. Rollback per table with the saved versions (`RESTORE TABLE ... TO VERSION AS OF`), order, when not to use it (node wrote after RUN), and forward recovery (rerun with the same pins after partial failure).
9. Result files under `evidence/results/` (counts only), then Main writes the note for D-13.

## Facts

- Expected `gld_init`, old pins: `info.new_inactive_n` 3768, `recommended_from_old_n` 8381 (+-2), `lost_row_inactive_n` 0; `media.candidates` 140463, `non_vi_only_n` 817, `blob_conflict_n` 0, `detail_dup_id_n` 0. Other existing keys equal, except `exec_id` and `media.cover_and_gallery_n`; on `gld` also `media.candidates` and `media.soft_delete_n` may change. New keys have no old value.
- `gld`: `old_inactive_n` 3983, so `new_inactive_n` 3983. `blob_conflict_n` and `detail_dup_id_n` on prd are not measured; nonzero means no RUN, ask the user.
- Node-owned rows (`load_origin` NULL) are not changed: they may stay `is_active = true`. Count them, do not treat as a failure (D-13).
- A manual re-enable on a `LEGACY_INIT` row is reset by the next legacy RUN while the old source is still false.
- `timing` has `stage_s`, `merge_s`, `dup_check_s`, `total_s`; `total_s` is the number for D-07. Over target: results still valid, Main decides phase 2 (`architecture.md` 16.7). Watch storage/spill (GATE-004). Compare `stage_s` through `media_preflight` on `gld` with the 90 minute lock lease (GATE-006).
- Backlog for the D-13 note: GATE-011, GATE-012.

## Read

- `.ai/tasks/20261211-legacy-gold-init-reconcile/architecture.md` Main brief "Order and stop points", sections 11-13, 15, 17
- `.ai/tasks/20261211-legacy-gold-init-reconcile/decision.md` D-04 to D-10, `## Xử lý findings`
- `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/results/p10_plan_summary_before.json`, `p09_pre_versions.json`
- `.ai/tasks/20261211-d13-label-code-contract/runtime-runbook.md` lines 180-205, 385-400 and the SQL of R-D13-5, R-D13-7 (Grep)
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cell `lgpmain` (Grep with context; large file)

## Constraints

- Vietnamese prose; SQL, parameters, keys and statuses in English. No secrets, no POI ids or names in saved results.
- Never invent a value: unknown expectations are written as "chưa biết, gửi Main".
