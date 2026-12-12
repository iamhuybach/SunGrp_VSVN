# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view.
# Mục đích (D-26 của task 20261211-d13-label-code-contract): đo các nhóm POI mà quy tắc cover phải xử lý, trước khi thiết kế và làm mốc so sánh sau khi sửa.
# JSON chỉ có số đếm: chép vào evidence/results/r01_cover_before.json.
# "Có ảnh" = blob_url khác NULL và trim khác rỗng.
import json

G = "lh_vv_gold.dbo"


def one(sql):
    return {k: (int(v) if v is not None else None) for k, v in spark.sql(sql).first().asDict().items()}


def version(fq):
    return int(spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()["version"])


out = {"versions": {t: version(f"{G}.{t}") for t in ("gld_srv_poi_media_gallery", "gld_srv_poi_info")}}
MV, IV = out["versions"]["gld_srv_poi_media_gallery"], out["versions"]["gld_srv_poi_info"]

spark.sql(f"""
SELECT poi_id, media_id, blob_url, display_order, coalesce(is_cover, false) AS cov,
       coalesce(load_origin, '') = 'LEGACY_INIT' AS leg,
       coalesce(trim(blob_url), '') <> '' AS img
FROM {G}.gld_srv_poi_media_gallery VERSION AS OF {MV}
WHERE deleted_at IS NULL AND coalesce(is_active, true)""").createOrReplaceTempView("cv_media")

# Một dòng mỗi POI. nc / lc: số cover của node / legacy. nci / lci: cover có ảnh. ni / li: số ảnh có blob_url.
spark.sql("""
SELECT poi_id, count_if(NOT leg) AS node_n, count_if(leg) AS leg_n,
       count_if(cov AND NOT leg) AS nc, count_if(cov AND leg) AS lc,
       count_if(cov AND NOT leg AND img) AS nci, count_if(cov AND leg AND img) AS lci,
       count_if(NOT leg AND img) AS ni, count_if(leg AND img) AS li,
       count(DISTINCT CASE WHEN cov AND img THEN blob_url END) AS cov_blob_n
FROM cv_media GROUP BY poi_id""").createOrReplaceTempView("cv_poi")

# A. 21798 POI hai cover: tách đủ bốn trường hợp có ảnh / không ảnh. Tổng bốn nhóm = multi_n.
out["multi"] = one("""
SELECT count(*) AS multi_n,
       count_if(nci = 0 AND lci > 0) AS node_null_legacy_img_n,
       count_if(nci = 0 AND lci = 0) AS both_null_n,
       count_if(nci > 0 AND lci = 0) AS node_img_legacy_null_n,
       count_if(nci > 0 AND lci > 0) AS both_img_n,
       count_if(nci > 0 AND lci > 0 AND cov_blob_n = 1) AS both_img_same_blob_n
FROM cv_poi WHERE nc + lc > 1""")

# B. Mọi POI có media: cover đích theo quy tắc và các ca mép.
out["all"] = one("""
SELECT count(*) AS poi_with_media_n,
       count_if(ni > 0) AS pick_node_n,
       count_if(ni = 0 AND li > 0) AS pick_legacy_n,
       count_if(ni = 0 AND li > 0 AND node_n > 0) AS pick_legacy_poi_has_node_media_n,
       count_if(ni + li = 0) AS no_image_n,
       count_if(ni + li = 0 AND nc + lc > 0) AS no_image_has_cover_n,
       count_if(nc > 0 AND nci = 0 AND ni > 0) AS node_cover_null_other_node_img_n,
       count_if(ni = 0 AND li > 0 AND lci = 0) AS legacy_cover_null_other_legacy_img_n,
       count_if(nc + lc = 1 AND nci + lci = 0 AND ni + li > 0) AS single_cover_null_other_img_n,
       count_if(nc + lc = 0 AND ni + li > 0) AS no_cover_has_img_n
FROM cv_poi""")

# C. Dòng: chuỗi rỗng, và cột legacy mà node sẽ phải mang theo nếu nhận dòng (kỳ vọng 0).
out["rows"] = one(f"""
SELECT count_if(blob_url IS NOT NULL AND trim(blob_url) = '') AS blank_blob_n,
       count_if(load_origin = 'LEGACY_INIT' AND (display_order IS NOT NULL OR width_px IS NOT NULL OR height_px IS NOT NULL
                OR photographer IS NOT NULL OR photo_api_uri IS NOT NULL OR thumbnail_url IS NOT NULL)) AS legacy_extra_cols_n
FROM {G}.gld_srv_poi_media_gallery VERSION AS OF {MV} WHERE deleted_at IS NULL""")

# D. info so với quy tắc: API compact và feature đọc cover_id, cover_blob_url của info.
out["info"] = one(f"""
SELECT count(*) AS info_live_n,
       count_if(NOT i.leg AND i.no_img AND p.ni = 0 AND p.li > 0) AS node_info_null_legacy_avail_n,
       count_if(NOT i.leg AND i.no_img AND p.ni > 0) AS node_info_null_node_avail_n,
       count_if(i.leg AND p.ni > 0) AS legacy_info_node_pick_n,
       count_if(i.cover_id IS NOT NULL AND i.no_img) AS info_cover_id_without_blob_n
FROM (SELECT poi_id, cover_id, coalesce(load_origin, '') = 'LEGACY_INIT' AS leg, coalesce(trim(cover_blob_url), '') = '' AS no_img
      FROM {G}.gld_srv_poi_info VERSION AS OF {IV} WHERE deleted_at IS NULL) i
LEFT JOIN cv_poi p ON p.poi_id = i.poi_id""")

# E. Dạng blob_url theo chủ dòng và nguồn: API trả nguyên giá trị làm file_key, nên node và legacy phải cùng dạng.
# Chỉ đếm, không in URL. query_n > 0: có thể là URL ký (hết hạn, chứa bí mật).
out["blob_form"] = [r.asDict() for r in spark.sql(f"""
SELECT CASE WHEN load_origin = 'LEGACY_INIT' THEN 'LEGACY_INIT' ELSE 'NODE' END AS owner, source_name,
       count(*) AS img_n, count_if(lower(trim(blob_url)) LIKE 'http%') AS absolute_url_n,
       count_if(blob_url LIKE '%?%') AS query_n, count_if(blob_url <> trim(blob_url)) AS untrimmed_n,
       count(DISTINCT CASE WHEN lower(trim(blob_url)) LIKE 'http%' THEN parse_url(trim(blob_url), 'HOST') END) AS host_n
FROM {G}.gld_srv_poi_media_gallery VERSION AS OF {MV}
WHERE deleted_at IS NULL AND coalesce(trim(blob_url), '') <> '' GROUP BY 1, 2 ORDER BY 1, 2""").collect()]

m = out["multi"]
out["multi_split_ok"] = m["multi_n"] == (m["node_null_legacy_img_n"] + m["both_null_n"]
                                         + m["node_img_legacy_null_n"] + m["both_img_n"])
print(json.dumps(out, ensure_ascii=False, indent=1))
