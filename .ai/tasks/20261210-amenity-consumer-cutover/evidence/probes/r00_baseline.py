# Môi trường: Fabric DEV, một cell PySpark trong notebook bất kỳ gắn lh_vv_silver (truy vấn three-part name). Chỉ đọc.
# Mục đích: baseline trước amcutpy (runtime-runbook.md "Baseline trước khi chạy", B1-B3) + kiểm tra khoá bước 2.
# Kết quả: copy toàn bộ output vào evidence/results/r00_baseline.txt. Chỉ DDL, số đếm, version; không có dòng dữ liệu.
import json

TABLES = [
    "lh_vv_silver.dbo.slv_poi_entity_non_enrich",
    "lh_vv_silver.dbo.slv_poi_amenity",
    "lh_vv_gold.enr.gld_enr_poi_info",
    "lh_vv_gold.dbo.gld_srv_poi_amenity",
    "lh_vv_gold.dbo.gld_init_srv_poi_amenity",
    "lh_vv_gold.dbo.gld_srv_poi_info",
    "lh_vv_gold.dbo.gld_init_srv_poi_info",
    "lh_vv_silver.dbo.ref_dictionary_amenities",
    "lh_vv_silver.dbo.ref_dictionary_place_type",
]
HISTORY = TABLES + ["lh_vv_silver.dbo.slv_ref_dictionary_amenities", "lh_vv_silver.dbo.slv_3p_poi"]
BAK = "_bak_20261210"


def _exists(fq):
    return spark.catalog.tableExists(fq)


print("===== B1. Schema runtime để rollback (Fabric không hỗ trợ SHOW CREATE TABLE cho Delta) =====")
for fq in TABLES:
    if not _exists(fq):
        print(f"-- {fq}: KHÔNG CÓ BẢNG")
        continue
    cols = [(f.name, f.dataType.simpleString().upper() + ("" if f.nullable else " NOT NULL"))
            for f in spark.table(fq).schema.fields]
    detail = spark.sql(f"DESCRIBE DETAIL {fq}").first()
    props = {r["key"]: r["value"] for r in spark.sql(f"SHOW TBLPROPERTIES {fq}").collect()
             if not r["key"].startswith(("delta.checkpoint", "delta.lastCommit", "delta.lastUpdate"))}
    print(json.dumps({"fq": fq, "cols": cols, "partitionColumns": list(detail["partitionColumns"]),
                      "format": detail["format"], "properties": props}, ensure_ascii=False))
    print()

print("===== B2. Số dòng (tổng, live) =====")
counts = {}
for fq in TABLES:
    if not _exists(fq):
        counts[fq] = None
        continue
    cols = {f.name.lower() for f in spark.table(fq).schema.fields}
    live = "count_if(deleted_at IS NULL)" if "deleted_at" in cols else "CAST(NULL AS BIGINT)"
    r = spark.sql(f"SELECT count(*) AS n, {live} AS live FROM {fq}").first()
    counts[fq] = {"n": r["n"], "live": r["live"]}
print(json.dumps(counts, indent=1))

print("===== B3. Phiên bản Delta hiện tại =====")
hist = {}
for fq in HISTORY:
    if not _exists(fq):
        hist[fq] = None
        continue
    r = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
    hist[fq] = {"version": r["version"], "timestamp": str(r["timestamp"]), "operation": r["operation"]}
print(json.dumps(hist, indent=1))

print("===== Kiểm tra trước amcutpy =====")
baks = {fq + BAK: _exists(fq + BAK) for fq in TABLES}
print("backup _bak_20261210 đã tồn tại (kỳ vọng toàn false):", json.dumps(baks, indent=1))
locks = [r.asDict() for r in spark.sql(
    "SELECT watermark_id, status, lock_exec_id, CAST(lock_at AS STRING) AS lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark "
    "WHERE watermark_id IN ('wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M', 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M', "
    "'wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H') ORDER BY watermark_id").collect()]
print("khoá luồng (kỳ vọng lock_exec_id = null cả ba):", json.dumps(locks, indent=1))
edges = [r.asDict() for r in spark.sql(
    "SELECT id, src_tbl, trg_tbl, is_active FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config "
    "WHERE pl_name = 'PL_VV_TRANS_SLV_TO_ENR_15M' AND ("
    "(src_tbl = 'ref_dictionary_amenities' AND trg_tbl = 'slv_poi_amenity') OR "
    "(src_tbl = 'ref_dictionary_place_type' AND trg_tbl = 'slv_poi_entity_non_enrich') OR "
    "(src_tbl = 'slv_poi_amenity' AND trg_tbl = 'gld_enr_poi_info') OR "
    "(src_tbl = 'slv_ref_dictionary_amenities' AND trg_tbl IN ('slv_poi_entity_non_enrich', 'slv_poi_amenity'))) "
    "ORDER BY id").collect()]
print("cạnh sẽ đổi (kỳ vọng PRE: 63/66/78 = 1, 130/131 = 0):", json.dumps(edges, indent=1))
cats = [r["c"] for r in spark.sql(
    "SELECT DISTINCT is_category AS c FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL").collect()]
print("slv_ref_dictionary_amenities is_category live (kỳ vọng [false, true]):", sorted(cats, key=str))

# ===== PostgreSQL DEV (chạy riêng trong psql / client PG, dán kết quả vào cùng file) =====
# SELECT 'srv_poi_amenity' t, count(*) n, count(*) FILTER (WHERE deleted_at IS NOT NULL) deleted_n FROM apps.srv_poi_amenity
# UNION ALL
# SELECT 'srv_poi_info', count(*), count(*) FILTER (WHERE deleted_at IS NOT NULL) FROM apps.srv_poi_info;
