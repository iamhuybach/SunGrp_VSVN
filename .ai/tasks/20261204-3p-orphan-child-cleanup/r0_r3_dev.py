# Fabric DEV — R0 đến R3 của runtime-runbook.md.
# Dán cả file vào một cell Python của notebook Fabric DEV, rồi Run.
# Trước khi Run:
#   1. Tắt lịch PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00,
#      PL_VV_TRANS_SLV_TO_ENR_15M, PL_VV_TRANS_SLV_TO_GLD_30M,
#      PL_VV_TRANS_SLV_TO_GLD_1H. Chờ hoặc huỷ run đang chạy.
#   2. Publish NB_GLD_SRV_POI_REVIEW và NB_SLV_POI_MEDIA_INFO (bản có cổng cha) lên DEV.
# Script không xoá silver, không chạy ENR/GLD_1H, không bật lại lịch.
# Gửi lại toàn bộ output. Tối đa 50 dòng mỗi bảng. Chỉ UUID và số đếm.

def show(title, sql):
    print("\n==== " + title + " ====")
    df = spark.sql(sql)
    df.show(50, truncate=False)
    return df

def must_free(title, sql):
    rows = show(title, sql).collect()
    bad = []
    for row in rows:
        locked = row["lock_exec_id"] is not None and str(row["lock_exec_id"]) != ""
        running = row["status"] == "RUNNING"
        if locked or running:
            bad.append(row["watermark_id"])
    if bad:
        raise SystemExit("DỪNG trước khi ghi. Khoá chưa trống: " + ", ".join(bad))
    return rows

def must_empty(title, sql):
    df = show(title, sql)
    n = df.count()
    if n:
        raise SystemExit("DỪNG trước khi ghi. Còn run RUNNING: " + str(n))
    return df

print("==== R0 mốc, chỉ đọc ====")

show("R0.1 LEGACY_INIT live", """
SELECT 'gld_srv_poi_info' AS tbl, COUNT(*) AS live_legacy_rows, COUNT(DISTINCT poi_id) AS live_legacy_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_review', COUNT(*), COUNT(DISTINCT poi_id)
FROM lh_vv_gold.dbo.gld_srv_poi_review WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
""")

show("R0.2 info LEGACY_INIT orphan poi_id", """
SELECT DISTINCT i.poi_id
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
ORDER BY 1
LIMIT 50
""")

show("R0.3 review live non-LEGACY orphan", """
SELECT r.poi_id, r.load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON r.poi_id = p.poi_id
WHERE r.deleted_at IS NULL AND COALESCE(r.load_origin, '') <> 'LEGACY_INIT'
GROUP BY r.poi_id, r.load_origin
ORDER BY r.poi_id
LIMIT 50
""")

show("R0.4 media orphan by source_name", """
SELECT m.source_name, COUNT(DISTINCT m.poi_id) AS orphan_poi, COUNT(*) AS live_rows
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL
GROUP BY m.source_name
ORDER BY m.source_name
""")

show("R0.5 google orphan poi_id", """
SELECT DISTINCT m.poi_id
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
ORDER BY 1
LIMIT 50
""")

show("R0.6 gallery of google orphan poi", """
WITH g AS (
  SELECT DISTINCT m.poi_id
  FROM lh_vv_silver.dbo.slv_poi_media_info m
  LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
  WHERE m.deleted_at IS NULL AND m.source_name = 'google'
)
SELECT COALESCE(gg.load_origin, '(null)') AS load_origin, COUNT(*) AS live_rows, COUNT(DISTINCT gg.poi_id) AS poi
FROM lh_vv_gold.dbo.gld_srv_poi_media_gallery gg
LEFT SEMI JOIN g ON gg.poi_id = g.poi_id
WHERE gg.deleted_at IS NULL
GROUP BY 1
""")

show("R0.7 LEGACY review rows of R0.2 poi", """
SELECT r.poi_id, COUNT(*) AS live_legacy_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
WHERE r.load_origin = 'LEGACY_INIT' AND r.deleted_at IS NULL
  AND r.poi_id IN (
    SELECT i.poi_id
    FROM lh_vv_gold.dbo.gld_srv_poi_info i
    LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
    WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
  )
GROUP BY r.poi_id
ORDER BY r.poi_id
""")

legacy_ids = [r["poi_id"] for r in spark.sql("""
SELECT DISTINCT i.poi_id
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
LIMIT 50
""").collect()]
google_ids = [r["poi_id"] for r in spark.sql("""
SELECT DISTINCT m.poi_id
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
LIMIT 50
""").collect()]

def sql_in(ids):
    if not ids:
        return "NULL"
    return ", ".join("'" + x.replace("'", "") + "'" for x in ids)

print("\n==== R0.8 chạy riêng trên PostgreSQL DEV, schema apps ====")
print("""
SELECT COUNT(*) AS live_review_leak
FROM apps.srv_poi_review
WHERE poi_id = '55b1a432-428e-a792-b9c2-f85147b7fa72' AND deleted_at IS NULL;

SELECT poi_id, COUNT(*) AS live_gallery
FROM apps.srv_poi_media_gallery
WHERE poi_id IN (""" + sql_in(google_ids) + """) AND is_active AND deleted_at IS NULL
GROUP BY poi_id ORDER BY poi_id;

SELECT poi_id, COUNT(*) AS live_review
FROM apps.srv_poi_review
WHERE poi_id IN (""" + sql_in(legacy_ids) + """) AND deleted_at IS NULL
GROUP BY poi_id ORDER BY poi_id;

SELECT COUNT(*) AS live_info
FROM apps.srv_poi_info
WHERE poi_id IN (""" + sql_in(legacy_ids) + """) AND deleted_at IS NULL;
""")

