FABRIC_NOTEBOOK_NAME = 'NB_LIB_TRANSFORM_SLV_GLD'
FABRIC_NOTEBOOK_KIND = 'library'

# %% cell id=9ff87eee
import json
import random
import re
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

from delta.tables import DeltaTable
from pyspark import StorageLevel
from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F
from pyspark.sql import types as T

try:
    from pyspark.errors import AnalysisException
except ImportError:
    from pyspark.sql.utils import AnalysisException

CTRL_SCHEMA       = "lh_vv_ctrl.dbo"
T_PIPELINE_CONFIG = f"{CTRL_SCHEMA}.ctrl_mng_pipeline_config"
T_WATERMARK       = f"{CTRL_SCHEMA}.ctrl_mng_watermark"
T_LOG_RUN         = f"{CTRL_SCHEMA}.ctrl_log_run"
T_LOG_TABLE_RUN   = f"{CTRL_SCHEMA}.ctrl_log_table_run"

EDGE_LOAD_MODE = "RECOMPUTE"
EDGE_LOAD_MODES = ("RECOMPUTE", "APPEND")
NODE_WRITE_MODE = {"RECOMPUTE": "MERGE", "APPEND": "APPEND"}
APPEND_TECH_COLUMNS = (("created_at", "timestamp"), ("updated_at", "timestamp"))
APPEND_MARKER_KEY = "vv_append"
APPEND_INVALIDATING_OPS = ("RESTORE", "DELETE", "UPDATE", "MERGE", "TRUNCATE", "CREATE OR REPLACE TABLE", "REPLACE TABLE")
RUN_MODES      = ("RUN", "PLAN", "DRY_RUN")
NODE_MODES     = ("RUN", "DRY_RUN")
NODE_OK        = ("SUCCESS", "NO_DATA")
NODE_BAD       = ("FAILED", "SKIPPED", "NOT_RUN")
WATERMARK_COLUMN_EDGE = "commit_ts"

DEFAULT_NON_DATA_OPS = (
    "OPTIMIZE", "VACUUM START", "VACUUM END", "SET TBLPROPERTIES", "UNSET TBLPROPERTIES", "ADD COLUMNS",
    "CHANGE COLUMN", "REPLACE COLUMNS", "UPGRADE PROTOCOL", "ADD CONSTRAINT", "DROP CONSTRAINT", "FSCK",
    "CREATE TABLE", "REORG",
)
OP_ROW_METRICS = {
    "MERGE":                  ("numTargetRowsInserted", "numTargetRowsUpdated", "numTargetRowsDeleted"),
    "UPDATE":                 ("numUpdatedRows",),
    "DELETE":                 ("numDeletedRows",),
    "WRITE":                  ("numOutputRows",),
    "STREAMING UPDATE":       ("numOutputRows",),
    "CREATE TABLE AS SELECT": ("numOutputRows",),
}

TECH_COLUMNS = (("row_hash", "string"), ("created_at", "timestamp"), ("updated_at", "timestamp"),
                ("deleted_at", "timestamp"))
OWNER_COL = "load_origin"
TECH_NAMES = tuple(n for n, _ in TECH_COLUMNS) + ("load_origin",)
TABLE_PROPERTIES = ("'delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true'")

LOCK_TIMEOUT_DEFAULT_MIN = 90
CADENCE_RE = re.compile(r"_(\d+)([MHD])$")
CADENCE_UNIT_MIN = {"M": 1, "H": 60, "D": 1440}
IDENT_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
NEW_LOG_COLUMNS = {T_LOG_TABLE_RUN: ("src_versions_json", "trg_version", "deactivated_rows", "qg_json"),
                   T_LOG_RUN: ("output_versions_json",)}

# %% cell id=649c6944
_LOG_LOCK = threading.Lock()

TRANSIENT_MARKERS = (
    "ConcurrentAppendException", "ConcurrentDeleteReadException", "ConcurrentDeleteDeleteException",
    "ConcurrentTransactionException", "ConcurrentWriteException", "MetadataChangedException",
    "ProtocolChangedException", "TooManyRequestsForCapacity", "Connection reset",
)

class ConfigError(Exception):
    """Cấu hình / tham số sai (cạnh, DAG, khoá, bảng ctrl thiếu cột). Không thử lại."""

class QualityGateError(Exception):
    """Exit QG chặn: không MERGE."""

def utc_now() -> datetime:
    """Giờ UTC không kèm tzinfo (ghi cột TIMESTAMP). Ví dụ: 16:30 giờ VN -> datetime(..., 9, 30)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

def to_bool(value) -> bool:
    """'true' / '1' / 'yes' / True -> True; còn lại False. Ví dụ: to_bool("TRUE") -> True."""
    return str(value).strip().lower() in ("1", "true", "yes", "y")

def split_csv(value) -> list:
    """" a, b ,," -> ["a", "b"]."""
    return [x.strip() for x in str(value or "").split(",") if x.strip()]

def short_error(e: BaseException, limit: int = 4000) -> str:
    """"<TênLỗi>: <nội dung>" cắt còn `limit` ký tự."""
    return f"{type(e).__name__}: {e}"[:limit]

def log(msg: str, level: str = "INFO", node: Optional[str] = None) -> None:
    """In 1 dòng log có giờ UTC, mức, node; an toàn khi nhiều luồng. Ví dụ: [09:41:31][INFO][slv_poi] ok."""
    tag = f"[{datetime.now(timezone.utc):%H:%M:%S}][{level}]" + (f"[{node}]" if node else "")
    with _LOG_LOCK:
        print(f"{tag} {msg}", flush=True)

def is_transient(e: BaseException) -> bool:
    """Lỗi tạm thời (xung đột ghi Delta, capacity bận, mất kết nối) -> nên thử lại."""
    text = f"{type(e).__name__} {e}"
    return any(m in text for m in TRANSIENT_MARKERS)

def with_retry(fn: Callable, label: str, attempts: int = 6, base_s: float = 2.0):
    """Chạy fn(); lỗi tạm thời thì chờ 2s, 4s, 8s... (+0–1s ngẫu nhiên) rồi chạy lại, tối đa `attempts` lần (như lib extract)."""
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as e:
            if i == attempts or not is_transient(e):
                raise
            wait = base_s * 2 ** (i - 1) + random.uniform(0, 1)
            log(f"{label}: lỗi tạm thời, thử lại sau {wait:.0f}s ({i}/{attempts - 1})", "WARN")
            time.sleep(wait)

def is_identifier(name) -> bool:
    """Tên 1 phần hợp lệ: chữ cái đầu, sau đó chữ / số / _. Ví dụ: "slv_poi" -> True, "a-b" -> False."""
    return bool(name) and IDENT_RE.fullmatch(str(name)) is not None

def is_fq_name(name) -> bool:
    """Tên nhiều phần hợp lệ. Ví dụ: "lh_vv_silver.dbo.slv_poi" -> True."""
    return bool(name) and all(is_identifier(p) for p in str(name).split("."))

def quote_name(fq_name: str) -> str:
    """"lh.dbo.t" -> "`lh`.`dbo`.`t`" (ghép vào SQL; tên đã kiểm tra bằng is_fq_name)."""
    return ".".join(f"`{p}`" for p in fq_name.split("."))

def table_exists(fq: str) -> bool:
    """Bảng có tồn tại không (spark.catalog.tableExists, như lib extract)."""
    try:
        return bool(spark.catalog.tableExists(fq))
    except Exception:
        return False

def table_columns(fq: str) -> dict:
    """{tên cột lower: kiểu simpleString} của bảng."""
    return {f.name.lower(): f.dataType.simpleString() for f in spark.table(fq).schema.fields}

def append_rows(table: str, rows: list) -> None:
    """Append list[dict] vào bảng Delta theo đúng schema bảng (thứ tự + kiểu); khoá thiếu -> NULL; thử lại khi xung đột.
    Chép từ lib extract. Ví dụ: append_rows(T_LOG_TABLE_RUN, [{"exec_id": "...", "status": "SUCCESS"}])."""
    if not rows:
        return
    schema = spark.table(table).schema
    df = spark.createDataFrame([tuple(r.get(f.name) for f in schema.fields) for r in rows], schema)
    with_retry(lambda: df.write.format("delta").mode("append").saveAsTable(table), table)

def json_dumps(obj) -> str:
    """JSON gọn, giữ tiếng Việt, khoá sắp xếp (ổn định khi so sánh), datetime -> ISO."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)

def current_notebook_name(default: str = "") -> str:
    """Tên notebook đang chạy (notebookutils.runtime.context), không có thì `default`."""
    try:
        return notebookutils.runtime.context.get("currentNotebookName") or default
    except Exception:
        return default

def cadence_minutes(pl_name: str) -> Optional[int]:
    """Nhịp của pl theo hậu tố tên. Ví dụ: "PL_X_1H" -> 60 ; "PL_X_15M" -> 15 ; "PL_X" -> None."""
    m = CADENCE_RE.search(pl_name or "")
    return int(m.group(1)) * CADENCE_UNIT_MIN[m.group(2)] if m else None

def edge_wm_id(src_tbl: str, trg_tbl: str) -> str:
    """Id dòng watermark của cạnh. Ví dụ: ("slv_3p_poi", "slv_poi") -> "wm_e__slv_poi__slv_3p_poi"."""
    return f"wm_e__{trg_tbl}__{src_tbl}"

def flow_lock_id(pl_name: str) -> str:
    """Id dòng khoá luồng. Ví dụ: "wm_flow__PL_VV_TRANSFORM_SLV_TO_GLD_1H"."""
    return f"wm_flow__{pl_name}"

def require_ctrl_columns() -> None:
    """Bảng ctrl đã có các cột gold-log chưa (NB_CREATE_DDL thêm). Thiếu -> ConfigError (append_rows sẽ bỏ cột âm thầm)."""
    missing = [f"{t}.{c}" for t, cols in NEW_LOG_COLUMNS.items() for c in cols if c.lower() not in table_columns(t)]
    if missing:
        raise ConfigError(f"Bảng ctrl thiếu cột {missing}: chạy cell thêm cột gold-log trong NB_CREATE_DDL trước")

# %% cell id=5217686f
def table_state(fq: str) -> Optional[dict]:
    """Version mới nhất, Delta table id, thời điểm commit. Bảng chưa có -> None.

    Input : fq — "lh_vv_silver.dbo.slv_3p_poi"
    Output: {"version": 12, "table_id": "65f3...", "commit_ts": datetime(...)} | None
    """
    if not table_exists(fq):
        return None
    h = DeltaTable.forName(spark, fq).history(1).select("version", "timestamp").first()
    tid = spark.sql(f"DESCRIBE DETAIL {quote_name(fq)}").select("id").first()[0]
    return {"version": int(h["version"]), "table_id": str(tid) if tid else None, "commit_ts": h["timestamp"]}

def table_history(fq: str, n: int) -> list:
    """n commit mới nhất (version giảm dần).

    Output: [{"version", "operation", "metrics" (dict), "params" (dict), "ts"}]
    """
    rows = (DeltaTable.forName(spark, fq).history(int(n))
            .select("version", "operation", "operationMetrics", "operationParameters", "timestamp").collect())
    return [{"version": int(r["version"]), "operation": r["operation"], "metrics": dict(r["operationMetrics"] or {}),
             "params": dict(r["operationParameters"] or {}), "ts": r["timestamp"]} for r in rows]

def is_data_change(commit: dict, non_data_ops) -> bool:
    """1 commit có làm đổi dữ liệu không. Không chắc -> True (chạy thừa, không bỏ sót).

    Ví dụ: OPTIMIZE -> False ; MERGE numTargetRowsInserted=0, Updated=0, Deleted=0 -> False ;
           WRITE mode Overwrite -> True ; operation NULL (Eventstream) -> True ; RESTORE -> True
    """
    op = (commit.get("operation") or "").strip().upper()
    if not op:
        return True
    if op in non_data_ops:
        return False
    if op == "WRITE" and str((commit.get("params") or {}).get("mode", "")).lower() == "overwrite":
        return True
    keys = OP_ROW_METRICS.get(op)
    if not keys:
        return True
    metrics = commit.get("metrics") or {}
    present = [k for k in keys if k in metrics]
    if not present:
        return True
    try:
        return sum(int(metrics[k] or 0) for k in present) > 0
    except (TypeError, ValueError):
        return True

class HistoryCache:
    """Đọc history mỗi bảng 1 lần / lần chạy; trả commit đổi dữ liệu trong (v_from, v_to].

    history(n) trả n commit mới nhất nên n = version hiện tại - v_from (version Delta liên tục). n > history_limit
    hoặc thiếu version trong khoảng (log đã bị dọn) -> complete = False (người gọi coi là Dirty Edge).
    """

    def __init__(self, non_data_ops, history_limit: int):
        self.non_data_ops = tuple(op.upper() for op in non_data_ops)
        self.limit = int(history_limit)
        self._rows: dict = {}
        self._from: dict = {}

    def changes(self, fq: str, v_from: int, v_to: int, v_current: int) -> tuple:
        """(danh sách version đổi dữ liệu, complete). Ví dụ: (fq, 10, 13, 13) -> ([12], True)."""
        if v_to <= v_from:
            return [], True
        need = v_current - v_from
        if need > self.limit:
            return [], False
        if fq not in self._rows or self._from[fq] > v_from:
            self._rows[fq] = {c["version"]: c for c in table_history(fq, need)}
            self._from[fq] = v_from
        rows = self._rows[fq]
        expected = range(v_from + 1, v_to + 1)
        if any(v not in rows for v in expected):
            return [], False
        return [v for v in expected if is_data_change(rows[v], self.non_data_ops)], True

def read_at(fq: str, version: int) -> DataFrame:
    """Đọc bảng tại version (time travel). Ví dụ: read_at("lh_vv_silver.dbo.slv_3p_poi", 12)."""
    return spark.sql(f"SELECT * FROM {quote_name(fq)} VERSION AS OF {int(version)}")

def read_current(fq: str) -> Optional[DataFrame]:
    """Bản hiện tại của bảng, chưa có bảng -> None."""
    return spark.table(fq) if table_exists(fq) else None

# %% cell id=b3673b19
@dataclass(frozen=True)
class Edge:
    pl_name: str
    src_schema: str
    src_tbl: str
    trg_schema: str
    trg_tbl: str
    nb_name: Optional[str] = None
    load_mode: str = "RECOMPUTE"

    @property
    def src_fq(self) -> str:
        return f"{self.src_schema}.{self.src_tbl}"

    @property
    def trg_fq(self) -> str:
        return f"{self.trg_schema}.{self.trg_tbl}"

    @property
    def wm_id(self) -> str:
        return edge_wm_id(self.src_tbl, self.trg_tbl)

@dataclass
class Dag:
    pl_name: str
    edges: list
    nodes: dict
    order: list
    level: dict
    parents: dict
    children: dict
    external: dict

    def descendants(self, starts) -> set:
        """Mọi hậu duệ (không gồm chính nó) của các node trong `starts`."""
        out, stack = set(), list(starts)
        while stack:
            for c in self.children.get(stack.pop(), ()):
                if c not in out:
                    out.add(c)
                    stack.append(c)
        return out

    def node_by_name(self, name: str) -> Optional[str]:
        """trg_tbl hoặc trg_fq -> trg_fq của node."""
        for fq, n in self.nodes.items():
            if name in (fq, n["name"]):
                return fq
        return None

