-- CANCELLED 2026-12-02 by D-OLD-DATA. Do not run. The user will supply the correct data.
-- Environment: Fabric DEV, SQL analytics endpoint, read-only.
-- Decision: what payload_value must contain (proposal question 13) and the I9 baseline.
-- Prerequisite: slv_poi_entity_non_enrich, slv_poi_amenity, lh_vv_ctrl.dbo.ctrl_log_table_run.
-- Limits: TOP 50 per result set. No personal data, no secrets. Run each statement separately.
-- Save as: .ai/tasks/20261202-portal-master-amenity-place-type/evidence/results/p2-partner-match.txt

SELECT primary_type, COUNT(*) AS row_count
FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
WHERE lower(trim(source_name)) = 'partner'
GROUP BY primary_type
ORDER BY row_count DESC;

SELECT
    CASE WHEN a.amenity_en IS NULL THEN 'amenity_en_null' ELSE 'amenity_en_present' END AS label_state,
    a.amenity_raw,
    COUNT(*) AS row_count
FROM lh_vv_silver.dbo.slv_poi_amenity AS a
INNER JOIN lh_vv_silver.dbo.slv_poi_entity_non_enrich AS e
    ON a.poi_id = e.poi_id
WHERE lower(trim(e.source_name)) = 'partner'
GROUP BY
    CASE WHEN a.amenity_en IS NULL THEN 'amenity_en_null' ELSE 'amenity_en_present' END,
    a.amenity_raw
ORDER BY row_count DESC;

SELECT TOP (4) trg_tbl, ended_at, status, qg_json
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl IN ('slv_poi_entity_non_enrich', 'slv_poi_amenity')
  AND status = 'SUCCESS'
ORDER BY ended_at DESC;
