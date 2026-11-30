-- Môi trường: Fabric DEV, cùng tenant. Chỉ đọc.
-- Model cũ: sgr_visitvn_prd_batch.lh_vv_gold.dbo. Model mới: sgr_visitvn_dev.lh_vv_gold.dbo.
-- Mục đích: khóa của 3 tên multi_lang lệch, hai legacy_poi_id của cặp map vi trùng, và mã lý do poi không có info.
-- Thứ tự: R1, R2, R3, R4. Không tạo view, không ghi Delta.
-- Chạy lại: không đổi dữ liệu.
-- Không chọn poi_name, district, địa chỉ, điện thoại, email, review.
-- Dán kết quả vào evidence/results/init_residual_keys.txt. Mẫu tối đa 50 dòng.

-- R1. Hai dòng map của poi_id bị trùng lang vi. Chỉ khóa nguồn.
SELECT m.legacy_poi_id, m.source_id, m.legacy_ingestion_source, m.source_name, m.poi_id_status,
       CASE WHEN pm.poi_id IS NULL THEN 0 ELSE 1 END AS in_master
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
LEFT JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
  ON pm.poi_id = m.legacy_poi_id
WHERE m.poi_id = 'f1468622-7ee3-74c1-7410-f87219148e5c'
  AND m.lang = 'vi'
ORDER BY m.legacy_poi_id;

-- R2. Đúng các dòng multi_lang LEGACY_INIT còn một tên nguồn và tên đó khác. Chỉ khóa.
WITH ml AS (
  SELECT poi_id, lang, poi_name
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
)
SELECT ml.poi_id, ml.lang
FROM ml
JOIN master_g g ON g.poi_id = ml.poi_id AND g.lang = ml.lang
WHERE g.name_n = 1 AND NOT (ml.poi_name <=> g.one_name)
ORDER BY ml.poi_id, ml.lang;

-- R3. POI có con LEGACY_INIT mà không có info sống. Lý do theo luật info hiện tại:
-- CMP_CONFLICT: source_name và các cột chung khác nhau giữa lang.
-- VI_CONFLICT: hơn một cặp tên/district của lang vi.
-- WOULD_KEEP: luật hiện tại vẫn cho ghi info, nhưng bảng info không có dòng.
-- NO_CURRENT_MASTER: map còn, poi_master hiện tại không còn dòng.
WITH orphan AS (
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  UNION
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  UNION
  SELECT t.poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
),
linked AS (
  SELECT o.poi_id, m.legacy_poi_id, m.source_name,
         pm.lang, pm.business_sector, pm.business_category, pm.subcategory_tags,
         pm.operating_status, pm.is_verified, pm.is_bookable, pm.rating_overall, pm.rating_count,
         pm.poi_name, pm.district
  FROM orphan o
  LEFT JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    ON m.poi_id = o.poi_id AND m.poi_id_status = 'OK'
  LEFT JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
    ON pm.poi_id = m.legacy_poi_id
),
grp AS (
  SELECT poi_id,
         COUNT(legacy_poi_id) AS map_n,
         COUNT(lang) AS master_n,
         size(collect_set(struct(
           source_name, business_sector, business_category, subcategory_tags,
           operating_status, is_verified, is_bookable, rating_overall, rating_count
         ))) AS cmp_n,
         size(collect_set(CASE WHEN lang = 'vi' THEN struct(poi_name, district) END)) AS vi_n
  FROM linked
  GROUP BY poi_id
)
SELECT reason, COUNT(*) AS poi_n
FROM (
  SELECT
    CASE
      WHEN map_n = 0 THEN 'NO_OK_MAP'
      WHEN master_n = 0 THEN 'NO_CURRENT_MASTER'
      WHEN cmp_n > 1 AND vi_n > 1 THEN 'CMP_AND_VI'
      WHEN cmp_n > 1 THEN 'CMP_CONFLICT'
      WHEN vi_n > 1 THEN 'VI_CONFLICT'
      WHEN cmp_n = 1 AND vi_n <= 1 THEN 'WOULD_KEEP'
      ELSE 'OTHER'
    END AS reason
  FROM grp
) s
GROUP BY reason
ORDER BY reason;

-- R4. Từng poi_id mồ côi và cờ bảng con. Tối đa 50 dòng. Chỉ khóa.
WITH orphan AS (
  SELECT t.poi_id, 1 AS media_n, 0 AS amenity_n, 0 AS review_n
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_media_gallery t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  UNION ALL
  SELECT t.poi_id, 0, 1, 0
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_amenity t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
  UNION ALL
  SELECT t.poi_id, 0, 0, 1
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
  WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
    AND NOT EXISTS (
      SELECT 1 FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
      WHERE i.poi_id = t.poi_id AND i.deleted_at IS NULL
    )
),
flags AS (
  SELECT poi_id,
         CASE WHEN SUM(media_n) > 0 THEN 1 ELSE 0 END AS has_media,
         CASE WHEN SUM(amenity_n) > 0 THEN 1 ELSE 0 END AS has_amenity,
         CASE WHEN SUM(review_n) > 0 THEN 1 ELSE 0 END AS has_review
  FROM orphan
  GROUP BY poi_id
),
linked AS (
  SELECT f.poi_id, f.has_media, f.has_amenity, f.has_review,
         m.legacy_poi_id, m.source_name,
         pm.lang, pm.business_sector, pm.business_category, pm.subcategory_tags,
         pm.operating_status, pm.is_verified, pm.is_bookable, pm.rating_overall, pm.rating_count,
         pm.poi_name, pm.district
  FROM flags f
  LEFT JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    ON m.poi_id = f.poi_id AND m.poi_id_status = 'OK'
  LEFT JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
    ON pm.poi_id = m.legacy_poi_id
)
SELECT poi_id, has_media, has_amenity, has_review,
       CASE
         WHEN COUNT(legacy_poi_id) = 0 THEN 'NO_OK_MAP'
         WHEN COUNT(lang) = 0 THEN 'NO_CURRENT_MASTER'
         WHEN size(collect_set(struct(
                source_name, business_sector, business_category, subcategory_tags,
                operating_status, is_verified, is_bookable, rating_overall, rating_count
              ))) > 1
          AND size(collect_set(CASE WHEN lang = 'vi' THEN struct(poi_name, district) END)) > 1
           THEN 'CMP_AND_VI'
         WHEN size(collect_set(struct(
                source_name, business_sector, business_category, subcategory_tags,
                operating_status, is_verified, is_bookable, rating_overall, rating_count
              ))) > 1 THEN 'CMP_CONFLICT'
         WHEN size(collect_set(CASE WHEN lang = 'vi' THEN struct(poi_name, district) END)) > 1
           THEN 'VI_CONFLICT'
         WHEN size(collect_set(struct(
                source_name, business_sector, business_category, subcategory_tags,
                operating_status, is_verified, is_bookable, rating_overall, rating_count
              ))) = 1
          AND size(collect_set(CASE WHEN lang = 'vi' THEN struct(poi_name, district) END)) <= 1
           THEN 'WOULD_KEEP'
         ELSE 'OTHER'
       END AS reason
FROM linked
GROUP BY poi_id, has_media, has_amenity, has_review
ORDER BY reason, poi_id
LIMIT 50;
