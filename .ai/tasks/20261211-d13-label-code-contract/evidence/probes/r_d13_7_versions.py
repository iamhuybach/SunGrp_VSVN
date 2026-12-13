# R-D13-7 mục 2: ảnh chụp version Delta, watermark cạnh và khoá flow. Chỉ đọc. Chạy trong một cell PySpark (Fabric DEV)
# trước PLAN bước 5 (tag = "before"), sau mỗi RUN ("after_5", "after_6a", "after_6b", và "after_5b" ... nếu chạy ép lần hai).
# Output chỉ gồm tên bảng, version, trạng thái, số dòng: không có dữ liệu POI.
import json

TAG = "before"  # đổi theo lần chụp

TABLES = (
    "lh_vv_silver.dbo.slv_ref_dictionary_amenities",
    "lh_vv_silver.dbo.slv_poi_entity_non_enrich",
    "lh_vv_silver.dbo.slv_poi_amenity",
    "lh_vv_gold.enr.gld_enr_poi_info",
    "lh_vv_gold.dbo.gld_srv_poi_info",
    "lh_vv_gold.dbo.gld_srv_poi_multi_lang",
    "lh_vv_gold.dbo.gld_srv_poi_amenity",
    "lh_vv_gold.dbo.gld_srv_poi_media_gallery",
)
NODES = ("slv_poi_amenity", "gld_srv_poi_info", "gld_srv_poi_multi_lang", "gld_srv_poi_amenity")
FLOWS = ("PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H")
WM = "lh_vv_ctrl.dbo.ctrl_mng_watermark"

versions = {}
for fq in TABLES:
    if not spark.catalog.tableExists(fq):
        versions[fq] = None
        continue
    h = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
    versions[fq] = {"version": int(h["version"]), "op": h["operation"], "ts": str(h["timestamp"])}

names = ", ".join(f"'{n}'" for n in NODES)
wm_e = [r.asDict() for r in spark.sql(
    f"SELECT trg_tbl, src_tbl, status, last_src_version, CAST(last_success_at AS STRING) AS last_success_at "
    f"FROM {WM} WHERE substr(watermark_id, 1, 6) = 'wm_e__' AND trg_tbl IN ({names}) ORDER BY trg_tbl, src_tbl").collect()]

flows = ", ".join(f"'wm_flow__{p}'" for p in FLOWS)
locks = [r.asDict() for r in spark.sql(
    f"SELECT watermark_id, status, lock_exec_id, CAST(updated_at AS STRING) AS updated_at "
    f"FROM {WM} WHERE watermark_id IN ({flows}) ORDER BY watermark_id").collect()]

print(json.dumps({"r_d13_7_versions": TAG, "versions": versions, "wm_e": wm_e, "flow_locks": locks},
                 ensure_ascii=False, default=str))
