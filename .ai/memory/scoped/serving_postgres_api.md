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
- JPQL `trim(col)` compiles to PostgreSQL `btrim(col)` (ASCII space `0x20` only); handle Unicode/tab/newline blanks explicitly when blank checks matter.
- Keep `services/data-serving-service` strictly read-only on schema `apps` (no Flyway, no writes, no cross-schema joins) and never hardcode DEV/UAT hosts in `OpenApiConfig` (ADR-0007).
- Follow D-13 code/label contract (ADR-0003): return canonical codes verbatim and labels strictly from `*_label` columns with documented fallbacks (`null` if missing).
