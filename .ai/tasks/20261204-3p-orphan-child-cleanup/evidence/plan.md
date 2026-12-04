# Evidence plan

## Decision to resolve

Diagnosis is already observed. These probes fix the counts the Architect and the runbook may rely on: orphan `poi_id` per `slv_3p_poi_*` child, whether those keys still exist in bronze or `ctrl_cdc_state`, and which downstream live rows are `LEGACY_INIT` versus pipeline rows.

## Existing evidence

User ran the probes in Fabric DEV on 2026-12-04. Main persisted the SQL and the reported aggregates. No count below was inferred.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `p_orphan_child_counts.sql` | Fabric DEV | How many distinct child `poi_id` values are absent from `slv_3p_poi`? | Counts match the 2026-12-04 ledger | `evidence/results/p_orphan_child_counts.md` |
| `p_orphan_event_bronze.sql` | Fabric DEV | Are orphan `_event_id` / `poi_id` values still in bronze or `ctrl_cdc_state`? | `event_not_in_bronze` = 271; derivable orphan `poi_id` = 0; parent `ctrl_cdc_state` hits = 0 | `evidence/results/p_orphan_event_bronze.md` |
| `p_downstream_leak.sql` | Fabric DEV | Which live downstream rows belong to a `poi_id` absent from `slv_3p_poi`, split by `load_origin`? | Info 4 `LEGACY_INIT`; review leak is `55b1a432-428e-a792-b9c2-f85147b7fa72` with 5 `load_origin` NULL rows; media 1; amenity and both enr tables 0 | `evidence/results/p_downstream_leak.md` |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
- Identifiers stored: `poi_id` UUID only.
