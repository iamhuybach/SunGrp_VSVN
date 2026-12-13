# p01_apply_postcheck_shape.py — GATE-002 (review vòng 3). CHỈ ĐỌC: không MERGE, không lấy khoá, không ghi bảng nào.
# Môi trường: Fabric DEV, notebook NB_CREATE_DDL, CÙNG phiên Spark.
# Điều kiện: vừa chạy cell actkeeppy với ACTION = "PLAN" (đủ PINS_JSON, EXPECT_OLD_INACTIVE_N) và PLAN ra ok = true.
#   Cell này dùng lại view actkeep_src và các biến INFO_FQ, SET_COLS, _one, _head của actkeeppy.
# Cách chạy: thêm một cell tạm ngay dưới actkeeppy, dán file này, chạy riêng cell đó. Xoá cell sau khi chạy, không lưu notebook.
# Đo: đúng dạng truy vấn hậu kiểm APPLY (NB_CREATE_DDL actkeeppy _apply, phần sau MERGE) trên hai version kề nhau
#   HEAD-1 / HEAD thay cho v_before / v_apply, cộng phép join nguồn của MERGE (apply_sql) ở dạng SELECT.
# Ra: JSON VSVN_P01 -> evidence/results/r15_gate002_probe.json. Quyết định: GATE-002 (APPLY < 5400 s, không lỗi, không spill lớn).
import json, time, urllib.request

try:
    spark.table("actkeep_src")
except Exception as e:
    raise RuntimeError("thiếu view actkeep_src: chạy actkeeppy ACTION = 'PLAN' trong cùng phiên trước") from e
sc = spark.sparkContext
GROUP = f"gate002_p01_{int(time.time())}"
V_APPLY = _head()
V_BEFORE = V_APPLY - 1
src_n = spark.table("actkeep_src").count()
others = [c for c in spark.table(INFO_FQ).columns if c.lower() not in SET_COLS + ("poi_id",)]
same = " AND ".join(f"a.`{c}` <=> b.`{c}`" for c in others)

Q = {
    # Phần đọc của MERGE (apply_sql): target join actkeep_src, điều kiện WHEN MATCHED. Không ghi.
    "merge_source_join": f"""SELECT count(*) AS merge_match_n, count_if(t.load_origin IS NULL AND NOT (t.is_active <=> false)) AS merge_update_n
FROM {INFO_FQ} t JOIN actkeep_src s ON t.poi_id = s.poi_id""",
    # Đúng câu hậu kiểm của _apply, với v_before = HEAD-1, v_apply = HEAD.
    "postcheck_two_versions": f"""
SELECT count_if(NOT (a.is_active <=> b.is_active)) AS flag_changed_n,
       count_if(NOT (a.is_active <=> b.is_active) AND b.is_active <=> false) AS updated_n,
       count_if(NOT (a.updated_at <=> b.updated_at)) AS touched_n,
       count_if(NOT ({same})) AS other_col_changed_n
FROM (SELECT /*+ BROADCAST(s) */ t.* FROM {INFO_FQ} VERSION AS OF {V_BEFORE} t JOIN actkeep_src s ON t.poi_id = s.poi_id) a
JOIN (SELECT /*+ BROADCAST(s) */ t.* FROM {INFO_FQ} VERSION AS OF {V_APPLY} t JOIN actkeep_src s ON t.poi_id = s.poi_id) b
  ON a.poi_id = b.poi_id""",
    # Như _apply: đọc operationMetrics của commit qua DESCRIBE HISTORY (DataFrame, không phải SQL con).
    "postcheck_history_metrics": lambda: {"has_metrics": bool(
        spark.sql(f"DESCRIBE HISTORY {INFO_FQ}").where(f"version = {V_APPLY}").select("operationMetrics").first()[0])},
    "postcheck_candidate_left": f"""SELECT count(*) AS candidate_left_n FROM {INFO_FQ} t JOIN actkeep_src s ON t.poi_id = s.poi_id
WHERE t.load_origin IS NULL AND NOT (t.is_active <=> false)""",
}

