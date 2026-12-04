# Fabric DEV — R6 xoá rồi R7 kiểm tra. Người dùng đã nói "đồng ý xoá" ngày 2026-12-04.
# Dán cả file vào một cell Python rồi Run. Lịch bốn pipeline vẫn tắt.
# Không RESTORE ctrl_cdc_state. Không xoá slv_3p_poi và slv_3p_poi_address.
# Nếu một số đếm lệch, script dừng trước câu xoá tiếp theo.

V_P = 5
V_STATE = 68
TABLES = (
    ("slv_3p_poi_contact", 9, 271),
    ("slv_3p_poi_price", 8, 271),
    ("slv_3p_poi_opening_hours", 8, 271),
    ("slv_3p_poi_rating", 8, 271),
    ("slv_3p_poi_amenity", 8, 271),
    ("slv_3p_poi_review", 8, 5),
    ("slv_3p_poi_media", 9, 10),
)

def show(title, sql):
    print("\n==== " + title + " ====")
    df = spark.sql(sql)
    df.show(50, truncate=False)
    return df

def latest(table):
    return spark.sql("DESCRIBE HISTORY " + table).limit(1).collect()[0]

def deleted_count(row):
    metrics = row["operationMetrics"]
    if metrics is None:
        return None
    if isinstance(metrics, dict):
        return int(metrics.get("numTargetRowsDeleted", -1))
    text = str(metrics)
    key = "numTargetRowsDeleted -> "
    if key not in text:
        return None
    return int(text.split(key, 1)[1].split(",", 1)[0].split("}", 1)[0].strip())

def require_parent_version():
    row = latest("lh_vv_silver.dbo.slv_3p_poi")
    version = int(row["version"])
    print("slv_3p_poi version=" + str(version) + " operation=" + str(row["operation"]))
    if version != V_P:
        raise SystemExit("DỪNG. slv_3p_poi version " + str(version) + " khác " + str(V_P))

print("==== Khoá ====")
locks = show("K1", """
SELECT watermark_id, status, lock_exec_id
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN (
  'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M',
  'wm_transform_brz_3rd_crawler_poi_stream')
""").collect()
for row in locks:
    if row["lock_exec_id"] not in (None, "") or row["status"] == "RUNNING":
        raise SystemExit("DỪNG. Khoá chưa trống: " + row["watermark_id"])

require_parent_version()
parent_count = spark.sql("SELECT COUNT(*) AS n FROM lh_vv_silver.dbo.slv_3p_poi").collect()[0]["n"]
print("n_P=" + str(parent_count))

show("R6 precheck orphan_rows", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_contact' AS trg_tbl, COUNT(*) AS orphan_rows
FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*)
FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
ORDER BY trg_tbl
""")
got = {r["trg_tbl"]: int(r["orphan_rows"]) for r in spark.sql("""
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_contact' AS trg_tbl, COUNT(*) AS orphan_rows
FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
""").collect()}
for name, _version, expect in TABLES:
    if got.get(name) != expect:
        raise SystemExit("DỪNG trước xoá. " + name + " orphan_rows=" + str(got.get(name)) + " kỳ vọng " + str(expect))

parent_state = spark.sql("""
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi),
o AS (
  SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_review
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_media
)
SELECT COUNT(*) AS n
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN (SELECT poi_id FROM o LEFT ANTI JOIN p ON o.poi_id = p.poi_id) s ON t.entity_key = s.poi_id
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.trg_tbl = 'slv_3p_poi'
""").collect()[0]["n"]
print("parent state rows=" + str(parent_state))
if int(parent_state) != 271:
    raise SystemExit("DỪNG trước xoá. State slv_3p_poi = " + str(parent_state) + ", kỳ vọng 271")

for name, version, expect in TABLES:
    require_parent_version()
    print("\n==== DELETE " + name + " VERSION AS OF " + str(version) + " ====")
    spark.sql("""
MERGE INTO lh_vv_silver.dbo.{name} AS t
USING (
  SELECT DISTINCT c.poi_id
  FROM lh_vv_silver.dbo.{name} VERSION AS OF {version} c
  LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON c.poi_id = p.poi_id
) AS s
ON t.poi_id = s.poi_id
WHEN MATCHED THEN DELETE
""".format(name=name, version=version))
    row = latest("lh_vv_silver.dbo." + name)
    removed = deleted_count(row)
    print(name + " version=" + str(row["version"]) + " operation=" + str(row["operation"]) + " deleted=" + str(removed))
    if str(row["operation"]) != "MERGE" or removed != expect:
        raise SystemExit("DỪNG. " + name + " deleted " + str(removed) + " kỳ vọng " + str(expect))

print("\n==== DELETE ctrl_cdc_state ====")
spark.sql("""
CREATE OR REPLACE TEMP VIEW orphan_state_keys AS
WITH o AS (
  SELECT poi_id, CAST(NULL AS STRING) AS row_key, CAST(NULL AS STRING) AS trg_tbl
  FROM lh_vv_silver.dbo.slv_3p_poi_contact VERSION AS OF 9
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_price VERSION AS OF 8
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours VERSION AS OF 8
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_rating VERSION AS OF 8
  UNION ALL SELECT poi_id, NULL, NULL FROM lh_vv_silver.dbo.slv_3p_poi_amenity VERSION AS OF 8
  UNION ALL SELECT poi_id, review_id, 'slv_3p_poi_review' FROM lh_vv_silver.dbo.slv_3p_poi_review VERSION AS OF 8
  UNION ALL SELECT poi_id, media_dedup_key, 'slv_3p_poi_media' FROM lh_vv_silver.dbo.slv_3p_poi_media VERSION AS OF 9
), orphan AS (
  SELECT o.* FROM o LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON o.poi_id = p.poi_id
)
SELECT DISTINCT poi_id AS entity_key, CAST(NULL AS STRING) AS trg_tbl FROM orphan
UNION
SELECT DISTINCT row_key, trg_tbl FROM orphan WHERE row_key IS NOT NULL
""")
before = spark.sql("""
SELECT COUNT(*) AS n
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
""").collect()[0]["n"]
print("state rows before delete=" + str(before))
if int(before) < 271:
    raise SystemExit("DỪNG. State khớp ít hơn 271")
spark.sql("""
MERGE INTO lh_vv_ctrl.dbo.ctrl_cdc_state AS t
USING orphan_state_keys AS s
ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
   AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
WHEN MATCHED THEN DELETE
""")
row = latest("lh_vv_ctrl.dbo.ctrl_cdc_state")
removed = deleted_count(row)
print("ctrl_cdc_state version=" + str(row["version"]) + " deleted=" + str(removed))
if removed != int(before):
    raise SystemExit("DỪNG. State deleted " + str(removed) + " khác " + str(before))

print("\n==== R7 ====")
require_parent_version()
after = spark.sql("SELECT COUNT(*) AS n FROM lh_vv_silver.dbo.slv_3p_poi").collect()[0]["n"]
print("slv_3p_poi count before=" + str(parent_count) + " after=" + str(after))
if int(after) != int(parent_count):
    raise SystemExit("DỪNG. slv_3p_poi count đổi")
show("R7 orphan query", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_address' AS trg_tbl, COUNT(*) AS orphan_rows,
       COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) AS null_poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
ORDER BY trg_tbl
""")
show("R7 state left", """
SELECT COUNT(*) AS state_rows_left
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN orphan_state_keys s
  ON t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.entity_key = s.entity_key
 AND (s.trg_tbl IS NULL OR t.trg_tbl = s.trg_tbl)
""")
print("==== R6 R7 xong. Giữ lịch tắt. Chưa RECOMPUTE. ====")
