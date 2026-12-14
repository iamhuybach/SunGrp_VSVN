---
domain: extract_cdc
globs:
  - "notebooks/NB_EXTRACT_*.ipynb"
  - "notebooks/NB_LIB_EXTRACT_RAWDATA.ipynb"
  - "lakehouse/nodes/extract/**"
  - "lakehouse/vsvn_core/extract/**"
  - "catalog/registry/**"
---
- Order enrichment/CDC state strictly by monotonic `version` (with `EventProcessedUtcTime, event_id` tie-breakers), never wall-clock time alone, or late higher-version events get permanently dropped.
- Under `table_filter` in 3P extract, guard parent/child ownership transitions (`sgm` vs `google`) so non-takeover rows cannot corrupt target state or leave orphan children.
- Handle PostgreSQL TOAST sentinel (`__debezium_unavailable_value`) explicitly in partner CDC extract without clobbering existing non-null columns.
- In PostgreSQL CDC triggers (`updated_at`), note `now()` returns transaction start time; long transactions can miss narrow CDC windows unless `clock_timestamp()` or overlap buffer is accounted for.
