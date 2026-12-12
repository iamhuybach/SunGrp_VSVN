# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook kiểm tra riêng gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view.
# Mục đích: bước 2b, TRƯỚC RUN 7.2. K0 + K1 của runtime-runbook.md (điền sẵn pin gld), thêm L1 (dòng vi thua đang inactive) và O1 (chủ sở hữu info).
# JSON chỉ có số đếm: chép vào evidence/results/r02b_media_soft_delete.json.
# K0. View kiểm tra. Đặt SCOPE và PINS đúng theo summary đang xét.
import json
SCOPE = "gld"
PINS = {
    "gld_init": {"sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1},
    "gld": {"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1},
}[SCOPE]
PRD, DEV = "sgr_visitvn_prd_batch", "sgr_visitvn_dev"
SOURCES = [DEV] if SCOPE == "gld_init" else [PRD, DEV]
G = "lh_vv_gold.dbo"
PFX = "gld_init_" if SCOPE == "gld_init" else "gld_"
T = {k: f"{G}.{PFX}{v}" for k, v in {
    "map": "poi_legacy_id_map", "info": "srv_poi_info", "ml": "srv_poi_multi_lang",
    "review": "srv_poi_review", "media": "srv_poi_media_gallery", "amenity": "srv_poi_amenity"}.items()}
MS = ("STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,"
      "gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>")

def pinned(table, cols):
    return " UNION ALL ".join(
        f"SELECT {i} AS pr, {cols} FROM {ws}.lh_vv_gold.dbo.{table} VERSION AS OF {int(PINS[ws][table])}"
        for i, ws in enumerate(SOURCES, start=1))

spark.sql(pinned("poi_master", "poi_id AS legacy_poi_id, lang, ingestion_source, source_id, created_at, is_active, is_recommended")
          ).createOrReplaceTempView("chk_pm")
spark.sql(pinned("poi_detail", "poi_id AS legacy_poi_id, poi_media_json")).createOrReplaceTempView("chk_det")

# Mỗi dòng cũ: USED (được dùng), LOST_SOURCE (thua nguồn ưu tiên), LOST_VI (thua vi_key).
spark.sql(f"""
WITH ids AS (SELECT DISTINCT source_id, legacy_ingestion_source, source_name, poi_id
             FROM {T['map']} WHERE poi_id_status = 'OK'),
m AS (SELECT p.*, i.source_name, i.poi_id FROM chk_pm p
      JOIN ids i ON p.source_id = i.source_id AND p.ingestion_source = i.legacy_ingestion_source),
hl AS (SELECT DISTINCT legacy_poi_id AS h_legacy FROM chk_pm WHERE pr = 1),
hn AS (SELECT DISTINCT poi_id AS h_new FROM m WHERE pr = 1),
w AS (SELECT m.*, (m.pr = 1 OR (hl.h_legacy IS NULL AND hn.h_new IS NULL)) AS win
      FROM m LEFT JOIN hl ON m.legacy_poi_id = hl.h_legacy LEFT JOIN hn ON m.poi_id = hn.h_new),
r AS (SELECT w.*, row_number() OVER (PARTITION BY poi_id, win, lang
                                     ORDER BY created_at DESC NULLS LAST, legacy_poi_id DESC) AS rn FROM w)
SELECT pr, legacy_poi_id, poi_id, source_name, lang, is_active, is_recommended,
       CASE WHEN NOT win THEN 'LOST_SOURCE' WHEN lang = 'vi' AND rn > 1 THEN 'LOST_VI' ELSE 'USED' END AS row_status
FROM r
""").createOrReplaceTempView("chk_row")

def media_view(name, det_view):
    spark.sql(f"""
    SELECT poi_id, lang, row_status, media_id FROM (
      SELECT r.poi_id, r.lang, r.row_status,
             explode(concat(array(d.j.cover.media_id),
                            coalesce(transform(d.j.gallery, g -> g.media_id), CAST(array() AS ARRAY<STRING>)))) AS media_id
      FROM (SELECT pr, legacy_poi_id, from_json(poi_media_json, '{MS}') AS j FROM {det_view}) d
      JOIN chk_row r ON r.pr = d.pr AND r.legacy_poi_id = d.legacy_poi_id)
    WHERE media_id IS NOT NULL
    """).createOrReplaceTempView(name)

media_view("chk_media", "chk_det")

# K1. Phân nhóm các dòng media sẽ bị xoá mềm. Chỉ đếm. Chạy TRƯỚC RUN.
spark.sql(f"""
WITH used AS (SELECT DISTINCT poi_id, media_id FROM chk_media WHERE row_status = 'USED')
SELECT t.poi_id, t.media_id, t.is_cover, t.source_name FROM {T['media']} t
LEFT ANTI JOIN used u ON u.poi_id = t.poi_id AND u.media_id = t.media_id
WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL
""").createOrReplaceTempView("chk_stale")

rows = spark.sql("""
WITH poi AS (SELECT r.poi_id, max(r.row_status = 'USED') AS has_used,
                    max(r.row_status = 'USED' AND d.legacy_poi_id IS NOT NULL) AS has_detail
             FROM chk_row r LEFT JOIN chk_det d ON d.pr = r.pr AND d.legacy_poi_id = r.legacy_poi_id GROUP BY r.poi_id),
k AS (SELECT poi_id, media_id, max(row_status = 'LOST_SOURCE') AS in_lost_source,
             max(row_status = 'LOST_VI') AS in_lost_vi FROM chk_media GROUP BY poi_id, media_id),
pm AS (SELECT DISTINCT poi_id AS pm_poi FROM chk_media WHERE row_status = 'USED'),
om AS (SELECT DISTINCT media_id AS om_media FROM chk_media WHERE row_status = 'USED')
SELECT CASE WHEN poi.poi_id IS NULL THEN '1_POI_NOT_IN_SOURCE'
            WHEN NOT poi.has_used THEN '2_POI_NO_USED_ROW'
            WHEN k.in_lost_source THEN '3_ONLY_IN_LOSING_SOURCE'
            WHEN k.in_lost_vi THEN '4_ONLY_IN_LOSING_VI_ROW'
            WHEN NOT poi.has_detail THEN '5_POI_NO_DETAIL'
            WHEN pm.pm_poi IS NULL THEN '6_POI_HAS_NO_MEDIA'
            WHEN om.om_media IS NOT NULL THEN '7_MEDIA_NOW_ON_OTHER_POI'
            ELSE '8_MEDIA_REMOVED_FROM_POI' END AS cause,
       s.source_name, s.is_cover, count(*) AS row_n, count(DISTINCT s.poi_id) AS poi_n
FROM chk_stale s
LEFT JOIN poi ON poi.poi_id = s.poi_id
LEFT JOIN k ON k.poi_id = s.poi_id AND k.media_id = s.media_id
LEFT JOIN pm ON pm.pm_poi = s.poi_id
LEFT JOIN om ON om.om_media = s.media_id
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3 LIMIT 50
""").collect()

# L1. Dòng vi thua vi_key đang inactive (info.lost_row_inactive_n). POI mới tương ứng có đang inactive không?
lost = [r.asDict() for r in spark.sql(f"""
WITH l AS (SELECT DISTINCT poi_id FROM chk_row WHERE row_status = 'LOST_VI' AND is_active = false),
a AS (SELECT r.poi_id,
             count_if(r.row_status = 'USED') AS used_row_n,
             count_if(r.row_status = 'USED' AND r.is_active = false) AS used_inactive_n,
             count_if(r.row_status = 'USED' AND r.lang = 'vi' AND r.is_active = false) AS used_vi_inactive_n,
             count_if(r.row_status = 'LOST_VI') AS lost_vi_n,
             count_if(r.row_status = 'LOST_VI' AND r.is_active = false) AS lost_vi_inactive_n,
             concat_ws(',', sort_array(collect_set(CASE WHEN r.row_status = 'LOST_VI' THEN CAST(r.pr AS STRING) END))) AS lost_pr,
             concat_ws(',', sort_array(collect_set(CASE WHEN r.row_status = 'USED' THEN CAST(r.pr AS STRING) END))) AS used_pr,
             max(r.source_name) AS source_name
      FROM chk_row r JOIN l USING (poi_id) GROUP BY r.poi_id)
SELECT a.used_row_n, a.used_inactive_n, a.used_vi_inactive_n, a.lost_vi_n, a.lost_vi_inactive_n, a.lost_pr, a.used_pr,
       a.source_name, i.load_origin AS target_load_origin, i.is_active AS target_is_active, i.deleted_at IS NOT NULL AS target_deleted
FROM a LEFT JOIN {T['info']} i ON i.poi_id = a.poi_id LIMIT 20""").collect()]

# O1. Chủ sở hữu hiện tại của info trên đích và số POI cũ inactive theo từng chủ (trước RUN).
owner = [r.asDict() for r in spark.sql(f"""
WITH e AS (SELECT poi_id, max(coalesce(is_active = false, false)) AS old_inactive FROM chk_row WHERE row_status = 'USED' GROUP BY poi_id)
SELECT coalesce(i.load_origin, CASE WHEN i.poi_id IS NULL THEN 'NOT_IN_TARGET' ELSE 'NODE' END) AS owner, e.old_inactive,
       i.is_active AS target_is_active, i.deleted_at IS NOT NULL AS target_deleted, count(*) AS poi_n
FROM e LEFT JOIN {T['info']} i ON i.poi_id = e.poi_id GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""").collect()]

# K1b. Bao nhiêu khoá sắp xoá từng có ở poi_detail prd tại pin của RUN 10.2 (9401, task cutover decision.md).
V_OLD = 9401
try:
    spark.sql(f"SELECT 1 AS pr, poi_id AS legacy_poi_id, poi_media_json FROM {PRD}.lh_vv_gold.dbo.poi_detail VERSION AS OF {V_OLD}"
              ).createOrReplaceTempView("chk_det_old")
    media_view("chk_media_old", "chk_det_old")
    old_pin = {"poi_detail_prd": V_OLD, "found_in_old_pin_n": int(spark.sql("""SELECT count(*) AS n FROM chk_stale s
LEFT SEMI JOIN chk_media_old o ON o.poi_id = s.poi_id AND o.media_id = s.media_id""").first()["n"])}
except Exception as exc:
    old_pin = {"poi_detail_prd": V_OLD, "error": str(exc)[:200]}

print(json.dumps({"scope": SCOPE, "pins": PINS, "stale_n": spark.table("chk_stale").count(),
                  "causes": [r.asDict() for r in rows], "old_pin": old_pin, "lost_vi_inactive": lost, "owner": owner},
                 ensure_ascii=False, indent=1, default=str))
