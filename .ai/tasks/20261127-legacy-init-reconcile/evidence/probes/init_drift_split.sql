-- Môi trường: Fabric DEV, cùng tenant. Chỉ đọc.
-- Model cũ: sgr_visitvn_prd_batch.lh_vv_gold.dbo. Model mới: sgr_visitvn_dev.lh_vv_gold.dbo.
-- Mục đích: tách số fail còn lại thành "nguồn hiện tại không còn dòng" và "nguồn còn dòng nhưng giá trị khác".
-- Thứ tự: S1, S2, S3, S4. Không tạo view, không ghi Delta.
-- Chạy lại: không đổi dữ liệu.
-- Dán kết quả vào evidence/results/init_drift_split.txt. Mẫu khóa tối đa 50 dòng. Không tên, địa chỉ, điện thoại, email, review.

-- S1. Đúng một nhóm (poi_id, lang) OK bị trùng trên map. Chỉ khóa.
SELECT m.poi_id, m.lang, COUNT(*) AS map_rows,
       SUM(CASE WHEN pm.poi_id IS NULL THEN 1 ELSE 0 END) AS legacy_missing_in_master
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
LEFT JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
  ON pm.poi_id = m.legacy_poi_id
WHERE m.poi_id_status = 'OK' AND m.poi_id IS NOT NULL
GROUP BY m.poi_id, m.lang
HAVING COUNT(*) > 1;

-- S2. multi_lang LEGACY_INIT: tên và description lệch vì mất nguồn, hay vì giá trị khác.
WITH ml AS (
  SELECT poi_id, lang, poi_name, description
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang
  WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
),
master_g AS (
  SELECT m.poi_id, m.lang,
         size(collect_set(struct(pm.poi_name))) AS name_n,
         max(pm.poi_name) AS one_name
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
    ON pm.poi_id = m.legacy_poi_id
  WHERE m.poi_id_status = 'OK'
  GROUP BY m.poi_id, m.lang
),
disp_g AS (
  SELECT m.poi_id, m.lang,
         size(collect_set(struct(d.description))) AS desc_n,
         max(d.description) AS one_desc
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_enrichment_display d
    ON d.poi_id = m.legacy_poi_id AND d.lang IS NOT NULL
  WHERE m.poi_id_status = 'OK'
  GROUP BY m.poi_id, m.lang
),
j AS (
  SELECT
    ml.poi_name,
    ml.description,
    g.name_n,
    g.one_name,
    d.desc_n,
    d.one_desc,
    CASE WHEN g.poi_id IS NULL THEN 1 ELSE 0 END AS no_master,
    CASE WHEN d.poi_id IS NULL THEN 1 ELSE 0 END AS no_display
  FROM ml
  LEFT JOIN master_g g ON g.poi_id = ml.poi_id AND g.lang = ml.lang
  LEFT JOIN disp_g d ON d.poi_id = ml.poi_id AND d.lang = ml.lang
)
SELECT 'ml_rows' AS metric, COUNT(*) AS n FROM j
UNION ALL
SELECT 'name_fail_no_master', COUNT(*) FROM j
WHERE no_master = 1 AND poi_name IS NOT NULL
UNION ALL
SELECT 'name_fail_multi', COUNT(*) FROM j
WHERE no_master = 0 AND name_n > 1 AND poi_name IS NOT NULL
UNION ALL
SELECT 'name_fail_value', COUNT(*) FROM j
WHERE no_master = 0 AND name_n = 1 AND NOT (poi_name <=> one_name)
UNION ALL
SELECT 'desc_fail_no_display', COUNT(*) FROM j
WHERE no_display = 1 AND description IS NOT NULL
UNION ALL
SELECT 'desc_fail_multi', COUNT(*) FROM j
WHERE no_display = 0 AND desc_n > 1 AND description IS NOT NULL
UNION ALL
SELECT 'desc_fail_value', COUNT(*) FROM j
WHERE no_display = 0 AND desc_n = 1 AND NOT (description <=> one_desc)
UNION ALL
SELECT 'both_fail_no_source', COUNT(*) FROM j
WHERE no_master = 1 AND no_display = 1 AND poi_name IS NOT NULL AND description IS NOT NULL;

-- S3. info.poi_name LEGACY_INIT: không còn dòng vi trên poi_master, hay tên vi hiện tại khác.
WITH vi AS (
  SELECT
    m.poi_id,
    pm.poi_name,
    row_number() OVER (
      PARTITION BY m.poi_id
      ORDER BY pm.created_at DESC NULLS LAST, m.legacy_poi_id DESC
    ) AS rn
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
    ON pm.poi_id = m.legacy_poi_id
  WHERE m.lang = 'vi' AND m.poi_id_status = 'OK'
),
winner AS (
  SELECT poi_id, poi_name FROM vi WHERE rn = 1
),
info AS (
  SELECT i.poi_id, i.poi_name, w.poi_id AS winner_id, w.poi_name AS winner_name
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
  LEFT JOIN winner w ON w.poi_id = i.poi_id
  WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
)
SELECT 'info_rows' AS metric, COUNT(*) AS n FROM info
UNION ALL
SELECT 'name_fail_no_vi', COUNT(*) FROM info
WHERE winner_id IS NULL AND poi_name IS NOT NULL
UNION ALL
SELECT 'name_fail_value', COUNT(*) FROM info
WHERE winner_id IS NOT NULL AND NOT (poi_name <=> winner_name);

-- S4. LEGACY_INIT không có info sống: còn dòng info đã xóa mềm hay không. Rồi mẫu khóa.
WITH orphan AS (
  SELECT 'review' AS tbl, t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
  UNION ALL
  SELECT 'amenity', t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
  UNION ALL
  SELECT 'media', t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
)
SELECT o.tbl AS metric,
       COUNT(*) AS n,
       SUM(CASE
             WHEN EXISTS (
               SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
               WHERE i.poi_id = o.poi_id AND i.deleted_at IS NOT NULL
             ) THEN 1 ELSE 0
           END) AS deleted_info_n
FROM orphan o
GROUP BY o.tbl
ORDER BY o.tbl;

SELECT tbl, poi_id
FROM (
  SELECT 'review' AS tbl, t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
  UNION ALL
  SELECT 'amenity', t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
  UNION ALL
  SELECT 'media', t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
) s
ORDER BY tbl, poi_id
LIMIT 50;
