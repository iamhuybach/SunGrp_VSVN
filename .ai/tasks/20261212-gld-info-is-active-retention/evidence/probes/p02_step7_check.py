# p02_step7_check.py — runbook bước 7 và R4. CHỈ ĐỌC. Chạy trong notebook tạm gắn lh_vv_gold, không chạy trong notebook node.
# PHASE = "BEFORE": trước khi RUN node. In khoá luồng và head_version (= v_before_run). Đạt khi lock_exec_id NULL, head = 5.
# PHASE = "AFTER": sau khi RUN node. Điền EXEC_ID (dòng log "Bắt đầu node ...") và V_BEFORE_RUN từ lần BEFORE.
#   In K-NODE, history, R4 (v_before_run -> trg_version) và chuỗi p_pinned_json cho lần chạy lại (R5).
# Ra: AFTER -> evidence/results/r09_node_run1.json và r10_retention.json. Quyết định: R3, R4 của runbook.
import json
PHASE = "BEFORE"
EXEC_ID = ""          # AFTER: exec_id của lần RUN bước 7
V_BEFORE_RUN = None   # AFTER: head_version in ra ở BEFORE
FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
WID = "wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M"

lock = [r.asDict() for r in spark.sql(f"""SELECT status, lock_exec_id, CAST(lock_at AS STRING) AS lock_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark WHERE watermark_id = '{WID}'""").collect()]
hist = [{"version": int(h["version"]), "operation": h["operation"], "meta": h["userMetadata"]}
        for h in spark.sql(f"DESCRIBE HISTORY {FQ} LIMIT 4").collect()]
out = {"phase": PHASE, "lock": lock, "head_version": hist[0]["version"], "history": hist}

if PHASE == "AFTER":
    assert EXEC_ID and V_BEFORE_RUN is not None, "điền EXEC_ID và V_BEFORE_RUN"
    rows = spark.sql(f"""SELECT * FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '{EXEC_ID}' AND trg_tbl = 'gld_srv_poi_info'""").collect()
    assert len(rows) == 1, f"cần đúng 1 dòng log, thấy {len(rows)}"
    r = rows[0].asDict()
    qg = json.loads(r["qg_json"] or "{}")
    pins = {fq: int(x["v"]) for fq, x in json.loads(r["src_versions_json"] or "{}").items()}
    out["k_node"] = ({k: r[k] for k in ("exec_id", "status", "entity_rows", "inserted_rows", "updated_rows", "deactivated_rows",
                                         "duration_ms", "trg_version", "started_at", "ended_at", "error_message")}
                     | {"mode": qg.get("mode"), "force": qg.get("force"), "blocks": qg.get("blocks"), "warns": qg.get("warns"),
                        "metrics": qg.get("metrics"), "pins": pins})
    v_after = r["trg_version"]
    out["v_before_run"], out["v_after_run"] = int(V_BEFORE_RUN), v_after
    if v_after is not None:
        out["r4"] = spark.sql(f"""
WITH a AS (SELECT poi_id, is_active, load_origin FROM {FQ} VERSION AS OF {int(V_BEFORE_RUN)}),
b AS (SELECT poi_id, is_active, load_origin FROM {FQ} VERSION AS OF {int(v_after)})
SELECT count_if(a.is_active = false) AS false_before_n,
       count_if(a.is_active = false AND NOT (b.is_active <=> false)) AS lost_false_n,
       count_if(NOT (a.is_active <=> false) AND b.is_active = false) AS gained_false_n,
       count_if(a.is_active = false AND a.load_origin = 'LEGACY_INIT' AND b.load_origin IS NULL) AS takeover_false_n
FROM a LEFT JOIN b ON a.poi_id = b.poi_id""").first().asDict()
    out["p_pinned_json_r5"] = json.dumps(pins)

print("===== BEGIN VSVN_STEP7 =====")
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print("===== END VSVN_STEP7 =====")
