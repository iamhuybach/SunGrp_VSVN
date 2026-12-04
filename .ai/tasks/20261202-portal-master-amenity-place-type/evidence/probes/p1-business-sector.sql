-- CANCELLED 2026-12-02 by D-OLD-DATA. Do not run. The user will supply the correct data.
-- Environment: Fabric DEV, SQL analytics endpoint, read-only.
-- Lakehouse: lh_vv_silver. Decision: legal values of master_value_set.business_sector (proposal question 5).
-- Pass/fail: not applicable. Record every distinct business_sector and its row count.
-- Prerequisite: slv_pn_business_services exists. No personal data. Paste at most 50 rows.
-- Save as: .ai/tasks/20261202-portal-master-amenity-place-type/evidence/results/p1-business-sector.txt

SELECT business_sector, COUNT(*) AS row_count
FROM lh_vv_silver.dbo.slv_pn_business_services
GROUP BY business_sector
ORDER BY business_sector;