out = {"probe": "p01_apply_postcheck_shape", "v_before": V_BEFORE, "v_apply": V_APPLY, "actkeep_src_n": src_n,
       "group": GROUP, "queries": {}}
T0 = time.time()
for name, sql in Q.items():
    sc.setJobGroup(f"{GROUP}:{name}", f"GATE-002 p01 {name}", interruptOnCancel=False)
    t = time.time()
    try:
        row = sql() if callable(sql) else spark.sql(sql).first().asDict()
        out["queries"][name] = {"elapsed_s": round(time.time() - t, 1), "result": row}
    except Exception as e:  # ghi lỗi, đi tiếp để vẫn có số đo
        out["queries"][name] = {"elapsed_s": round(time.time() - t, 1), "error": str(e)[:300]}
sc.setJobGroup("", "", interruptOnCancel=False)
out["total_s"] = round(time.time() - T0, 1)

# Số đo stage. Ưu tiên REST của Spark UI; không gọi được thì dùng statusTracker (chỉ có số task) và đọc Spark UI bằng tay.
def _rest(path):
    with urllib.request.urlopen(f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}/{path}", timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

stage_keys = ("inputBytes", "shuffleReadBytes", "shuffleWriteBytes", "memoryBytesSpilled", "diskBytesSpilled",
              "numFailedTasks", "numTasks", "executorRunTime")
try:
    jobs = [j for j in _rest("jobs") if str(j.get("jobGroup") or "").startswith(GROUP)]
    agg = {}
    for j in jobs:
        q = j["jobGroup"].split(":", 1)[1]
        a = agg.setdefault(q, {k: 0 for k in stage_keys} | {"jobs": 0, "failed_jobs": 0, "failed_stages": 0, "stages": 0})
        a["jobs"] += 1
        a["failed_jobs"] += int(j.get("status") == "FAILED")
        for sid in j.get("stageIds", []):
            for s in _rest(f"stages/{sid}"):
                a["stages"] += 1
                a["failed_stages"] += int(s.get("status") == "FAILED")
                for k in stage_keys:
                    a[k] += int(s.get(k) or 0)
    execs = _rest("allexecutors")
    out["stage_metrics_source"] = "rest"
    out["stage_metrics"] = agg
    out["executors"] = {
        "n": len(execs),
        "failed_tasks": sum(int(x.get("failedTasks") or 0) for x in execs),
        "removed_n": sum(1 for x in execs if not x.get("isActive", True)),
        "max_memory_bytes": max((int(x.get("maxMemory") or 0) for x in execs), default=0),
        "peak_jvm_heap_bytes": max((int((x.get("peakMemoryMetrics") or {}).get("JVMHeapMemory") or 0) for x in execs), default=0),
        "peak_onheap_execution_bytes": max((int((x.get("peakMemoryMetrics") or {}).get("OnHeapExecutionMemory") or 0)
                                            for x in execs), default=0),
    }
except Exception as e:
    tr = sc.statusTracker()
    agg = {}
    for name in Q:
        a = {"jobs": 0, "stages": 0, "numTasks": 0, "numFailedTasks": 0}
        for jid in tr.getJobIdsForGroup(f"{GROUP}:{name}"):
            info = tr.getJobInfo(jid)
            a["jobs"] += 1
            for sid in (info.stageIds if info else []):
                st = tr.getStageInfo(sid)
                if st:
                    a["stages"] += 1
                    a["numTasks"] += st.numTasks
                    a["numFailedTasks"] += st.numFailedTasks
        agg[name] = a
    out["stage_metrics_source"] = f"statusTracker (REST lỗi: {str(e)[:150]})"
    out["stage_metrics"] = agg
    out["manual"] = ("Đọc Spark UI tab Jobs, lọc mô tả 'GATE-002 p01': input, shuffle read/write, spill memory/disk "
                     "của từng query; tab Executors: peak memory, executor bị mất")

print("===== BEGIN VSVN_P01 =====")
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print("===== END VSVN_P01 =====")
