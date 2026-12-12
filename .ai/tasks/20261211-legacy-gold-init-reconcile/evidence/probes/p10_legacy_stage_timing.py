# Môi trường: Fabric DEV (sgr_visitvn_dev). Chỉ PLAN, không ghi bảng.
# Mục đích (D-05): đo thời gian từng stage và từng action Spark của NB_SETUP_LEGACY_GOLD_POI mà không sửa notebook
#   trong repo. Kết quả là đầu vào cho kế hoạch tối ưu (persist, gom count, shuffle partitions, UDF).
# Cách dùng:
#   1. Trên Fabric, tạo bản copy tạm của NB_SETUP_LEGACY_GOLD_POI, đặt tên NB_TMP_P10_TIMING (cùng workspace).
#   2. Trong bản copy, cell lgpparams: p_mode = "PLAN", p_scope = "gld_init" (lần 2: "gld"),
#      p_target_ws = "sgr_visitvn_dev", p_pin_json = "".
#   3. Chèn MỘT cell mới ngay sau cell lgplib (%run NB_LIB_TRANSFORM_SLV_GLD), dán toàn bộ file này vào.
#   4. Run all. Cuối cùng có dòng bắt đầu bằng "P10_TIMING". Chép dòng đó (JSON) cho Main.
#      Không cần chép summary của notebook (giống PLAN thường).
#   5. Xoá bản copy NB_TMP_P10_TIMING sau khi đo xong.
# RUN không đo bằng probe này (RUN ghi bảng đích). Mốc RUN trước tối ưu = thời lượng các lần chạy cũ trong Fabric
#   Monitor hub (xem evidence/plan.md); mốc RUN sau tối ưu = RUN 7.1/7.2/7.3 của phạm vi A.
# session_to_probe_s = từ lúc Spark context khởi động tới cell probe (khởi động session + %run lib).
# Output chỉ có tên stage, tên hàm, số dòng trong cell và thời gian (giây). Không có dữ liệu POI.
import json
import sys
import time

from pyspark.sql import DataFrame, SparkSession

if globals().get("p_mode") != "PLAN":
    raise RuntimeError("p10 chỉ chạy với p_mode = 'PLAN'")

P10_WALL0 = time.time()
P10 = {"t0": time.monotonic(),"events": [], "stage_first": {}, "depth": 0, "orig": {}}
_PROBE_FILE = sys._getframe().f_code.co_filename


def _caller():
    f = sys._getframe(2)
    while f is not None:
        fn = f.f_code.co_filename
        if fn != _PROBE_FILE and "pyspark" not in fn and "py4j" not in fn:
            return f.f_code.co_name, f.f_lineno
        f = f.f_back
    return "?", 0


def _wrap(owner, name, kind):
    orig = getattr(owner, name)
    P10["orig"][(owner, name)] = orig

    def wrapper(*args, **kwargs):
        if P10["depth"] > 0:  # first() -> collect(): chỉ đo lớp ngoài cùng
            return orig(*args, **kwargs)
        st = str(globals().get("stage", "setup"))
        start = time.monotonic()
        P10["stage_first"].setdefault(st, start - P10["t0"])
        fn, line = _caller()
        P10["depth"] += 1
        try:
            return orig(*args, **kwargs)
        finally:
            P10["depth"] -= 1
            P10["events"].append((st, kind, fn, line, time.monotonic() - start))
    setattr(owner, name, wrapper)


def p10_report():
    total = time.monotonic() - P10["t0"]
    order = sorted(P10["stage_first"].items(), key=lambda kv: kv[1])
    wall = {}
    for i, (st, t) in enumerate(order):
        end = order[i + 1][1] if i + 1 < len(order) else total
        wall[st] = round(end - t, 2)
    per = {}
    for st, kind, fn, line, dt in P10["events"]:
        d = per.setdefault(st, {"actions": 0, "action_s": 0.0, "by_kind": {}})
        d["actions"] += 1
        d["action_s"] = round(d["action_s"] + dt, 2)
        k = d["by_kind"].setdefault(kind, [0, 0.0])
        k[0] += 1
        k[1] = round(k[1] + dt, 2)
    top = sorted(P10["events"], key=lambda e: -e[4])[:25]
    conf = {}
    for key in ("spark.sql.shuffle.partitions", "spark.sql.adaptive.enabled",
                "spark.sql.adaptive.coalescePartitions.enabled", "spark.executor.instances",
                "spark.dynamicAllocation.maxExecutors", "spark.native.enabled"):
        try:
            conf[key] = spark.conf.get(key)
        except Exception:  # noqa: BLE001
            conf[key] = None
    try:
        conf["defaultParallelism"] = spark.sparkContext.defaultParallelism
    except Exception:  # noqa: BLE001
        conf["defaultParallelism"] = None
    # Thời gian từ lúc Spark context khởi động tới khi cell p10 chạy (khởi động session + cell lgplib/%run).
    try:
        session_to_probe_s = round(P10_WALL0 - spark.sparkContext.startTime / 1000.0, 2)
    except Exception:  # noqa: BLE001
        session_to_probe_s = None
    return {"p10": "stage_timing", "scope": globals().get("p_scope"), "mode": globals().get("p_mode"),
            "session_to_probe_s": session_to_probe_s,
            "total_s_from_probe": round(total, 2), "stage_wall_s": wall, "stage_actions": per,
            "top_actions": [{"stage": s, "kind": k, "func": f, "line": ln, "s": round(dt, 2)} for s, k, f, ln, dt in top],
            "conf": conf}


def _restore():
    for (owner, name), orig in P10["orig"].items():
        setattr(owner, name, orig)
    P10["orig"].clear()


for _owner, _name, _kind in ((DataFrame, "count", "count"), (DataFrame, "collect", "collect"),
                             (DataFrame, "first", "first"), (DataFrame, "take", "take"),
                             (DataFrame, "toPandas", "toPandas"), (SparkSession, "sql", "sql")):
    _wrap(_owner, _name, _kind)

# notebook.exit ở cuối lgpmain dừng mọi cell sau đó: in báo cáo trước rồi mới exit.
try:
    _orig_exit = notebookutils.notebook.exit

    def _exit_with_report(value=None, *a, **k):
        try:
            print("P10_TIMING " + json.dumps(p10_report(), default=str))
        finally:
            _restore()
        return _orig_exit(value, *a, **k)

    notebookutils.notebook.exit = _exit_with_report
    print("p10: đã gắn đo thời gian; báo cáo in khi notebook exit")
except Exception as _exc:  # noqa: BLE001
    print(f"p10: không gắn được notebook.exit ({type(_exc).__name__}). Trong bản copy, xoá dòng cuối "
          "notebookutils.notebook.exit(...) của lgpmain rồi thêm cell cuối: print('P10_TIMING ' + json.dumps(p10_report(), default=str))")
