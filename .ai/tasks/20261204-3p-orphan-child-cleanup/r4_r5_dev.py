# Fabric DEV — R4 baseline rồi R5 chỉ đọc. Không xoá.
# Lịch bốn pipeline vẫn tắt. Dán cả file vào một cell Python rồi Run.
# Nếu orphan_poi lệch 0/271/271/271/271/271/1/1 thì dừng và gửi output. Chưa nói "đồng ý xoá".

def show(title, sql):
    print("\n==== " + title + " ====")
    df = spark.sql(sql)
    df.show(50, truncate=False)
    return df

def run_nb(title, name, args):
    print("\n==== " + title + " ====")
    out = notebookutils.notebook.run(name, 3600, args)
    print(out)
    return show("L2 " + title, """
SELECT exec_id, pl_name, run_mode, status, tbl_total_count, tbl_success_count,
       tbl_failed_count, tbl_no_data_count, started_at, ended_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE pl_name = '""" + args["p_pl_name"] + """'
ORDER BY started_at DESC
LIMIT 1
""")

common = {
    "p_run_id": "",
    "p_mode": "RUN",
    "p_force_nodes": "",
    "p_history_limit": "1000",
    "p_non_data_ops": "",
    "useRootDefaultLakehouse": True,
}
runs = [
    ("R4 ENR_15M", "NB_00_ORCHES_SLV_TO_ENR", {
        "p_pl_name": "PL_VV_TRANS_SLV_TO_ENR_15M",
        "p_max_parallel": "2", "p_node_timeout_min": "15",
        "p_dag_timeout_min": "25", "p_lock_timeout_min": "35",
    }),
    ("R4 GLD_30M", "NB_00_ORCHES_SLV_TO_GLD", {
        "p_pl_name": "PL_VV_TRANS_SLV_TO_GLD_30M",
        "p_max_parallel": "3", "p_node_timeout_min": "20",
        "p_dag_timeout_min": "45", "p_lock_timeout_min": "90",
    }),
    ("R4 GLD_1H", "NB_00_ORCHES_SLV_TO_GLD", {
        "p_pl_name": "PL_VV_TRANS_SLV_TO_GLD_1H",
        "p_max_parallel": "3", "p_node_timeout_min": "20",
        "p_dag_timeout_min": "45", "p_lock_timeout_min": "90",
    }),
]
for title, name, extra in runs:
    call = dict(common)
    call.update(extra)
    latest = run_nb(title, name, call).collect()
    if not latest:
        continue
    exec_id = str(latest[0]["exec_id"]).replace("'", "")
    show("L1 " + title + " " + exec_id, """
SELECT trg_tbl, status, inserted_rows, updated_rows, deactivated_rows, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '""" + exec_id + """'
ORDER BY trg_tbl
LIMIT 50
""")

print("\n==== R5 versions, ghi một lần ====")
for table in (
    "lh_vv_silver.dbo.slv_3p_poi",
    "lh_vv_silver.dbo.slv_3p_poi_address",
    "lh_vv_silver.dbo.slv_3p_poi_contact",
    "lh_vv_silver.dbo.slv_3p_poi_price",
    "lh_vv_silver.dbo.slv_3p_poi_opening_hours",
    "lh_vv_silver.dbo.slv_3p_poi_rating",
    "lh_vv_silver.dbo.slv_3p_poi_amenity",
    "lh_vv_silver.dbo.slv_3p_poi_review",
    "lh_vv_silver.dbo.slv_3p_poi_media",
    "lh_vv_ctrl.dbo.ctrl_cdc_state",
):
    row = spark.sql("DESCRIBE HISTORY " + table).limit(1).collect()[0]
    print(table + " version=" + str(row["version"]) + " operation=" + str(row["operation"]))

show("R5 orphan poi by child", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_address' AS trg_tbl, COUNT(*) AS orphan_rows,
       COUNT(DISTINCT c.poi_id) AS orphan_poi,
       COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END) AS null_poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*), COUNT(DISTINCT c.poi_id), COUNT(CASE WHEN c.poi_id IS NULL THEN 1 END)
FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
ORDER BY trg_tbl
""")
show("R5 distinct poi across the five 271 tables", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi),
u AS (
  SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_contact
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_price
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_rating
  UNION SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi_amenity
)
SELECT COUNT(*) AS distinct_orphan_poi_5 FROM u LEFT ANTI JOIN p ON u.poi_id = p.poi_id
""")
show("R5 review and media orphan poi_id", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_review' AS trg_tbl, c.poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
GROUP BY c.poi_id
UNION ALL
SELECT 'slv_3p_poi_media', c.poi_id
FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
GROUP BY c.poi_id
LIMIT 50
""")
show("R5 parent state rows for any child orphan poi", """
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
SELECT COUNT(*) AS orphan_parent_state_rows
FROM lh_vv_ctrl.dbo.ctrl_cdc_state t
JOIN (SELECT poi_id FROM o LEFT ANTI JOIN p ON o.poi_id = p.poi_id) s
  ON t.entity_key = s.poi_id
WHERE t.src_tbl = 'brz_3rd_crawler_poi_stream' AND t.trg_tbl = 'slv_3p_poi'
""")
print("\n==== R5 xong. Nếu số lệch kỳ vọng thì dừng. Chưa xoá. ====")
