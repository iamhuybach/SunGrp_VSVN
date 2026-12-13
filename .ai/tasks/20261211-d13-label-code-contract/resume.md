# Resume

## Status
waiting_evidence. Main = EX-MAIN-D13 (`claude-opus-5-5`, `medium`). Only open finding: API-001 (P1), closed by R11-D13 in Phase B. Reviews 4/4 used: any new code other than comments/docs needs the user's approval. Deployed: `0e4a7c6`, `f4ee481`, `01e0118` (info is_active), `20fc607` (gallery cover), `e7a9bc9` (info comment only). Runtime steps 0-6, L1-L4, R-D13-1..8 PASS (R-D13-7 item 2 on 2026-12-13, item 3 in the legacy task); D-25, D-26, D-27 met.

## Done this session (2026-12-13)
- D-28: step 14 (S6 `amdictdroppy`) taken over from the cutover (cutover D-15). Runbook step 12 = S4 then S6; L5; idempotency item 6; RB-C.
- R-D13-7 item 2 PASS (`r03_nodes.json` `r_d13_7`): 0 dirty edges in all three PLANs; forced RUN of 4 nodes 0/0/0, versions unchanged (3/6/36/4); L1 warns same as 2026-12-11; L2/L4 clean. Recorded in runbook results table and decision history.
- Cover comment/docs (committed `e7a9bc9`, deployed): `_cover` comment + markdown cell in `notebooks/NB_GLD_SRV_POI_INFO.ipynb`, `docs/context/mapping_gld_srv_poi_info.md` §1.2 and column table. pytest 589 passed; `vv.py verify` PASS.

## Next action
1. Parameter cells reset and `TMP_R_D13_7` deleted (user, 2026-12-13). Cover comment/docs committed (`e7a9bc9`) and `NB_GLD_SRV_POI_INFO` deployed by the user (2026-12-13).
2. STOP S2 done (D-29): schedules and Copy Job stay paused until after Phase B; 11 blank-sector POIs and 8 multi_lang rows without entity accepted-risk.
3. STOP S3 (T3 task `20261213-serving-api-copy-job`: B-1..B-3; user runs P04). Then Phase B 10.0-10.6, step 11, STOP S4 + S6, close D-13, then close cutover (remove EX-REVIEW first).

## Constraints
Never run an old `NB_GLD_SRV_POI_INFO` / `NB_GLD_SRV_POI_MEDIA_GALLERY`. No `VACUUM` on `gld_srv_poi_info` until D-13 closes. Copy Job paused until 10.4. No push; commit only on request.

## Read next
- `runtime-runbook.md` results table, Bước 9-12
- `decision.md` D-16, D-24..D-29, history 2026-12-13

## Waiting on
- User: T3 B-1..B-3 and P04 for STOP S3.
