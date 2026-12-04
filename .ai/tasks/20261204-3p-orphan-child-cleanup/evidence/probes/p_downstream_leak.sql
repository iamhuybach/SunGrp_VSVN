-- Environment: Fabric DEV (Spark SQL). Read-only.
-- Decision: which live downstream rows belong to a poi_id absent from slv_3p_poi, and which are LEGACY_INIT.
-- Live predicate: deleted_at IS NULL (NB_LIB_TRANSFORM_SLV_GLD node read).
-- Limits: aggregates plus one poi_id. No author name, review text, or other personal data.
-- Save sanitized output to evidence/results/p_downstream_leak.md.

-- 1) gld_srv_poi_info orphans by load_origin.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
)
SELECT
    i.load_origin,
    COUNT(DISTINCT i.poi_id) AS orphan_poi_count,
    MIN(i.created_at) AS min_created_at,
    MAX(i.created_at) AS max_created_at
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN parent p ON i.poi_id = p.poi_id
WHERE i.deleted_at IS NULL
GROUP BY i.load_origin
ORDER BY i.load_origin;

-- 2) gld_srv_poi_review orphans by load_origin. poi_id only when the group is the non-LEGACY leak.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
live AS (
    SELECT r.poi_id, r.review_id, r.load_origin, r.created_at
    FROM lh_vv_gold.dbo.gld_srv_poi_review r
    LEFT ANTI JOIN parent p ON r.poi_id = p.poi_id
    WHERE r.deleted_at IS NULL
)
SELECT
    load_origin,
    COUNT(DISTINCT poi_id) AS orphan_poi_count,
    COUNT(*) AS live_row_count,
    MIN(created_at) AS min_created_at,
    MAX(created_at) AS max_created_at
FROM live
GROUP BY load_origin
ORDER BY load_origin;

SELECT poi_id, COUNT(*) AS live_row_count, MIN(created_at) AS min_created_at
FROM lh_vv_gold.dbo.gld_srv_poi_review
WHERE deleted_at IS NULL
  AND load_origin IS NULL
  AND poi_id NOT IN (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
GROUP BY poi_id
ORDER BY poi_id
LIMIT 50;

-- 3) The known leak poi is absent from the entity spine and from serving info.
SELECT 'slv_poi_entity_non_enrich' AS tbl, COUNT(*) AS rows_for_leak_poi
FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72'
  AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_info', COUNT(*)
FROM lh_vv_gold.dbo.gld_srv_poi_info
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72'
  AND deleted_at IS NULL
UNION ALL
SELECT 'slv_3p_poi', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72';

-- 4) Other downstream tables. enr lives in lh_vv_gold.enr.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
)
SELECT 'slv_poi_media_info' AS tbl, COUNT(DISTINCT m.poi_id) AS orphan_poi_count,
       MIN(m.created_at) AS min_created_at, MAX(m.created_at) AS max_created_at
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN parent p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL
UNION ALL
SELECT 'slv_poi_amenity', COUNT(DISTINCT a.poi_id), CAST(NULL AS TIMESTAMP), CAST(NULL AS TIMESTAMP)
FROM lh_vv_silver.dbo.slv_poi_amenity a
LEFT ANTI JOIN parent p ON a.poi_id = p.poi_id
WHERE a.deleted_at IS NULL
UNION ALL
SELECT 'gld_enr_poi_info', COUNT(DISTINCT e.poi_id), CAST(NULL AS TIMESTAMP), CAST(NULL AS TIMESTAMP)
FROM lh_vv_gold.enr.gld_enr_poi_info e
LEFT ANTI JOIN parent p ON e.poi_id = p.poi_id
WHERE e.deleted_at IS NULL
UNION ALL
SELECT 'gld_enr_poi_review', COUNT(DISTINCT e.poi_id), CAST(NULL AS TIMESTAMP), CAST(NULL AS TIMESTAMP)
FROM lh_vv_gold.enr.gld_enr_poi_review e
LEFT ANTI JOIN parent p ON e.poi_id = p.poi_id
WHERE e.deleted_at IS NULL;