def load_config_rows() -> list:
    """Cạnh đang active của MỌI pl (cần để kiểm tra 1 node 1 chủ). Cột nb_name tuỳ chọn (chưa có -> NULL).

    Output: list[Edge]
    """
    cols = table_columns(T_PIPELINE_CONFIG)
    if "load_mode" not in cols:
        raise ConfigError(f"{T_PIPELINE_CONFIG} chưa có cột load_mode")
    nb = "nb_name" if "nb_name" in cols else "CAST(NULL AS STRING) AS nb_name"
    rows = spark.sql(f"""
        SELECT pl_name, src_schema, src_tbl, trg_schema, trg_tbl, {nb},
               upper(trim(load_mode)) AS load_mode
        FROM {T_PIPELINE_CONFIG}
        WHERE is_active = 1 AND upper(trim(load_mode)) IN ('RECOMPUTE', 'APPEND')
    """).collect()
    return [Edge(r["pl_name"], r["src_schema"], r["src_tbl"], r["trg_schema"], r["trg_tbl"],
                 (r["nb_name"] or "").strip() or None, (r["load_mode"] or "RECOMPUTE")) for r in rows]

def node_owner(rows: list, trg_fq: str) -> list:
    """Các pl có cạnh active ghi vào node (đúng ra chỉ 1)."""
    return sorted({e.pl_name for e in rows if e.trg_fq == trg_fq})

def build_dag(rows: list, pl_name: str) -> Dag:
    """Dựng DAG của pl từ cạnh active và kiểm tra:
    - tên schema / bảng / notebook hợp lệ; không trùng cạnh; id watermark không trùng;
    - mỗi node của pl chỉ thuộc pl này (§11 chốt 1); node trùng tên bảng khác schema -> lỗi (tên activity runMultiple);
    - không chu trình; node tự đọc chính nó -> lỗi;
    - pl nhanh hơn không được đọc node của pl chậm hơn (nhịp theo hậu tố tên pl);
    - mọi cạnh của 1 node cùng nb_name.
    Lỗi -> ConfigError liệt kê hết.

    Ví dụ: pl có 33 cạnh, 8 node -> Dag(order=[slv_poi_source_map, ...], level={...})
    """
    errs = []
    mine = [e for e in rows if e.pl_name == pl_name]
    if not mine:
        raise ConfigError(f"pl '{pl_name}' không có cạnh active (load_mode IN {EDGE_LOAD_MODES}) trong {T_PIPELINE_CONFIG}")
    for e in mine:
        for part in (e.src_schema, e.trg_schema):
            if not is_fq_name(part):
                errs.append(f"schema không hợp lệ '{part}'")
        for part in (e.src_tbl, e.trg_tbl):
            if not is_identifier(part):
                errs.append(f"tên bảng không hợp lệ '{part}'")
        if e.nb_name and not is_identifier(e.nb_name):
            errs.append(f"nb_name không hợp lệ '{e.nb_name}'")
        if e.src_fq == e.trg_fq:
            errs.append(f"cạnh tự đọc chính nó: {e.trg_fq}")
    seen, wm_ids = set(), {}
    for e in mine:
        k = (e.src_fq, e.trg_fq)
        if k in seen:
            errs.append(f"cạnh trùng {k}")
        seen.add(k)
        if wm_ids.get(e.wm_id, k) != k:
            errs.append(f"id watermark trùng '{e.wm_id}' cho {wm_ids[e.wm_id]} và {k}")
        wm_ids[e.wm_id] = k

    owners = {}
    for e in rows:
        owners.setdefault(e.trg_fq, set()).add(e.pl_name)
    nodes = {}
    for e in mine:
        n = nodes.setdefault(e.trg_fq, {"name": e.trg_tbl, "nb": None, "edges": [], "nb_set": set(), "lm_set": set()})
        n["edges"].append(e)
        n["nb_set"].add(e.nb_name)
        n["lm_set"].add(e.load_mode)
    for fq, n in nodes.items():
        if len(owners[fq]) > 1:
            errs.append(f"node {fq} thuộc nhiều pl đang active: {sorted(owners[fq])}")
        nbs = {x for x in n.pop("nb_set") if x}
        if len(nbs) > 1:
            errs.append(f"node {fq} có nhiều nb_name: {sorted(nbs)}")
        n["nb"] = next(iter(nbs)) if nbs else f"NB_{n['name'].upper()}"
        modes = n.pop("lm_set")
        if len(modes) > 1:
            errs.append(f"node {fq} has edges with more than one load_mode: {sorted(modes)}")
        n["load_mode"] = next(iter(modes))
    names = {}
    for fq, n in nodes.items():
        if n["name"] in names:
            errs.append(f"2 node trùng tên bảng '{n['name']}': {names[n['name']]}, {fq}")
        names[n["name"]] = fq

    parents = {fq: set() for fq in nodes}
    children = {fq: set() for fq in nodes}
    external = {}
    for e in mine:
        if e.src_fq in nodes:
            parents[e.trg_fq].add(e.src_fq)
            children[e.src_fq].add(e.trg_fq)
        else:
            other = sorted(owners.get(e.src_fq, set()))
            external[e.src_fq] = other[0] if other else None
    my_cad = cadence_minutes(pl_name)
    for src, other_pl in external.items():
        if other_pl is None:
            continue
        o_cad = cadence_minutes(other_pl)
        if my_cad is None or o_cad is None:
            log(f"Không đọc được nhịp của {pl_name} / {other_pl} từ hậu tố tên, bỏ qua kiểm tra nhịp cho {src}", "WARN")
        elif o_cad > my_cad:
            errs.append(f"{pl_name} ({my_cad} phút) đọc node {src} của luồng chậm hơn {other_pl} ({o_cad} phút)")

    indeg = {fq: len(parents[fq]) for fq in nodes}
    level = {fq: 0 for fq in nodes}
    queue = sorted(fq for fq, d in indeg.items() if d == 0)
    order = []
    while queue:
        fq = queue.pop(0)
        order.append(fq)
        for c in sorted(children[fq]):
            level[c] = max(level[c], level[fq] + 1)
            indeg[c] -= 1
            if indeg[c] == 0:
                queue.append(c)
    if len(order) != len(nodes):
        errs.append(f"DAG có chu trình: {sorted(set(nodes) - set(order))}")
    if errs:
        raise ConfigError("Cấu hình DAG sai:\n  - " + "\n  - ".join(errs))
    return Dag(pl_name, mine, nodes, order, level, parents, children, external)

# %% cell id=5cd650fc
WM_EDGE_SCHEMA = T.StructType([
    T.StructField("watermark_id", T.StringType()), T.StructField("src_schema", T.StringType()),
    T.StructField("src_tbl", T.StringType()), T.StructField("trg_schema", T.StringType()),
    T.StructField("trg_tbl", T.StringType()), T.StructField("advance", T.BooleanType()),
    T.StructField("last_src_version", T.LongType()), T.StructField("last_src_table_id", T.StringType()),
    T.StructField("watermark_value", T.TimestampType()), T.StructField("status", T.StringType()),
    T.StructField("flow_name", T.StringType()), T.StructField("last_run_id", T.StringType()),
    T.StructField("error_message", T.StringType()),
])

def load_edge_wm(edges: list) -> dict:
    """Dòng watermark của các cạnh, khoá (src_fq, trg_fq). Cạnh chưa có dòng -> không có trong dict (= chưa đọc lần nào).
    Dòng có id đúng nhưng src / trg lệch config -> ConfigError (tránh tiến nhầm cạnh).

    Output: {(src_fq, trg_fq): {"version": 12 | None, "table_id": ..., "ts": ..., "status": ...}}
    """
    ids = {e.wm_id: e for e in edges}
    if not ids:
        return {}
    rows = (spark.table(T_WATERMARK).where(F.col("watermark_id").isin(list(ids)))
            .select("watermark_id", "src_schema", "src_tbl", "trg_schema", "trg_tbl", "last_src_version",
                    "last_src_table_id", "watermark_value", "status").collect())
    out, errs, dup = {}, [], set()
    for r in rows:
        e = ids[r["watermark_id"]]
        k = (e.src_fq, e.trg_fq)
        if (r["src_schema"], r["src_tbl"], r["trg_schema"], r["trg_tbl"]) != (e.src_schema, e.src_tbl, e.trg_schema, e.trg_tbl):
            errs.append(f"{r['watermark_id']}: dòng watermark ({r['src_schema']}.{r['src_tbl']} -> "
                        f"{r['trg_schema']}.{r['trg_tbl']}) lệch config {k}")
        if k in out:
            dup.add(r["watermark_id"])
        v = r["last_src_version"]
        out[k] = {"version": None if v is None else int(v), "table_id": r["last_src_table_id"],
                  "ts": r["watermark_value"], "status": r["status"]}
    if dup:
        errs.append(f"trùng dòng watermark: {sorted(dup)}")
    if errs:
        raise ConfigError("ctrl_mng_watermark sai:\n  - " + "\n  - ".join(errs))
    return out

def edge_status(consumed: Optional[dict], state: Optional[dict], read_version: Optional[int],
                hist: HistoryCache, src_fq: str) -> tuple:
    """Dirty Edge không.

    Input : consumed — dòng watermark của cạnh (load_edge_wm) hoặc None ; state — table_state(src) ;
            read_version — version sẽ đọc (đã chốt / hiện tại) ; hist — HistoryCache
    Output: (dirty: bool, reason: str, versions: list)
    Ví dụ : chưa đọc lần nào -> (True, "NEW_EDGE", []) ; table id khác -> (True, "TABLE_RECREATED", [])
            có MERGE 3 dòng ở v13 sau v12 -> (True, "DATA_CHANGED", [13]) ; chỉ OPTIMIZE -> (False, "MAINTENANCE_ONLY", [])
    """
    if state is None or read_version is None:
        return True, "MISSING_TABLE", []
    if not consumed or consumed.get("version") is None:
        return True, "NEW_EDGE", []
    if consumed.get("table_id") and state.get("table_id") and consumed["table_id"] != state["table_id"]:
        return True, "TABLE_RECREATED", []
    cv = consumed["version"]
    if read_version < cv:
        return True, "VERSION_BACKWARD", []
    if read_version == cv:
        return False, "UNCHANGED", []
    changed, complete = hist.changes(src_fq, cv, read_version, max(read_version, state["version"]))
    if not complete:
        return True, "HISTORY_GAP", []
    if changed:
        return True, "DATA_CHANGED", changed[:20]
    return False, "MAINTENANCE_ONLY", []

def sql_merge_edge_wm(view: str) -> str:
    """Câu MERGE tiến cạnh (tách hàm để test parse). advance = true: ghi version / table id / mốc commit, chỉ tiến không lùi
    (trừ khi bảng bị tạo lại); advance = false: chỉ ghi trạng thái + lỗi. Cạnh chưa có dòng -> INSERT."""
    return f"""
MERGE INTO {quote_name(T_WATERMARK)} AS t
USING {view} AS s
ON t.watermark_id = s.watermark_id
WHEN MATCHED AND s.advance AND (t.last_src_version IS NULL OR t.last_src_table_id IS NULL
                                OR t.last_src_table_id <> s.last_src_table_id
                                OR s.last_src_version >= t.last_src_version) THEN UPDATE SET
    t.last_src_version  = s.last_src_version,
    t.last_src_table_id = s.last_src_table_id,
    t.watermark_column  = '{WATERMARK_COLUMN_EDGE}',
    t.watermark_value   = s.watermark_value,
    t.last_success_at   = current_timestamp(),
    t.status            = s.status,
    t.flow_name         = s.flow_name,
    t.last_run_id       = s.last_run_id,
    t.error_message     = NULL,
    t.updated_at        = current_timestamp()
WHEN MATCHED AND NOT s.advance THEN UPDATE SET
    t.status        = s.status,
    t.last_run_id   = s.last_run_id,
    t.error_message = s.error_message,
    t.updated_at    = current_timestamp()
WHEN NOT MATCHED THEN INSERT
    (watermark_id, src_schema, src_tbl, trg_schema, trg_tbl, watermark_column, watermark_value, last_success_at,
     status, flow_name, watermark_sequence, last_run_id, last_src_version, last_src_table_id, error_message,
     lock_exec_id, lock_at, updated_at)
VALUES
    (s.watermark_id, s.src_schema, s.src_tbl, s.trg_schema, s.trg_tbl, '{WATERMARK_COLUMN_EDGE}',
     CASE WHEN s.advance THEN s.watermark_value END, CASE WHEN s.advance THEN current_timestamp() END,
     s.status, s.flow_name, CAST(NULL AS BIGINT), s.last_run_id,
     CASE WHEN s.advance THEN s.last_src_version END, CASE WHEN s.advance THEN s.last_src_table_id END,
     s.error_message, CAST(NULL AS STRING), CAST(NULL AS TIMESTAMP), current_timestamp())
"""

def merge_edge_wm(rows: list, tag: str) -> None:
    """Ghi các dòng cạnh bằng 1 MERGE (thử lại khi xung đột). rows: dict theo WM_EDGE_SCHEMA."""
    if not rows:
        return
    df = spark.createDataFrame([tuple(r.get(f.name) for f in WM_EDGE_SCHEMA.fields) for r in rows], WM_EDGE_SCHEMA)
    view = f"_v_wm_{tag}"
    df.createOrReplaceTempView(view)
    try:
        with_retry(lambda: spark.sql(sql_merge_edge_wm(view)), "ctrl_mng_watermark")
    finally:
        spark.catalog.dropTempView(view)

def sql_ensure_lock_row(view: str) -> str:
    """MERGE chỉ INSERT dòng khoá nếu chưa có (2 lần tạo cùng lúc: 1 lần bị xung đột, thử lại thì đã có dòng)."""
    return f"""
MERGE INTO {quote_name(T_WATERMARK)} AS t
USING {view} AS s
ON t.watermark_id = s.watermark_id
WHEN NOT MATCHED THEN INSERT
    (watermark_id, src_schema, src_tbl, trg_schema, trg_tbl, watermark_column, watermark_value, last_success_at,
     status, flow_name, watermark_sequence, last_run_id, last_src_version, last_src_table_id, error_message,
     lock_exec_id, lock_at, updated_at)
VALUES
    (s.watermark_id, CAST(NULL AS STRING), s.src_tbl, CAST(NULL AS STRING), CAST(NULL AS STRING), CAST(NULL AS STRING),
     CAST(NULL AS TIMESTAMP), CAST(NULL AS TIMESTAMP), 'INITIALIZED', s.flow_name, CAST(NULL AS BIGINT),
     CAST(NULL AS STRING), CAST(NULL AS BIGINT), CAST(NULL AS STRING), CAST(NULL AS STRING), CAST(NULL AS STRING),
     CAST(NULL AS TIMESTAMP), current_timestamp())
"""

