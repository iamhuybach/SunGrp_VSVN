# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view.
# Mục đích: kiểm tra sau RUN legacy = K0 + K2 của runtime-runbook.md (nguyên văn, điền sẵn pin) và K3 (so cột trước/sau RUN).
# Chép JSON cuối cell vào evidence/results/r08_checks_gld_init.json (gld: r09_checks_gld.json).
from pyspark.sql import functions as F

# K0. View kiểm tra. Đặt SCOPE và PINS đúng theo summary đang xét.
import json
SCOPE = "gld"   # "gld_init" đã kiểm sau RUN 7.1; "gld" kiểm sau RUN 7.3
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

# K2. R1, U6, U1, R-D13-5 và R-D13-4(c) phần legacy. Chỉ đếm.
def one(sql):
    return spark.sql(sql).first().asDict()

out = {"scope": SCOPE, "pins": PINS}

# R1 và U6: cờ kỳ vọng tính từ nguồn pin. load_origin NULL = dòng node sở hữu.
out["info"] = one(f"""
WITH e AS (SELECT poi_id, NOT max(coalesce(is_active = false, false)) AS exp_active,
                  coalesce(max(CASE WHEN lang = 'vi' THEN is_recommended END), max(source_name) = 'partner') AS exp_rec
           FROM chk_row WHERE row_status = 'USED' GROUP BY poi_id)
SELECT count(e.poi_id) AS source_poi_n, count_if(NOT e.exp_active) AS source_inactive_n,
       count_if(i.load_origin = 'LEGACY_INIT') AS legacy_live_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND i.is_active = false) AS legacy_inactive_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND NOT (i.is_active <=> e.exp_active)) AS r1_mismatch_n,
       count_if(i.load_origin = 'LEGACY_INIT' AND NOT (i.is_recommended <=> e.exp_rec)) AS u6_mismatch_n,
       count_if(i.poi_id IS NOT NULL AND i.load_origin IS NULL AND NOT e.exp_active) AS node_old_inactive_n,
       count_if(i.load_origin IS NULL AND i.is_active = true AND NOT e.exp_active) AS node_old_inactive_still_true_n,
       count_if(i.poi_id IS NULL) AS source_poi_not_live_n
FROM e LEFT JOIN {T['info']} i ON i.poi_id = e.poi_id AND i.deleted_at IS NULL
""")

# U1: khoá media của mọi lang so với đích.
out["media"] = one(f"""
WITH s AS (SELECT poi_id, media_id, max(coalesce(lang = 'vi', false)) AS on_vi
           FROM chk_media WHERE row_status = 'USED' GROUP BY poi_id, media_id),
t AS (SELECT DISTINCT poi_id AS t_poi, media_id AS t_media FROM {T['media']} WHERE deleted_at IS NULL)
SELECT count(*) AS source_key_n, count_if(NOT on_vi) AS non_vi_key_n,
       count_if(t_poi IS NULL) AS missing_n, count_if(t_poi IS NULL AND NOT on_vi) AS non_vi_missing_n
FROM s LEFT JOIN t ON t_poi = s.poi_id AND t_media = s.media_id
""")
out["media"].update(one(f"""
SELECT count(*) AS legacy_extra_n FROM {T['media']} t
LEFT ANTI JOIN (SELECT DISTINCT poi_id, media_id FROM chk_media WHERE row_status = 'USED') s
  ON s.poi_id = t.poi_id AND s.media_id = t.media_id
WHERE t.load_origin = 'LEGACY_INIT' AND t.deleted_at IS NULL"""))
out["media"].update(one(f"""
SELECT count_if(legacy_cover_n > 1) AS poi_multi_legacy_cover_n, count_if(cover_n > 1) AS poi_multi_cover_any_owner_n FROM (
  SELECT poi_id, count_if(is_cover AND load_origin = 'LEGACY_INIT') AS legacy_cover_n, count_if(is_cover) AS cover_n
  FROM {T['media']} WHERE deleted_at IS NULL GROUP BY poi_id)"""))
out["media"].update(one(f"""
SELECT count(*) AS dup_key_n FROM (SELECT media_id, poi_id FROM {T['media']} GROUP BY 1, 2 HAVING count(*) > 1)"""))

# R-D13-5 phần legacy.
out["amenity"] = one(f"""
SELECT count_if(deleted_at IS NULL) AS live_n,
       count_if(deleted_at IS NULL AND load_origin = 'LEGACY_INIT') AS legacy_live_n,
       count_if(deleted_at IS NULL AND load_origin = 'LEGACY_INIT' AND category_group IS NULL) AS legacy_cg_null_n,
       (SELECT count_if(deleted_at IS NULL) FROM {T['amenity']}_bak_20261211) AS bak_live_n
FROM {T['amenity']}""")
out["amenity"].update(one(f"""
SELECT count(*) AS dup_key_n FROM (SELECT poi_id, amenity_group, amenity, lang FROM {T['amenity']}
  GROUP BY 1, 2, 3, 4 HAVING count(*) > 1)"""))

# R-D13-4 (c): nhãn loại của dòng LEGACY_INIT có mã loại 'other'.
out["label_other"] = {r["kind"]: int(r["n"]) for r in spark.sql(f"""
SELECT CASE WHEN m.business_category_label IS NULL THEN 'null'
            WHEN m.business_category_label = 'other' THEN 'other' ELSE 'legacy_label' END AS kind, count(*) AS n
FROM {T['ml']} m JOIN {T['info']} i USING (poi_id)
WHERE m.deleted_at IS NULL AND m.load_origin = 'LEGACY_INIT' AND i.business_category = 'other'
GROUP BY 1""").collect()}

# K3. So từng cột giữa version trước và sau RUN: cột nào đổi, bao nhiêu dòng. Chỉ đếm.
VERS = {
    "gld_init": {"info": (2, 3), "ml": (3, 4), "amenity": (2, 3)},
    "gld": {"info": (3, 4), "ml": (35, 36), "review": (20, 21), "amenity": (3, 4)},  # v_pre, v_post của RUN 7.2
}[SCOPE]
PKS = {"info": ["poi_id"], "ml": ["poi_id", "lang"], "review": ["review_id"], "amenity": ["poi_id", "amenity_group", "amenity", "lang"]}
out["version_diff"] = {}
for k, (va, vb) in VERS.items():
    o = spark.sql(f"SELECT * FROM {T[k]} VERSION AS OF {int(va)}")
    n = spark.sql(f"SELECT * FROM {T[k]} VERSION AS OF {int(vb)}")
    cols = [c for c in n.columns if c in o.columns and c not in PKS[k]]
    j = o.alias("o").join(n.alias("n"), PKS[k])
    r = j.agg(F.count(F.lit(1)).alias("_matched"),
              *[F.sum((~F.col(f"o.{c}").eqNullSafe(F.col(f"n.{c}"))).cast("long")).alias(c) for c in cols]).first().asDict()
    out["version_diff"][k] = {"versions": [va, vb], "old_n": o.count(), "new_n": n.count(), "matched_n": r.pop("_matched"),
                              "changed_by_column": {c: v for c, v in r.items() if v},
                              "cols_added": [c for c in n.columns if c not in o.columns],
                              "cols_removed": [c for c in o.columns if c not in n.columns]}

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
