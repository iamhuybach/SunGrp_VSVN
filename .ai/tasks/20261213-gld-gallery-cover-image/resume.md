# Resume

## Status
`waiting_runtime`. Architecture, verification (589 tests), specialist review round 2 and risk gate PASS. No open finding. Committed 2026-12-13 on user request, not deployed; nothing has been written on Fabric.

## Done this session
- `srvgallerybuild` recomputes `is_cover` with `COVER_SQL` (live rows with an image only). Tests, mapping, operator guide, probes p01-p03, Vietnamese runbook.
- p01 run by the user (`r01_cover_before.json`): expect 20505 node covers off and 10 on; 43 POIs stay without an imaged cover (R-2 24, R-3 19); R-1 = 0. The user accepted the 43 as "no cover" until the main flow has an image (D-08).

## Next action
1. Steps 1-3 PASS (`r02_collect_all.json`): P0 = 7, V_BEFORE = 23, expected updated = 20515. Whether image files load is out of scope (D-09).
3. User: pushes, deploys, picks a window that does not interleave with the is_active runbook. Then steps 4-10, with a stop at step 6.
4. Report to D-13: D-07 and D-08 in `decision.md`.

## Read next
- `runtime-runbook.md`; `decision.md` D-05 to D-08.

## Waiting on
- User: push, deploy and runbook steps 4-5.