def ensure_lock_row(pl_name: str, flow_name: str) -> str:
    """Tạo dòng khoá wm_flow__<pl> nếu chưa có (src_tbl = pl_name, trg NULL). Output: watermark_id."""
    wid = flow_lock_id(pl_name)
    df = spark.createDataFrame([(wid, pl_name, flow_name)], "watermark_id string, src_tbl string, flow_name string")
    view = f"_v_lock_{uuid.uuid4().hex[:8]}"
    df.createOrReplaceTempView(view)
    try:
        with_retry(lambda: spark.sql(sql_ensure_lock_row(view)), "ctrl_mng_watermark")
    finally:
        spark.catalog.dropTempView(view)
    return wid

def _lock_expired_sql(timeout_min: int) -> str:
    """Khoá quá hạn (lock_at NULL coi như quá hạn), tính bằng current_timestamp() như lúc ghi lock_at."""
    return f"coalesce(lock_at < current_timestamp() - INTERVAL {int(timeout_min)} MINUTES, true)"

def read_flow_lock(pl_name: str, timeout_min: int):
    """Row(lock_exec_id, lock_at, expired) của dòng khoá; chưa có dòng -> None."""
    return spark.sql(f"""
        SELECT lock_exec_id, lock_at, {_lock_expired_sql(timeout_min)} AS expired
        FROM {T_WATERMARK} WHERE watermark_id = :wid
    """, args={"wid": flow_lock_id(pl_name)}).first()

def _update_lock_row(pl_name: str, values: dict, condition: Column) -> None:
    cond = (F.col("watermark_id") == F.lit(flow_lock_id(pl_name))) & condition
    with_retry(lambda: DeltaTable.forName(spark, T_WATERMARK).update(
        cond, {**values, "updated_at": F.current_timestamp()}), "ctrl_mng_watermark")

def acquire_flow_lock(pl_name: str, exec_id: str, run_id: str, timeout_min: int) -> tuple:
    """Nhận khoá luồng (nguyên tử nhờ Delta optimistic concurrency, cùng cách lib extract):
    UPDATE ... SET lock_exec_id = exec_id WHERE (lock_exec_id IS NULL OR quá hạn), rồi đọc lại.

    Output: (True, None) | (False, "exec_id ... đang giữ khoá từ ...")
    """
    before = read_flow_lock(pl_name, timeout_min)
    if before is None:
        raise ConfigError(f"Chưa có dòng khoá {flow_lock_id(pl_name)} (ensure_lock_row)")
    if before["lock_exec_id"] and not before["expired"]:
        return False, f"exec_id {before['lock_exec_id']} đang giữ khoá từ {before['lock_at']}"
    free = F.col("lock_exec_id").isNull() | F.expr(_lock_expired_sql(timeout_min))
    _update_lock_row(pl_name, {"lock_exec_id": F.lit(exec_id), "lock_at": F.current_timestamp(),
                               "status": F.lit("RUNNING"), "last_run_id": F.lit(run_id)}, free)
    after = read_flow_lock(pl_name, timeout_min)
    if after["lock_exec_id"] != exec_id:
        return False, f"exec_id {after['lock_exec_id']} nhận khoá trước (từ {after['lock_at']})"
    if before["lock_exec_id"]:
        log(f"Lấy lại khoá quá hạn của exec_id {before['lock_exec_id']} (giữ từ {before['lock_at']})", "WARN")
    return True, None

def release_flow_lock(pl_name: str, exec_id: str, status: str) -> None:
    """Nhả khoá nếu run này còn giữ (khoá đã bị run khác lấy lại vì quá hạn -> không sửa gì)."""
    _update_lock_row(pl_name, {"lock_exec_id": F.lit(None).cast("string"), "lock_at": F.lit(None).cast("timestamp"),
                               "status": F.lit(status)}, F.col("lock_exec_id") == F.lit(exec_id))

def refresh_flow_lock(pl_name: str, exec_id: str) -> None:
    """Gia hạn lease và từ chối nếu run này không còn là chủ khoá.

    Gọi ngay trước MERGE bảng đích và trước khi tiến watermark cạnh.
    Chủ cũ không được ghi sau khi run khác đã lấy khoá.
    """
    _update_lock_row(pl_name, {"lock_at": F.current_timestamp()},
                     F.col("lock_exec_id") == F.lit(exec_id))
    lock = read_flow_lock(pl_name, LOCK_TIMEOUT_DEFAULT_MIN)
    owner = None if lock is None else lock["lock_exec_id"]
    if owner != exec_id:
        raise ConfigError(f"Luồng {pl_name} mất khoá trước khi ghi (exec {exec_id}, đang: {owner})")

def close_stale_runs(pl_name: str, exec_id: str, timeout_min: int) -> list:
    """Run log RUNNING của pl (khác run này) quá hạn khoá -> ABANDONED (NB_00 chết không đóng log). Output: exec_id đã đóng."""
    rows = spark.sql(f"""
        SELECT exec_id FROM {T_LOG_RUN}
        WHERE pl_name = :pl AND status = 'RUNNING' AND exec_id <> :me
          AND coalesce(started_at < current_timestamp() - INTERVAL {int(timeout_min)} MINUTES, true)
    """, args={"pl": pl_name, "me": exec_id}).collect()
    stale = [r["exec_id"] for r in rows]
    if stale:
        with_retry(lambda: DeltaTable.forName(spark, T_LOG_RUN).update(
            F.col("exec_id").isin(stale),
            {"status": F.lit("ABANDONED"), "ended_at": F.current_timestamp(),
             "error_message": F.lit(f"RUNNING quá {timeout_min} phút, coi như đã dừng")}), "ctrl_log_run")
        log(f"Đánh dấu ABANDONED: {stale}", "WARN")
    return stale

def write_run_log(row: dict) -> None:
    """Append 1 dòng ctrl_log_run (RUNNING hoặc dòng cuối khi không giữ được khoá)."""
    append_rows(T_LOG_RUN, [row])

def update_run_log(exec_id: str, values: dict) -> None:
    """Cập nhật dòng run log của exec_id (đóng run). values: {cột: giá trị Python}."""
    cols = table_columns(T_LOG_RUN)
    sets = {k: F.lit(v).cast(cols[k.lower()]) for k, v in values.items() if k.lower() in cols}
    with_retry(lambda: DeltaTable.forName(spark, T_LOG_RUN).update(F.col("exec_id") == F.lit(exec_id), sets),
               "ctrl_log_run")

def write_node_log(row: dict) -> None:
    """Append 1 dòng ctrl_log_table_run của node (blind append: nhiều node cùng lúc không xung đột)."""
    append_rows(T_LOG_TABLE_RUN, [row])

def node_logs(exec_id: str) -> dict:
    """Dòng log mới nhất của từng node trong exec. Output: {trg_fq: dict dòng log}."""
    rows = spark.table(T_LOG_TABLE_RUN).where(F.col("exec_id") == exec_id).collect()
    out = {}
    for r in sorted(rows, key=lambda x: (x["ended_at"] or datetime.min)):
        d = r.asDict()
        out[f"{d['trg_schema']}.{d['trg_tbl']}"] = d
    return out

def last_output_versions(pl_name: str) -> dict:
    """§11 chốt 2: version các bảng pl sở hữu ở run SUCCESS / NO_DATA gần nhất (lát cắt nhất quán). Không có -> {}."""
    r = spark.sql(f"""
        SELECT output_versions_json FROM {T_LOG_RUN}
        WHERE pl_name = :pl AND status IN ('SUCCESS', 'NO_DATA') AND output_versions_json IS NOT NULL
        ORDER BY ended_at DESC LIMIT 1
    """, args={"pl": pl_name}).first()
    return json.loads(r[0]) if r and r[0] else {}

# %% cell id=926a3f9c
@dataclass
class NodeSpec:
    trg_tbl: str
    inputs: dict
    pk: tuple
    build: Callable
    required_inputs: tuple = ()
    unique_checks: tuple = ()
    block_checks: tuple = ()
    warn_checks: tuple = ()
    hash_exclude: tuple = ()
    soft_delete_set: dict = field(default_factory=dict)
    reads_self: bool = False
    write_mode: str = "MERGE"
    deleted_flag: Optional[str] = None
    deleted_at_col: Optional[str] = None
    keep_owner_col: Optional[str] = None

def _internal_cols(spec: NodeSpec) -> set:
    return {c for c in (spec.deleted_flag, spec.deleted_at_col, spec.keep_owner_col) if c is not None}

class NodeContext:
    """Thứ `build(ctx)` dùng: đọc đầu vào theo version đã chốt, đọc bảng đích hiện tại, ghi cảnh báo / số liệu."""

    def __init__(self, spec: NodeSpec, trg_fq: str, edges_by_role: dict, read_versions: dict, exec_id: str, mode: str):
        self.spec, self.trg_fq, self.exec_id, self.mode = spec, trg_fq, exec_id, mode
        self.edges_by_role, self.read_versions = edges_by_role, read_versions
        self.warns: dict = {}
        self.metrics: dict = {}
        self.basis: dict = {}
        self.cached: list = []

    def input(self, role: str, live_only: bool = True) -> DataFrame:
        """DataFrame của đầu vào theo version đã chốt. Bảng do lib này ghi (có row_hash + deleted_at): live_only = True
        -> chỉ dòng deleted_at IS NULL và bỏ 4 cột kỹ thuật. Ví dụ: ctx.input("src_map")."""
        if role not in self.edges_by_role:
            raise ConfigError(f"{self.spec.trg_tbl}: vai trò đầu vào '{role}' không có trong spec.inputs")
        e = self.edges_by_role[role]
        df = read_at(e.src_fq, self.read_versions[e.src_fq])
        cols = {c.lower() for c in df.columns}
        if live_only and {"row_hash", "deleted_at"} <= cols:
            df = df.where(F.col("deleted_at").isNull()).drop(*[c for c in df.columns if c.lower() in TECH_NAMES])
        return df

    def is_empty(self, role: str) -> bool:
        return self.input(role).limit(1).count() == 0

    def current_target(self) -> Optional[DataFrame]:
        """Bản hiện tại của bảng đích (gồm dòng đã xoá mềm và cột kỹ thuật); chưa có bảng -> None."""
        return read_current(self.trg_fq)

    def warn(self, name: str, n) -> None:
        """Ghi 1 cảnh báo (số dòng) vào qg_json; > 0 thì in WARN."""
        self.warns[name] = int(n or 0)
        if self.warns[name]:
            log(f"QG cảnh báo {name}: {self.warns[name]}", "WARN", self.spec.trg_tbl)

    def _input_at(self, role: str, version: int) -> DataFrame:
        """Đọc một đầu vào tại một version, cùng lọc live với input().

        Input : role — vai trò; version — Delta version
        Output: DataFrame
        Ví dụ : ctx._input_at("poi", 3)
        """
        if role not in self.edges_by_role:
            raise ConfigError(f"{self.spec.trg_tbl}: vai trò '{role}' không có trong spec.inputs")
        edge = self.edges_by_role[role]
        frame = read_at(edge.src_fq, version)
        cols = {col.lower() for col in frame.columns}
        if {"row_hash", "deleted_at"} <= cols:
            frame = frame.where(F.col("deleted_at").isNull()).drop(*[col for col in frame.columns if col.lower() in TECH_NAMES])
        return frame

    def changed(self, role: str) -> DataFrame:
        """Dòng đầu vào khác baseline. FULL và FORCE trả cả version đang đọc.

        Input : role — vai trò trong spec.inputs
        Output: DataFrame cùng schema input()
        Ví dụ : ctx.changed("review").select("review_id")
        """
        if role in getattr(self, "_changed_memo", {}):
            return self._changed_memo[role]
        info = self.basis[role]
        current = self._input_at(role, info["to"])
        label = info["basis"]
        start = info["from"]
        if label in ("FULL", "FORCE", "FULL_VERSION_UNAVAILABLE") or start is None:
            frame = current
        elif start >= info["to"]:
            frame = current.limit(0).persist(StorageLevel.MEMORY_AND_DISK)
            frame.count()
        else:
            frame = None
            try:
                old = _align_snapshot(current, self._input_at(role, start))
                frame = current.subtract(old).persist(StorageLevel.MEMORY_AND_DISK)
                frame.count()
            except Exception as exc:
                if frame is not None:
                    frame.unpersist()
                if not _version_unavailable(exc):
                    raise
                info["basis"] = "FULL_VERSION_UNAVAILABLE"
                self.warn(f"version_unavailable_{role}", 1)
                frame = current.persist(StorageLevel.MEMORY_AND_DISK)
                frame.count()
        if frame is None or label in ("FULL", "FORCE") or start is None:
            frame = current.persist(StorageLevel.MEMORY_AND_DISK)
            frame.count()
        self.cached.append(frame)
        if not hasattr(self, "_changed_memo"):
            self._changed_memo = {}
        self._changed_memo[role] = frame
        return frame

def _hash_expr(df: DataFrame, cols: list) -> Column:
    """Biểu thức row_hash. Timestamp -> unix_micros, date -> chuỗi (không phụ thuộc timezone session)."""
    parts = []
    for c in cols:
        dt = df.schema[c].dataType
        if isinstance(dt, T.TimestampType):
            parts.append(F.expr(f"unix_micros(`{c}`)").alias(c))
        elif isinstance(dt, T.DateType):
            parts.append(F.col(c).cast("string").alias(c))
        else:
            parts.append(F.col(c).alias(c))
    return F.sha2(F.to_json(F.struct(*parts)), 256)

def add_row_hash(df: DataFrame, spec: NodeSpec) -> DataFrame:
    """Kiểm tra cột rồi thêm row_hash. DataFrame build có cột kỹ thuật / thiếu khoá / kiểu void -> ConfigError."""
    names = [c.lower() for c in df.columns]
    errs = [f"cột kỹ thuật '{c}' do lib thêm, build không được trả" for c in df.columns if c.lower() in TECH_NAMES]
    errs += [f"thiếu cột khoá '{c}'" for c in spec.pk if c.lower() not in names]
    errs += [f"cột '{f.name}' kiểu void (NULL chưa cast)" for f in df.schema.fields if isinstance(f.dataType, T.NullType)]
    errs += [f"hash_exclude có cột khoá '{c}'" for c in spec.hash_exclude if c in spec.pk]
    if len(set(names)) != len(names):
        errs.append(f"trùng tên cột {sorted({c for c in names if names.count(c) > 1})}")
    if spec.deleted_flag is not None:
        flag = spec.deleted_flag
        if not _flag_name_ok(flag):
            errs.append(f"tên cờ '{flag}' không hợp lệ")
        if flag not in df.columns:
            errs.append(f"thiếu cột cờ '{flag}'")
        else:
            field = next(item for item in df.schema.fields if item.name == flag)
            if not isinstance(field.dataType, T.BooleanType):
                errs.append(f"cột cờ '{flag}' phải là boolean")
        if flag in spec.pk:
            errs.append(f"cột cờ '{flag}' là khoá")
        if flag.lower() in TECH_NAMES:
            errs.append(f"cột cờ '{flag}' trùng cột kỹ thuật")
        if spec.soft_delete_set:
            errs.append("deleted_flag không dùng chung với soft_delete_set")
    if spec.deleted_flag is not None and (spec.deleted_at_col is not None or spec.keep_owner_col is not None):
        errs.append("deleted_flag không dùng chung với deleted_at_col/keep_owner_col")
    if spec.deleted_at_col is not None and spec.keep_owner_col is not None and spec.deleted_at_col == spec.keep_owner_col:
        errs.append("deleted_at_col và keep_owner_col không được trùng tên")
    if spec.deleted_at_col is not None:
        dcol = spec.deleted_at_col
        if not _flag_name_ok(dcol):
            errs.append(f"tên cột deleted_at_col '{dcol}' không hợp lệ")
        if dcol not in df.columns:
            errs.append(f"thiếu cột '{dcol}'")
        else:
            field = next(item for item in df.schema.fields if item.name == dcol)
            if not isinstance(field.dataType, T.TimestampType):
                errs.append(f"cột '{dcol}' phải là timestamp")
        if dcol in spec.pk:
            errs.append(f"cột '{dcol}' là khoá")
        if dcol.lower() in TECH_NAMES:
            errs.append(f"cột '{dcol}' trùng cột kỹ thuật")
    if spec.keep_owner_col is not None:
        kcol = spec.keep_owner_col
        if not _flag_name_ok(kcol):
            errs.append(f"tên cột keep_owner_col '{kcol}' không hợp lệ")
        if kcol not in df.columns:
            errs.append(f"thiếu cột '{kcol}'")
        else:
            field = next(item for item in df.schema.fields if item.name == kcol)
            if not isinstance(field.dataType, T.BooleanType):
                errs.append(f"cột '{kcol}' phải là boolean")
        if kcol in spec.pk:
            errs.append(f"cột '{kcol}' là khoá")
        if kcol.lower() in TECH_NAMES:
            errs.append(f"cột '{kcol}' trùng cột kỹ thuật")
    if errs:
        raise ConfigError(f"{spec.trg_tbl}: " + "; ".join(errs))
    internal = _internal_cols(spec)
    cols = [c for c in df.columns if c not in spec.hash_exclude and c not in internal]
    return df.withColumn("row_hash", _hash_expr(df, cols))

