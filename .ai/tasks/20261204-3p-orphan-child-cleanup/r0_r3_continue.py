# Fabric DEV — tiếp R2/R3. Không chèn config lại, không xoá silver.
# Hai cạnh slv_3p_poi đã có (ctrl_mng_pipeline_config version 39).
# Dán cả file vào một cell Python, rồi Run.
# Lịch bốn pipeline vẫn tắt. Hai notebook cổng cha đã publish.

def show(title, sql):
    print("\n==== " + title + " ====")
    df = spark.sql(sql)
    df.show(50, truncate=False)
    return df

show("R0.2 count info LEGACY orphan", """
SELECT COUNT(*) AS orphan_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
""")

args = {
    "p_pl_name": "PL_VV_TRANS_SLV_TO_GLD_30M",
    "p_run_id": "",
    "p_max_parallel": "3",
    "p_node_timeout_min": "20",
    "p_dag_timeout_min": "45",
    "p_lock_timeout_min": "90",
    "p_force_nodes": "",
    "p_history_limit": "1000",
    "p_non_data_ops": "",
    "useRootDefaultLakehouse": True,
}
for mode in ("PLAN", "DRY_RUN", "RUN"):
    print("\n==== NB_00 GLD_30M " + mode + " ====")
    call = dict(args)
    call["p_mode"] = mode
    out = notebookutils.notebook.run("NB_00_ORCHES_SLV_TO_GLD", 3600, call)
    print(out)
    if mode == "PLAN":
        continue
    latest = show("L2 latest " + mode, """
SELECT exec_id, pl_name, run_mode, status, tbl_total_count, tbl_success_count,
       tbl_failed_count, tbl_no_data_count, started_at, ended_at, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M'
ORDER BY started_at DESC
LIMIT 1
""").collect()
    if not latest:
        print("Không có ctrl_log_run cho " + mode)
        continue
    exec_id = str(latest[0]["exec_id"]).replace("'", "")
    show("L1 " + mode + " " + exec_id, """
SELECT trg_tbl, status, inserted_rows, updated_rows, deactivated_rows, trg_version, qg_json, error_message
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '""" + exec_id + """'
ORDER BY trg_tbl
LIMIT 50
""")

print("\n==== R3 sau RUN ====")
show("R3 LEGACY_INIT live", """
SELECT 'gld_srv_poi_info' AS tbl, COUNT(*) AS live_legacy_rows, COUNT(DISTINCT poi_id) AS live_legacy_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_review', COUNT(*), COUNT(DISTINCT poi_id)
FROM lh_vv_gold.dbo.gld_srv_poi_review WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
""")
show("R3 info LEGACY orphan count", """
SELECT COUNT(*) AS orphan_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
""")
show("R3 review non-LEGACY orphan", """
SELECT r.poi_id, r.load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON r.poi_id = p.poi_id
WHERE r.deleted_at IS NULL AND COALESCE(r.load_origin, '') <> 'LEGACY_INIT'
GROUP BY r.poi_id, r.load_origin
ORDER BY r.poi_id
LIMIT 50
""")
show("R3 google media orphan", """
SELECT COUNT(DISTINCT m.poi_id) AS orphan_poi, COUNT(*) AS live_rows
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
""")
print("\n==== XONG. Giữ lịch tắt. Chưa xoá silver. ====")
