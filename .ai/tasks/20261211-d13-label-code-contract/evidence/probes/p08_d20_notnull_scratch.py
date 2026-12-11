# Môi trường: Fabric DEV, một cell PySpark trong notebook bất kỳ gắn lh_vv_silver (cùng runtime Spark với NB_CREATE_DDL).
# Mục đích: SPARK-001 (review vòng 3). Chứng minh Delta trên Fabric hỗ trợ ALTER COLUMN ... SET NOT NULL và DROP NOT NULL,
#   và xem có nâng protocol (minReader/minWriter, tableFeatures) hay không. Chạy TRƯỚC d20nnpy (runbook bước 4b).
# Ghi: chỉ một bảng scratch lh_vv_silver.dbo.tmp_d20_nn_probe_<uuid>, xoá ở finally. Ba bảng thật chỉ được đọc (DESCRIBE DETAIL).
# Kết quả: copy output JSON vào evidence/results/p08_d20_notnull_scratch.json. Không có dữ liệu thật.
import json
import uuid

SCRATCH = f"lh_vv_silver.dbo.tmp_d20_nn_probe_{uuid.uuid4().hex[:12]}"
REAL = ["lh_vv_silver.dbo.slv_enr_poi_info_multi_lang", "lh_vv_silver.dbo.slv_enr_poi_destination",
        "lh_vv_gold.dbo.gld_srv_poi_multi_lang"]


def _proto(fq):
    d = spark.sql(f"DESCRIBE DETAIL {fq}").first().asDict()
    return {"minReaderVersion": d.get("minReaderVersion"), "minWriterVersion": d.get("minWriterVersion"),
            "tableFeatures": sorted(d.get("tableFeatures") or [])}


def _nullable(fq, col):
    return [f.nullable for f in spark.table(fq).schema.fields if f.name == col][0]


out = {"scratch": SCRATCH, "real_protocol": {fq: _proto(fq) for fq in REAL}, "steps": {}}
try:
    spark.sql(f"CREATE TABLE {SCRATCH} (poi_id STRING, lang STRING) USING DELTA")
    spark.sql(f"INSERT INTO {SCRATCH} VALUES ('a', 'en')")
    out["steps"]["proto_before"] = _proto(SCRATCH)
    spark.sql(f"ALTER TABLE {SCRATCH} ALTER COLUMN poi_id SET NOT NULL")
    out["steps"]["set_not_null_nullable"] = _nullable(SCRATCH, "poi_id")      # kỳ vọng False
    out["steps"]["proto_after_set"] = _proto(SCRATCH)
    try:
        spark.sql(f"INSERT INTO {SCRATCH} VALUES (NULL, 'vi')")
        out["steps"]["null_insert_rejected"] = False
    except Exception as exc:  # kỳ vọng lỗi vi phạm NOT NULL
        out["steps"]["null_insert_rejected"] = True
        out["steps"]["null_insert_error"] = type(exc).__name__ + ": " + str(exc).splitlines()[0][:200]
    spark.sql(f"MERGE INTO {SCRATCH} t USING (SELECT 'b' AS poi_id, 'vi' AS lang) s ON t.poi_id = s.poi_id "
              "WHEN NOT MATCHED THEN INSERT *")
    out["steps"]["merge_after_set_ok"] = spark.table(SCRATCH).count() == 2
    spark.sql(f"ALTER TABLE {SCRATCH} ALTER COLUMN poi_id DROP NOT NULL")
    out["steps"]["drop_not_null_nullable"] = _nullable(SCRATCH, "poi_id")     # kỳ vọng True
    spark.sql(f"INSERT INTO {SCRATCH} VALUES (NULL, 'ko')")
    out["steps"]["null_insert_after_drop_ok"] = True
    out["steps"]["proto_after_drop"] = _proto(SCRATCH)
except Exception as exc:
    out["error"] = type(exc).__name__ + ": " + str(exc).splitlines()[0][:300]
finally:
    spark.sql(f"DROP TABLE IF EXISTS {SCRATCH}")
    out["scratch_dropped"] = not spark.catalog.tableExists(SCRATCH)

s = out["steps"]
out["pass"] = (s.get("set_not_null_nullable") is False and s.get("null_insert_rejected") is True
               and s.get("merge_after_set_ok") is True and s.get("drop_not_null_nullable") is True
               and s.get("null_insert_after_drop_ok") is True and "error" not in out and out["scratch_dropped"])
print(json.dumps(out, ensure_ascii=False, indent=1))
