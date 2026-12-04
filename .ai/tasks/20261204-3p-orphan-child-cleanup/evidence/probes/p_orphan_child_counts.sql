-- Environment: Fabric DEV (Spark SQL). Read-only.
-- Decision: orphan child poi_id counts before any delete.
-- Live predicate: silver L1 has no deleted_at. Orphan = child poi_id absent from slv_3p_poi.
-- Limits: aggregates only. No personal data.
-- Save sanitized output to evidence/results/p_orphan_child_counts.md.

-- 1) Distinct orphan poi_id per child table.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
kids AS (
    SELECT 'slv_3p_poi_address' AS trg_tbl, poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_address
    UNION ALL
    SELECT 'slv_3p_poi_contact', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_contact
    UNION ALL
    SELECT 'slv_3p_poi_price', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_price
    UNION ALL
    SELECT 'slv_3p_poi_opening_hours', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
    UNION ALL
    SELECT 'slv_3p_poi_rating', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_rating
    UNION ALL
    SELECT 'slv_3p_poi_amenity', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_amenity
    UNION ALL
    SELECT 'slv_3p_poi_review', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_review
    UNION ALL
    SELECT 'slv_3p_poi_media', poi_id, _crawled_at, created_at FROM lh_vv_silver.dbo.slv_3p_poi_media
),
orphans AS (
    SELECT k.trg_tbl, k.poi_id, k._crawled_at, k.created_at
    FROM kids k
    LEFT ANTI JOIN parent p ON k.poi_id = p.poi_id
)
SELECT
    trg_tbl,
    COUNT(DISTINCT poi_id) AS orphan_poi_count,
    MIN(_crawled_at) AS min_crawled_at,
    MAX(_crawled_at) AS max_crawled_at,
    MIN(created_at) AS min_created_at,
    MAX(created_at) AS max_created_at
FROM orphans
GROUP BY trg_tbl
ORDER BY trg_tbl;

-- 2) Whether the five tables that share the large orphan set are the same poi_id set.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
shared AS (
    SELECT 'slv_3p_poi_contact' AS trg_tbl, poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
    UNION ALL SELECT 'slv_3p_poi_price', poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price
    UNION ALL SELECT 'slv_3p_poi_opening_hours', poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
    UNION ALL SELECT 'slv_3p_poi_rating', poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
    UNION ALL SELECT 'slv_3p_poi_amenity', poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
),
orphans AS (
    SELECT s.trg_tbl, s.poi_id
    FROM shared s
    LEFT ANTI JOIN parent p ON s.poi_id = p.poi_id
)
SELECT COUNT(DISTINCT poi_id) AS distinct_poi_across_five,
       COUNT(DISTINCT trg_tbl) AS tables_present
FROM orphans;

-- 3) Parent and address recreate. Version 0 operation and timestamp.
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi;
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi_address;
