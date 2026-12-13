# p03_final_checks.py — R5, R6 và "Kiểm tra log và watermark" của runbook. CHỈ ĐỌC. Notebook tạm gắn lh_vv_gold.
# Chạy sau lần RUN ép thứ hai (R5). Điền EXEC_ID2 = exec_id của lần đó (dòng log "Bắt đầu node ...").
# In: K-NODE lần hai, lịch sử Delta từ version 4, khoá luồng, 10 dòng log node gần nhất (K-DUR), watermark cạnh.
# Ra: JSON VSVN_FINAL -> evidence/results/r11_node_run2.json và r13_log_lock.json. Quyết định: R5, R6, log/khoá/lịch sử.
import json
EXEC_ID2 = ""
FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
CTRL = "lh_vv_ctrl.dbo"
assert EXEC_ID2, "điền EXEC_ID2"

rows = spark.sql(f"SELECT * FROM {CTRL}.ctrl_log_table_run WHERE exec_id = '{EXEC_ID2}' AND trg_tbl = 'gld_srv_poi_info'").collect()
assert len(rows) == 1, f"cần đúng 1 dòng log, thấy {len(rows)}"
r = rows[0].asDict()
qg = json.loads(r["qg_json"] or "{}")
out = {"run2": {k: r[k] for k in ("exec_id", "status", "entity_rows", "inserted_rows", "updated_rows", "deactivated_rows",
                                   "duration_ms", "trg_version", "started_at", "error_message")}
                | {"mode": qg.get("mode"), "force": qg.get("force"), "warns": qg.get("warns"),
                   "is_active_false_kept": (qg.get("metrics") or {}).get("is_active_false_kept"),
                   "pins": {fq: int(x["v"]) for fq, x in json.loads(r["src_versions_json"] or "{}").items()}}}
out["history"] = [{"version": int(h["version"]), "operation": h["operation"], "meta": h["userMetadata"]}
                  for h in spark.sql(f"DESCRIBE HISTORY {FQ}").where("version >= 4").orderBy("version").collect()]
out["lock"] = [x.asDict() for x in spark.sql(f"""SELECT status, lock_exec_id, CAST(lock_at AS STRING) AS lock_at, last_run_id
FROM {CTRL}.ctrl_mng_watermark WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M'""").collect()]
out["log"] = [x.asDict() for x in spark.sql(f"""
SELECT exec_id, status, get_json_object(qg_json, '$.mode') AS mode, get_json_object(qg_json, '$.force') AS forced,
       inserted_rows, updated_rows, deactivated_rows, trg_version, duration_ms,
       get_json_object(qg_json, '$.metrics.is_active_false_kept') AS is_active_false_kept,
       get_json_object(qg_json, '$.warns') AS warns, CAST(started_at AS STRING) AS started_at
FROM {CTRL}.ctrl_log_table_run WHERE trg_tbl = 'gld_srv_poi_info' ORDER BY started_at DESC LIMIT 10""").collect()]
out["edge_watermarks"] = [x.asDict() for x in spark.sql(f"""
SELECT watermark_id, last_src_version, status, last_run_id, CAST(updated_at AS STRING) AS updated_at
FROM {CTRL}.ctrl_mng_watermark WHERE watermark_id LIKE 'wm\\_e\\_\\_gld\\_srv\\_poi\\_info\\_\\_%'
ORDER BY watermark_id LIMIT 50""").collect()]

print("===== BEGIN VSVN_FINAL =====")
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print("===== END VSVN_FINAL =====")
