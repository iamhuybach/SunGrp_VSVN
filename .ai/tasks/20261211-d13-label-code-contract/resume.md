# Resume

## Status
**done**. Main = EX-MAIN-D13 (`claude-opus-5-5`, `medium`), completed on Agent Kit v1.0. All gates = **pass** (`evidence`, `spec`, `local_verify`, `specialist_review`, `adversarial_risk_gate`, `runtime`). Open P0/P1 findings: **0** (`API-001` closed by `R11-D13` PASS). Deployed: `0e4a7c6`, `f4ee481`, `01e0118` (info is_active), `20fc607` (gallery cover), `e7a9bc9` (info comment only), plus T3 API `539c8af` (`BUILD #20261214.1`). Runtime steps 0–12 (Fabric migration, nodes, legacy, R-D13-1..8, Phase B 10.0–10.6 `R11-D13` + T3 B-3, Step 11 schedules + `enr_poi_info` Copy Job fix, Step 12 STOP S4 + S6 `amdictdroppy`) **100% PASS**; D-25..D-30 met.

## Done this session (2026-12-14)
- Received T3 Phase B handoff (`20261213-serving-api-copy-job/handoffs/d13-phase-b-inputs.md`) and copied `p04_b2_pg.txt` to `evidence/results/p04_pg_baseline.txt`.
- Recorded D-30 (pass STOP S3 into Phase B 10.0–10.5, hold B-3 SHA + ADO build for step 10.6 after R11-D13 PASS); updated `runtime-runbook.md` (B-1, B-2, fixed 10.0 pre-query, RB-3 + post-10.6 warning).
- Executed Phase B steps 10.0 → 10.5 (`R11-D13`) **PASS** (`evidence/results/r05_phase_b.txt`) and closed `API-001` (P1).
- Recorded Step 10.6 (T3 B-3) **COMPLETE**: `SunGrp_VSVN_API` `develop` `539c8af`, ADO `BUILD #20261214.1` SUCCEEDED (`data/data-serving-service:20261214.1` deployed DEV), Probe P-2 & P-5 PASS (`poi_with_cover_n=55017`, `first_pick_null_order_n=0`).
- Executed Step 12 (STOP S4 + S6 `amdictdroppy`) **PASS** (`evidence/results/r06_amdictdrop.json`): GATE-005 PASS (`entity` 2/0, `amenity` 4/0); run1 backed up `_bak_20261210` and dropped `ref_dictionary_amenities` (175) & `ref_dictionary_place_type` (387); rerun idempotent (`exists=false, bak=true`); `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` released (`SUCCESS`, `lock_exec_id=null`).
- Completed Step 11: 3 Fabric pipeline schedules (`15m`, `30m`, `60m`) enabled and clean; migrated `apps.enr_poi_info` + updated 33-col Copy Job mapping; `CJ_SYNC_DATA_TO_SERVING_DB` Succeeded across all 6 tables (`apps.enr_poi_info`: `n=66292`, `cat_code_n=66193`, `max_upd=2026-12-14 06:40:07.144`, `max_ing=2026-12-14 08:27:15.703`).
- Updated S5 (`r05_phase_b.txt`) & S6 (`r06_amdictdrop.json`) pointers in `20261210-amenity-consumer-cutover/runtime-runbook.md`.

## Done previously (2026-12-13)
- D-28: step 14 (S6 `amdictdroppy`) taken over from the cutover (cutover D-15). Runbook step 12 = S4 then S6; L5; idempotency item 6; RB-C.
- R-D13-7 item 2 PASS (`r03_nodes.json` `r_d13_7`): 0 dirty edges in all three PLANs; forced RUN of 4 nodes 0/0/0, versions unchanged (3/6/36/4); L1 warns same as 2026-12-11; L2/L4 clean. Recorded in runbook results table and decision history.
- Cover comment/docs (committed `e7a9bc9`, deployed): `_cover` comment + markdown cell in `notebooks/NB_GLD_SRV_POI_INFO.ipynb`, `docs/context/mapping_gld_srv_poi_info.md` §1.2 and column table. pytest 589 passed; `vv.py verify` PASS.

## Next action
- Task `20261211-d13-label-code-contract` is **done**.
- Separate follow-up: close `20261210-amenity-consumer-cutover` (remove EX-REVIEW first; S5 & S6 pointers already updated).

## Constraints
Never run an old `NB_GLD_SRV_POI_INFO` / `NB_GLD_SRV_POI_MEDIA_GALLERY`. Keep `_bak_20261210` and `_bak_20261211` backups until user approves cleanup. No push; commit only on request.

## Read next
- `runtime-runbook.md` Kết quả người dùng ghi nhận
- `decision.md` D-28..D-30, history 2026-12-14

## Waiting on
- None (user runs `git push origin main` manually).
