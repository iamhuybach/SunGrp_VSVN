# Evidence plan

## Decision to resolve

D-74, quoted in `decision.md`: the Lakehouse types that Copy Data Activity writes for PostgreSQL `text`, `boolean`, `timestamptz`, and `integer`, plus whether §11 V1–V4 hold. DDL for `brz_pm_*` and `slv_pm_*` waits on this result.

The probe uses one literal PostgreSQL row. It does not read `amenity`, `amenity_map_source`, or `policy`. The acceptance comparison of portal `max(updated_at)` with L1 stays a later runtime check, after the real pipeline exists and before the first incremental load.

## Existing evidence

None in this task. The design-lock ledger states that the types are unknown until a DEV Copy.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `p01_copy_sink_contract` | Fabric DEV; `lh_vv_bronze`, `lh_vv_silver`; existing portal PostgreSQL connection | What Delta and SQL-endpoint types does one Copy write for `text`, `boolean`, `timestamptz`, and `integer`, and do V1–V4 hold on scratch tables? | V1: silver table id is unchanged and history adds one version. V2: `c_timestamptz` is `2026-12-08 02:30:00.123456` UTC on both Spark and the silver SQL endpoint. V3: the second Copy source is the Lakehouse table, not a T-SQL query, and the silver row matches bronze. V4: `_loaded_at`, `_pipeline_run_id`, and `_watermark_from` exist and hold the values set on the Copy. Bronze is created by that Copy. Silver DDL is `CREATE TABLE ... AS SELECT * FROM bronze WHERE 1 = 0` and declares no column type. | `evidence/results/p01_copy_sink_contract.txt` |
| `p06_portal_catalog` | Portal PostgreSQL DEV, read-only | Is the server PostgreSQL 13+ and UTF8, and is `public` free of the three table names and `pm_set_updated_at`? | `server_version_num >= 130000`, encoding `UTF8`, and no relation or function with those names. Stored 2026-12-08: 180006, UTF8, no such objects. Schemas seen: `admin_ref`, `apps`, `destination_mgmt`, `enrichment`, `poi_mgmt`, `public`. | `evidence/results/p06_portal_catalog.txt` |
| `p04_append_schema` | Fabric DEV; `lh_vv_bronze`; existing portal PostgreSQL connection | Does Copy Append into the Spark-created scratch table `brz_pm_ddl_probe` leave that schema unchanged? | Activity Succeeded, and the Spark field list after the copy equals the list printed before it (name, type, nullable, order). One `poi_mgmt.policy` row. This blocks running `pmddlpy` on the real names. Stored 2026-12-09: Succeeded, schema unchanged, table id unchanged. | `evidence/results/p04_append_schema.txt` |
| `p02_enr_gate` | Fabric DEV; SQL endpoint `lh_vv_ctrl` | Does the ENR gate SQL with CTEs `pm` and `dict` return one row before the pipeline JSON changes? | One row, no error. Columns include `gate_reason`, `pm_loaded_at`, `seen`, `edge_on`. Read only. Blocks the gate deploy. | `evidence/results/p02_enr_gate.txt` |
| `p03_lookup_endpoint` | Fabric DEV; SQL endpoint `lh_vv_silver` | Do `Lookup_WM` and empty-window `Lookup_L1_FP` run on the three empty `slv_pm_*` tables? | Three `lower_iso` values are `''`. Three fingerprint rows are `n` `0`, `mx` `''`, `sm` `''`. Read only. Blocks the master pipeline deploy. | `evidence/results/p03_lookup_endpoint.txt` |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
- The source query returns one literal row and reads no portal table.
