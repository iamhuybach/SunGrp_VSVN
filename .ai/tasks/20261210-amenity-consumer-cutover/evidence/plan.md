# Evidence plan

## Decision to resolve

- V5: behavior of NB_00 for children of a failed node. Decides what the Architect requires when `NB_SLV_REF_DICTIONARY_AMENITIES` fails after the edges are switched (consumers must not run on a half-updated or stale dictionary).
- V7: gold -> `apps` transfer (Fabric Copy Job, D-11 of `20261116-enr-lang-destination-from-bronze`) carries `deleted_at` and accepts the new key of `apps.srv_poi_amenity`; what a recreate or `ADD COLUMN` on PostgreSQL loses.
- Runbook inputs: edges to switch, `wm_e__` rows to delete, lock state, runtime columns and row counts of every recreated, altered, or removed table (rollback DDL must match runtime, not the repo).

## Existing evidence

- T1 `20261208-amenity-policy-master-ingest/evidence/results/r04_step4_compare.md`: S9 reconciliation (h5: 97 POI to fallback, 534 from `other` to a new match), approved "Duyệt S9" 2026-12-09.
- T1 OBS-S8: dictionary node RUN 2436 rows; two consumer edges inactive (`pmedgepy`).
- `docs/context/NB_LIB_TRANSFORM_SLV_GLD.md` §6 step 3 and §6 guarantees: design says descendants of a failed node are `SKIPPED` and edges do not advance. Not yet observed on Fabric.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| P01 `probes/p01_v5_failed_node_children.sql` | `lh_vv_ctrl` endpoint | Child of a FAILED node: `SKIPPED` row, no row, or ran? Next run reruns both? | Pass: at least one FAILED node with a RECOMPUTE child observed, child not `SUCCESS` in that exec, and both rerun in the next RUN exec. No FAILED case in 90 days -> follow-up controlled probe | `results/p01_v5.txt` |
| P02 `probes/p02_v7_gold_to_apps.md` | Copy Job, `lh_vv_gold` endpoint, PostgreSQL DEV | Write mode, keys, mapping, `deleted_at` filter; deleted counts gold vs `apps`; PG dependants | Pass: (A) no unknown field; (B) `deleted_n` equal within one cycle; (C) listed | `results/p02_v7.txt` |
| P03 `probes/p03_cutover_state.sql` | `lh_vv_ctrl`, `lh_vv_silver`, `lh_vv_gold` endpoints | Edges, `wm_e__`, `wm_flow__`, columns, row counts | Pass: all blocks returned; any column drift vs repo DDL recorded | `results/p03_state.txt` |
| P04 `probes/p04_enr_info_columns.sql` | `lh_vv_gold` endpoint | Columns of `lh_vv_gold.enr.gld_enr_poi_info` (P03 filtered `dbo`) | Pass: column list returned | `results/p03_state.txt` (appended) |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts. Connection ids, server names, and personal logins are replaced by `<redacted>`.

## Status (2026-12-10)

- P01 (V5): PASS. Children of a failed node get no row (runMultiple does not start them, `NOT_RUN`); next RUN reruns node and child.
- P02 (V7): (B) PASS on the user's word. (A) Copy Job settings and (C) PostgreSQL dependants deferred by the user to the API task T3 (`poi-amenity-api-enum-fields`), decision D-04.
- P03 + P04: PASS.
