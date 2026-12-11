# P02 — V7: gold -> `apps` transfer

Environment: Fabric DEV (Copy Job and SQL endpoint `lh_vv_gold`), PostgreSQL DEV (schema `apps`). Read only.

Decision it resolves (`amenity_design.md` §11 V7): whether the gold -> `apps` transfer carries `deleted_at` and can take the new key (`poi_id`, `enum_group_code`, `enum_code`, `lang`) of `apps.srv_poi_amenity`, and what a recreate of `apps.srv_poi_amenity` / an `ADD COLUMN` on `apps.srv_poi_info` would lose (grants, views, indexes). The transfer job is not in the repository (D-11 of task `20261116-enr-lang-destination-from-bronze`: Fabric Copy Job, every 15 minutes, maps columns by the names on gold).

Pass criterion: (A) states, for both tables, write mode and key columns; (B) shows `apps` deleted counts equal gold deleted counts within one job cycle; (C) lists dependants. Any "unknown" in (A) keeps V7 open.

## (A) Copy Job settings — only the two table pairs below

From the Copy Job (UI, or Fabric REST `getDefinition` with connection ids and server names replaced by `<redacted>`), for `gld_srv_poi_amenity -> apps.srv_poi_amenity` and `gld_srv_poi_info -> apps.srv_poi_info`:

| Field | srv_poi_amenity | srv_poi_info |
|---|---|---|
| Copy Job name | | |
| Source: table or query (paste query text if query) | | |
| Source filter on `deleted_at` (yes/no) | | |
| Copy mode: full / incremental (+ watermark column) | | |
| Destination write behavior: append / overwrite / merge (upsert) | | |
| Key columns if merge | | |
| Column mapping: automatic by name / explicit (paste list) | | |
| Behavior when destination has a column the source lacks (e.g. `ingestion_ts`) | | |
| Schedule; can it be paused (yes/no) | | |

## (B) Does `deleted_at` reach `apps`? Run both sides close together.

Fabric, SQL endpoint `lh_vv_gold`:

```sql
SELECT 'gld_srv_poi_amenity' AS t, COUNT(*) AS n,
       SUM(CASE WHEN deleted_at IS NOT NULL THEN 1 ELSE 0 END) AS deleted_n,
       MAX(updated_at) AS max_updated_at, MAX(deleted_at) AS max_deleted_at
FROM dbo.gld_srv_poi_amenity
UNION ALL
SELECT 'gld_srv_poi_info', COUNT(*),
       SUM(CASE WHEN deleted_at IS NOT NULL THEN 1 ELSE 0 END),
       MAX(updated_at), MAX(deleted_at)
FROM dbo.gld_srv_poi_info;
```

PostgreSQL DEV:

```sql
SELECT 'srv_poi_amenity' AS t, COUNT(*) AS n,
       COUNT(*) FILTER (WHERE deleted_at IS NOT NULL) AS deleted_n,
       MAX(updated_at) AS max_updated_at, MAX(deleted_at) AS max_deleted_at,
       MAX(ingestion_ts) AS max_ingestion_ts
FROM apps.srv_poi_amenity
UNION ALL
SELECT 'srv_poi_info', COUNT(*),
       COUNT(*) FILTER (WHERE deleted_at IS NOT NULL),
       MAX(updated_at), MAX(deleted_at), MAX(ingestion_ts)
FROM apps.srv_poi_info;
```

## (C) PostgreSQL objects that depend on the two tables

```sql
-- Primary key and other indexes
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info')
ORDER BY tablename, indexname;

-- Views or other objects that reference the tables
SELECT DISTINCT dep_ns.nspname AS dep_schema, dep.relname AS dep_object, dep.relkind
FROM pg_depend AS d
JOIN pg_rewrite AS rw ON rw.oid = d.objid
JOIN pg_class AS dep ON dep.oid = rw.ev_class
JOIN pg_namespace AS dep_ns ON dep_ns.oid = dep.relnamespace
WHERE d.refobjid IN ('apps.srv_poi_amenity'::regclass, 'apps.srv_poi_info'::regclass)
  AND dep.oid NOT IN ('apps.srv_poi_amenity'::regclass, 'apps.srv_poi_info'::regclass);

-- Foreign keys pointing to or from the tables
SELECT conrelid::regclass AS tbl, conname, contype, confrelid::regclass AS ref_tbl
FROM pg_constraint
WHERE (conrelid IN ('apps.srv_poi_amenity'::regclass, 'apps.srv_poi_info'::regclass)
    OR confrelid IN ('apps.srv_poi_amenity'::regclass, 'apps.srv_poi_info'::regclass))
  AND contype = 'f';

-- Grants (role names only; replace a personal login with <person>)
SELECT table_name, grantee, string_agg(privilege_type, ',' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE table_schema = 'apps' AND table_name IN ('srv_poi_amenity', 'srv_poi_info')
GROUP BY table_name, grantee
ORDER BY table_name, grantee;

-- Current columns, in physical order
SELECT table_name, ordinal_position, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'apps' AND table_name IN ('srv_poi_amenity', 'srv_poi_info')
ORDER BY table_name, ordinal_position;
```
