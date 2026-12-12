# Resume

## Status
waiting_evidence. Only open finding: API-001 (P1), closed by R11-D13 in Phase B. Reviews 4/4 used. Deployed: `0e4a7c6` (D-13) + `f4ee481` (D-20/D-22). Runtime steps 0-6 + L1-L4 PASS. D-24: step 7 and the legacy part of step 8 moved to a new task (legacy reconcile, handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`); D-13 no longer edits `NB_SETUP_LEGACY_GOLD_POI` or its two tests.

## Done this session
- S1, step 3 (`d13py` + rerun SKIP, R-D13-1/2), step 4/4b (installers, D-20/D-22), step 5 (silver), step 6 (gold), L1-L4: all PASS, evidence in `evidence/results/`.
- PLAN 7.1 `gld_init` clean (`r04_legacy_d13.json` `7.1_plan`); RUN 7.1 not run (moved, D-24).

## Next action
1. R-D13-3..6 run 2026-12-13 (`r03_nodes.json`): pass except 11 node POIs with a blank sector code (33 rows without label) and 3 `ko` rows without label; causes confirmed by p05, see `decision.md` history. Main proposes backlog P2; user decides at STOP S2.
2. D-25 (task `20261212-gld-info-is-active-retention`, round 3 approved 2026-12-13; waits on commit, deploy and read-only steps 1-3): deploy fixed node -> DRY_RUN/PLAN -> review 3 -> APPLY 1374 -> forced node runs. Never run the OLD `NB_GLD_SRV_POI_INFO`: 2609 LEGACY_INIT rows are now false. Then R-D13-7 item 2 here.
3. D-26 (cover): scope is only `gld_srv_poi_media_gallery`; info is unchanged; API compact and feature fall back to the gallery (T3, test `cover_blob_url`, not `cover_id`). Work runs in task `20261213-gld-gallery-cover-image`; it is at `waiting_runtime` (review PASS); two covers per POI are allowed in the table. Probe `.ai/tasks/20261213-gld-gallery-cover-image/evidence/probes/p01_cover_candidates.py` is read-only and can run now -> `r01_cover_before.json`. No file shared with the is_active work.
4. D-27: propose schedules and Copy Job only after 2 and 3 are done; S2, S3 and Phase B still apply.
5. STOP S2 (legacy part PASS 2026-12-13; needs 1-3). Then S3 (T3 B-1..B-3, P04), Phase B (R11-D13 closes API-001), step 11 schedules, S4.

## Read next
- `runtime-runbook.md` Bước 8, Kiểm tra kết quả R-D13-3..6, Chạy lại để kiểm tra idempotency
- `decision.md` D-24..D-27

## Waiting on
- User: commit and deploy of the is_active task, T3 inputs for Phase B (no T3 task yet).
