# Resume

## Status

`waiting_evidence` (validate PASS). Main = EX-MAIN-SACJ (`claude-opus-5-5` `medium`, checked).

## Done this session

- Created task; `request.md`, `decision.md` (EX-MAIN-SACJ, D-01..D-04), `task-state.yaml` (high/high; evidence, architecture, runtime required; reviewers api-contract, jpa-performance; risk-gate runs automatically for high risk).
- D-04 (2026-12-14): compact/feature cover = info `cover_blob_url` first, then gallery (only `blob_url` non-empty, one cover, node first then legacy).
- Probes: `evidence/probes/b1_copy_job_definition.py`, `b1_copy_job_checklist.md`, `p04_b2_pg_dependents.sql`, `b1b_watermark_and_runs.md`; `evidence/plan.md`.
- 2026-12-14: `results/b1_copy_job.json` analysed (D-05): mapping by name OK; schedule `enabled: true` conflicts with "paused"; full-reload path open. Draft `handoffs/d13-phase-b-inputs.md`.

## Next action

1. Receive `evidence/results/b1_copy_job.json` (+ checklist) and `p04_b2_pg.txt`. If Copy Job does not map by column name: tell the user, D-13 stops.
2. Write `handoffs/d13-phase-b-inputs.md` (B-1; B-2 with exact DROP/CREATE + GRANT/OWNER for 10.2 and RB-3; P04 path; B-3 pending).
3. Set `gates.evidence`, transition to `waiting_architecture`, `python scripts/vv.py run-gate 20261213-serving-api-copy-job`.

## Read next

- `decision.md` `## Quyết định hiện hành`
- `.ai/tasks/20261211-d13-label-code-contract/runtime-runbook.md` "Bước 9", "Bước 10", "RB-3"

## Waiting on

User: b1b results (A1-A4, gold/PG counts), B-1 checklist, P04/B-2 `p04_b2_pg.txt`.
