-- Môi trường: Fabric DEV, cùng tenant. Chỉ đọc.
-- Model cũ: sgr_visitvn_prd_batch.lh_vv_gold.dbo. Model mới: sgr_visitvn_dev.lh_vv_gold.dbo.
-- Mục đích: khóa map có đủ so với poi_master hiện tại, và cột copy thẳng trên dòng LEGACY_INIT còn khớp nguồn hiện tại.
-- Thứ tự: O1, O2, O3, O4, rồi O5. Không tạo view, không ghi Delta.
-- Điều kiện: notebook có quyền đọc cả hai workspace. So version hiện tại, không time-travel theo pin lần init.
-- Chạy lại: không đổi dữ liệu.
-- Đạt khi mọi metric fail_ bằng 0. info_ không chặn.
-- Dòng pipeline (load_origin null) chỉ được tính ở độ phủ review_id, không so giá trị.
-- Dán kết quả vào evidence/results/init_old_vs_new.txt. Mẫu khóa tối đa 50 dòng. Không tên, địa chỉ, điện thoại, email, review.

-- O1. Độ phủ map so với poi_master hiện tại.
WITH src AS (
  SELECT
    poi_id AS legacy_poi_id,
    lang,
    ingestion_source,
    CASE
      WHEN ingestion_source = 'google' AND source_id IS NOT NULL AND trim(source_id) <> ''
        THEN regexp_replace(md5(concat('google', source_id)), '^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')
      WHEN ingestion_source = 'partner_portal' AND source_id IS NOT NULL AND trim(source_id) <> ''
        THEN regexp_replace(md5(concat(source_id, 'partner')), '^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')
    END AS poi_id,
    CASE
      WHEN ingestion_source = 'google' THEN 'google'
      WHEN ingestion_source = 'partner_portal' THEN 'partner'
    END AS source_name
  FROM sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master
),
cmp AS (
  SELECT
    s.legacy_poi_id AS src_legacy,
    m.legacy_poi_id AS map_legacy,
    s.poi_id AS src_poi,
    m.poi_id AS map_poi,
    s.lang AS src_lang,
    m.lang AS map_lang,
    s.source_name AS src_source_name,
    m.source_name AS map_source_name,
    s.ingestion_source AS src_ingestion,
    m.legacy_ingestion_source AS map_ingestion
  FROM src s
  FULL OUTER JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    ON s.legacy_poi_id = m.legacy_poi_id
)
SELECT 'info_master_rows' AS metric, COUNT(src_legacy) AS n FROM cmp
UNION ALL
SELECT 'info_map_rows', COUNT(map_legacy) FROM cmp
UNION ALL
SELECT 'fail_master_with_id_missing_in_map', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NULL AND src_poi IS NOT NULL
UNION ALL
SELECT 'info_master_without_id_missing_in_map', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NULL AND src_poi IS NULL
UNION ALL
SELECT 'fail_map_missing_in_master', COUNT(*)
FROM cmp
WHERE src_legacy IS NULL AND map_legacy IS NOT NULL
UNION ALL
SELECT 'fail_poi_id_mismatch', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NOT NULL AND NOT (src_poi <=> map_poi)
UNION ALL
SELECT 'fail_lang_mismatch', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NOT NULL AND NOT (src_lang <=> map_lang)
UNION ALL
SELECT 'fail_source_name_mismatch', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NOT NULL AND NOT (src_source_name <=> map_source_name)
UNION ALL
SELECT 'fail_ingestion_mismatch', COUNT(*)
FROM cmp
WHERE src_legacy IS NOT NULL AND map_legacy IS NOT NULL AND NOT (src_ingestion <=> map_ingestion);