def quality_gate(spec: NodeSpec, df: DataFrame, ctx: NodeContext) -> dict:
    """Exit QG trên kết quả build (đã có row_hash). Chặn: khoá NULL, khoá trùng, unique_checks, block_checks.
    Cảnh báo: warn_checks + ctx.warns. Chặn -> QualityGateError (thông điệp JSON số dòng lỗi).

    Output: {"rows": n, "blocks": {...}, "warns": {...}}
    """
    pk = list(spec.pk)
    exprs = [F.count(F.lit(1)).alias("_rows"),
             F.sum(F.when(F.expr(" OR ".join(f"`{c}` IS NULL" for c in pk)), 1).otherwise(0)).alias("_pk_null")]
    for i, (_, cond) in enumerate(spec.block_checks):
        exprs.append(F.sum(F.when(F.expr(cond), 1).otherwise(0)).alias(f"_b{i}"))
    for i, (_, cond) in enumerate(spec.warn_checks):
        exprs.append(F.sum(F.when(F.expr(cond), 1).otherwise(0)).alias(f"_w{i}"))
    if spec.deleted_flag is not None:
        exprs.append(F.sum(F.when(F.col(spec.deleted_flag).isNull(), 1).otherwise(0)).alias("_flag_null"))
    if spec.keep_owner_col is not None:
        exprs.append(F.sum(F.when(F.col(spec.keep_owner_col).isNull(), 1).otherwise(0)).alias("_keep_own_null"))
    agg = df.agg(*exprs).first().asDict()
    blocks = {"pk_null": int(agg["_pk_null"] or 0),
              "pk_duplicate": df.groupBy(*pk).count().where("count > 1").count()}
    if spec.deleted_flag is not None:
        blocks["deleted_flag_null"] = int(agg["_flag_null"] or 0)
    if spec.keep_owner_col is not None:
        blocks["keep_owner_null"] = int(agg["_keep_own_null"] or 0)
    for i, (name, _) in enumerate(spec.block_checks):
        blocks[name] = int(agg[f"_b{i}"] or 0)
    for name, cols, where in spec.unique_checks:
        d = df.where(where) if where else df
        d = d.where(" AND ".join(f"`{c}` IS NOT NULL" for c in cols))
        blocks[name] = d.groupBy(*cols).count().where("count > 1").count()
    for i, (name, _) in enumerate(spec.warn_checks):
        ctx.warn(name, agg[f"_w{i}"])
    qg = {"rows": int(agg["_rows"]), "blocks": blocks, "warns": dict(ctx.warns)}
    failed = {k: v for k, v in blocks.items() if v}
    if failed:
        raise QualityGateError(f"QG chặn {spec.trg_tbl}: {json_dumps(failed)}")
    return qg

def diff_counts(src: DataFrame, trg_fq: str, pk: tuple, deleted_flag=None,
                deleted_at_col=None, keep_owner_col=None) -> dict:
    """Số dòng MERGE sẽ insert / update / xoá mềm (1 lần full outer join theo khoá). Dùng cho DRY_RUN, log, và bỏ qua
    MERGE khi không có gì đổi (không tạo commit -> node con thấy hộp thư rỗng).

    Output: {"target_exists": bool, "inserted": n, "updated": n, "deactivated": n}
    """
    if deleted_flag is not None:
        if deleted_at_col is not None or keep_owner_col is not None:
            raise ConfigError(f"{trg_fq}: deleted_flag không dùng chung với deleted_at_col/keep_owner_col")
        return _diff_counts_flag(src, trg_fq, pk, deleted_flag)
    t = read_current(trg_fq)
    if t is None:
        return {"target_exists": False, "inserted": src.count(), "updated": 0, "deactivated": 0}
    pk = list(pk)
    has_owner = OWNER_COL in {c.lower() for c in t.columns}
    own = F.col(OWNER_COL) if has_owner else F.lit(None).cast("string")
    s_cols = [*pk, F.col("row_hash").alias("_s_hash"), F.lit(1).alias("_s_in")]
    if deleted_at_col is not None:
        s_cols.append(F.col(deleted_at_col).alias("_s_del"))
    if keep_owner_col is not None:
        s_cols.append(F.col(keep_owner_col).alias("_s_keep_own"))
    s = src.select(*s_cols)
    tt = t.select(*pk, F.col("row_hash").alias("_t_hash"), F.col("deleted_at").alias("_t_del"),
                  own.alias("_t_own"), F.lit(1).alias("_t_in"))
    j = s.join(tt, pk, "full_outer")
    both = F.col("_s_in").isNotNull() & F.col("_t_in").isNotNull()
    del_changed = (~F.col("_t_del").eqNullSafe(F.col("_s_del"))) if deleted_at_col is not None else F.col("_t_del").isNotNull()
    if keep_owner_col is not None:
        keep_own = F.coalesce(F.col("_s_keep_own"), F.lit(False))
        own_changed = ((~keep_own & F.col("_t_own").isNotNull())
                       | (keep_own & F.col("_t_own").isNull()))
    else:
        own_changed = F.col("_t_own").isNotNull()
    r = j.agg(
        F.sum(F.when(F.col("_s_in").isNotNull() & F.col("_t_in").isNull(), 1).otherwise(0)).alias("ins"),
        F.sum(F.when(both & (F.col("_t_hash").isNull() | (F.col("_t_hash") != F.col("_s_hash"))
                             | del_changed | own_changed), 1).otherwise(0)).alias("upd"),
        F.sum(F.when(F.col("_s_in").isNull() & F.col("_t_in").isNotNull() & F.col("_t_del").isNull()
                     & F.col("_t_own").isNull(), 1).otherwise(0)).alias("dea"),
    ).first()
    return {"target_exists": True, "inserted": int(r["ins"] or 0), "updated": int(r["upd"] or 0),
            "deactivated": int(r["dea"] or 0)}

def _diff_counts_flag(src: DataFrame, trg_fq: str, pk: tuple, deleted_flag: str) -> dict:
    """Đếm dòng MERGE khi build có cờ xoá. Mỗi nhóm updated khớp một nhánh WHEN MATCHED.

    Input : src — build đã có row_hash và cờ; trg_fq — bảng đích; pk — khoá; deleted_flag — tên cờ
    Output: inserted, updated, deactivated, insert_deleted, to_deleted, undeleted, deleted_changed
    Ví dụ : cờ true, đích đang sống -> to_deleted = 1 và updated = 1
    """
    t = read_current(trg_fq)
    if t is None:
        inserted = src.count()
        insert_deleted = src.where(F.col(deleted_flag) == F.lit(True)).count()
        return {"target_exists": False, "inserted": inserted, "updated": 0, "deactivated": 0,
                "insert_deleted": insert_deleted, "to_deleted": 0, "undeleted": 0, "deleted_changed": 0}
    if OWNER_COL in {col.lower() for col in t.columns}:
        raise ConfigError(f"{trg_fq}: deleted_flag không dùng chung với {OWNER_COL}")
    pk = list(pk)
    frame = src.select(*pk, F.col("row_hash").alias("_s_hash"), F.col(deleted_flag).alias("_s_flag"),
                       F.lit(1).alias("_s_in"))
    target = t.select(*pk, F.col("row_hash").alias("_t_hash"), F.col("deleted_at").alias("_t_del"),
                      F.lit(1).alias("_t_in"))
    joined = frame.join(target, pk, "full_outer")
    hc = F.col("_t_hash").isNull() | (F.col("_t_hash") != F.col("_s_hash"))
    both = F.col("_s_in").isNotNull() & F.col("_t_in").isNotNull()
    s_in = F.col("_s_in").isNotNull()
    t_in = F.col("_t_in").isNotNull()
    s_flag = F.col("_s_flag") == F.lit(True)
    not_flag = F.col("_s_flag") == F.lit(False)
    tallied = joined.agg(
        F.sum(F.when(s_in & ~t_in, 1).otherwise(0)).alias("inserted"),
        F.sum(F.when(s_in & ~t_in & s_flag, 1).otherwise(0)).alias("insert_deleted"),
        F.sum(F.when(
            both & ((not_flag & (hc | F.col("_t_del").isNotNull())) | (s_flag & (F.col("_t_del").isNull() | hc))),
            1).otherwise(0)).alias("updated"),
        F.sum(F.when(both & s_flag & F.col("_t_del").isNull(), 1).otherwise(0)).alias("to_deleted"),
        F.sum(F.when(both & not_flag & F.col("_t_del").isNotNull(), 1).otherwise(0)).alias("undeleted"),
        F.sum(F.when(both & s_flag & F.col("_t_del").isNotNull() & hc, 1).otherwise(0)).alias("deleted_changed"),
        F.sum(F.when(~s_in & t_in & F.col("_t_del").isNull(), 1).otherwise(0)).alias("deactivated"),
    ).first()
    keys = ("inserted", "updated", "deactivated", "insert_deleted", "to_deleted", "undeleted", "deleted_changed")
    return {"target_exists": True, **{key: int(tallied[key] or 0) for key in keys}}

def target_ddl(fq: str, schema: T.StructType, include_owner: bool = False) -> str:
    cols = [(f.name, f.dataType.simpleString()) for f in schema.fields if f.name != "row_hash"] + list(TECH_COLUMNS)
    if include_owner and OWNER_COL not in {n.lower() for n, _ in cols}:
        cols.append((OWNER_COL, "string"))
    body = ",\n    ".join(f"`{n}` {t}" for n, t in cols)
    return f"CREATE TABLE IF NOT EXISTS {quote_name(fq)} (\n    {body}\n) USING DELTA\nTBLPROPERTIES ({TABLE_PROPERTIES})"

def ensure_target(fq: str, schema: T.StructType, node: str, include_owner: bool = False) -> Optional[str]:
    wanted = [(f.name, f.dataType.simpleString()) for f in schema.fields if f.name != "row_hash"] + list(TECH_COLUMNS)
    if include_owner and OWNER_COL not in {n.lower() for n, _ in wanted}:
        wanted.append((OWNER_COL, "string"))
    if not table_exists(fq):
        spark.sql(target_ddl(fq, schema, include_owner=include_owner))
        return "CREATED"
    existing = table_columns(fq)
    mism = [f"{n} (bảng {existing[n.lower()]}, build {t})" for n, t in wanted
            if n.lower() in existing and existing[n.lower()] != t]
    if mism:
        raise ConfigError(f"{fq} lệch kiểu cột: {'; '.join(mism)}")
    extra = sorted(set(existing) - {n.lower() for n, _ in wanted} - {OWNER_COL})
    if extra:
        log(f"Bảng đích có cột build không trả: {extra}", "WARN", node)
    missing = [(n, t) for n, t in wanted if n.lower() not in existing]
    if missing:
        spark.sql(f"ALTER TABLE {quote_name(fq)} ADD COLUMNS (" + ", ".join(f"`{n}` {t}" for n, t in missing) + ")")
        return f"ADDED {[n for n, _ in missing]}"
    return None

def _flag_name_ok(name: str) -> bool:
    """Tên cờ nội bộ hợp lệ khi có tiền tố _ và phần còn lại là identifier.

    Input : name — NodeSpec.deleted_flag
    Output: True khi khớp _[A-Za-z][A-Za-z0-9_]*
    Ví dụ : _flag_name_ok("_is_deleted") -> True
    """
    return bool(name) and name.startswith("_") and len(name) > 1 and name[1].isalpha() and all(
        char.isalnum() or char == "_" for char in name[1:])

def reject_deleted_flag(name: Optional[str]) -> None:
    """Mọi giá trị khác None là cờ đang bật. Tên rỗng hoặc không hợp lệ thì dừng trước khi ghi.

    Input : name — NodeSpec.deleted_flag
    Output: None
    Ví dụ : reject_deleted_flag("") -> ConfigError
    """
    if name is None:
        return
    if not _flag_name_ok(name):
        raise ConfigError(f"tên cờ '{name}' không hợp lệ")

def reject_internal_cols(spec: NodeSpec) -> None:
    reject_deleted_flag(spec.deleted_flag)
    if spec.deleted_flag is not None and (spec.deleted_at_col is not None or spec.keep_owner_col is not None):
        raise ConfigError(f"{spec.trg_tbl}: deleted_flag không dùng chung với deleted_at_col/keep_owner_col")
    if spec.deleted_at_col is not None and not _flag_name_ok(spec.deleted_at_col):
        raise ConfigError(f"tên cột deleted_at_col '{spec.deleted_at_col}' không hợp lệ")
    if spec.keep_owner_col is not None and not _flag_name_ok(spec.keep_owner_col):
        raise ConfigError(f"tên cột keep_owner_col '{spec.keep_owner_col}' không hợp lệ")
    if spec.deleted_at_col is not None and spec.keep_owner_col is not None and spec.deleted_at_col == spec.keep_owner_col:
        raise ConfigError(f"{spec.trg_tbl}: deleted_at_col và keep_owner_col không được trùng tên")

