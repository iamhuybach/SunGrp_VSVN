-- CANCELLED 2026-12-02 by D-OLD-DATA. Do not run. The user will supply the correct data.
-- Environment: Fabric DEV, SQL analytics endpoint, read-only.
-- Decision: partner-row backfill and owner of other/other rows (architecture P3).
-- Prerequisite: ref_dictionary_place_type and ref_dictionary_amenities.
-- Limits: counts are complete. Row dumps use TOP 50. If a count exceeds 50, rerun that
-- dump with OFFSET 50 ROWS FETCH NEXT 50 ROWS ONLY and paste the rest beside the first file.
-- No personal data. Save as evidence/results/p3-partner-dictionary.txt

SELECT source_name, COUNT(*) AS row_count
FROM lh_vv_silver.dbo.ref_dictionary_place_type
GROUP BY source_name
ORDER BY source_name;

SELECT source_name, COUNT(*) AS row_count
FROM lh_vv_silver.dbo.ref_dictionary_amenities
GROUP BY source_name
ORDER BY source_name;

SELECT source_name, business_sector, amenity_group, amenity_raw, amenity, COUNT(*) AS row_count
FROM lh_vv_silver.dbo.ref_dictionary_amenities
WHERE amenity_group = 'other' AND amenity = 'other'
GROUP BY source_name, business_sector, amenity_group, amenity_raw, amenity
ORDER BY source_name, business_sector;

SELECT TOP (50)
    source_name, place_type, business_sector, business_category, business_category_vi,
    category_group, range_low_min, range_high_min, avg_range_min,
    candidate_best_time_code, canonical_candidate, is_active
FROM lh_vv_silver.dbo.ref_dictionary_place_type
WHERE lower(trim(source_name)) = 'partner'
ORDER BY place_type;

SELECT TOP (50)
    source_name, business_sector, amenity_group, amenity_raw, amenity,
    amenity_en, amenity_vi, service_flags, is_active
FROM lh_vv_silver.dbo.ref_dictionary_amenities
WHERE lower(trim(source_name)) = 'partner'
ORDER BY business_sector, amenity_group, amenity_raw, amenity;
