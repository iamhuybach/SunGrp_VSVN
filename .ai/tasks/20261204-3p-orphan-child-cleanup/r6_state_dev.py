# Fabric DEV — chỉ xoá ctrl_cdc_state còn lại sau R6.
# Bảy bảng con đã xoá. Không MERGE lại các bảng đó.
# Không đọc VERSION AS OF. Không RESTORE ctrl_cdc_state.
# Dán cả file vào một cell Python rồi Run. Lịch vẫn tắt.

def show(title, sql):
    print("\n==== " + title + " ====")
    df = spark.sql(sql)
    df.show(50, truncate=False)
    return df

def latest(table):
    return spark.sql("DESCRIBE HISTORY " + table).limit(1).collect()[0]

def deleted_count(row):
    metrics = row["operationMetrics"]
    if isinstance(metrics, dict):
        return int(metrics.get("numTargetRowsDeleted", -1))
    text = str(metrics)
    key = "numTargetRowsDeleted -> "
    if key not in text:
        return None
    return int(text.split(key, 1)[1].split(",", 1)[0].split("}", 1)[0].strip())

parent = latest("lh_vv_silver.dbo.slv_3p_poi")
parent_n = spark.sql("SELECT COUNT(*) AS n FROM lh_vv_silver.dbo.slv_3p_poi").collect()[0]["n"]
print("slv_3p_poi version=" + str(parent["version"]) + " count=" + str(parent_n))
if int(parent["version"]) != 5 or int(parent_n) != 22765:
    raise SystemExit("DỪNG. slv_3p_poi không còn là version 5 / 22765 dòng")

show("orphan rows now", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_contact' AS trg_tbl, COUNT(*) AS orphan_rows
FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_address', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
ORDER BY trg_tbl
""")

spark.sql("""
SELECT t.entity_key
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON t.entity_key = p.poi_id
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.trg_tbl = 'slv_3p_poi'
""").createOrReplaceTempView("orphan_poi_keys")
n_keys = spark.sql("SELECT COUNT(*) AS n FROM orphan_poi_keys").collect()[0]["n"]
print("orphan parent state keys=" + str(n_keys))
if int(n_keys) != 271:
    raise SystemExit("DỪNG. Số khoá state slv_3p_poi = " + str(n_keys) + ", kỳ vọng 271")

show("state rows by trg_tbl for those 271 keys", """
SELECT t.trg_tbl, COUNT(*) AS state_rows
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_poi_keys k ON t.entity_key = k.entity_key
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream'
GROUP BY t.trg_tbl
ORDER BY t.trg_tbl
""")
before = spark.sql("""
SELECT COUNT(*) AS n
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_poi_keys k ON t.entity_key = k.entity_key
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream'
""").collect()[0]["n"]
print("state rows to delete=" + str(before))

spark.sql("""
MERGE INTO lh_vv_ctrl.dbo.ctrl_cdc_state AS t
USING orphan_poi_keys AS s
ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
WHEN MATCHED THEN DELETE
""")
row = latest("lh_vv_ctrl.dbo.ctrl_cdc_state")
removed = deleted_count(row)
print("ctrl_cdc_state version=" + str(row["version"]) + " operation=" + str(row["operation"]) + " deleted=" + str(removed))
if removed != int(before):
    raise SystemExit("DỪNG. deleted " + str(removed) + " khác " + str(before))

left = spark.sql("""
SELECT COUNT(*) AS n
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_poi_keys k ON t.entity_key = k.entity_key
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream'
""").collect()[0]["n"]
print("state rows left for those keys=" + str(left))
if int(left) != 0:
    raise SystemExit("DỪNG. Còn state của các khoá mồ côi")
print("==== State xoá xong. Giữ lịch tắt. Chưa RECOMPUTE. ====")
