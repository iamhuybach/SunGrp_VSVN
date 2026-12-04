# Fabric DEV — R8 RECOMPUTE rồi R9 chỉ đọc. Không xoá. Không bật lịch.
# Dán cả file vào một cell Python rồi Run.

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
    ("R8 ENR_15M", "NB_00_ORCHES_SLV_TO_ENR", {
        "p_pl_name": "PL_VV_TRANS_SLV_TO_ENR_15M",
        "p_max_parallel": "2", "p_node_timeout_min": "15",
        "p_dag_timeout_min": "25", "p_lock_timeout_min": "35",
    }),
    ("R8 GLD_30M", "NB_00_ORCHES_SLV_TO_GLD", {
        "p_pl_name": "PL_VV_TRANS_SLV_TO_GLD_30M",
        "p_max_parallel": "3", "p_node_timeout_min": "20",
        "p_dag_timeout_min": "45", "p_lock_timeout_min": "90",
    }),
    ("R8 GLD_1H", "NB_00_ORCHES_SLV_TO_GLD", {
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
SELECT trg_tbl, status, inserted_rows, updated_rows, deactivated_rows, qg_json, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '""" + exec_id + """'
  AND (COALESCE(inserted_rows, 0) <> 0 OR COALESCE(updated_rows, 0) <> 0
       OR COALESCE(deactivated_rows, 0) <> 0 OR status NOT IN ('SUCCESS', 'NO_DATA'))
ORDER BY trg_tbl
LIMIT 50
""")

print("\n==== R9 ====")
show("LEGACY live", """
SELECT 'gld_srv_poi_info' AS tbl, COUNT(*) AS live_legacy_rows, COUNT(DISTINCT poi_id) AS live_legacy_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_review', COUNT(*), COUNT(DISTINCT poi_id)
FROM lh_vv_gold.dbo.gld_srv_poi_review WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
""")
show("info LEGACY orphan count", """
SELECT COUNT(*) AS orphan_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
""")
show("review non-LEGACY orphan", """
SELECT COUNT(*) AS live_rows, COUNT(DISTINCT r.poi_id) AS poi
FROM lh_vv_gold.dbo.gld_srv_poi_review r
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON r.poi_id = p.poi_id
WHERE r.deleted_at IS NULL AND COALESCE(r.load_origin, '') <> 'LEGACY_INIT'
""")
show("google media orphan", """
SELECT COUNT(DISTINCT m.poi_id) AS orphan_poi, COUNT(*) AS live_rows
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
""")
show("gallery live for former leak poi", """
SELECT COALESCE(load_origin, '(null)') AS load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery
WHERE deleted_at IS NULL AND poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72'
GROUP BY 1
""")
show("child orphan rows", """
WITH p AS (SELECT poi_id FROM lh_vv_silver.dbo.slv_3p_poi)
SELECT 'slv_3p_poi_address' AS trg_tbl, COUNT(*) AS orphan_rows
FROM lh_vv_silver.dbo.slv_3p_poi_address c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_contact', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_contact c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_price', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_price c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_opening_hours', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_opening_hours c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_rating', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_rating c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_amenity', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_amenity c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_review', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_review c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
UNION ALL SELECT 'slv_3p_poi_media', COUNT(*) FROM lh_vv_silver.dbo.slv_3p_poi_media c LEFT ANTI JOIN p ON c.poi_id = p.poi_id
ORDER BY trg_tbl
""")
print("==== R8 R9 xong. Giữ lịch tắt. ====")
