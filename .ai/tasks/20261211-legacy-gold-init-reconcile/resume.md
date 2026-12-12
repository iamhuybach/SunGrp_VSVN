# Resume

## Status
`ready_to_merge` (marked by the user, 2026-12-13). All gates PASS; runtime gate closed 2026-12-13. The user accepted the D-07 timing miss (D-15); phase 2 is not done in this task. No Fabric step is left.

## Done this session
- RUN 7.1 `gil-0ca65eae20b74227b7db0fb8a80c0c46`, 7.2 `lgp-70f89277224f44ccb4173a29d154e823`, 7.3 `lgp-7b6f0613154c446097ab0d31e2d39f98` (all six `NOT_COMMITTED`). Lock released.
- Versions now (map, info, multi_lang, review, media, amenity): `gld_init` 1/3/4/2/2/3; `gld` 6/4/36/21/23/4.
- Probes `p11`, `p12`, `p13` added; results `r00` to `r09b` in `evidence/results/` (gitignored, this machine only).
- `decision.md` D-11, D-12, D-13 and GATE-012 measurement; `handoffs/d13-result-note.md`.

## Next action
- User: push when ready. Nothing else is left in this task.
- Before any further `gld` RUN: consider performance phase 2 (`architecture.md` section 16.7). It edits `lgpmain`, so it needs an extra review round approved by the user.

## Constraints
- Schedules and Copy Job stay stopped, and `NB_GLD_SRV_POI_INFO` is not run, until D-13 fixes the node and backfills 1374 POIs. No `VACUUM`.

## Read next
- `runtime-runbook.md` results table; `handoffs/d13-result-note.md`.

## Waiting on
- D-13: keep-false rule, backfill, and the cover fix in gold (D-14: one cover per POI, only media with `blob_url`, node first, then legacy; 20505 POIs affected).