def sql_merge_target(fq: str, view: str, cols: list, pk: tuple, soft_delete_set: dict,
                     owner_col: Optional[str] = None, deleted_flag: Optional[str] = None,
                     deleted_at_col: Optional[str] = None, keep_owner_col: Optional[str] = None) -> str:
    # ADR-0010
    if deleted_flag is not None and (deleted_at_col is not None or keep_owner_col is not None):
        raise ConfigError(f"{fq}: deleted_flag không dùng chung với deleted_at_col/keep_owner_col")
    if deleted_at_col is not None:
        if not _flag_name_ok(deleted_at_col):
            raise ConfigError(f"{fq}: tên cột deleted_at_col '{deleted_at_col}' không hợp lệ")
        if deleted_at_col in cols:
            raise ConfigError(f"{fq}: cột '{deleted_at_col}' không được nằm trong cols")
    if keep_owner_col is not None:
        if not _flag_name_ok(keep_owner_col):
            raise ConfigError(f"{fq}: tên cột keep_owner_col '{keep_owner_col}' không hợp lệ")
        if keep_owner_col in cols:
            raise ConfigError(f"{fq}: cột '{keep_owner_col}' không được nằm trong cols")
        if keep_owner_col == deleted_at_col:
            raise ConfigError(f"{fq}: deleted_at_col và keep_owner_col không được trùng tên")

    on = " AND ".join(f"t.`{c}` = s.`{c}`" for c in pk)
    del_upd = f"t.`deleted_at` = s.`{deleted_at_col}`" if deleted_at_col is not None else "t.`deleted_at` = NULL"
    del_ins = f"s.`{deleted_at_col}`" if deleted_at_col is not None else "CAST(NULL AS TIMESTAMP)"
    del_changed = (f"NOT (t.`deleted_at` <=> s.`{deleted_at_col}`)"
                   if deleted_at_col is not None else "t.`deleted_at` IS NOT NULL")
    upd = [f"t.`{c}` = s.`{c}`" for c in cols if c not in pk]
    upd += ["t.`row_hash` = s.`row_hash`", "t.`updated_at` = current_timestamp()", del_upd]
    changed = f"t.`row_hash` IS NULL OR t.`row_hash` <> s.`row_hash` OR {del_changed}"
    sd_when = "t.`deleted_at` IS NULL"
    ins_cols = [f"`{c}`" for c in cols] + ["`row_hash`", "`created_at`", "`updated_at`", "`deleted_at`"]
    ins_vals = [f"s.`{c}`" for c in cols] + ["s.`row_hash`", "current_timestamp()", "current_timestamp()", del_ins]
    if owner_col:
        if keep_owner_col is not None:
            upd.append(
                f"t.`{owner_col}` = CASE WHEN s.`{keep_owner_col}` "
                f"THEN COALESCE(t.`{owner_col}`, '{OVERRIDE_OWNER_VALUE}') "
                f"ELSE CAST(NULL AS STRING) END"
            )
            changed += (
                f" OR (NOT coalesce(s.`{keep_owner_col}`, false) AND t.`{owner_col}` IS NOT NULL)"
                f" OR (coalesce(s.`{keep_owner_col}`, false) AND t.`{owner_col}` IS NULL)"
            )
            ins_cols.append(f"`{owner_col}`")
            ins_vals.append(
                f"CASE WHEN s.`{keep_owner_col}` THEN '{OVERRIDE_OWNER_VALUE}' ELSE CAST(NULL AS STRING) END"
            )
        else:
            upd.append(f"t.`{owner_col}` = CAST(NULL AS STRING)")
            changed += f" OR t.`{owner_col}` IS NOT NULL"
        sd_when += f" AND t.`{owner_col}` IS NULL"
    sd = ["t.`deleted_at` = current_timestamp()", "t.`updated_at` = current_timestamp()"]
    sd += [f"t.`{c}` = {expr}" for c, expr in soft_delete_set.items()]
    nl = ",\n    "

    if deleted_flag is not None:
        if not _flag_name_ok(deleted_flag):
            raise ConfigError(f"{fq}: tên cờ '{deleted_flag}' không hợp lệ")
        if owner_col:
            raise ConfigError(f"{fq}: deleted_flag không dùng chung với {owner_col}")
        if soft_delete_set:
            raise ConfigError(f"{fq}: deleted_flag không dùng chung với soft_delete_set")
        if deleted_flag in cols:
            raise ConfigError(f"{fq}: cột cờ '{deleted_flag}' không được nằm trong cols")
        flag = f"s.`{deleted_flag}`"
        hash_changed = "t.`row_hash` IS NULL OR t.`row_hash` <> s.`row_hash`"
        keep = [item for item in upd if not item.startswith("t.`deleted_at`")]
        ins_vals[-1] = f"CASE WHEN {flag} THEN current_timestamp() ELSE CAST(NULL AS TIMESTAMP) END"
        return f"""
MERGE INTO {quote_name(fq)} AS t
USING {view} AS s
ON {on}
WHEN MATCHED AND NOT {flag} AND ({changed}) THEN UPDATE SET
    {nl.join(upd)}
WHEN MATCHED AND {flag} AND t.`deleted_at` IS NULL THEN UPDATE SET
    {nl.join(keep + ["t.`deleted_at` = current_timestamp()"])}
WHEN MATCHED AND {flag} AND ({hash_changed}) THEN UPDATE SET
    {nl.join(keep)}
WHEN NOT MATCHED THEN INSERT ({', '.join(ins_cols)})
VALUES ({', '.join(ins_vals)})
WHEN NOT MATCHED BY SOURCE AND {sd_when} THEN UPDATE SET
    {nl.join(sd)}
"""
    return f"""
MERGE INTO {quote_name(fq)} AS t
USING {view} AS s
ON {on}
WHEN MATCHED AND ({changed}) THEN UPDATE SET
    {nl.join(upd)}
WHEN NOT MATCHED THEN INSERT ({', '.join(ins_cols)})
VALUES ({', '.join(ins_vals)})
WHEN NOT MATCHED BY SOURCE AND {sd_when} THEN UPDATE SET
    {nl.join(sd)}
"""

def persist_schema(schema: T.StructType, spec: NodeSpec) -> T.StructType:
    internal = _internal_cols(spec)
    if not internal:
        return schema
    return T.StructType([field for field in schema.fields if field.name not in internal])

def merge_target(fq: str, df: DataFrame, spec: NodeSpec, tag: str, before_write=None) -> None:
    """MERGE df (đã có row_hash) vào bảng đích qua temp view tên duy nhất (các node chạy chung Spark session).

    before_write chạy lại trước mỗi lần thử, kể cả retry, để gia hạn và kiểm chủ khoá.
    """
    view = f"_v_{spec.trg_tbl}_{tag}"
    df.createOrReplaceTempView(view)
    excluded = {"row_hash"} | _internal_cols(spec)
    cols = [c for c in df.columns if c not in excluded]
    owner = OWNER_COL if OWNER_COL in table_columns(fq) else None
    sql = sql_merge_target(fq, view, cols, spec.pk, spec.soft_delete_set, owner,
                           spec.deleted_flag, spec.deleted_at_col, spec.keep_owner_col)

    def _write():
        if before_write is not None:
            before_write()
        spark.sql(sql)

    try:
        with_retry(_write, fq)
    finally:
        spark.catalog.dropTempView(view)

def _resolve_node(spec: NodeSpec, rows: list, p_pl_name: str, p_trg_fq: str) -> tuple:
    """Tìm node trong config, pl sở hữu, DAG, cạnh theo vai trò; đối chiếu spec.inputs với cạnh."""
    trg = sorted({e.trg_fq for e in rows if e.trg_tbl == spec.trg_tbl})
    if len(trg) != 1:
        raise ConfigError(f"{spec.trg_tbl}: cần đúng 1 bảng đích active trong config, thấy {trg or 'không có'}")
    trg_fq = trg[0]
    if p_trg_fq and p_trg_fq != trg_fq:
        raise ConfigError(f"{spec.trg_tbl}: NB_00 gọi với p_trg_fq = {p_trg_fq}, config là {trg_fq} (sai nb_name?)")
    owners = node_owner(rows, trg_fq)
    if len(owners) != 1:
        raise ConfigError(f"{trg_fq} thuộc {owners}: cần đúng 1 pl")
    pl = owners[0]
    if p_pl_name and p_pl_name != pl:
        raise ConfigError(f"{trg_fq} thuộc {pl}, không thuộc {p_pl_name}")
    dag = build_dag(rows, pl)
    edges = dag.nodes[trg_fq]["edges"]
    by_tbl = {}
    for e in edges:
        by_tbl.setdefault(e.src_tbl, []).append(e)
    errs = [f"vai trò '{r}' -> {t}: không có cạnh" for r, t in spec.inputs.items() if t not in by_tbl]
    errs += [f"cạnh từ {e.src_fq} không có vai trò trong spec.inputs" for e in edges if e.src_tbl not in spec.inputs.values()]
    errs += [f"{t} có {len(v)} cạnh (khác schema)" for t, v in by_tbl.items() if len(v) > 1]
    errs += [f"vai trò bắt buộc '{r}' không có trong spec.inputs" for r in spec.required_inputs if r not in spec.inputs]
    if errs:
        raise ConfigError(f"{trg_fq}: spec.inputs lệch config:\n  - " + "\n  - ".join(errs))
    load_mode = dag.nodes[trg_fq]["load_mode"]
    expected = NODE_WRITE_MODE[load_mode]
    if spec.write_mode != expected:
        raise ConfigError(f"{trg_fq}: write_mode {spec.write_mode} không khớp load_mode {load_mode} (cần {expected})")
    return trg_fq, pl, dag, {r: by_tbl[t][0] for r, t in spec.inputs.items()}

def choose_append_baseline(edge_version, edge_tid, marker_version, marker_tid, current_tid, force):
    """Chọn version baseline của một đầu vào APPEND.

    Input : edge_version, edge_tid — watermark cạnh; marker_version, marker_tid — marker mới nhất;
            current_tid — table id hiện tại; force — p_force
    Output: (version hoặc None, nhãn EDGE | MARKER | FULL | FORCE)
    Ví dụ : choose_append_baseline(4, "t1", 7, "t1", "t1", False) -> (7, "MARKER")
    """
    if force:
        return None, "FORCE"
    candidates = []
    if edge_version is not None and edge_tid == current_tid:
        candidates.append(("EDGE", int(edge_version)))
    if marker_version is not None and marker_tid == current_tid:
        candidates.append(("MARKER", int(marker_version)))
    if not candidates:
        return None, "FULL"
    best = max(version for _, version in candidates)
    winners = [name for name, version in candidates if version == best]
    if "EDGE" in winners:
        return best, "EDGE"
    return best, "MARKER"

def append_history_stops(operation, write_mode=None):
    """Commit làm marker cũ hết hiệu lực.

    Input : operation — Delta operation; write_mode — operationParameters.mode
    Output: True khi phải dừng quét history
    Ví dụ : append_history_stops("WRITE", "Overwrite") -> True
    """
    op = (operation or "").upper()
    if op in APPEND_INVALIDATING_OPS:
        return True
    return op == "WRITE" and (write_mode or "").lower() == "overwrite"

def parse_append_marker(text):
    """Đọc userMetadata của commit append.

    Input : text — chuỗi userMetadata hoặc None
    Output: dict khi có khóa vv_append, còn lại None
    Ví dụ : parse_append_marker('{"vv_append": 1, "exec_id": "a"}')["exec_id"] -> "a"
    """
    if not text:
        return None
    try:
        obj = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(obj, dict) or APPEND_MARKER_KEY not in obj:
        return None
    return obj

def _version_unavailable(exc) -> bool:
    """Lỗi time travel hoặc file version đã bị VACUUM.

    Input : exc — exception khi đọc VERSION AS OF
    Output: True khi được phép fallback FULL
    Ví dụ : _version_unavailable(AnalysisException("Cannot time travel")) -> True
    """
    text = short_error(exc).lower()
    needles = ("time travel", "filenotfound", "file not found", "no reconstructed", "not a delta table version")
    return any(needle in text for needle in needles)

def _align_snapshot(current, old):
    """Đưa schema version cũ về đúng cột và kiểu của version đang đọc.

    Input : current, old — DataFrame cùng một bảng ở hai version
    Output: DataFrame old với cột của current
    Ví dụ : cột mới ở current thành NULL ở old
    """
    old_fields = {field.name.lower(): field for field in old.schema.fields}
    cols = []
    for field in current.schema.fields:
        previous = old_fields.get(field.name.lower())
        if previous is None:
            cols.append(F.lit(None).cast(field.dataType).alias(field.name))
        else:
            cols.append(F.col(previous.name).cast(field.dataType).alias(field.name))
    return old.select(*cols)

def find_append_marker(trg_fq: str, history_limit, exec_id: str = None):
    """Marker vv_append mới nhất còn hiệu lực.

    Input : trg_fq — bảng gold; history_limit — số commit đọc; exec_id — lọc một lần chạy, None = marker bất kỳ
    Output: {"version", "marker"} hoặc None khi không có marker hợp lệ
    Ví dụ : find_append_marker("lh_vv_gold.enr.gld_enr_poi_review", 1000, "abc") 
    """
    if not is_fq_name(trg_fq):
        raise ConfigError(f"tên bảng không hợp lệ '{trg_fq}'")
    if not table_exists(trg_fq):
        return None
    rows = (DeltaTable.forName(spark, trg_fq).history(int(history_limit))
            .select("version", "operation", "operationParameters", "userMetadata").collect())
    rows = sorted(rows, key=lambda row: int(row["version"]), reverse=True)
    if not rows:
        return None
    covers_origin = min(int(row["version"]) for row in rows) == 0
    for row in rows:
        params = dict(row["operationParameters"] or {})
        if append_history_stops(row["operation"], params.get("mode")):
            return None
        marker = parse_append_marker(row["userMetadata"])
        if marker is None:
            continue
        if exec_id is not None and marker.get("exec_id") != exec_id:
            continue
        return {"version": int(row["version"]), "marker": marker}
    if not covers_origin:
        return None
    return None

def check_append_schema(trg_fq: str, df, pk: tuple) -> None:
    """So sánh toàn bộ schema đích với contract APPEND, đúng vị trí.

    Input : trg_fq — bảng đã có; df — DataFrame build; pk — cột khóa NOT NULL
    Output: None. Lệch tên, kiểu, vị trí hoặc nullability của bất kỳ cột -> ConfigError
    Ví dụ : created_at đứng trước cột nghiệp vụ -> ConfigError
    """
    if not is_fq_name(trg_fq):
        raise ConfigError(f"tên bảng không hợp lệ '{trg_fq}'")
    pk_names = {name.lower() for name in pk}
    expected = [
        (field.name, field.dataType.simpleString(), field.name.lower() not in pk_names)
        for field in df.schema.fields
    ]
    expected.extend([("created_at", "timestamp", True), ("updated_at", "timestamp", True)])
    actual = [
        (field.name, field.dataType.simpleString(), field.nullable)
        for field in spark.table(trg_fq).schema.fields
    ]
    if actual != expected:
        raise ConfigError(f"{trg_fq} lệch schema APPEND: có {actual}, cần {expected}")

def _reject_append_build(df, spec: NodeSpec) -> None:
    """Build APPEND không được trả cột kỹ thuật, thiếu khóa, kiểu void, hoặc trùng tên.

    Input : df — DataFrame build; spec — NodeSpec
    Output: None hoặc ConfigError
    Ví dụ : DataFrame có created_at -> ConfigError
    """
    names = [col.lower() for col in df.columns]
    errs = [f"cột kỹ thuật '{col}' do lib thêm" for col in df.columns if col.lower() in TECH_NAMES]
    errs += [f"thiếu cột khóa '{col}'" for col in spec.pk if col.lower() not in names]
    errs += [f"cột '{field.name}' kiểu void" for field in df.schema.fields if isinstance(field.dataType, T.NullType)]
    if len(set(names)) != len(names):
        errs.append("trùng tên cột")
    if errs:
        raise ConfigError(f"{spec.trg_tbl}: " + "; ".join(errs))

