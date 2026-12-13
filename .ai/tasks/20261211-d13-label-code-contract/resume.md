# Resume

## Status
waiting_evidence. Only open finding: API-001 (P1), closed by R11-D13 in Phase B. Reviews 4/4 used. Deployed: `0e4a7c6` (D-13) + `f4ee481` (D-20/D-22). Runtime steps 0-6 + L1-L4 PASS; legacy part (step 7, R-D13-7 item 3) PASS in task `20261211-legacy-gold-init-reconcile`. Blockers D-25 (is_active) and D-26 (cover) are done on Fabric 2026-12-13: both tasks `ready_to_merge`, committed `340f31c`. D-27 is met.

## Done (2026-12-13)
- R-D13-3..6 (`r03_nodes.json`): pass except 11 partner POIs with a blank sector code (33 rows without label) and 8 node multi_lang rows without an entity (3 `ko`); causes confirmed by p05. Main proposes backlog P2.
- is_active: APPLY v5 (1374 rows), info node v6, forced rerun 0/0/0, p11 `node_old_inactive_still_true_n` 0. Rollback target `ROLLBACK_VERSION = 5`.
- Cover: gallery v24, 20515 node covers changed, legacy rows untouched, rerun 0/0/0; 43 POIs accepted without an imaged cover.
- Schedule proposal recorded in `decision.md` history (D-27): Copy Job paused until Phase B 10.4; three pipeline schedules may be enabled early after STOP S2.

## Next action
1. R-D13-7 item 2 (runbook "Chạy lại để kiểm tra idempotency"): rerun step 5 (`NB_00_ORCHES_SLV_TO_ENR`, `p_force_nodes = "slv_poi_amenity"`) and step 6a/6b (`NB_00_ORCHES_SLV_TO_GLD`, `"gld_srv_poi_info,gld_srv_poi_multi_lang"` on GLD_30M, `"gld_srv_poi_amenity"` on GLD_1H). Run `p_mode = "PLAN"` first: the ENR schedule has been paused since 2026-12-11 while Eventstream kept writing bronze, so dirty edges may make other nodes run and the forced nodes may change for data reasons. Main compares source versions before judging non-zero counts. Save to `r03_nodes.json` `r_d13_7`.
2. Cover task D-07 (code, Main): update `docs/context/mapping_gld_srv_poi_info.md` and the `_cover` comment in `NB_GLD_SRV_POI_INFO` (info cover is no longer always the gallery cover). Needs pytest + `vv.py verify`; deploy is comment-only.
3. STOP S2 (user): approve Fabric results (R-D13-1..8 incl. legacy), backlog P2 for the 11 + 8 anomalies, and step 11 timing (D-16 alternative per D-27 proposal).
4. Then S3 (T3 B-1..B-3, P04), Phase B 10.0-10.6 (R11-D13 closes API-001), step 11 (Copy Job after 10.6), S4.
5. Never run an OLD `NB_GLD_SRV_POI_INFO` or `NB_GLD_SRV_POI_MEDIA_GALLERY`. No `VACUUM` on `gld_srv_poi_info` until D-13 closes.

## Read next
- `runtime-runbook.md` Bước 5, 6, 8, "Chạy lại để kiểm tra idempotency", "Kiểm tra log và watermark" (L1-L2)
- `decision.md` D-16, D-24..D-27 and the 2026-12-13 history lines

## Waiting on
- User: run R-D13-7 item 2 (PLAN first), then STOP S2. T3 inputs for Phase B (no T3 task yet).
