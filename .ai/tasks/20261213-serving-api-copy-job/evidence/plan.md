# Evidence plan

## Decision to resolve

- B-1: Copy Job maps by column name (D-15 of D-13: otherwise STOP), gold-only columns excluded, new amenity key, write mode, full reload of amenity into an empty table, item name.
- B-2: dependent objects on `apps.srv_poi_amenity`, `apps.srv_poi_info`, `apps.srv_poi_multi_lang` and their DROP / re-CREATE statements (D-13 step 10.2, RB-3); must match P04.
- P04: PostgreSQL DEV baseline for D-13 (row counts, columns, dependents).
- B-3 preparation: current API build on DEV, build/tag convention, rollback path.

## Existing evidence

- None in this task. D-13 `runtime-runbook.md` "P04" defines the base queries; `p04_b2_pg_dependents.sql` is a superset.
- Cutover D-04: Architect must not assume Copy Job write mode or key columns.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `probes/b1_copy_job_definition.py` + `probes/b1_copy_job_checklist.md` | Fabric DEV, read-only | B-1 items 1-13, B-3 items 14-16 | Mapping by column name for all three tables; items 4, 7, 9, 10 answered concretely | `results/b1_copy_job.json`, `results/b1_copy_job_checklist.md` |
| `probes/p04_b2_pg_dependents.sql` + `pg_dump -s` | PostgreSQL DEV, `BEGIN READ ONLY` | P04 baseline; every dependent object with re-create DDL; grants/owner lost on DROP TABLE | File complete for sections 0-15; no secrets/personal names | `results/p04_b2_pg.txt` |

## Data-handling limits

- Use Fabric DEV and PostgreSQL DEV only.
- Aggregates and metadata only; no row samples.
- Do not store personal data, secrets, connection strings, hosts, or production extracts. Replace personal role names with `<user>`.