def append_target(trg_fq: str, df, marker: str, exec_id: str, history_limit) -> int:
    """Ghi một commit append. Lần thử lại thấy marker cùng exec_id thì không ghi nữa.

    Input : trg_fq, df đã có created_at và updated_at, marker JSON, exec_id, history_limit
    Output: version của commit
    Ví dụ : append_target(fq, df, marker, exec_id, 1000) -> 12
    """
    if not is_fq_name(trg_fq):
        raise ConfigError(f"tên bảng không hợp lệ '{trg_fq}'")

    def _once():
        found = find_append_marker(trg_fq, history_limit, exec_id=exec_id)
        if found:
            return found["version"]
        (df.write.format("delta").mode("append").option("userMetadata", marker).saveAsTable(trg_fq))
        return int(table_state(trg_fq)["version"])

    return with_retry(_once, trg_fq)

def execute_append(spec, ctx, trg_fq, mode, exec_id, run_id, pl_name, history_limit, res, force, wm, states, read_v, edges_by_role):
    """Tính baseline, build, QG và append khi có dòng.

    Input : spec, ctx, tham số run và watermark cạnh
    Output: DataFrame đã persist, hoặc None khi lỗi trước persist
    Ví dụ : mode DRY_RUN trả DataFrame và không ghi
    """
    persisted = []
    try:
        found = find_append_marker(trg_fq, history_limit)
        marker = (found or {}).get("marker") or {}
        src_map = marker.get("src") or {}
        ctx.basis = {}
        for role, edge in edges_by_role.items():
            wm_row = wm.get((edge.src_fq, trg_fq)) or {}
            src_entry = src_map.get(edge.src_fq) or {}
            baseline, label = choose_append_baseline(
                wm_row.get("version"), wm_row.get("table_id"),
                src_entry.get("v"), src_entry.get("tid"),
                states[edge.src_fq]["table_id"], force,
            )
            ctx.basis[role] = {"from": baseline, "to": read_v[edge.src_fq], "basis": label}
        built = spec.build(ctx)
        _reject_append_build(built, spec)
        check_append_schema(trg_fq, built, spec.pk)
        built = built.persist(StorageLevel.MEMORY_AND_DISK)
        persisted.append(built)
        qg = quality_gate(spec, built, ctx)
        qg["basis"] = {role: dict(info) for role, info in ctx.basis.items()}
        qg["changed"] = {role: ctx.changed(role).count() for role in edges_by_role}
        qg["mode"] = mode
        qg["force"] = force
        res["qg"].update(qg)
        n = int(qg["rows"])
        res.update(inserted=n, updated=0, deactivated=0)
        if mode == "RUN" and n > 0:
            batch_ts = spark.sql("SELECT current_timestamp() AS ts").first()["ts"]
            out = (built.withColumn("created_at", F.lit(batch_ts).cast("timestamp"))
                        .withColumn("updated_at", F.lit(batch_ts).cast("timestamp")))
            marker_json = json_dumps({
                "vv_append": 1, "exec_id": exec_id, "run_id": run_id, "pl_name": pl_name,
                "node": trg_fq, "batch_ts": batch_ts, "rows": n, "force": bool(force),
                "src": {fq: {"v": info["v"], "tid": info["tid"]} for fq, info in res["src_versions"].items()},
            })
            res["trg_version"] = append_target(trg_fq, out, marker_json, exec_id, history_limit)
        elif mode == "RUN":
            log("APPEND 0 dòng -> không ghi", node=spec.trg_tbl)
        res["status"] = "SUCCESS"
        return built
    except Exception:
        for frame in persisted:
            frame.unpersist()
        for frame in list(getattr(ctx, "cached", ())):
            frame.unpersist()
        ctx.cached = []
        raise

def run_node(spec: NodeSpec, p_exec_id: str = "", p_run_id: str = "", p_pinned_json: str = "", p_mode: str = "RUN",
             p_force: str = "false", p_pl_name: str = "", p_trg_fq: str = "", p_history_limit: str = "1000") -> dict:
    """Chạy 1 node (xem bảng bước ở đầu mục 6).

    Input : spec ; tham số notebook (chuỗi): p_exec_id / p_run_id / p_pinned_json do NB_00 truyền, rỗng = chạy tay ;
            p_mode RUN | DRY_RUN ; p_force true = bỏ qua hộp thư
    Output: dict kết quả (exit value). FAILED / SKIPPED -> ghi log rồi raise RuntimeError
    Ví dụ : run_node(SPEC) chạy tay -> {"status": "SUCCESS", "inserted": 12, "updated": 3, "deactivated": 0, ...}
    """
    log(f"ctrl={CTRL_SCHEMA}")
    started = utc_now()
    mode = (p_mode or "RUN").strip().upper()
    if mode not in NODE_MODES:
        raise ConfigError(f"p_mode '{p_mode}' không hợp lệ, chỉ {NODE_MODES}")
    try:
        pinned = {k: int(v) for k, v in (json.loads(p_pinned_json) if p_pinned_json else {}).items()}
    except Exception as e:
        raise ConfigError(f"p_pinned_json không hợp lệ: {e}") from None
    force = to_bool(p_force)
    history_limit = int(p_history_limit or 1000)
    require_ctrl_columns()
    rows = load_config_rows()
    trg_fq, pl, dag, edges_by_role = _resolve_node(spec, rows, p_pl_name, p_trg_fq)
    edges = dag.nodes[trg_fq]["edges"]
    node = spec.trg_tbl
    exec_id = p_exec_id or str(uuid.uuid4())
    run_id = p_run_id or exec_id
    tag = exec_id.replace("-", "")[:12]
    res = {"status": "FAILED", "node": trg_fq, "pl_name": pl, "mode": mode, "exec_id": exec_id, "error": None,
           "inserted": None, "updated": None, "deactivated": None, "trg_version": None,
           "src_versions": {}, "qg": {"mode": mode, "force": force}}
    own_lock, df, ctx = False, None, None
    log(f"Bắt đầu node {trg_fq} (pl {pl}, mode {mode}, exec {exec_id}, {'qua NB_00' if p_exec_id else 'chạy tay'})",
        node=node)
    try:
        lock = read_flow_lock(pl, LOCK_TIMEOUT_DEFAULT_MIN)
        if p_exec_id:
            if lock is None or lock["lock_exec_id"] != p_exec_id:
                raise ConfigError(f"Khoá luồng {flow_lock_id(pl)} không thuộc exec {p_exec_id} "
                                  f"(đang: {lock['lock_exec_id'] if lock else 'chưa có dòng khoá'})")
        elif mode == "RUN":
            ensure_lock_row(pl, current_notebook_name(dag.nodes[trg_fq]["nb"]))
            ok, who = acquire_flow_lock(pl, exec_id, run_id, LOCK_TIMEOUT_DEFAULT_MIN)
            if not ok:
                raise ConfigError(f"Luồng {pl} đang chạy ({who}); chạy tay lúc này chỉ được p_mode = DRY_RUN")
            own_lock = True
        elif lock is not None and lock["lock_exec_id"] and not lock["expired"]:
            log(f"Luồng đang chạy (exec {lock['lock_exec_id']}): DRY_RUN chỉ đọc, kết quả có thể lệch", "WARN", node)

        if p_exec_id:
            logs = node_logs(exec_id)
            bad = sorted(p for p in dag.parents[trg_fq] if logs.get(p, {}).get("status") in NODE_BAD)
            if bad:
                res.update(status="SKIPPED", error=f"node cha lỗi / bị bỏ qua: {bad}")
                return res

        states = {e.src_fq: table_state(e.src_fq) for e in edges}
        missing = sorted(fq for fq, s in states.items() if s is None)
        if missing and mode == "DRY_RUN" and all(fq in dag.nodes for fq in missing):
            res.update(status="SKIPPED", error=f"DRY_RUN: bảng node cha chưa có (chưa RUN lần nào): {missing}")
            return res
        if missing:
            raise ConfigError(f"Bảng đầu vào chưa có: {missing}")
        read_v = {fq: pinned.get(fq, s["version"]) for fq, s in states.items()}
        bad_pin = sorted(fq for fq, v in read_v.items() if v > states[fq]["version"])
        if bad_pin:
            raise ConfigError(f"Version chốt lớn hơn version hiện tại: {bad_pin}")
        wm = load_edge_wm(edges)
        hist = HistoryCache(DEFAULT_NON_DATA_OPS, history_limit)
        inbox = {}
        for e in edges:
            dirty, reason, vers = edge_status(wm.get((e.src_fq, trg_fq)), states[e.src_fq], read_v[e.src_fq], hist, e.src_fq)
            inbox[e.src_fq] = reason
            res["src_versions"][e.src_fq] = {"v": read_v[e.src_fq], "tid": states[e.src_fq]["table_id"],
                                             "ts": str(states[e.src_fq]["commit_ts"]) if read_v[e.src_fq] == states[e.src_fq]["version"] else None,
                                             "dirty": reason if dirty else None}
        res["qg"]["inbox"] = inbox
        load_mode = dag.nodes[trg_fq]["load_mode"]
        if (spec.deleted_flag is not None or spec.deleted_at_col is not None or spec.keep_owner_col is not None) and load_mode == "APPEND":
            raise ConfigError(f"{trg_fq}: deleted_flag/deleted_at_col/keep_owner_col không dùng với APPEND")
        if load_mode == "APPEND" and not table_exists(trg_fq):
            raise ConfigError(f"{trg_fq}: chưa có bảng đích, tạo bằng NB_CREATE_DDL")
        target_missing = not table_exists(trg_fq)
        any_dirty = any(v["dirty"] for v in res["src_versions"].values())
        if not any_dirty and not force and not target_missing:
            res["status"] = "NO_DATA"
            log("Hộp thư rỗng -> NO_DATA", node=node)
            return res
        log(f"New Edge: { {k: v for k, v in inbox.items() if v not in ('UNCHANGED', 'MAINTENANCE_ONLY')} }"
            + (" | p_force" if force else "") + (" | chưa có bảng đích" if target_missing else ""), node=node)

        ctx = NodeContext(spec, trg_fq, edges_by_role, read_v, exec_id, mode)
        empty = [r for r in spec.required_inputs if ctx.is_empty(r)]
        if empty:
            raise QualityGateError(f"Đầu vào bắt buộc rỗng: {[edges_by_role[r].src_fq for r in empty]}")
        if load_mode == "APPEND":
            df = execute_append(spec, ctx, trg_fq, mode, exec_id, run_id, pl, history_limit, res, force, wm, states, read_v, edges_by_role)
            return res
        reject_internal_cols(spec)
        df = add_row_hash(spec.build(ctx), spec).persist(StorageLevel.MEMORY_AND_DISK)
        res["qg"].update(quality_gate(spec, df, ctx))
        res["qg"]["metrics"] = ctx.metrics
        diff = diff_counts(df, trg_fq, spec.pk, spec.deleted_flag, spec.deleted_at_col, spec.keep_owner_col)
        if spec.deleted_flag is not None:
            res["qg"]["delete_flag"] = {
                key: diff[key] for key in ("insert_deleted", "to_deleted", "undeleted", "deleted_changed")}
        res.update(inserted=diff["inserted"], updated=diff["updated"], deactivated=diff["deactivated"])
        log(f"Diff: insert {diff['inserted']}, update {diff['updated']}, xoá mềm {diff['deactivated']} "
            f"(nguồn {res['qg']['rows']} dòng)", node=node)
        if mode == "RUN":
            refresh_flow_lock(pl, exec_id)
            changed = ensure_target(trg_fq, persist_schema(df.schema, spec), node,
                                    include_owner=(spec.keep_owner_col is not None))
            if changed:
                log(f"Bảng đích: {changed}", node=node)
            if diff["inserted"] or diff["updated"] or diff["deactivated"]:
                refresh_flow_lock(pl, exec_id)
                merge_target(trg_fq, df, spec, tag, lambda: refresh_flow_lock(pl, exec_id))
            else:
                log("Không có dòng đổi -> bỏ qua MERGE (không tạo commit)", node=node)
            res["trg_version"] = table_state(trg_fq)["version"]
        res["status"] = "SUCCESS"
        return res
    except Exception as e:
        res.update(status="FAILED", error=short_error(e))
        log(res["error"], "ERROR", node)
        return res
    finally:
        ended = utc_now()
        try:
            write_node_log({
                "exec_id": exec_id, "run_id": run_id, "pl_name": pl, "trg_schema": trg_fq.rsplit(".", 1)[0],
                "trg_tbl": node, "priority": dag.level.get(trg_fq), "attempt_no": 1,
                "entity_rows": res["qg"].get("rows"), "inserted_rows": res["inserted"], "updated_rows": res["updated"],
                "deactivated_rows": res["deactivated"], "rejected_rows": 0, "status": res["status"],
                "started_at": started, "ended_at": ended, "duration_ms": int((ended - started).total_seconds() * 1000),
                "error_message": res["error"], "src_versions_json": json_dumps(res["src_versions"]),
                "trg_version": res["trg_version"], "qg_json": json_dumps(res["qg"])[:16000],
            })
        finally:
            if ctx is not None:
                for cached in list(getattr(ctx, "cached", ())):
                    cached.unpersist()
            if df is not None:
                df.unpersist()
            if own_lock:
                release_flow_lock(pl, exec_id, res["status"])
        log(f"Kết thúc {res['status']} ({(ended - started).total_seconds():.0f}s)", node=node)

def finish_node(res: dict) -> str:
    """Gọi ở cell cuối notebook node: FAILED / SKIPPED -> raise (runMultiple ghi nhận lỗi, node con không chạy);
    còn lại trả chuỗi JSON để notebookutils.notebook.exit."""
    if res["status"] in ("FAILED", "SKIPPED"):
        raise RuntimeError(f"{res['node']} {res['status']}: {res['error']}")
    return json_dumps({k: res[k] for k in ("status", "node", "inserted", "updated", "deactivated", "trg_version")})

# %% cell id=294534d1
@dataclass
class Plan:
    dag: Dag
    states: dict
    pinned: dict
    edges: list
    dirty: set
    forced: set
    candidates: list

