# Resume

## Status
`ready_to_merge` (user approved closing 2026-12-13, "Duyệt đóng"). All gates pass. Runtime: APPLY v5 (1374 rows), node v6, rerun 0/0/0, p11 still_true 0 (`r04`-`r13`, `r15`). GATE-002 `accepted-risk`; R4 takeover proof by code/tests accepted. Artifacts since `8f60476` uncommitted.

## Done this session
- `NB_GLD_SRV_POI_INFO` keeps `is_active = false`; `actkeeppy` backfill cell in `NB_CREATE_DDL`; tests, mapping, Vietnamese runbook.
- GATE-001 fixed and confirmed by round 3. Probe `p01_apply_postcheck_shape.py` written for GATE-002.

## Next action
1. User: commit artifacts when wanted (Main commits only on request).
2. Rollback only on user decision: `actkeeppy` `ROLLBACK_VERSION = 5` (runbook "Rollback và forward recovery").
3. Never run the OLD `NB_GLD_SRV_POI_INFO`. No `VACUUM` on `gld_srv_poi_info` until D-13 closes.

## Read next
- `runtime-runbook.md`; `decision.md` `## Xử lý findings`; `reviews/round-2.md`.

## Waiting on
- Nothing for this task. D-13 continues (R-D13-7 item 2, STOP S2).