-- O2. Cột info copy thẳng, chỉ dòng LEGACY_INIT còn sống.
-- poi_name lấy dòng lang = vi vào sau: created_at lớn nhất, rồi legacy_poi_id lớn hơn.
-- old_address và giá lấy đúng dòng legacy đó trên ai_enriched_poi lang vi. Nhiều payload thì kỳ vọng NULL.
WITH vi AS (
  SELECT
    m.poi_id,
    m.legacy_poi_id,
    m.source_name,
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
  SELECT poi_id, legacy_poi_id, poi_name
  FROM vi
  WHERE rn = 1
),
src_set AS (
  SELECT poi_id, collect_set(struct(source_name)) AS payload
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map
  WHERE poi_id_status = 'OK' AND poi_id IS NOT NULL
  GROUP BY poi_id
),
src_one AS (
  SELECT poi_id,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).source_name END AS source_name
  FROM src_set
),
ai_raw AS (
  SELECT
    w.poi_id,
    a.address_line_2,
    a.price_level,
    a.price_min,
    a.price_max
  FROM winner w
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi a
    ON a.poi_id = w.legacy_poi_id AND a.lang = 'vi'
),
ai_set AS (
  SELECT poi_id, collect_set(struct(address_line_2, price_level, price_min, price_max)) AS payload
  FROM ai_raw
  GROUP BY poi_id
),
ai_one AS (
  SELECT
    poi_id,
    size(payload) AS n,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).address_line_2 END AS old_address,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).price_level END AS price_level,
    CASE WHEN size(payload) = 1 THEN cast(element_at(payload, 1).price_min AS DECIMAL(18, 2)) END AS price_min,
    CASE WHEN size(payload) = 1 THEN cast(element_at(payload, 1).price_max AS DECIMAL(18, 2)) END AS price_max
  FROM ai_set
)
SELECT 'fail_info_name' AS metric, COUNT(*) AS n
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN winner w ON w.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.poi_name <=> w.poi_name)
UNION ALL
SELECT 'fail_info_source_name', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN src_one s ON s.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.source_name <=> s.source_name)
UNION ALL
SELECT 'fail_info_old_address', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN ai_one a ON a.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.old_address <=> a.old_address)
UNION ALL
SELECT 'fail_info_price_level', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN ai_one a ON a.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.price_level <=> a.price_level)
UNION ALL
SELECT 'fail_info_price_min', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN ai_one a ON a.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.price_min <=> a.price_min)
UNION ALL
SELECT 'fail_info_price_max', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_info i
LEFT JOIN ai_one a ON a.poi_id = i.poi_id
WHERE i.deleted_at IS NULL AND i.load_origin = 'LEGACY_INIT'
  AND NOT (i.price_max <=> a.price_max)
UNION ALL
SELECT 'info_ai_payload_conflict', COUNT(*)
FROM ai_one
WHERE n > 1;

-- O3. multi_lang copy thẳng. Nhiều payload trên cùng (poi_id, lang) thì kỳ vọng NULL.
WITH names AS (
  SELECT m.poi_id, m.lang, collect_set(struct(pm.poi_name)) AS payload
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master pm
    ON pm.poi_id = m.legacy_poi_id
  WHERE m.poi_id_status = 'OK'
  GROUP BY m.poi_id, m.lang
),
name_one AS (
  SELECT poi_id, lang,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).poi_name END AS poi_name
  FROM names
),
disp AS (
  SELECT m.poi_id, m.lang,
    collect_set(struct(d.description, d.time_to_spend, d.best_time, d.cost, d.experiences)) AS payload
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_enrichment_display d
    ON d.poi_id = m.legacy_poi_id AND d.lang IS NOT NULL
  WHERE m.poi_id_status = 'OK'
  GROUP BY m.poi_id, m.lang
),
disp_one AS (
  SELECT poi_id, lang, size(payload) AS n,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).description END AS description,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).time_to_spend END AS time_to_spend,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).best_time END AS best_time,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).cost END AS cost,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).experiences END AS experience
  FROM disp
),
story AS (
  SELECT m.poi_id, m.lang,
    collect_set(struct(a.story, a.local_tips_or_neighborhood)) AS payload
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.ai_enriched_poi a
    ON a.poi_id = m.legacy_poi_id AND a.lang = m.lang
  WHERE m.poi_id_status = 'OK'
  GROUP BY m.poi_id, m.lang
),
story_one AS (
  SELECT poi_id, lang,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).story END AS story,
    CASE WHEN size(payload) = 1 THEN element_at(payload, 1).local_tips_or_neighborhood END AS local_tips
  FROM story
),
src_name AS (
  SELECT poi_id, lang, max(source_name) AS source_name
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map
  WHERE poi_id_status = 'OK'
  GROUP BY poi_id, lang
)
SELECT 'fail_ml_poi_name' AS metric, COUNT(*) AS n
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN name_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.poi_name <=> e.poi_name)
UNION ALL
SELECT 'fail_ml_source_name', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN src_name e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.source_name <=> e.source_name)
UNION ALL
SELECT 'fail_ml_description', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN disp_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.description <=> e.description)
UNION ALL
SELECT 'fail_ml_time_to_spend', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN disp_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.time_to_spend <=> e.time_to_spend)
UNION ALL
SELECT 'fail_ml_best_time', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN disp_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.best_time <=> e.best_time)
UNION ALL
SELECT 'fail_ml_cost', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN disp_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.cost <=> e.cost)
UNION ALL
SELECT 'fail_ml_experience', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN disp_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.experience <=> e.experience)
UNION ALL
SELECT 'fail_ml_story', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN story_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.story <=> e.story)
UNION ALL
SELECT 'fail_ml_local_tips', COUNT(*)
FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_multi_lang t
LEFT JOIN story_one e ON e.poi_id = t.poi_id AND e.lang = t.lang
WHERE t.deleted_at IS NULL AND t.load_origin = 'LEGACY_INIT'
  AND NOT (t.local_tips <=> e.local_tips)
