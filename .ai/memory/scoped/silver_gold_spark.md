---
domain: silver_gold_spark
globs:
  - "notebooks/NB_SLV_*.ipynb"
  - "notebooks/NB_ENR_*.ipynb"
  - "notebooks/NB_GLD_*.ipynb"
  - "notebooks/NB_LIB_TRANSFORM_SLV_GLD.ipynb"
  - "lakehouse/nodes/silver/**"
  - "lakehouse/nodes/enrich/**"
  - "lakehouse/nodes/gold/**"
  - "lakehouse/vsvn_core/transform/**"
---
- In Delta `MERGE ON`, use null-safe equality (`<=>`) whenever any key component may be NULL; plain `=` inserts duplicate rows on every rerun.
- Multi-column `countDistinct(a, b)` in Spark silently drops tuples containing NULL; coalesce sentinels or group-by count when validating composite keys.
- Never put Fabric Delta commands inside SQL subqueries (`SELECT ... FROM (DESCRIBE HISTORY ...)`); execute `DESCRIBE HISTORY` directly and filter in Python/DataFrame.
- Materialize shared label/lookup DAGs before running multiple actions and MERGEs to prevent recomputation spikes on Fabric F16.
- Validate `deleted_flag` and required schema columns before calling `ensure_target` so invalid configs never materialize partial target tables.
- Preserve `is_active = false` for `LEGACY_INIT` rows in `gld_srv_poi_info` (ADR-0005), and pick `is_cover = true` strictly among live rows with non-null, non-blank `blob_url` (ADR-0004).