def plan_run(pl_name: str, force_nodes: list, non_data_ops, history_limit: int) -> Plan:
    """Lập kế hoạch 1 lần chạy (chỉ đọc). Bảng ngoài chưa tồn tại -> ConfigError. Node chưa có bảng đích -> Dirty Edge."""
    rows = load_config_rows()
    dag = build_dag(rows, pl_name)
    forced = set()
    for n in force_nodes:
        fq = dag.node_by_name(n)
        if not fq:
            raise ConfigError(f"p_force_nodes: '{n}' không phải node của {pl_name}: {[v['name'] for v in dag.nodes.values()]}")
        forced.add(fq)
    states = {fq: table_state(fq) for fq in sorted({e.src_fq for e in dag.edges} | set(dag.nodes))}
    missing = sorted(fq for fq in dag.external if states[fq] is None)
    if missing:
        raise ConfigError(f"Bảng đầu vào ngoài chưa tồn tại: {missing}")
    pinned, foreign = {}, {}
    for fq, owner in sorted(dag.external.items()):
        v = states[fq]["version"]
        if owner:
            ov = foreign.setdefault(owner, last_output_versions(owner))
            if fq in ov and int(ov[fq]) <= v:
                v = int(ov[fq])
            else:
                log(f"{fq} (node của {owner}) chưa có output_versions_json -> đọc version hiện tại {v}", "WARN")
        pinned[fq] = v
    wm = load_edge_wm(dag.edges)
    hist = HistoryCache(non_data_ops, history_limit)
    edge_rows = []
    for e in dag.edges:
        st = states.get(e.src_fq)
        consumed = wm.get((e.src_fq, e.trg_fq))
        if e.src_fq in dag.nodes and st is None:
            dirty, reason, vers, rv = True, "PARENT_NOT_BUILT", [], None
        else:
            rv = pinned.get(e.src_fq, st["version"])
            dirty, reason, vers = edge_status(consumed, st, rv, hist, e.src_fq)
        edge_rows.append({"edge": e, "dirty": dirty, "reason": reason, "versions": vers,
                          "consumed": consumed.get("version") if consumed else None, "read": rv})
    dirty = {r["edge"].trg_fq for r in edge_rows if r["dirty"]} | {fq for fq in dag.nodes if states[fq] is None}
    start = dirty | forced
    cand = start | dag.descendants(start)
    return Plan(dag, states, pinned, edge_rows, dirty, forced, [fq for fq in dag.order if fq in cand])

def plan_summary(plan: Plan) -> dict:
    """Tóm tắt kế hoạch (in + ghi read_note)."""
    return {
        "dirty_edges": [f"{r['edge'].trg_tbl} <- {r['edge'].src_fq}: {r['reason']} "
                        f"(đã đọc {r['consumed']}, đọc {r['read']}{', commit ' + str(r['versions']) if r['versions'] else ''})"
                        for r in plan.edges if r["dirty"]],
        "dirty_nodes": sorted(plan.dag.nodes[fq]["name"] for fq in plan.dirty),
        "forced": sorted(plan.dag.nodes[fq]["name"] for fq in plan.forced),
        "candidates": [f"L{plan.dag.level[fq]} {plan.dag.nodes[fq]['name']} ({plan.dag.nodes[fq]['nb']})"
                       for fq in plan.candidates],
        "pinned": plan.pinned,
    }

def print_plan(plan: Plan) -> None:
    s = plan_summary(plan)
    log(f"Kế hoạch {plan.dag.pl_name}: {len(plan.dag.nodes)} node, {len(plan.dag.edges)} cạnh, "
        f"{len(s['dirty_edges'])} Dirty Edge, {len(plan.candidates)} node ứng viên")
    for line in s["dirty_edges"]:
        log(f"  Dirty Edge: {line}")
    for line in s["candidates"]:
        log(f"  chạy: {line}")
    if s["forced"]:
        log(f"  ép chạy: {s['forced']}")

def build_run_multiple_dag(plan: Plan, exec_id: str, run_id: str, node_mode: str, node_timeout_min: int,
                           dag_timeout_min: int, max_parallel: int, history_limit: int) -> dict:
    """DAG cho notebookutils.notebook.runMultiple: 1 activity / node ứng viên, phụ thuộc = node cha cũng là ứng viên.
    args chỉ chứa version chốt của đầu vào ngoài của chính node. [VERIFY] tên trường theo tài liệu runMultiple."""
    cand = set(plan.candidates)
    acts = []
    for fq in plan.candidates:
        n = plan.dag.nodes[fq]
        srcs = {e.src_fq for e in n["edges"]}
        acts.append({
            "name": n["name"],
            "path": n["nb"],
            "timeoutPerCellInSeconds": int(node_timeout_min) * 60,
            "retry": 0,
            "args": {"p_exec_id": exec_id, "p_run_id": run_id, "p_pl_name": plan.dag.pl_name, "p_trg_fq": fq,
                     "p_mode": node_mode, "p_force": "true" if fq in plan.forced else "false",
                     "p_history_limit": str(history_limit),
                     "p_pinned_json": json_dumps({k: v for k, v in plan.pinned.items() if k in srcs}),
                     "useRootDefaultLakehouse": True},
            "dependencies": [plan.dag.nodes[p]["name"] for p in sorted(plan.dag.parents[fq]) if p in cand],
        })
    return {"activities": acts, "timeoutInSeconds": int(dag_timeout_min) * 60, "concurrency": int(max_parallel)}

def collect_outcomes(exec_id: str, plan: Plan) -> dict:
    """Kết quả từng node ứng viên từ ctrl_log_table_run (không phụ thuộc dạng trả về của runMultiple).
    Output: {trg_fq: {"status", "error", "src_versions" (dict), "log" (dict | None)}}"""
    logs = node_logs(exec_id)
    out = {}
    for fq in plan.candidates:
        r = logs.get(fq)
        if r is None:
            out[fq] = {"status": "NOT_RUN", "error": "không có dòng log (không khởi động / timeout / bị huỷ)",
                       "src_versions": {}, "log": None}
            continue
        sv = json.loads(r["src_versions_json"]) if r.get("src_versions_json") else {}
        out[fq] = {"status": r["status"], "error": r.get("error_message"), "src_versions": sv, "log": r}
    return out

def advance_edges(plan: Plan, outcomes: dict, run_id: str, tag: str) -> int:
    """Tiến cạnh của node SUCCESS / NO_DATA tới version node đã đọc (src_versions_json của chính node);
    node lỗi: chỉ ghi trạng thái + lỗi lên cạnh. 1 MERGE. Output: số cạnh được tiến."""
    rows, n_adv = [], 0
    for fq in plan.candidates:
        n, o = plan.dag.nodes[fq], outcomes[fq]
        for e in n["edges"]:
            base = {"watermark_id": e.wm_id, "src_schema": e.src_schema, "src_tbl": e.src_tbl,
                    "trg_schema": e.trg_schema, "trg_tbl": e.trg_tbl, "flow_name": n["nb"], "last_run_id": run_id}
            sv = o["src_versions"].get(e.src_fq)
            if o["status"] in NODE_OK and sv and sv.get("v") is not None:
                ts = sv.get("ts")
                rows.append({**base, "advance": True, "last_src_version": int(sv["v"]), "last_src_table_id": sv.get("tid"),
                             "watermark_value": datetime.fromisoformat(ts) if ts and ts != "None" else None,
                             "status": "SUCCESS"})
                n_adv += 1
            else:
                st = o["status"] if o["status"] in NODE_BAD else "FAILED"
                rows.append({**base, "advance": False, "status": st, "error_message": (o["error"] or st)[:1000]})
    merge_edge_wm(rows, tag)
    return n_adv

def _validate_orch_params(p: dict) -> dict:
    """Kiểm tra miền giá trị tham số NB_00 trước khi làm gì (bài học C2). Sai -> ConfigError liệt kê hết."""
    errs, out = [], {}
    out["pl_name"] = (p.get("p_pl_name") or "").strip()
    if not is_identifier(out["pl_name"]):
        errs.append(f"p_pl_name '{out['pl_name']}' không hợp lệ")
    out["mode"] = (p.get("p_mode") or "RUN").strip().upper()
    if out["mode"] not in RUN_MODES:
        errs.append(f"p_mode '{p.get('p_mode')}' chỉ {RUN_MODES}")
    for k, lo, hi in (("p_max_parallel", 1, 8), ("p_node_timeout_min", 1, 240), ("p_dag_timeout_min", 1, 720),
                      ("p_lock_timeout_min", 5, 1440), ("p_history_limit", 10, 100000)):
        try:
            v = int(str(p.get(k)).strip())
            if not lo <= v <= hi:
                raise ValueError
            out[k] = v
        except (TypeError, ValueError):
            errs.append(f"{k} = '{p.get(k)}' phải là số nguyên trong [{lo}, {hi}]")
    if not errs:
        if out["p_node_timeout_min"] > out["p_dag_timeout_min"]:
            errs.append("p_node_timeout_min phải <= p_dag_timeout_min")
        if out["p_lock_timeout_min"] <= out["p_dag_timeout_min"] + 5:
            errs.append("p_lock_timeout_min phải > p_dag_timeout_min + 5 (khoá không được hết hạn khi DAG còn chạy)")
    out["force_nodes"] = split_csv(p.get("p_force_nodes"))
    ops = split_csv(p.get("p_non_data_ops"))
    out["non_data_ops"] = tuple(o.upper() for o in ops) if ops else DEFAULT_NON_DATA_OPS
    out["run_id"] = (p.get("p_run_id") or "").strip()
    if errs:
        raise ConfigError("Tham số NB_00 sai:\n  - " + "\n  - ".join(errs))
    return out

def orchestrate(**params) -> dict:
    """Thân NB_00 (xem sơ đồ đầu mục 7). params = các tham số notebook p_*.

    Output: dict tóm tắt. Node lỗi / NB_00 lỗi -> raise sau khi đã đóng run log và nhả khoá.
    Ví dụ : orchestrate(p_pl_name="PL_VV_TRANSFORM_SLV_TO_GLD_1H", p_mode="PLAN", ...) -> in kế hoạch, không ghi
    """
    log(f"ctrl={CTRL_SCHEMA}")
    p = _validate_orch_params(params)
    pl, mode = p["pl_name"], p["mode"]
    if mode != "PLAN":
        build_dag(load_config_rows(), pl)
    exec_id = str(uuid.uuid4())
    run_id = p["run_id"] or exec_id
    nb_name = current_notebook_name("NB_00_ORCHES_SLV_TO_GLD")
    started = utc_now()
    require_ctrl_columns()
    log(f"NB_00 {pl} mode {mode} exec {exec_id} run {run_id}")
    if mode == "PLAN":
        plan = plan_run(pl, p["force_nodes"], p["non_data_ops"], p["p_history_limit"])
        print_plan(plan)
        dag_json = build_run_multiple_dag(plan, "<exec_id>", run_id, "RUN", p["p_node_timeout_min"],
                                          p["p_dag_timeout_min"], p["p_max_parallel"], p["p_history_limit"])
        return {"status": "PLAN", "plan": plan_summary(plan), "run_multiple_dag": dag_json}

    lock_id = ensure_lock_row(pl, nb_name)
    base = {"exec_id": exec_id, "run_id": run_id, "pl_name": pl, "nb_name": nb_name, "watermark_id": lock_id,
            "run_mode": mode, "table_filter": ",".join(p["force_nodes"]) or None, "started_at": started,
            "read_mode": "VERSION_INBOX", "run_params": json_dumps(params)}
    close_stale_runs(pl, exec_id, p["p_lock_timeout_min"])
    ok, who = acquire_flow_lock(pl, exec_id, run_id, p["p_lock_timeout_min"])
    if not ok:
        write_run_log({**base, "status": "SKIPPED_CONCURRENT", "ended_at": utc_now(), "error_message": who})
        log(f"Bỏ qua: {who}", "WARN")
        return {"status": "SKIPPED_CONCURRENT", "reason": who}

    status, err, out_versions, read_note = "FAILED", None, None, None
    counts = {"tbl_total_count": 0, "tbl_success_count": 0, "tbl_failed_count": 0, "tbl_no_data_count": 0}
    summary = {"exec_id": exec_id, "pl_name": pl, "mode": mode}
    try:
        write_run_log({**base, "status": "RUNNING"})
        plan = plan_run(pl, p["force_nodes"], p["non_data_ops"], p["p_history_limit"])
        print_plan(plan)
        read_note = json_dumps(plan_summary(plan))[:8000]
        if not plan.candidates:
            status = "NO_DATA"
            if mode == "RUN":
                out_versions = {fq: plan.states[fq]["version"] for fq in plan.dag.nodes}
        else:
            dag_json = build_run_multiple_dag(plan, exec_id, run_id, mode, p["p_node_timeout_min"],
                                              p["p_dag_timeout_min"], p["p_max_parallel"], p["p_history_limit"])
            rm_err = None
            try:
                notebookutils.notebook.runMultiple(dag_json, {"displayDAGViaGraphviz": False, "useRootDefaultLakehouse": True})
            except Exception as e:
                rm_err = short_error(e, 1500)
                log(f"runMultiple báo lỗi: {rm_err}", "WARN")
            outcomes = collect_outcomes(exec_id, plan)
            for fq, o in outcomes.items():
                log(f"  {plan.dag.nodes[fq]['name']}: {o['status']}" + (f" — {o['error']}" if o["error"] else ""))
            if mode == "RUN":
                refresh_flow_lock(pl, exec_id)
                n_adv = advance_edges(plan, outcomes, run_id, exec_id.replace("-", "")[:12])
                log(f"Tiến {n_adv} cạnh")
            bad = {plan.dag.nodes[fq]["name"]: o["status"] for fq, o in outcomes.items() if o["status"] in NODE_BAD}
            counts = {"tbl_total_count": len(outcomes),
                      "tbl_success_count": sum(o["status"] == "SUCCESS" for o in outcomes.values()),
                      "tbl_failed_count": len(bad),
                      "tbl_no_data_count": sum(o["status"] == "NO_DATA" for o in outcomes.values())}
            status = "PARTIAL_FAILED" if bad else "SUCCESS"
            err = (f"node lỗi: {json_dumps(bad)}" + (f" | runMultiple: {rm_err}" if rm_err else "")) if bad else None
            if status == "SUCCESS" and mode == "RUN":
                out_versions = {fq: (table_state(fq) or {}).get("version") for fq in plan.dag.nodes}
            summary["outcomes"] = {plan.dag.nodes[fq]["name"]: o["status"] for fq, o in outcomes.items()}
    except Exception as e:
        status, err = "FAILED", short_error(e)
        raise
    finally:
        ended = utc_now()
        try:
            update_run_log(exec_id, {"status": status, "ended_at": ended,
                                     "duration_ms": int((ended - started).total_seconds() * 1000),
                                     "error_message": err, "read_note": read_note,
                                     "output_versions_json": json_dumps(out_versions) if out_versions else None,
                                     **counts})
        finally:
            release_flow_lock(pl, exec_id, status)
        log(f"NB_00 kết thúc {status} ({(ended - started).total_seconds():.0f}s)")
    summary.update(status=status, error=err, **counts)
    if status not in ("SUCCESS", "NO_DATA"):
        raise RuntimeError(f"{pl} {status}: {err}")
    return summary

# %% cell id=4938ec32
TOAST_SENTINEL = "__debezium_unavailable_value"
ADMIN_PREFIX_PATTERNS = (r"^(thành phố|tỉnh|tp\.?)\s+", r"^(phường|xã|thị trấn|tt\.?)\s+")

def _build_unaccent_map() -> tuple:
    """Bảng chuyển chữ Latin có dấu -> chữ gốc (sinh từ Unicode NFD, gồm đủ chữ Việt) + đ/Đ."""
    src, dst = [], []
    for cp in list(range(0x00C0, 0x0250)) + list(range(0x1E00, 0x1F00)):
        ch = chr(cp)
        base = unicodedata.normalize("NFD", ch)[0]
        if base != ch and base.isascii() and base.isalpha():
            src.append(ch)
            dst.append(base)
    return "".join(src) + "đĐ", "".join(dst) + "dD"

