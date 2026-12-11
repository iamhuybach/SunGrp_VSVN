## Model and reviewer manifest

`gpt-5.6-sol`, reasoning `medium`. Reviewers: state-correctness, spark-runtime, sql-data, fabric-pipeline, api-contract, jpa-performance. Risk gate completed.

## Gate verdict

`FIX_REQUIRED`

## Deduplicated P0/P1 findings

- **GATE-001 — P0 — `notebooks/NB_CREATE_DDL.ipynb:8365`**: Fixed-name backups accepted by row count can restore a stale preimage on retry, causing silent data loss. Fix: use an immutable per-attempt manifest and backup identity containing the source Delta table/version and schema hash.
- **GATE-002 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8285`**: Cancellation, kernel death, or release failure can strand committed flow locks permanently. Fix: implement owner-fenced lease expiry/reclaim, attempt every release independently, verify cleanup, and document tested operator recovery.
- **GATE-003 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8359`**: Missing required info/init tables can be skipped, allowing success without the required schema or a recoverable preimage. Fix: fail closed for `gld_srv_poi_info`, require an attempt-specific backup for missing `DROP_ONLY` tables, and explicitly prove any optional init-table state.
- **GATE-004 — P1 — `notebooks/NB_SETUP_POI_ENTITY.ipynb:209`**: Setup MERGEs omit active `SPEC.inputs`—opening hours for entity and both partner service inputs for amenity—causing setup failure or stale outputs. Fix: add every input edge and test exact equality between setup edges and each `NodeSpec`.
- **GATE-005 — P1 — `notebooks/NB_CREATE_DDL.ipynb:8524`**: Dictionary-drop gating selects the latest success nondeterministically when `ended_at` ties. Fix: add a unique monotonic tie-breaker and verify the selected execution started after cutover and pinned the approved dictionary version.
- **GATE-006 — P1 — `sql/postgres/gld_srv_serve.pg.sql:94`**: The new PostgreSQL amenity schema/key is incompatible with the current API entity while `T3_PENDING` disables contract checks. Fix: keep Phase B blocked, integrate T3 atomically, remove the exemption, and restore strict DDL/entity/key/Copy Job assertions.

P2: **2**. P3: **0**.

Probe: Run the exact T3 amenity batch query for 100 distinct DEV `poi_id` values with `EXPLAIN (ANALYZE, BUFFERS, VERBOSE)` and request SQL-count capture; require one batched query, no per-POI selects or full-table sequential scan, and an index/bitmap path led by `poi_id`.