print("\n==== K1 K2 trước khi ghi ====")
must_free("K1 locks", """
SELECT watermark_id, status, lock_exec_id, lock_at, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_flow__PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00',
                       'wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M',
                       'wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H',
                       'wm_transform_brz_3rd_crawler_poi_stream')
ORDER BY watermark_id
""")
must_empty("K2 running", """
SELECT exec_id, pl_name, src_tbl, status, started_at
FROM lh_vv_ctrl.dbo.ctrl_log_run
WHERE status = 'RUNNING'
  AND (pl_name IN ('PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00', 'PL_VV_TRANS_SLV_TO_ENR_15M',
                   'PL_VV_TRANS_SLV_TO_GLD_30M', 'PL_VV_TRANS_SLV_TO_GLD_1H')
       OR src_tbl = 'brz_3rd_crawler_poi_stream')
ORDER BY started_at DESC
LIMIT 50
""")

show("R2 edges before insert", """
SELECT trg_tbl, pl_name, src_schema, src_tbl, is_active, priority, load_mode, nb_name
FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE trg_tbl IN ('gld_srv_poi_review', 'slv_poi_media_info')
ORDER BY trg_tbl, src_tbl
""")

print("\n==== R2 insert two slv_3p_poi edges ====")
spark.sql("""
INSERT INTO lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
  (id, pl_name, src_schema, src_tbl, trg_schema, trg_tbl, is_active, priority, load_mode, align_path, dedup_order, nb_name)
SELECT COALESCE((SELECT MAX(id) FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config), 0) + t.seq,
       'PL_VV_TRANS_SLV_TO_GLD_30M', 'lh_vv_silver.dbo', 'slv_3p_poi', t.trg_schema, t.trg_tbl,
       1, 1, 'RECOMPUTE', CAST(NULL AS STRING), CAST(NULL AS STRING), t.nb_name
FROM VALUES
  (1, 'lh_vv_gold.dbo', 'gld_srv_poi_review', 'NB_GLD_SRV_POI_REVIEW'),
  (2, 'lh_vv_silver.dbo', 'slv_poi_media_info', 'NB_SLV_POI_MEDIA_INFO')
  AS t(seq, trg_schema, trg_tbl, nb_name)
WHERE NOT EXISTS (
  SELECT 1 FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config c
  WHERE c.pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M' AND c.src_schema = 'lh_vv_silver.dbo'
    AND c.src_tbl = 'slv_3p_poi' AND c.trg_schema = t.trg_schema AND c.trg_tbl = t.trg_tbl)
""")
show("R2 config history", """
DESCRIBE HISTORY lh_vv_ctrl.dbo.ctrl_mng_pipeline_config LIMIT 1
""")
show("R2 edges after insert", """
SELECT trg_tbl, pl_name, src_schema, src_tbl, is_active, priority, load_mode, nb_name
FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE trg_tbl IN ('gld_srv_poi_review', 'slv_poi_media_info')
ORDER BY trg_tbl, src_tbl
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
}
for mode in ("PLAN", "DRY_RUN", "RUN"):
    print("\n==== NB_00 GLD_30M " + mode + " ====")
    call = dict(args)
    call["p_mode"] = mode
    try:
        out = notebookutils.notebook.run("NB_00_ORCHES_SLV_TO_GLD", 3600, call)
        print(out)
    except Exception as exc:
        print("NB_00 FAILED " + mode + ": " + str(exc))
        raise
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
show("R3.1 LEGACY_INIT live", """
SELECT 'gld_srv_poi_info' AS tbl, COUNT(*) AS live_legacy_rows, COUNT(DISTINCT poi_id) AS live_legacy_poi
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
UNION ALL
SELECT 'gld_srv_poi_review', COUNT(*), COUNT(DISTINCT poi_id)
FROM lh_vv_gold.dbo.gld_srv_poi_review WHERE load_origin = 'LEGACY_INIT' AND deleted_at IS NULL
""")
show("R3.2 info LEGACY orphan poi_id", """
SELECT DISTINCT i.poi_id
FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON i.poi_id = p.poi_id
WHERE i.load_origin = 'LEGACY_INIT' AND i.deleted_at IS NULL
ORDER BY 1
LIMIT 50
""")
show("R3.3 review non-LEGACY orphan", """
SELECT r.poi_id, r.load_origin, COUNT(*) AS live_rows
FROM lh_vv_gold.dbo.gld_srv_poi_review r
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON r.poi_id = p.poi_id
WHERE r.deleted_at IS NULL AND COALESCE(r.load_origin, '') <> 'LEGACY_INIT'
GROUP BY r.poi_id, r.load_origin
ORDER BY r.poi_id
LIMIT 50
""")
show("R3.4 google media orphan", """
SELECT m.source_name, COUNT(DISTINCT m.poi_id) AS orphan_poi, COUNT(*) AS live_rows
FROM lh_vv_silver.dbo.slv_poi_media_info m
LEFT ANTI JOIN lh_vv_silver.dbo.slv_3p_poi p ON m.poi_id = p.poi_id
WHERE m.deleted_at IS NULL AND m.source_name = 'google'
GROUP BY m.source_name
""")
print("\n==== XONG R0-R3. Giữ lịch tắt. Chưa xoá silver. ====")
