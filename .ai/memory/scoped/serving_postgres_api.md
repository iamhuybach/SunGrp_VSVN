---
domain: serving_postgres_api
globs:
  - "services/data-serving-service/**"
  - "services/poi-serving-api/**"
  - "sql/postgres/**"
  - "docs/context/api-mapping/**"
---
- Never use PostgreSQL `@>` (`arrayContains`) for batch ID lookups — it disables B-tree PK scans; always bind one `text[]` parameter with `= ANY(:ids)` (ADR-0006).
- Every `apps.srv_poi_*` table containing `poi_id` where `poi_id` is not leading in `PRIMARY KEY` (`srv_poi_media_gallery`, `srv_poi_review`) must define an index led by `poi_id` (INV-003).
- Align blank checks across SQL, Java, and gates: PG 1-arg `btrim()` / JPQL `trim()` strips only `0x20` and Java `isBlank()` skips NBSP (`\u00A0`/`\u2007`/`\u202F`); use one shared whitespace set (e.g. `btrim(..., E' \t\n\r\u00A0')`).
- PG partial index predicates must match exact function signatures (1-arg vs 2-arg `btrim` fails `predicate_implied_by()`); keep predicates simple (e.g. `col IS NOT NULL`) and verify via `EXPLAIN` tests.
- Two-writer PG serving tables (Copy Job + external writer) need `BEFORE UPDATE` invalidation triggers (with `WHEN`), CAS contracts, and `IS DISTINCT FROM` overwrite/rollback checks (not `IS NULL`/`COALESCE`); `gld_srv_serve.pg.sql` omits indexes/triggers, so apply `srv_poi_tables.pg.sql` & verify `pg_trigger`.
- Keep `services/data-serving-service` strictly read-only on schema `apps` (no Flyway, no writes, no cross-schema joins) and never hardcode DEV/UAT hosts in `OpenApiConfig` (ADR-0007).
- Follow D-13 code/label contract (ADR-0003): return canonical codes verbatim and labels strictly from `*_label` columns with documented fallbacks (`null` if missing).
