-- Môi trường: Fabric DEV, SQL analytics endpoint lh_vv_gold (T-SQL; không thêm %%sql). Chỉ đọc.
-- Mục đích: soi dòng LEGACY_INIT có business_sector = 'other' trước khi chọn cách xử lý (A/B/C) cho AD-9.
-- Kết quả: chỉ lưu (1)-(3) vào evidence/results/p05b_legacy_other.txt (số đếm, nhãn danh mục).
--   (4) có tên POI: chỉ xem, không lưu vào repo.

-- (1) Nhãn business_category và nguồn của dòng 'other', theo bảng.
SELECT TOP 50 t.tbl, t.source_name, t.business_category, COUNT(*) AS poi_n
FROM (
    SELECT 'gld_srv_poi_info' AS tbl, source_name, lower(trim(business_category)) AS business_category
    FROM dbo.gld_srv_poi_info
    WHERE load_origin = 'LEGACY_INIT' AND lower(trim(business_sector)) = 'other'
    UNION ALL
    SELECT 'gld_init_srv_poi_info', source_name, lower(trim(business_category))
    FROM dbo.gld_init_srv_poi_info
    WHERE load_origin = 'LEGACY_INIT' AND lower(trim(business_sector)) = 'other'
) t
GROUP BY t.tbl, t.source_name, t.business_category
ORDER BY poi_n DESC;

-- (2) Nhãn của dòng 'other' có khớp danh mục (en/vi, is_category) của NGÀNH KHÁC trong từ điển không.
--     Nếu khớp nhiều: có thể gán lại ngành thật thay vì để 'other'.
WITH cat AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector, lower(trim(enum_label)) AS label, enum_code
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL AND is_category = 1 AND lang IN ('en', 'vi')
),
o AS (
    SELECT poi_id, lower(trim(business_category)) AS label
    FROM dbo.gld_srv_poi_info
    WHERE load_origin = 'LEGACY_INIT' AND lower(trim(business_sector)) = 'other'
)
SELECT TOP 50 o.label, c.sector AS dict_sector, c.enum_code, COUNT(DISTINCT o.poi_id) AS poi_n
FROM o
LEFT JOIN cat c ON c.label = o.label
GROUP BY o.label, c.sector, c.enum_code
ORDER BY poi_n DESC;

-- (3) Tổng hợp (2): bao nhiêu POI 'other' khớp đúng 1 ngành / nhiều ngành / không khớp.
WITH cat AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector, lower(trim(enum_label)) AS label
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL AND is_category = 1 AND lang IN ('en', 'vi')
),
per_poi AS (
    SELECT i.poi_id, COUNT(DISTINCT c.sector) AS sector_n
    FROM dbo.gld_srv_poi_info i
    LEFT JOIN cat c ON c.label = lower(trim(i.business_category))
    WHERE i.load_origin = 'LEGACY_INIT' AND lower(trim(i.business_sector)) = 'other'
    GROUP BY i.poi_id
)
SELECT COUNT(*) AS other_n,
       SUM(CASE WHEN sector_n = 0 THEN 1 ELSE 0 END) AS no_match_n,
       SUM(CASE WHEN sector_n = 1 THEN 1 ELSE 0 END) AS one_sector_n,
       SUM(CASE WHEN sector_n > 1 THEN 1 ELSE 0 END) AS multi_sector_n
FROM per_poi;

-- (4) Mẫu 50 dòng để xem bằng mắt (CHỈ XEM, không lưu repo).
SELECT TOP 50 poi_id, poi_name, source_name, business_category, subcategory_tags, city
FROM dbo.gld_srv_poi_info
WHERE load_origin = 'LEGACY_INIT' AND lower(trim(business_sector)) = 'other'
ORDER BY business_category, poi_name;