UNION ALL
SELECT 'info_display_payload_conflict', COUNT(*)
FROM disp_one
WHERE n > 1;

-- O4. Review: phủ review_id, rồi giá trị trên dòng LEGACY_INIT.
WITH live AS (
  SELECT review_id, poi_id, load_origin, title, review_text, rating, review_date, author_name, source_name
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review
  WHERE deleted_at IS NULL
),
keys AS (
  SELECT
    s.review_id AS src_id,
    t.review_id AS tgt_id,
    t.load_origin
  FROM sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s
  FULL OUTER JOIN live t ON s.review_id = t.review_id
)
SELECT 'fail_review_missing_in_new' AS metric, COUNT(*) AS n
FROM keys
WHERE src_id IS NOT NULL AND tgt_id IS NULL
UNION ALL
SELECT 'fail_legacy_review_missing_in_old', COUNT(*)
FROM keys
WHERE src_id IS NULL AND tgt_id IS NOT NULL AND load_origin = 'LEGACY_INIT'
UNION ALL
SELECT 'info_pipeline_review_not_in_old', COUNT(*)
FROM keys
WHERE src_id IS NULL AND tgt_id IS NOT NULL AND load_origin IS NULL
UNION ALL
SELECT 'fail_review_poi_id', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
LEFT JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m ON m.legacy_poi_id = s.poi_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.poi_id <=> m.poi_id)
UNION ALL
SELECT 'fail_review_title', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.title <=> s.title)
UNION ALL
SELECT 'fail_review_text', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.review_text <=> s.review_text)
UNION ALL
SELECT 'fail_review_rating', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.rating <=> s.rating)
UNION ALL
SELECT 'fail_review_date', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.review_date <=> cast(s.review_date AS STRING))
UNION ALL
SELECT 'fail_review_author', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
WHERE t.load_origin = 'LEGACY_INIT' AND NOT (t.author_name <=> s.reviewer_name)
UNION ALL
SELECT 'fail_review_source_name', COUNT(*)
FROM live t
JOIN sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s ON s.review_id = t.review_id
LEFT JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m ON m.legacy_poi_id = s.poi_id
WHERE t.load_origin = 'LEGACY_INIT'
  AND NOT (t.source_name <=> CASE WHEN s.source IS NULL THEN m.source_name ELSE s.source END);

-- O5. Mẫu khóa lệch map và review. Tối đa 50 dòng. Chỉ khóa.
WITH src AS (
  SELECT
    poi_id AS legacy_poi_id,
    CASE
      WHEN ingestion_source = 'google' AND source_id IS NOT NULL AND trim(source_id) <> ''
        THEN regexp_replace(md5(concat('google', source_id)), '^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')
      WHEN ingestion_source = 'partner_portal' AND source_id IS NOT NULL AND trim(source_id) <> ''
        THEN regexp_replace(md5(concat(source_id, 'partner')), '^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')
    END AS poi_id
  FROM sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master
)
SELECT kind, key1
FROM (
  SELECT 'master_missing_in_map' AS kind, s.legacy_poi_id AS key1
  FROM src s
  LEFT ANTI JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
    ON s.legacy_poi_id = m.legacy_poi_id
  WHERE s.poi_id IS NOT NULL
  UNION ALL
  SELECT 'map_missing_in_master', m.legacy_poi_id
  FROM sgr_visitvn_dev.lh_vv_gold.dbo.gld_poi_legacy_id_map m
  LEFT ANTI JOIN src s ON s.legacy_poi_id = m.legacy_poi_id
  UNION ALL
  SELECT 'review_missing_in_new', s.review_id
  FROM sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_review s
  LEFT ANTI JOIN sgr_visitvn_dev.lh_vv_gold.dbo.gld_srv_poi_review t
    ON t.review_id = s.review_id AND t.deleted_at IS NULL
) u
ORDER BY kind, key1
LIMIT 50;
