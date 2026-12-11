# r10 (bước 11, trước DỪNG S4): mọi kiểm tra còn lại sau RUN 10.2 trong một cell PySpark.
# Chạy trong notebook PySpark ở workspace sgr_visitvn_dev (cùng workspace với NB_SETUP_LEGACY_GOLD_POI,
# NB_00_ORCHES_SLV_TO_GLD). Chỉ in số đếm. Dán toàn bộ output (dòng "R10_RESULT") cho Main;
# Main lưu vào evidence/results/r04_legacy.json (mục r10).
#  1. R10: số dòng amenity LEGACY_INIT (srv, init > 0), va chạm khoá với node (0), phân bố mã AD-9.
#  2. Idempotency: chạy lại NB_SETUP_LEGACY_GOLD_POI RUN gld cùng pin của RUN 10.2; kỳ vọng mọi stage
#     NOT_COMMITTED và inserted/updated/deleted = 0. Lệch thì dừng (không chạy bước 3).
#  3. Media tự lành (review vòng 4): dòng media LEGACY_INIT đã xoá mềm mà khoá còn sống ở slv_poi_media_info.
#     Kỳ vọng 0. Khác 0: chạy tay NB_00_ORCHES_SLV_TO_GLD ép node gld_srv_poi_media_gallery (xem bước 3), đo lại.
import json

PINS = {
    "sgr_visitvn_prd_batch": {"poi_master": 11090, "poi_enrichment_display": 8774, "poi_detail": 9401,
                              "poi_review": 69, "poi_rating": 63, "ai_enriched_poi": 14119},
    "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799,
                        "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709},
    "slv_ref_dictionary_amenities": 1,
}
STAGES = ("map", "info", "multi_lang", "review", "media", "amenity")
out = {"errors": []}


def rows(sql):
    return [r.asDict() for r in spark.sql(sql).collect()]


# 1. R10
out["legacy_amenity_n"] = rows("""
SELECT 'srv' t, count(*) n FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE load_origin = 'LEGACY_INIT'
UNION ALL SELECT 'init', count(*) FROM lh_vv_gold.dbo.gld_init_srv_poi_amenity WHERE load_origin = 'LEGACY_INIT'""")
out["collision_n"] = rows("""
SELECT count(*) AS n FROM lh_vv_gold.dbo.gld_srv_poi_amenity g
JOIN lh_vv_silver.dbo.slv_poi_amenity s
  ON s.poi_id = g.poi_id AND s.enum_group_code = g.enum_group_code AND s.enum_code = g.enum_code AND s.lang = g.lang
 AND s.deleted_at IS NULL
WHERE g.load_origin = 'LEGACY_INIT'""")[0]["n"]
out["ad9_code_dist"] = rows("""
SELECT CASE WHEN business_category_code IS NULL THEN 'null'
            WHEN business_category_code <=> business_sector THEN 'fallback' ELSE 'matched' END k,
       count(*) n, count_if(deleted_at IS NOT NULL) deleted_n
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' GROUP BY 1 ORDER BY 1""")
if any(r["n"] == 0 for r in out["legacy_amenity_n"]):
    out["errors"].append("legacy_amenity_n = 0")
if out["collision_n"]:
    out["errors"].append("collision_n > 0")

# 2. Idempotency
# [SỬA 11/12] notebook con gắn default lakehouse khác: useRootDefaultLakehouse (NB_SETUP_LEGACY_GOLD_POI chỉ dùng tên
# bảng đầy đủ <ws>.lh_vv_*.dbo.*, nên không phụ thuộc default lakehouse). Lỗi thì vẫn in R10.
bad = ["not_run"]
try:
    raw = notebookutils.notebook.run("NB_SETUP_LEGACY_GOLD_POI", 7200, {
        "p_mode": "RUN", "p_scope": "gld", "p_target_ws": "sgr_visitvn_dev", "p_pin_json": json.dumps(PINS),
        "useRootDefaultLakehouse": True})
    rerun = json.loads(raw)
    out["rerun_exec_id"] = rerun.get("exec_id")
    out["rerun"] = {s: {k: rerun.get(s, {}).get(k) for k in ("commit", "inserted", "updated", "deleted", "v_pre",
                                                             "v_post", "soft_delete_n", "dup_key_n")} for s in STAGES}
    bad = [s for s, v in out["rerun"].items()
           if v["commit"] == "COMMITTED" or any((v[k] or 0) != 0 for k in ("inserted", "updated", "deleted"))]
    if bad:
        out["errors"].append(f"rerun not idempotent: {bad}")
except Exception as e:
    out["errors"].append(f"rerun error: {type(e).__name__}: {str(e)[:300]}")

# 3. Media tự lành
HEAL_SQL = """
SELECT count(*) AS n FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery g
JOIN lh_vv_silver.dbo.slv_poi_media_info s
  ON s.media_id = g.media_id AND s.poi_id = g.poi_id AND s.deleted_at IS NULL
WHERE g.load_origin = 'LEGACY_INIT' AND g.deleted_at IS NOT NULL"""
out["media_heal_n"] = rows(HEAL_SQL)[0]["n"]
# [SỬA 11/12] Không gọi NB_00_ORCHES_SLV_TO_GLD từ đây (orchestrator chạy node bằng runMultiple, lỗi default lakehouse).
# Khác 0: mở NB_00_ORCHES_SLV_TO_GLD, p_pl_name=PL_VV_TRANS_SLV_TO_GLD_30M, p_force_nodes=gld_srv_poi_media_gallery,
# PLAN rồi RUN; sau đó chạy lại script này (bước 2 khi đó vẫn phải 0 ghi).
if out["media_heal_n"]:
    out["errors"].append("media_heal_n > 0: chạy tay node gold media rồi chạy lại script")

out["status"] = "FAIL" if out["errors"] else "PASS"
print("R10_RESULT " + json.dumps(out, ensure_ascii=False, default=str))
