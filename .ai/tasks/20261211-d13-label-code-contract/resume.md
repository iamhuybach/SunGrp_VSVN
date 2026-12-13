# Resume

## Status
waiting_evidence. Only open finding: API-001 (P1), closed by R11-D13 in Phase B. Reviews 4/4 used. Deployed: `0e4a7c6` (D-13) + `f4ee481` (D-20/D-22). Runtime steps 0-6 + L1-L4 PASS. D-24: step 7 and the legacy part of step 8 moved to a new task (legacy reconcile, handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`); D-13 no longer edits `NB_SETUP_LEGACY_GOLD_POI` or its two tests.

## Done this session
- S1, step 3 (`d13py` + rerun SKIP, R-D13-1/2), step 4/4b (installers, D-20/D-22), step 5 (silver), step 6 (gold), L1-L4: all PASS, evidence in `evidence/results/`.
- PLAN 7.1 `gld_init` clean (`r04_legacy_d13.json` `7.1_plan`); RUN 7.1 not run (moved, D-24).

## Next action
1. R-D13-3..6 run 2026-12-13 (`r03_nodes.json`): pass except 11 node POIs with a blank sector code (33 rows without label) and 3 `ko` rows without label; causes confirmed by p05, see `decision.md` history. Main proposes backlog P2; user decides at STOP S2.
2. D-25 DONE on Fabric 2026-12-13 (task `20261212-gld-info-is-active-retention`, `ready_to_merge`, user approved closing): APPLY v5 (1374 rows), node v6, rerun 0/0/0, p11 still_true 0. Next here: R-D13-7 item 2 (rerun steps 5 and 6 with the same `p_force_nodes`, expect 0 inserted/updated for the four nodes). Never run the OLD `NB_GLD_SRV_POI_INFO`; no VACUUM on `gld_srv_poi_info` until D-13 closes.
3. D-26 (cover): scope is only `gld_srv_poi_media_gallery`; info is unchanged; API compact and feature fall back to the gallery (T3, test `cover_blob_url`, not `cover_id`). DONE on Fabric 2026-12-13: task `20261213-gld-gallery-cover-image` is `ready_to_merge` (gallery version 24, 20515 node covers changed, legacy rows untouched, rerun 0/0/0; 43 POIs accepted without an imaged cover). Left for D-13 (cover task D-07): fix `docs/context/mapping_gld_srv_poi_info.md` and the `_cover` comment in `NB_GLD_SRV_POI_INFO` (info cover is no longer always the gallery cover); do it after the is_active runtime, since that task owns the notebook now. T3: test `cover_blob_url`, and skip blank-blob covers in the fallback query.
4. D-27 met 2026-12-13. Main proposal recorded in `decision.md` history: Copy Job stays paused until Phase B 10.4; pipeline schedules may be enabled early after STOP S2 (D-16 alternative) once R-D13-7 item 2 passes and params are back to defaults. User decides at S2. Also do the cover task D-07 doc items now (mapping + `_cover` comment).
5. STOP S2 (legacy part PASS 2026-12-13; needs 1-3). Then S3 (T3 B-1..B-3, P04), Phase B (R11-D13 closes API-001), step 11 schedules, S4.

## Read next
- `runtime-runbook.md` Bước 8, Kiểm tra kết quả R-D13-3..6, Chạy lại để kiểm tra idempotency
- `decision.md` D-24..D-27

## Waiting on
- User: commit and deploy of the is_active task, T3 inputs for Phase B (no T3 task yet).
