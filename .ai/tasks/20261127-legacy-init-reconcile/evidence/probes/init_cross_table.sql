-- Môi trường: Fabric DEV, cùng tenant. Chỉ đọc workspace sgr_visitvn_dev, lakehouse lh_vv_gold, schema dbo.
-- Mục đích: dòng LEGACY_INIT còn sống trên năm bảng gld_srv có cùng poi_id / lang với map và với gld_srv_poi_info.
-- Thứ tự: chạy cả cell. Không tạo view, không ghi Delta.
-- Điều kiện: notebook mở ở workspace có quyền đọc ba phần tên sgr_visitvn_dev.lh_vv_gold.dbo.
-- Chạy lại: không đổi dữ liệu.
-- Đạt khi mọi metric fail_ bằng 0. Metric info_ chỉ để xem quy mô.
-- Dán kết quả vào evidence/results/init_cross_table.txt. Mẫu khóa tối đa 50 dòng. Không tên, địa chỉ, điện thoại, email, review.

-- C1. Quy mô dòng sống và khóa trùng.
SELECT 'info_live_legacy' AS metric, COUNT(*) AS n
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info
WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'info_live_pipeline', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info
WHERE deleted_at IS NULL AND load_origin IS NULL
UNION ALL
SELECT 'info_deleted_legacy', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info
WHERE deleted_at IS NOT NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'fail_info_dup_poi', COUNT(*)
FROM (
  SELECT poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info
  WHERE deleted_at IS NULL
  GROUP BY poi_id
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'info_ml_live_legacy', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang
WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'info_ml_live_pipeline', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang
WHERE deleted_at IS NULL AND load_origin IS NULL
UNION ALL
SELECT 'fail_ml_dup_poi_lang', COUNT(*)
FROM (
  SELECT poi_id, lang
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang
  WHERE deleted_at IS NULL
  GROUP BY poi_id, lang
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'info_review_live_legacy', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review
WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'fail_review_dup_id', COUNT(*)
FROM (
  SELECT review_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review
  WHERE deleted_at IS NULL
  GROUP BY review_id
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'info_amenity_live_legacy', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity
WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'fail_amenity_dup_key', COUNT(*)
FROM (
  SELECT poi_id, business_sector, amenity_group, amenity_raw
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity
  WHERE deleted_at IS NULL
  GROUP BY poi_id, business_sector, amenity_group, amenity_raw
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'info_media_live_legacy', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery
WHERE deleted_at IS NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'fail_media_dup_key', COUNT(*)
FROM (
  SELECT media_id, poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery
  WHERE deleted_at IS NULL
  GROUP BY media_id, poi_id
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'fail_map_dup_legacy', COUNT(*)
FROM (
  SELECT legacy_poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map
  GROUP BY legacy_poi_id
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'fail_map_dup_poi_lang', COUNT(*)
FROM (
  SELECT poi_id, lang
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map
  WHERE poi_id_status = 'OK' AND poi_id IS NOT NULL
  GROUP BY poi_id, lang
  HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'fail_info_poi_not_on_map', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    WHERE m.poi_id = i.poi_id AND m.poi_id_status = 'OK'
  )
UNION ALL
SELECT 'fail_ml_pair_not_on_map', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    WHERE m.poi_id = t.poi_id AND m.lang = t.lang AND m.poi_id_status = 'OK'
  )
UNION ALL
SELECT 'fail_review_poi_not_on_map', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    WHERE m.poi_id = t.poi_id AND m.poi_id_status = 'OK'
  )
UNION ALL
SELECT 'fail_amenity_poi_not_on_map', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    WHERE m.poi_id = t.poi_id AND m.poi_id_status = 'OK'
  )
UNION ALL
SELECT 'fail_media_poi_not_on_map', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    WHERE m.poi_id = t.poi_id AND m.poi_id_status = 'OK'
  )
UNION ALL
SELECT 'fail_ml_poi_without_info', COUNT(*)
FROM (
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1
      FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
)
UNION ALL
SELECT 'fail_review_poi_without_info', COUNT(*)
FROM (
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1
      FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
)
UNION ALL
SELECT 'fail_amenity_poi_without_info', COUNT(*)
FROM (
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1
      FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
)
UNION ALL
SELECT 'fail_media_poi_without_info', COUNT(*)
FROM (
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1
      FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  GROUP BY t.poi_id
)
UNION ALL
SELECT 'info_init_info_without_ml', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT EXISTS (
    SELECT 1
    FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
    WHERE t.poi_id = i.poi_id AND t.deleted_at IS NULL
  );

-- C2. Mẫu khóa lệch. Tối đa 50 dòng. Chỉ khóa.
SELECT kind, key1, key2
FROM (
  SELECT 'info_poi_not_on_map' AS kind, i.poi_id AS key1, CAST(NULL AS STRING) AS key2
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
  WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
      WHERE m.poi_id = i.poi_id AND m.poi_id_status = 'OK'
    )
  UNION ALL
  SELECT 'ml_pair_not_on_map', t.poi_id, t.lang
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
      WHERE m.poi_id = t.poi_id AND m.lang = t.lang AND m.poi_id_status = 'OK'
    )
  UNION ALL
  SELECT 'review_poi_not_on_map', t.poi_id, t.review_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
      WHERE m.poi_id = t.poi_id AND m.poi_id_status = 'OK'
    )
  UNION ALL
  SELECT 'child_poi_without_info', t.poi_id, 'multi_lang'
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
) s
ORDER BY kind, key1, key2
LIMIT 50;
