-- Environment: Fabric DEV (Spark SQL). Read-only.
-- Decision: can a full reload regenerate the orphan keys from current bronze or ctrl_cdc_state?
-- HASH_MD5_UUID matches NB_LIB_EXTRACT_RAWDATA.derived_sql: md5(concat(source_name, source_id)) as 8-4-4-4-12.
-- Limits: aggregates and at most 50 poi_id values. No payload text.
-- Save sanitized output to evidence/results/p_orphan_event_bronze.md.

-- 1) Orphan _event_id of the five shared child tables vs current bronze.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
shared AS (
    SELECT poi_id, _event_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
    UNION ALL SELECT poi_id, _event_id FROM lh_vv_silver.dbo.slv_3p_poi_price
    UNION ALL SELECT poi_id, _event_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
    UNION ALL SELECT poi_id, _event_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
    UNION ALL SELECT poi_id, _event_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
),
orphans AS (
    SELECT DISTINCT s.poi_id, s._event_id
    FROM shared s
    LEFT ANTI JOIN parent p ON s.poi_id = p.poi_id
),
bronze AS (
    SELECT event_id FROM lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream
)
SELECT
    CASE WHEN b.event_id IS NULL THEN 'event_not_in_bronze' ELSE 'event_in_bronze' END AS bucket,
    COUNT(DISTINCT o._event_id) AS event_id_count,
    COUNT(DISTINCT o.poi_id) AS poi_id_count
FROM orphans o
LEFT JOIN bronze b ON o._event_id = b.event_id
GROUP BY CASE WHEN b.event_id IS NULL THEN 'event_not_in_bronze' ELSE 'event_in_bronze' END;

-- 2) Orphan poi_id derivable from current bronze with HASH_MD5_UUID(source_name, source_id).
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
shared AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_review
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_media
),
orphans AS (
    SELECT DISTINCT s.poi_id
    FROM shared s
    LEFT ANTI JOIN parent p ON s.poi_id = p.poi_id
),
bronze_poi AS (
    SELECT DISTINCT regexp_replace(
        md5(concat(source_name, source_id)),
        '^(.{8})(.{4})(.{4})(.{4})(.{12})$',
        '$1-$2-$3-$4-$5'
    ) AS poi_id
    FROM lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream
    WHERE source_name IS NOT NULL AND trim(source_name) <> ''
      AND source_id IS NOT NULL AND trim(source_id) <> ''
)
SELECT COUNT(*) AS orphan_poi_derivable_from_bronze
FROM orphans o
INNER JOIN bronze_poi b ON o.poi_id = b.poi_id;

-- 3) ctrl_cdc_state for the parent table, restricted to orphan entity keys.
WITH parent AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi
),
shared AS (
    SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_review
    UNION ALL SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_media
),
orphans AS (
    SELECT DISTINCT s.poi_id
    FROM shared s
    LEFT ANTI JOIN parent p ON s.poi_id = p.poi_id
)
SELECT COUNT(*) AS orphan_parent_state_rows
FROM lh_vv_ctrl.dbo.ctrl_cdc_state st
INNER JOIN orphans o ON st.entity_key = o.poi_id
WHERE st.src_tbl = 'brz_3rd_crawler_poi_stream'
  AND st.trg_tbl = 'slv_3p_poi';

-- 4) Extract runs that recorded a failure. Column names match the operator query in the extract notebook.
SELECT COUNT(*) AS runs_with_failure
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE src_tbl = 'brz_3rd_crawler_poi_stream'
  AND (error_message IS NOT NULL OR COALESCE(tbl_failed_count, 0) > 0);

-- 5) Parent history operations. Data changes are MERGE only when no other DML operation appears.
SELECT operation, COUNT(*) AS version_count
FROM (DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi)
GROUP BY operation
ORDER BY operation;
