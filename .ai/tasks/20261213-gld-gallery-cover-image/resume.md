# Resume

## Status
`ready_to_merge`. All gates pass: architecture, verification (589 tests), specialist review round 2, risk gate, runtime (steps 1-10, 2026-12-13). No open finding. Code committed in `20fc607` and deployed by hand; runtime artifacts since `8f60476` are uncommitted.

## Done
- `srvgallerybuild` recomputes `is_cover` with `COVER_SQL` (live rows with an image only), checks `cover_without_image`, `cover_inactive`, `is_cover_null`, `one_cover_per_poi`.
- Runtime: DRY_RUN `88ac8006` (`r04`), RUN `7769ff0b` gallery version 24, update 20515 (`r05`), p06 AFTER PASS (`r06`), second RUN `5a3c4fd2` 0/0/0 with MERGE skipped (`r07`), log/lock/params reset PASS (`r08`).
- 55017/55060 POIs have an imaged cover; 43 accepted without one (D-08). Image loading out of scope (D-09).
- Reported to D-13 (`decision.md` history and D-26, `resume.md` item 3).

## Next action
1. User: commit the runtime artifacts when wanted (Main commits only on request).
2. Rollback only on user decision: runbook "Rollback và forward recovery" (old cells at `1f66b74`).
3. Never run an old `NB_GLD_SRV_POI_MEDIA_GALLERY` again: node covers without an image would come back.

## Read next
- `runtime-runbook.md` results table; `decision.md` D-06 to D-09.

## Waiting on
- Nothing for this task. D-13 continues with the is_active runtime (D-25).
