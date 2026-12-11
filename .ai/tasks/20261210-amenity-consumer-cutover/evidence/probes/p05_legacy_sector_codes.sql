-- Môi trường: Fabric DEV, SQL endpoint lh_vv_gold (truy vấn chéo sang lh_vv_silver cùng workspace). Chỉ đọc, chạy lại được.
-- Mục đích: AD-9 option A (D-07). Chạy TRƯỚC điểm dừng S4a (trước RUN hai notebook legacy).
--   (1) business_sector của dòng LEGACY_INIT có thuộc bộ business_sector_code của slv_ref_dictionary_amenities không.
--   (2) Tỉ lệ khớp lower(trim(business_category)) cũ với enum_label (lang en/vi, is_category = true, cùng ngành).
-- D-11 (A1): `other` là ngành fallback được nhận (sector_in_dict = 2, mã = 'other'), không tính là lỗi.
-- Quyết định: nếu (1) có giá trị ngoài từ điển (sector_in_dict = 0) thì Main DỪNG và hỏi lại người dùng (D-07);
--   không ghi nhãn ngành vào cột mã. (2) chỉ để người dùng ước lượng tỉ lệ fallback trước khi duyệt S4a.
-- Kết quả: evidence/results/p05_legacy_sector_codes.txt. Chỉ số đếm và giá trị ngành/nhãn danh mục (dữ liệu danh mục,
--   không phải dữ liệu cá nhân); tối đa 50 dòng mỗi phần.

-- (1a) Ngành legacy so với bộ mã ngành của từ điển, cho hai bảng.
WITH dict_sector AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL
),
legacy AS (
    SELECT 'gld_srv_poi_info' AS tbl, lower(trim(business_sector)) AS sector
    FROM dbo.gld_srv_poi_info
    WHERE load_origin = 'LEGACY_INIT'
    UNION ALL
    SELECT 'gld_init_srv_poi_info', lower(trim(business_sector))
    FROM dbo.gld_init_srv_poi_info
    WHERE load_origin = 'LEGACY_INIT'
)
SELECT TOP 50 l.tbl, l.sector, COUNT(*) AS poi_n,
       CASE WHEN l.sector IS NULL OR l.sector = '' THEN NULL
            WHEN l.sector = 'other' THEN 2
            WHEN d.sector IS NULL THEN 0 ELSE 1 END AS sector_in_dict
FROM legacy l
LEFT JOIN dict_sector d ON d.sector = l.sector
GROUP BY l.tbl, l.sector, d.sector
ORDER BY sector_in_dict, poi_n DESC;

-- (1b) Tổng hợp: số ngành / số dòng ngoài từ điển (phải = 0 để đi tiếp S4a).
WITH dict_sector AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL
),
legacy AS (
    SELECT 'gld_srv_poi_info' AS tbl, lower(trim(business_sector)) AS sector
    FROM dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT'
    UNION ALL
    SELECT 'gld_init_srv_poi_info', lower(trim(business_sector))
    FROM dbo.gld_init_srv_poi_info WHERE load_origin = 'LEGACY_INIT'
)
SELECT l.tbl,
       COUNT(*) AS legacy_n,
       SUM(CASE WHEN l.sector IS NULL OR l.sector = '' THEN 1 ELSE 0 END) AS sector_blank_n,
       SUM(CASE WHEN l.sector = 'other' THEN 1 ELSE 0 END) AS sector_fallback_n,
       SUM(CASE WHEN l.sector <> '' AND l.sector <> 'other' AND d.sector IS NULL THEN 1 ELSE 0 END) AS sector_not_in_dict_n,
       COUNT(DISTINCT CASE WHEN l.sector <> '' AND l.sector <> 'other' AND d.sector IS NULL THEN l.sector END) AS sector_not_in_dict_distinct
FROM legacy l
LEFT JOIN dict_sector d ON d.sector = l.sector
GROUP BY l.tbl;

-- (2) Tỉ lệ khớp nhãn danh mục cũ với enum_label (en, vi; is_category = true; cùng ngành). Ambiguous = khớp > 1 mã.
WITH cat AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector, lower(trim(enum_label)) AS label, enum_code
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL AND is_category = 1 AND lang IN ('en', 'vi')
),
legacy AS (
    SELECT 'gld_srv_poi_info' AS tbl, poi_id, lower(trim(business_sector)) AS sector,
           lower(trim(business_category)) AS label
    FROM dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT'
    UNION ALL
    SELECT 'gld_init_srv_poi_info', poi_id, lower(trim(business_sector)), lower(trim(business_category))
    FROM dbo.gld_init_srv_poi_info WHERE load_origin = 'LEGACY_INIT'
),
per_poi AS (
    SELECT l.tbl, l.poi_id, l.sector, COUNT(DISTINCT c.enum_code) AS code_n
    FROM legacy l
    LEFT JOIN cat c ON c.sector = l.sector AND c.label = l.label
    GROUP BY l.tbl, l.poi_id, l.sector
)
SELECT tbl,
       COUNT(*) AS legacy_n,
       SUM(CASE WHEN code_n = 1 THEN 1 ELSE 0 END) AS matched_n,
       SUM(CASE WHEN code_n > 1 THEN 1 ELSE 0 END) AS ambiguous_n,
       SUM(CASE WHEN code_n = 0 AND sector <> '' THEN 1 ELSE 0 END) AS fallback_n,
       SUM(CASE WHEN sector IS NULL OR sector = '' THEN 1 ELSE 0 END) AS null_n
FROM per_poi
GROUP BY tbl;

-- (2b) Top 50 nhãn danh mục legacy không khớp (giá trị danh mục, không có poi_id).
WITH cat AS (
    SELECT DISTINCT lower(trim(business_sector_code)) AS sector, lower(trim(enum_label)) AS label
    FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
    WHERE deleted_at IS NULL AND is_category = 1 AND lang IN ('en', 'vi')
)
SELECT TOP 50 lower(trim(i.business_sector)) AS sector, lower(trim(i.business_category)) AS label, COUNT(*) AS poi_n
FROM dbo.gld_srv_poi_info i
LEFT JOIN cat c ON c.sector = lower(trim(i.business_sector)) AND c.label = lower(trim(i.business_category))
WHERE i.load_origin = 'LEGACY_INIT' AND c.label IS NULL AND trim(coalesce(i.business_sector, '')) <> ''
GROUP BY lower(trim(i.business_sector)), lower(trim(i.business_category))
ORDER BY poi_n DESC;
