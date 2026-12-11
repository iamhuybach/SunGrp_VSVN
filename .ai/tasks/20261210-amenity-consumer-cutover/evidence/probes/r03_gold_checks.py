# Môi trường: Fabric DEV, một cell PySpark. Chỉ đọc. Chạy sau khi GLD_30M và GLD_1H SUCCESS.
# Mục đích: R8-R9 (runtime-runbook.md "Kiểm tra kết quả") + trạng thái lần chạy node gold + số dòng theo load_origin.
# Kết quả: copy toàn bộ output vào evidence/results/r03_gold_checks.txt. Chỉ số đếm; không dữ liệu cá nhân.
import json

print("===== Lần chạy gần nhất của node gold =====")
for r in spark.sql(
    "SELECT trg_tbl, exec_id, status, CAST(started_at AS STRING) s, CAST(ended_at AS STRING) e "
    "FROM (SELECT *, row_number() OVER (PARTITION BY trg_tbl ORDER BY started_at DESC) rn "
    "FROM lh_vv_ctrl.dbo.ctrl_log_table_run WHERE trg_tbl IN ('gld_srv_poi_info', 'gld_srv_poi_amenity')) "
    "WHERE rn = 1 ORDER BY trg_tbl").collect():
    print(json.dumps(r.asDict(), ensure_ascii=False))

CHECKS = [
    ("Số dòng gold theo load_origin (live / đã xoá)",
     """SELECT 'gld_srv_poi_info' t, coalesce(load_origin, 'NODE') o, count_if(deleted_at IS NULL) live, count_if(deleted_at IS NOT NULL) deleted
FROM lh_vv_gold.dbo.gld_srv_poi_info GROUP BY 1, 2
UNION ALL
SELECT 'gld_srv_poi_amenity', coalesce(load_origin, 'NODE'), count_if(deleted_at IS NULL), count_if(deleted_at IS NOT NULL)
FROM lh_vv_gold.dbo.gld_srv_poi_amenity GROUP BY 1, 2 ORDER BY 1, 2"""),
    ("gld_srv_poi_info dòng node chưa có business_category_code (live)",
     """SELECT count(*) AS code_null_n FROM lh_vv_gold.dbo.gld_srv_poi_info
WHERE load_origin IS NULL AND deleted_at IS NULL AND business_category_code IS NULL"""),
    ("R8. gld_srv_poi_info dòng node khác entity về business_category / business_category_code (kỳ vọng 0)",
     """SELECT count(*) AS mismatch_n FROM lh_vv_gold.dbo.gld_srv_poi_info g
JOIN lh_vv_silver.dbo.slv_poi_entity_non_enrich e ON e.poi_id = g.poi_id AND e.deleted_at IS NULL
WHERE g.load_origin IS NULL AND g.deleted_at IS NULL
  AND NOT (g.business_category <=> e.business_category AND g.business_category_code <=> e.business_category_code)"""),
    ("R9. gld_srv_poi_amenity dòng node EXCEPT slv_poi_amenity live, hai chiều (kỳ vọng 0 và 0)",
     """WITH g AS (SELECT poi_id, business_sector, enum_group_code, enum_code, lang, amenity_group, enum_label
           FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE load_origin IS NULL AND deleted_at IS NULL),
     s AS (SELECT poi_id, business_sector, enum_group_code, enum_code, lang, amenity_group, enum_label
           FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL)
SELECT (SELECT count(*) FROM (SELECT * FROM g EXCEPT SELECT * FROM s)) AS gold_not_silver,
       (SELECT count(*) FROM (SELECT * FROM s EXCEPT SELECT * FROM g)) AS silver_not_gold"""),
]

for label, sql in CHECKS:
    print(f"\n===== {label} =====")
    for r in spark.sql(sql).collect():
        print(json.dumps(r.asDict(), ensure_ascii=False, default=str))