UNACCENT_SRC, UNACCENT_DST = _build_unaccent_map()

def clean_str(c) -> Column:
    c = F.trim(F.col(c) if isinstance(c, str) else c)
    return F.when((c == "") | (c == TOAST_SENTINEL), F.lit(None).cast("string")).otherwise(c)

def norm_text(c) -> Column:
    c = F.lower(F.trim(F.regexp_replace(F.col(c) if isinstance(c, str) else c, r"\s+", " ")))
    return F.when(c == "", F.lit(None).cast("string")).otherwise(c)

def norm_admin(c) -> Column:
    c = norm_text(c)
    for pat in ADMIN_PREFIX_PATTERNS:
        c = F.regexp_replace(c, pat, "")
    c = F.trim(c)
    return F.when(c == "", F.lit(None).cast("string")).otherwise(c)

def unaccent(c) -> Column:
    c = F.col(c) if isinstance(c, str) else c
    return F.regexp_replace(F.translate(c, UNACCENT_SRC, UNACCENT_DST), r"\p{M}+", "")

def slugify(c) -> Column:
    s = F.lower(unaccent(c))
    s = F.regexp_replace(s, r"[^a-z0-9]+", "-")
    return F.regexp_replace(s, r"^-+|-+$", "")

def uuid_md5(*cols) -> Column:
    parts = [F.col(c) if isinstance(c, str) else c for c in cols]
    return F.regexp_replace(F.md5(F.concat(*parts)), r"^(.{8})(.{4})(.{4})(.{4})(.{12})$", "$1-$2-$3-$4-$5")

def epoch_to_ts(c) -> Column:
    c = (F.col(c) if isinstance(c, str) else c).cast("long")
    return (F.when(c.isNull() | (c == 0), F.lit(None).cast("timestamp"))
             .when(c > 9999999999, F.timestamp_seconds((c / 1000).cast("long")))
             .otherwise(F.timestamp_seconds(c)))

def json_scalar(json_col: str, path_col: str) -> Column:
    """get_json_object(json_col, path_col) với path là CỘT (mỗi dòng 1 path, vd lấy từ ref); giá trị là mảng JSON
    -> phần tử đầu (như 2.1); rỗng / sentinel -> NULL. Ví dụ: amentities, '$.facilities.main_cuisine' -> 'Vietnamese'."""
    raw = F.expr(f"get_json_object(`{json_col}`, `{path_col}`)")
    return clean_str(F.when(F.trim(raw).startswith("["), F.get_json_object(raw, "$[0]")).otherwise(raw))

def json_array_at(json_col: str, path_col: str) -> Column:
    """Mảng chuỗi tại path (path là cột); giá trị đơn -> mảng 1 phần tử; không có -> NULL."""
    raw = F.expr(f"get_json_object(`{json_col}`, `{path_col}`)")
    return (F.when(raw.isNull() | (F.trim(raw) == ""), F.lit(None).cast("array<string>"))
             .when(F.trim(raw).startswith("["), F.from_json(raw, "array<string>"))
             .otherwise(F.array(raw)))

def json_sorted_array(c) -> Column:
    """Mảng chuỗi -> JSON mảng đã bỏ NULL / trùng và sắp xếp; mảng rỗng / NULL -> NULL."""
    c = F.col(c) if isinstance(c, str) else c
    a = F.array_sort(F.array_distinct(F.filter(c, lambda x: x.isNotNull() & (F.trim(x) != ""))))
    return F.when(F.size(a) > 0, F.to_json(a))

def iso_utc_ts(col) -> Column:
    """Cast chuỗi ISO instant sang timestamp UTC, cùng rule ISO_UTC_TS của lib extract.

    Input : col — cột hoặc biểu thức chuỗi, ví dụ slv_3p_poi_review.time
    Output: timestamp UTC, hoặc NULL khi chuỗi không phải instant
    Ví dụ : iso_utc_ts(F.col("time")) với "2026-10-08T08:25:03.721Z"
    """
    value = F.col(col) if isinstance(col, str) else col
    pattern = ("^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]"
               "([.][0-9]+)?(Z|[+-][0-9][0-9]:[0-9][0-9])$")
    return F.when(value.rlike(pattern), F.to_utc_timestamp(value.cast("timestamp"), F.current_timezone()))

# ADR-0010
OVERRIDE_DELETED_AT_COL = "_ov_deleted_at"
OVERRIDE_KEEP_OWNER_COL = "_ov_keep_owner"
OVERRIDE_OWNER_VALUE = "POI_CHANGE_OVERRIDE"
OVERRIDE_REQUIRED_COLS = (
    "entity",
    "field_name",
    "field_value",
    "is_explicit_null",
    "occurred_at_ts",
    "occurred_at_ns_rem",
    "ingest_timestamp",
    "event_id",
)
OVERRIDE_ISO_INSTANT_RE = (
    "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    "(\\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$"
)
OVERRIDE_META_SCHEMA = T.StructType([
    T.StructField("val", T.StringType()),
    T.StructField("is_null", T.BooleanType()),
    T.StructField("ots", T.TimestampType()),
    T.StructField("ons", T.IntegerType()),
    T.StructField("its", T.TimestampType()),
    T.StructField("eid", T.StringType()),
])

def cast_override_value(col_sql: str, data_type: T.DataType) -> Column:
    if isinstance(data_type, T.StringType):
        return F.expr(f"CAST({col_sql} AS STRING)")
    if isinstance(data_type, T.BooleanType):
        return F.expr(
            f"CASE WHEN lower(trim({col_sql})) = 'true' THEN true "
            f"WHEN lower(trim({col_sql})) = 'false' THEN false END"
        )
    if isinstance(data_type, T.TimestampType):
        return F.when(
            F.expr(f"trim({col_sql})").rlike(OVERRIDE_ISO_INSTANT_RE),
            F.expr(f"try_cast(trim({col_sql}) AS TIMESTAMP)"),
        )
    return F.expr(f"try_cast(trim({col_sql}) AS {data_type.simpleString()})")

def apply_field_overrides(
    base_df: DataFrame,
    overrides_df: DataFrame,
    entity: str,
    pk: tuple,
    out_cols: tuple,
    ctx: NodeContext,
    *,
    allow_insert: bool = False,
    insert_defaults: Optional[dict] = None,
    deleted_at_col: str = OVERRIDE_DELETED_AT_COL,
    keep_owner_col: str = OVERRIDE_KEEP_OWNER_COL,
    return_field_meta: tuple = (),
) -> DataFrame:
    # ADR-0010
    pk = tuple(pk)
    out_cols = tuple(out_cols)
    need_cols = list(OVERRIDE_REQUIRED_COLS) + list(pk)
    missing_ov = [c for c in need_cols if c not in overrides_df.columns]
    if missing_ov:
        raise ConfigError(f"{ctx.spec.trg_tbl}: slv_poi_change_field_override thiếu {missing_ov}")
    pk_not_null = " AND ".join(f"`{k}` IS NOT NULL" for k in pk)
    ov = overrides_df.where((F.col("entity") == F.lit(entity)) & F.expr(pk_not_null))
    if ov.limit(1).count() == 0:
        out = (base_df.select(*out_cols)
               .withColumn(deleted_at_col, F.lit(None).cast("timestamp"))
               .withColumn(keep_owner_col, F.lit(False)))
        for mc in return_field_meta:
            out = out.withColumn(f"__ov_m_{mc}", F.lit(None).cast(OVERRIDE_META_SCHEMA))
        ctx.metrics["override_entity_keys"] = 0
        return out

    w_dedup = Window.partitionBy(*pk, "field_name").orderBy(
        F.col("occurred_at_ts").desc_nulls_last(),
        F.col("occurred_at_ns_rem").desc_nulls_last(),
        F.col("ingest_timestamp").desc_nulls_last(),
        F.col("event_id").desc_nulls_last(),
        F.col("is_explicit_null").asc_nulls_last(),
        F.col("field_value").asc_nulls_last(),
    )
    mutable_cols = [c for c in out_cols if c not in pk]
    pivot_fields = mutable_cols + ["deleted_at"]
    ov_latest = (
        ov.where(F.col("field_name").isin(pivot_fields))
        .withColumn("_rn", F.row_number().over(w_dedup))
        .where(F.col("_rn") == 1)
        .select(
            *pk,
            "field_name",
            F.struct(
                F.col("field_value").cast("string").alias("val"),
                F.coalesce(F.col("is_explicit_null"), F.lit(False)).alias("is_null"),
                F.col("occurred_at_ts").cast("timestamp").alias("ots"),
                F.coalesce(F.col("occurred_at_ns_rem"), F.lit(0)).cast("int").alias("ons"),
                F.col("ingest_timestamp").cast("timestamp").alias("its"),
                F.col("event_id").cast("string").alias("eid"),
            ).alias("_ov_payload"),
        )
    )
    ov_wide = ov_latest.groupBy(*pk).pivot("field_name", pivot_fields).agg(F.first("_ov_payload"))
    ov_wide = ov_wide.select(*pk, *[F.col(c).alias(f"__ov_p_{c}") for c in pivot_fields]).persist(
        StorageLevel.MEMORY_AND_DISK
    )
    ctx.cached.append(ov_wide)
    ov_key_count = ov_wide.count()
    ctx.metrics["override_entity_keys"] = int(ov_key_count)
    if ov_key_count == 0:
        out = (base_df.select(*out_cols)
               .withColumn(deleted_at_col, F.lit(None).cast("timestamp"))
               .withColumn(keep_owner_col, F.lit(False)))
        for mc in return_field_meta:
            out = out.withColumn(f"__ov_m_{mc}", F.lit(None).cast(OVERRIDE_META_SCHEMA))
        return out

    types = {f.name: f.dataType for f in base_df.schema.fields}

    def _overlay(col_name: str, fallback: Column) -> Column:
        ov_c = F.col(f"__ov_p_{col_name}")
        is_null_c = F.coalesce(ov_c.getField("is_null"), F.lit(False))
        casted = cast_override_value(f"`__ov_p_{col_name}`.`val`", types[col_name])
        return (
            F.when(ov_c.isNull(), fallback)
            .when(is_null_c, F.lit(None).cast(types[col_name]))
            .when(casted.isNotNull(), casted)
            .otherwise(fallback)
            .alias(col_name)
        )

    def _del_expr(fallback_ts: Column) -> Column:
        ov_d = F.col("__ov_p_deleted_at")
        is_null_d = F.coalesce(ov_d.getField("is_null"), F.lit(False))
        casted = cast_override_value("`__ov_p_deleted_at`.`val`", T.TimestampType())
        return (
            F.when(ov_d.isNull(), fallback_ts)
            .when(is_null_d, F.lit(None).cast("timestamp"))
            .when(casted.isNotNull(), casted)
            .otherwise(fallback_ts)
            .alias(deleted_at_col)
        )

    def _cast_fail_count(wide_df: DataFrame) -> int:
        fail_terms = []
        for cname in mutable_cols:
            ov_c = F.col(f"__ov_p_{cname}")
            is_null_c = F.coalesce(ov_c.getField("is_null"), F.lit(False))
            casted = cast_override_value(f"`__ov_p_{cname}`.`val`", types[cname])
            fail_terms.append(F.when(ov_c.isNotNull() & (~is_null_c) & casted.isNull(), F.lit(1)).otherwise(F.lit(0)))
        ov_d = F.col("__ov_p_deleted_at")
        is_null_d = F.coalesce(ov_d.getField("is_null"), F.lit(False))
        casted_d = cast_override_value("`__ov_p_deleted_at`.`val`", T.TimestampType())
        fail_terms.append(F.when(ov_d.isNotNull() & (~is_null_d) & casted_d.isNull(), F.lit(1)).otherwise(F.lit(0)))
        total_expr = fail_terms[0]
        for term in fail_terms[1:]:
            total_expr = total_expr + term
        row = wide_df.agg(F.sum(total_expr).alias("n")).first()
        return int((row["n"] if row is not None else 0) or 0)

    ctx.warn("override_cast_failed", _cast_fail_count(ov_wide))

    def _meta_exprs() -> list:
        return [F.col(f"__ov_p_{mc}").alias(f"__ov_m_{mc}") for mc in return_field_meta]

    case_a = base_df.select(*out_cols).join(ov_wide, list(pk), "left").select(
        *[F.col(c) if c in pk else _overlay(c, F.col(c)) for c in out_cols],
        _del_expr(F.lit(None).cast("timestamp")),
        F.lit(False).alias(keep_owner_col),
        *_meta_exprs(),
    )

    ov_missing = ov_wide.join(base_df.select(*pk), list(pk), "left_anti").persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(ov_missing)
    if ov_missing.limit(1).count() == 0:
        if not allow_insert:
            ctx.warn("override_unmatched_pk", 0)
        return case_a

    parts = [case_a]
    cur = ctx.current_target()
    if cur is not None:
        missing_cur = [c for c in (*out_cols, "deleted_at") if c not in cur.columns]
        if missing_cur:
            raise ConfigError(f"{ctx.spec.trg_tbl}: bảng đích thiếu {missing_cur}")
        cur_proj = cur.select(
            *[F.col(c).cast(types[c]).alias(c) for c in out_cols],
            F.col("deleted_at").cast("timestamp").alias("__cur_deleted_at"),
        )
        case_b = cur_proj.join(ov_missing, list(pk), "inner").select(
            *[F.col(c) if c in pk else _overlay(c, F.col(c)) for c in out_cols],
            _del_expr(F.col("__cur_deleted_at")),
            F.lit(True).alias(keep_owner_col),
            *_meta_exprs(),
        )
        parts.append(case_b)
        ov_still_missing = ov_missing.join(cur.select(*pk), list(pk), "left_anti").persist(StorageLevel.MEMORY_AND_DISK)
        ctx.cached.append(ov_still_missing)
    else:
        ov_still_missing = ov_missing

    if allow_insert:
        defaults = insert_defaults or {}
        ins_del = _del_expr(F.lit(None).cast("timestamp"))
        with_del = ov_still_missing.withColumn("__ins_deleted_at", ins_del)
        ins_exprs = []
        for c in out_cols:
            if c in pk:
                ins_exprs.append(F.col(c).cast(types[c]).alias(c))
                continue
            default_spec = defaults.get(c)
            if callable(default_spec):
                fb = default_spec(F.col("__ins_deleted_at")).cast(types[c])
            elif default_spec is not None:
                fb = F.lit(default_spec).cast(types[c])
            else:
                fb = F.lit(None).cast(types[c])
            ins_exprs.append(_overlay(c, fb))
        case_c = with_del.select(
            *ins_exprs,
            F.col("__ins_deleted_at").alias(deleted_at_col),
            F.lit(True).alias(keep_owner_col),
            *_meta_exprs(),
        )
        parts.append(case_c)
    else:
        unmatched = ov_still_missing.count()
        ctx.warn("override_unmatched_pk", unmatched)

    result = parts[0]
    for p in parts[1:]:
        result = result.unionByName(p)
    return result
