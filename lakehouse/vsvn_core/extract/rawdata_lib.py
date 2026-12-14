FABRIC_NOTEBOOK_NAME = 'NB_LIB_EXTRACT_RAWDATA'
FABRIC_NOTEBOOK_KIND = 'library'

# %% cell id=b756d39b
import json
import random
import re
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import reduce
from typing import Callable, Optional
from urllib.parse import unquote

from delta.tables import DeltaTable
from pyspark import StorageLevel, inheritable_thread_target
from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (ArrayType, BooleanType, IntegerType, LongType, MapType, StringType, StructField,
                               StructType)

try:
    from pyspark.errors import AnalysisException
except ImportError:
    from pyspark.sql.utils import AnalysisException

CTRL_SCHEMA       = "lh_vv_ctrl.dbo"
T_PIPELINE_CONFIG = f"{CTRL_SCHEMA}.ctrl_mng_pipeline_config"
T_WATERMARK       = f"{CTRL_SCHEMA}.ctrl_mng_watermark"
T_REGISTRY        = f"{CTRL_SCHEMA}.ctrl_cfg_schema_registry"
T_LOG_RUN         = f"{CTRL_SCHEMA}.ctrl_log_run"
T_LOG_TABLE_RUN   = f"{CTRL_SCHEMA}.ctrl_log_table_run"
T_CDC_STATE       = f"{CTRL_SCHEMA}.ctrl_cdc_state"
T_CDC_REJECT      = f"{CTRL_SCHEMA}.ctrl_cdc_reject"

UTC_TS_FORMAT = "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'"
UTC_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
AUDIT_COLUMNS = (("created_at", "timestamp"), ("updated_at", "timestamp"))
TECH_COLUMNS = (("deleted", "boolean"), ("_source_db", "string")) + AUDIT_COLUMNS

IDENT_RE     = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
JSON_PATH_RE = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*")
MIN_TS       = datetime(1900, 1, 1)

LOAD_MODES     = ("CDC", "DOC", "DOC_ARRAY", "LANG", "LANG_ARRAY")
SNAPSHOT_MODES = ("DOC", "DOC_ARRAY", "LANG", "LANG_ARRAY")
SNAPSHOT_TECH_COLUMNS = (("_crawled_at", "timestamp"), ("_event_id", "string"), ("_first_seen_at", "timestamp"),
                         ("_last_seen_at", "timestamp")) + AUDIT_COLUMNS
PATH_SCOPES = ("_doc", "_root", "_align", "_lang", "_pos", "_langs")

# %% cell id=146e9a83
def utc_now() -> datetime:
    """Thời điểm hiện tại theo UTC, bỏ thông tin múi giờ.

    Input : không
    Output: datetime không kèm tzinfo, giá trị theo giờ UTC
    Ví dụ : lúc 16:30 giờ Việt Nam -> datetime(2026, 10, 2, 9, 30, ...)
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)

def utc_ts_text(dt: datetime) -> str:
    """Đồng hồ MERGE dạng UTC yyyy-MM-dd'T'HH:mm:ss.SSS'Z'. Cắt micro giây, không làm tròn.

    Input : dt — datetime không kèm tzinfo, giá trị đã là UTC
    Output: str khớp UTC_TS_RE
    Ví dụ : datetime(2026, 10, 9, 16, 20, 1, 123999) -> "2026-10-09T16:20:01.123Z"
    """
    text = dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"
    if not UTC_TS_RE.fullmatch(text):
        raise ConfigError(f"đồng hồ UTC không đúng dạng: {text}")
    return text

def to_bool(value) -> bool:
    """Chuẩn hoá giá trị bool từ tham số notebook.

    Input : value — bool | str | int | None
    Output: True nếu value là "1", "true", "yes", "y" (không phân biệt hoa thường), ngược lại False
    Ví dụ : to_bool(True) -> True ; to_bool("TRUE") -> True ; to_bool("0") -> False ; to_bool(None) -> False
    """
    return str(value).strip().lower() in ("1", "true", "yes", "y")

def split_csv(value) -> list:
    """Tách chuỗi phân cách bởi dấu phẩy, bỏ khoảng trắng và phần tử rỗng.

    Input : value — str | None, vd " slv_products, slv_orders ,,"
    Output: list[str]
    Ví dụ : split_csv(" slv_products, slv_orders ,,") -> ["slv_products", "slv_orders"] ; split_csv("") -> []
    """
    return [x.strip() for x in str(value or "").split(",") if x.strip()]

def short_error(e: BaseException, limit: int = 4000) -> str:
    """Chuỗi lỗi ngắn gọn: "<TênLỗi>: <nội dung>", cắt còn tối đa `limit` ký tự.

    Input : e — exception ; limit — số ký tự tối đa (mặc định 4000)
    Output: str
    Ví dụ : short_error(ValueError("sai kiểu")) -> "ValueError: sai kiểu"
    """
    return f"{type(e).__name__}: {e}"[:limit]

# %% cell id=d261413d
_LOG_LOCK = threading.Lock()

def log(msg: str, level: str = "INFO", wave: Optional[int] = None, table: Optional[str] = None) -> None:
    """In 1 dòng log định dạng cố định, an toàn khi gọi từ nhiều luồng.

    Input : msg — nội dung ; level — INFO | WARN | ERROR ; wave — số wave (tuỳ chọn) ; table — tên bảng (tuỳ chọn)
    Output: không (in ra console)
    Ví dụ : log("ok in=12", wave=1, table="slv_products")
            -> [09:41:31][INFO][w1][slv_products] ok in=12
    """
    tags = f"[{datetime.now(timezone.utc):%H:%M:%S}][{level}]"
    tags += f"[w{wave}]" if wave is not None else ""
    tags += f"[{table}]" if table else ""
    with _LOG_LOCK:
        print(f"{tags} {msg}", flush=True)

# %% cell id=db06dad6
_TYPE_CACHE: dict = {}

def is_identifier(name) -> bool:
    """Tên 1 phần (schema, bảng, cột) có hợp lệ không.

    Input : name — str | None
    Output: bool. Hợp lệ khi bắt đầu bằng chữ cái, sau đó chỉ có chữ, số, "_"
    Ví dụ : is_identifier("slv_products") -> True ; is_identifier("_raw") -> False ; is_identifier("a-b") -> False
    """
    return bool(name) and IDENT_RE.fullmatch(name) is not None

def is_fq_name(name) -> bool:
    """Tên nhiều phần ngăn bởi dấu chấm có hợp lệ không (mọi phần đều là identifier).

    Input : name — str, vd "lh_vv_bronze.dbo.partner_raw_data"
    Output: bool
    Ví dụ : is_fq_name("lh_vv_silver.dbo") -> True ; is_fq_name("lh.dbo.`x`") -> False
    """
    return bool(name) and all(is_identifier(part) for part in name.split("."))

def quote_name(fq_name: str) -> str:
    """Bọc từng phần của tên bằng backtick để dùng trong Spark SQL.

    Input : fq_name — tên đã kiểm tra bằng is_fq_name, vd "lh_vv_silver.dbo.slv_x"
    Output: str
    Ví dụ : quote_name("lh_vv_silver.dbo.slv_x") -> "`lh_vv_silver`.`dbo`.`slv_x`"
    """
    return ".".join(f"`{part}`" for part in fq_name.split("."))

def canonical_type(data_type: str) -> str:
    """Kiểm tra kiểu dữ liệu bằng Spark (CAST(NULL AS <kiểu>)) và trả về tên chuẩn.
    Kết quả được cache theo tên kiểu.

    Input : data_type — str, vd "BIGINT", "decimal(19, 4)", "Timestamp"
    Output: str tên chuẩn của Spark (simpleString). Kiểu sai -> ValueError
    Ví dụ : canonical_type("BIGINT") -> "bigint" ; canonical_type("decimal(19, 4)") -> "decimal(19,4)"
            canonical_type("strng") -> ValueError("data_type không hợp lệ 'strng'")
    """
    key = re.sub(r"\s+", "", (data_type or "").lower())
    if key not in _TYPE_CACHE:
        try:
            if not re.fullmatch(r"[a-z]+(\(\d+(,\d+)?\))?", key):
                raise ValueError(key)
            _TYPE_CACHE[key] = spark.sql(f"SELECT CAST(NULL AS {key}) AS x").schema[0].dataType.simpleString()
        except Exception:
            raise ValueError(f"data_type không hợp lệ '{data_type}'") from None
    return _TYPE_CACHE[key]

# %% cell id=e7b1fa18
TRANSIENT_MARKERS = (
    "ConcurrentAppendException", "ConcurrentDeleteReadException", "ConcurrentDeleteDeleteException",
    "ConcurrentTransactionException", "ConcurrentWriteException", "MetadataChangedException",
    "ProtocolChangedException", "TooManyRequestsForCapacity", "Connection reset",
)

def is_transient(e: BaseException) -> bool:
    """Lỗi có phải lỗi tạm thời (nên thử lại) không. So theo tên lớp lỗi và nội dung.

    Input : e — exception (kể cả lỗi Java bọc qua Py4J)
    Output: bool
    Ví dụ : is_transient(Exception("io.delta.exceptions.ConcurrentAppendException: ...")) -> True
            is_transient(ValueError("cột không tồn tại")) -> False
    """
    text = f"{type(e).__name__} {e}"
    return any(marker in text for marker in TRANSIENT_MARKERS)

def with_retry(fn: Callable, label: str, attempts: int = 6, base_s: float = 2.0):
    """Chạy fn(); nếu lỗi tạm thời thì chờ base_s * 2^(lần-1) + 0..1 giây ngẫu nhiên rồi chạy lại, tối đa `attempts` lần.
    [03/10 3P] attempts 4 -> 6 (tổng chờ ~62s) + jitter: partner và 3rd-party chạy song song (ForEach FL_00) có thể ghi
    cùng bảng control; jitter tránh 2 run thử lại đúng cùng lúc. Partner: chỉ thêm lượt thử lại, logic không đổi.

    Input : fn — hàm không tham số ; label — tên thao tác để ghi log ; attempts — số lần chạy tối đa ;
            base_s — thời gian chờ lần đầu (giây)
    Output: giá trị fn() trả về. Hết lượt hoặc lỗi không tạm thời -> raise lỗi gốc
    Ví dụ : with_retry(lambda: df.write.mode("append").saveAsTable(t), "ctrl_log_table_run")
            -> xung đột lần 1: chờ ~2s, lần 2: ~4s, ... lần 5: ~32s, lần 6 lỗi thì raise
    """
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as e:
            if i == attempts or not is_transient(e):
                raise
            wait = base_s * 2 ** (i - 1) + random.uniform(0, 1)
            log(f"{label}: lỗi tạm thời, thử lại sau {wait:.0f}s ({i}/{attempts - 1})", "WARN")
            time.sleep(wait)

# %% cell id=2b674d7f
CAST_FN = "TRY_CAST" if spark.conf.get("spark.sql.ansi.enabled", "false").lower() == "true" else "CAST"

CONVERT_RULES = {
    "NONE":           "{cast}({col} AS {dt})",
    "EPOCH_S_TS":     None,
    "EPOCH_MS_TS":    None,
    "EPOCH_US_TS":    None,
    "EPOCH_AUTO_TS":  None,
    "ISO_UTC_TS":     None,
    "DATE_DAYS":      "{cast}(date_add(DATE'1970-01-01', {cast}({col} AS INT)) AS {dt})",
    "DECIMAL_BASE64": None,
    "LOWER_TRIM":     "{cast}(lower(trim({col})) AS {dt})",
}

TIME_RULES = ("EPOCH_S_TS", "EPOCH_MS_TS", "EPOCH_US_TS", "EPOCH_AUTO_TS", "ISO_UTC_TS")
EPOCH_FN = {"EPOCH_S_TS": "timestamp_seconds", "EPOCH_MS_TS": "timestamp_millis", "EPOCH_US_TS": "timestamp_micros"}
EPOCH_AUTO_RULE = "EPOCH_AUTO_TS"
ISO_INSTANT_RE = (
    "^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]"
    "([.][0-9]+)?(Z|[+-][0-9][0-9]:[0-9][0-9])$"
)
UTC_SELF_CHECK = (
    ("1791562801123", "EPOCH_MS_TS", 1791562801123),
    ("1791562801", "EPOCH_S_TS", 1791562801000),
    ("0", "EPOCH_S_TS", None),
    ("2026-10-08T08:25:03.999Z", "ISO_UTC_TS", 1791447903999),
    ("2026-10-08T08:25:03.721Z", "ISO_UTC_TS", 1791447903721),
    ("2026-10-09T23:20:01.123+07:00", "ISO_UTC_TS", 1791562801123),
    ("1970-01-01T00:00:00Z", "ISO_UTC_TS", 0),
    ("2026-10-08", "ISO_UTC_TS", None),
    ("1791562801123", "EPOCH_AUTO_TS", 1791562801123),
    ("1791562801", "EPOCH_AUTO_TS", 1791562801000),
    ("0", "EPOCH_AUTO_TS", None),
    ("17915628011", "EPOCH_AUTO_TS", None),
    ("253402214400", "EPOCH_AUTO_TS", None),
    ("17915628011234", "EPOCH_AUTO_TS", None),
    ("-1791562801", "EPOCH_AUTO_TS", None),
    ("abc", "EPOCH_AUTO_TS", None),
)

DERIVED_RULES = ("HASH_MD5_UUID", "HASH_SHA256", "HASH_SHA256_PIPE")
ARG_RULES = {"ARRAY_PICK", "ARRAY_AT", "ENUM_MAP", "ARRAY_PROJECT", "JSON_PICK"}
MULTI_PART_RULES = set(DERIVED_RULES) | {"COALESCE", "JSON_PICK"}
SNAPSHOT_ONLY_RULES = set(DERIVED_RULES) | {"COALESCE", "ARRAY_PICK", "ARRAY_AT", "ENUM_MAP", "ARRAY_PROJECT", "POS_1BASED", "JSON_PICK"}

def decimal_base64_sql(col: str, data_type: str) -> str:
    """Biểu thức SQL giải mã decimal của Debezium (decimal.handling.mode = precise):
    chuỗi base64 của số nguyên chưa chia scale, big-endian, bù 2 -> decimal(p,s).
    Chỉ dùng hàm Spark có sẵn (không UDF). Hỗ trợ tới 15 byte; vượt kiểu đích -> NULL.

    Input : col — tên cột chuỗi đã quote, vd "`_raw__total_payment`" ; data_type — "decimal(p,s)"
    Output: str biểu thức SQL
    Ví dụ : 'CMHohyA=' -> byte 08 C1 E8 87 20 -> 37612980000 -> decimal(19,4) = 3761298.0000
            'C319PYA=' -> 49350000000 -> 4935000.0000 ; '/w==' (0xFF) -> -1 -> -0.0001
    """
    scale = int(re.fullmatch(r"decimal\(\d+,(\d+)\)", data_type).group(1))
    hx, nbytes = f"hex(unbase64({col}))", f"length(unbase64({col}))"
    low = f"CAST(conv(right({hx}, 14), 16, 10) AS DECIMAL(38,0))"
    high = (f"CAST(CASE WHEN length({hx}) > 14 THEN conv(left({hx}, length({hx}) - 14), 16, 10) "
            f"ELSE '0' END AS DECIMAL(38,0))")
    unsigned = f"({high} * CAST('{2 ** 56}' AS DECIMAL(38,0)) + {low})"
    two_pow = "CASE " + " ".join(f"WHEN {nbytes} = {i} THEN CAST('{2 ** (8 * i)}' AS DECIMAL(38,0))"
                                 for i in range(1, 16)) + " END"
    signed = (f"(CASE WHEN CAST(conv(left({hx}, 2), 16, 10) AS INT) >= 128 "
              f"THEN {unsigned} - {two_pow} ELSE {unsigned} END)")
    return f"CAST({signed} / CAST('{10 ** scale}' AS DECIMAL(38,0)) AS {data_type})"

def utc_ts_sql(ts_sql: str) -> str:
    """Biểu thức SQL đưa timestamp về chuỗi UTC cố định, không phụ thuộc session time zone khi tự kiểm tra.

    Input : ts_sql — biểu thức timestamp
    Output: str biểu thức concat(date, 'T', time, 'Z')
    """
    utc = f"to_utc_timestamp({ts_sql}, current_timezone())"
    return (
        f"concat(date_format({utc}, 'yyyy-MM-dd'), 'T', "
        f"date_format({utc}, 'HH:mm:ss.SSS'), 'Z')"
    )

def time_rule_sql(col: str, rule: str) -> str:
    """Biểu thức epoch hoặc ISO -> chuỗi UTC. col đã là biểu thức SQL (cột quote hoặc hằng).

    Số 0 của epoch là sentinel -> NULL. ISO thiếu giờ hoặc thiếu múi giờ -> NULL.
    """
    if rule == "ISO_UTC_TS":
        cast_ts = f"to_utc_timestamp({CAST_FN}({col} AS TIMESTAMP), current_timezone())"
        return f"CASE WHEN {col} RLIKE '{ISO_INSTANT_RE}' THEN {cast_ts} END"
    if rule == EPOCH_AUTO_RULE:
        n = f"{CAST_FN}({col} AS BIGINT)"
        digits = f"{col} RLIKE '^[0-9]+$'"
        return (f"CASE WHEN {n} = 0 THEN NULL "
                f"WHEN {digits} AND length({col}) = 13 THEN timestamp_millis({n}) "
                f"WHEN {digits} AND length({col}) <= 10 THEN timestamp_seconds({n}) END")
    fn = EPOCH_FN[rule]
    cast_n = f"{CAST_FN}({col} AS BIGINT)"
    return f"CASE WHEN {cast_n} = 0 THEN NULL ELSE {fn}({cast_n}) END"

def unset_raw_sql(c) -> str:
    """True khi giá trị gốc là epoch 0. ISO và rule khác -> false, không tính là cast-null."""
    if c.convert_rule in EPOCH_FN or c.convert_rule == EPOCH_AUTO_RULE:
        return f"coalesce({CAST_FN}(`{c.raw_col}` AS BIGINT) = 0, false)"
    return "false"

def assert_utc_format() -> None:
    """Tự kiểm tra dạng UTC trên hằng số, trước khi đọc bảng. Sai -> ConfigError, không ghi gì."""
    parts = []
    for i, (raw, rule, expected) in enumerate(UTC_SELF_CHECK):
        lit = "'" + raw.replace("'", "''") + "'"
        exp = "CAST(NULL AS BIGINT)" if expected is None else str(expected)
        parts.append(f"SELECT {i} AS i, unix_millis(({time_rule_sql(lit, rule)})) AS got, {exp} AS expected")
    rows = spark.sql(" UNION ALL ".join(parts)).collect()
    bad = [f"case {r['i']}: got={r['got']!r} expected={r['expected']!r}" for r in rows if r["got"] != r["expected"]]
    if bad:
        raise ConfigError("UTC format self-check FAIL:\n  - " + "\n  - ".join(bad))
    log(f"UTC format self-check PASS timezone={spark.conf.get('spark.sql.session.timeZone')}")

def derived_sql(raw_cols: list, rule: str) -> str:
    """[03/10 3P] Biểu thức SQL khoá suy ra từ nhiều cột chuỗi. Có phần NULL hoặc rỗng (sau trim) -> NULL,
    để dòng bị tính là thiếu khoá thay vì sinh khoá sai (vd hash của "google|123|").

    Input : raw_cols — tên cột chuỗi (chưa quote), theo thứ tự trong json_path ; rule — 1 phần tử DERIVED_RULES
    Output: str biểu thức, dùng với F.expr(...)
    Ví dụ : derived_sql(["_raw__poi_id__0", "_raw__poi_id__1"], "HASH_MD5_UUID")
              ("google", "ChIJ123") -> "83c577de-0491-adff-5ce0-a78f7b7dc193"
            derived_sql([...], "HASH_SHA256_PIPE")   (" google", "1", "uri ") = sha2("google|1|uri", 256)
            1 phần NULL hoặc "  " -> NULL
    """
    cols = [f"`{c}`" for c in raw_cols]
    missing = " OR ".join(f"{c} IS NULL OR trim({c}) = ''" for c in cols)
    if rule == "HASH_MD5_UUID":
        value = (f"regexp_replace(md5(concat({', '.join(cols)})), "
                 "'^(.{8})(.{4})(.{4})(.{4})(.{12})$', '$1-$2-$3-$4-$5')")
    elif rule == "HASH_SHA256":
        value = f"sha2(concat({', '.join(cols)}), 256)"
    elif rule == "HASH_SHA256_PIPE":
        value = f"sha2(concat_ws('|', {', '.join(f'trim({c})' for c in cols)}), 256)"
    else:
        raise ValueError(f"rule khoá suy ra không hỗ trợ: {rule}")
    return f"CASE WHEN {missing} THEN CAST(NULL AS STRING) ELSE {value} END"

import json as _json
import re as _re

_RULE_IDENT = _re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_RULE_PATH = _re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*")
_RULE_TOKEN = _re.compile(r"[A-Za-z0-9_]+")
_JSON_OPTS = "map('allowUnquotedControlChars','true','allowSingleQuotes','true')"
_FIELD_TYPES = {"int", "bigint", "string", "boolean", "double"}
_KIND = {"boolean", "object"}
_INT32 = 2147483647
_MAX_INDEX = 63

def _index(value, label):
    if type(value) is not int or not 0 <= value <= _MAX_INDEX:
        raise ValueError(f"{label} phải là int 0..{_MAX_INDEX}")
    return value

def _need_object(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} phải là object JSON")
    return value

def _tokens(items, label):
    if not isinstance(items, list) or not items or len(items) > 64:
        raise ValueError(f"{label} phải là list 1..64 phần tử")
    if len(set(items)) != len(items):
        raise ValueError(f"{label} bị trùng")
    for item in items:
        if not isinstance(item, str) or not _RULE_TOKEN.fullmatch(item):
            raise ValueError(f"{label} có token không hợp lệ")
    return items

def _path(value, label):
    if not isinstance(value, str) or not _RULE_PATH.fullmatch(value):
        raise ValueError(f"{label} không phải đường dẫn")
    return value

def _ident(value, label):
    if not isinstance(value, str) or not _RULE_IDENT.fullmatch(value):
        raise ValueError(f"{label} không phải tên")
    return value

def _int32(value, label):
    if type(value) is not int or not -_INT32 - 1 <= value <= _INT32:
        raise ValueError(f"{label} không phải int32")
    return value

def parse_convert_arg(rule, text):
    """Đối số convert_arg -> dict. Sai ngữ pháp -> ValueError.

    Input : rule — tên rule ; text — chuỗi JSON hoặc None
    Output: dict đã kiểm tra
    Ví dụ : parse_convert_arg("ENUM_MAP", '{"map":{"PRICE_LEVEL_FREE":0}}')
    """
    if rule not in {"ARRAY_PICK", "ARRAY_AT", "ENUM_MAP", "ARRAY_PROJECT", "JSON_PICK"}:
        if text not in (None, ""):
            raise ValueError(f"{rule} không được có convert_arg")
        return {}
    if text in (None, ""):
        raise ValueError(f"{rule} thiếu convert_arg")
    try:
        raw = _json.loads(text) if isinstance(text, str) else text
    except _json.JSONDecodeError as exc:
        raise ValueError(f"convert_arg không phải JSON: {exc}") from exc
    obj = _need_object(raw, "convert_arg")
    if rule == "ARRAY_PICK":
        if set(obj) != {"match", "values", "take"}:
            raise ValueError("ARRAY_PICK chỉ có match, values, take")
        return {"match": _path(obj["match"], "match"), "values": _tokens(obj["values"], "values"),
                "take": _path(obj["take"], "take")}
    if rule == "ARRAY_AT":
        if set(obj) != {"index", "take"}:
            raise ValueError("ARRAY_AT chỉ có index, take")
        return {"index": _index(obj["index"], "index"), "take": _path(obj["take"], "take")}
    if rule == "ENUM_MAP":
        if set(obj) != {"map"}:
            raise ValueError("ENUM_MAP chỉ có map")
        mapping = _need_object(obj["map"], "map")
        if not mapping or len(mapping) > 64:
            raise ValueError("map phải có 1..64 token")
        return {"map": {_ident(k, "token") if False else _tokens([k], "token")[0]: _int32(v, k)
                        for k, v in mapping.items()}}
    if rule == "ARRAY_PROJECT":
        if set(obj) != {"fields", "keep_nulls"} or type(obj["keep_nulls"]) is not bool:
            raise ValueError("ARRAY_PROJECT cần fields và keep_nulls boolean")
        fields = obj["fields"]
        if not isinstance(fields, list) or not fields or len(fields) > 64:
            raise ValueError("fields phải là list 1..64")
        names = []
        clean = []
        for field in fields:
            field = _need_object(field, "field")
            if set(field) != {"name", "path", "type"}:
                raise ValueError("field chỉ có name, path, type")
            name = _ident(field["name"], "name")
            if field["type"] not in _FIELD_TYPES:
                raise ValueError("type không hỗ trợ")
            names.append(name)
            clean.append({"name": name, "path": _path(field["path"], "path"), "type": field["type"]})
        if len(set(names)) != len(names):
            raise ValueError("field.name bị trùng")
        return {"fields": clean, "keep_nulls": obj["keep_nulls"]}
    if set(obj) != {"members"}:
        raise ValueError("JSON_PICK chỉ có members")
    members = obj["members"]
    if not isinstance(members, list) or not members or len(members) > 64:
        raise ValueError("members phải là list 1..64")
    clean = []
    seen = []
    for member in members:
        member = _need_object(member, "member")
        if set(member) == {"name", "kind", "keys"}:
            name = _ident(member["name"], "name")
            if member["kind"] not in _KIND:
                raise ValueError("kind không hỗ trợ")
            keys = _tokens(member["keys"], "keys")
            clean.append({"name": name, "kind": member["kind"], "keys": keys})
            seen.extend(keys)
        elif set(member) == {"key", "kind"}:
            key = _ident(member["key"], "key")
            if member["kind"] not in _KIND:
                raise ValueError("kind không hỗ trợ")
            clean.append({"key": key, "kind": member["kind"]})
            seen.append(key)
        else:
            raise ValueError("member không đúng dạng")
    if len(set(seen)) != len(seen):
        raise ValueError("JSON_PICK trùng khóa")
    return {"members": clean}

def json_pick_keys(arg):
    """Thứ tự khóa phẳng của JSON_PICK. Ví dụ members flags rồi parkingOptions."""
    keys = []
    for member in arg["members"]:
        keys.extend(member["keys"] if "keys" in member else [member["key"]])
    return keys

def array_pick_sql(raw_col, arg):
    """SQL ARRAY_PICK. Ví dụ match types[0] = street_number rồi lấy longText."""
    raw = f"`{raw_col}`"
    parts = []
    for token in arg["values"]:
        pred = f"get_json_object(e, '$.{arg['match']}[0]') = '{token}'"
        parts.append(f"try_element_at(filter(from_json({raw}, 'array<string>', {_JSON_OPTS}), e -> {pred}), 1)")
    chosen = parts[0] if len(parts) == 1 else "coalesce(" + ", ".join(parts) + ")"
    return f"get_json_object({chosen}, '$.{arg['take']}')"

def array_pick_cn_sql(raw_col):
    """True khi raw có giá trị nhưng không phải mảng. Ví dụ 'abc' -> true."""
    raw = f"`{raw_col}`"
    return f"{raw} IS NOT NULL AND from_json({raw}, 'array<string>', {_JSON_OPTS}) IS NULL"

def array_at_sql(raw_col, arg):
    """SQL ARRAY_AT. Ví dụ index 0, take displayName -> displayName của phần tử đầu."""
    raw = f"`{raw_col}`"
    elem = f"try_element_at(from_json({raw}, 'array<string>', {_JSON_OPTS}), {arg['index'] + 1})"
    return f"get_json_object({elem}, '$.{arg['take']}')"

def enum_map_sql(raw_col, data_type, arg, cast_fn):
    """SQL ENUM_MAP. Ví dụ PRICE_LEVEL_FREE -> 0."""
    raw = f"`{raw_col}`"
    whens = " ".join(f"WHEN '{token}' THEN {value}" for token, value in arg["map"].items())
    return f"{cast_fn}(CASE trim({raw}) {whens} END AS {data_type})"

def array_project_sql(raw_col, arg, cast_fn):
    """SQL ARRAY_PROJECT. Ví dụ periods -> JSON đúng thứ tự field."""
    raw = f"`{raw_col}`"
    fields = ", ".join(
        f"'{field['name']}', {cast_fn}(get_json_object(e, '$.{field['path']}') AS {field['type']})"
        for field in arg["fields"]
    )
    ignore = "false" if arg["keep_nulls"] else "true"
    return (
        f"to_json(transform(from_json({raw}, 'array<string>', {_JSON_OPTS}), "
        f"e -> named_struct({fields})), map('ignoreNullFields', '{ignore}'))"
    )

def array_project_cn_sql(raw_col, arg, cast_fn):
    """True khi mảng không parse được hoặc 1 field có raw nhưng cast ra NULL."""
    raw = f"`{raw_col}`"
    checks = []
    for field in arg["fields"]:
        got = f"get_json_object(e, '$.{field['path']}')"
        checks.append(f"({got} IS NOT NULL AND {cast_fn}({got} AS {field['type']}) IS NULL)")
    bad_field = " OR ".join(checks) if checks else "false"
    return (
        f"{raw} IS NOT NULL AND (from_json({raw}, 'array<string>', {_JSON_OPTS}) IS NULL OR "
        f"exists(from_json({raw}, 'array<string>', {_JSON_OPTS}), e -> "
        f"from_json(e, 'map<string,string>', {_JSON_OPTS}) IS NULL OR {bad_field}))"
    )

def pos_1based_sql(raw_col, data_type, cast_fn):
    """SQL POS_1BASED. Ví dụ _pos 0 -> 1."""
    raw = f"`{raw_col}`"
    return f"{cast_fn}({cast_fn}({raw} AS BIGINT) + 1 AS {data_type})"

def coalesce_raw_sql(part_cols):
    """SQL gộp phần COALESCE. Ví dụ coalesce(`_raw__open_now__0`, `_raw__open_now__1`)."""
    return "coalesce(" + ", ".join(f"`{col}`" for col in part_cols) + ")"

def _json_piece(key, part_col):
    return (
        f"CASE WHEN array_contains(_top_keys, '{key}') "
        f"THEN concat('\"{key}\":', coalesce(`{part_col}`, 'null')) END"
    )

def json_pick_sql(part_cols, arg):
    """SQL JSON_PICK. Ví dụ flags object và parkingOptions khi khóa có mặt."""
    keys = json_pick_keys(arg)
    key_col = dict(zip(keys, part_cols))
    members = []
    for member in arg["members"]:
        if "keys" in member:
            bits = ", ".join(_json_piece(key, key_col[key]) for key in member["keys"])
            members.append(f"concat('\"{member['name']}\":{{', concat_ws(',', {bits}), '}}')")
        else:
            members.append(_json_piece(member["key"], key_col[member["key"]]))
    return "concat('{', concat_ws(',', " + ", ".join(members) + "), '}')"

def json_pick_bad_sql(part_cols, arg):
    """True khi khóa có mặt nhưng không đúng kind. Ví dụ boolean mà giá trị là chuỗi."""
    keys = json_pick_keys(arg)
    checks = []
    index = 0
    for member in arg["members"]:
        member_keys = member["keys"] if "keys" in member else [member["key"]]
        for _key in member_keys:
            col = f"`{part_cols[index]}`"
            index += 1
            if member["kind"] == "boolean":
                ok = f"{col} IN ('true', 'false')"
            else:
                ok = f"ltrim({col}) LIKE '{{%' AND from_json({col}, 'map<string,string>', {_JSON_OPTS}) IS NOT NULL"
            checks.append(f"(array_contains(_top_keys, '{_key}') AND {col} IS NOT NULL AND NOT ({ok}))")
    return " OR ".join(checks) if checks else "false"

def convert_sql(raw_col: str, data_type: str, convert_rule: str, arg=None) -> str:
    """Biểu thức SQL chuyển 1 cột chuỗi sang kiểu đích theo convert_rule.

    Input : raw_col — tên cột chuỗi ; data_type — kiểu đích ; convert_rule — tên rule ; arg — JSON hoặc None
    Output: str biểu thức, dùng với F.expr(...)
    Ví dụ : convert_sql("_raw__id", "bigint", "NONE") -> "CAST(`_raw__id` AS bigint)"
            convert_sql("_raw__price_level", "int", "ENUM_MAP", '{"map":{"PRICE_LEVEL_FREE":0}}')
    """
    col = f"`{raw_col}`"
    if convert_rule == "DECIMAL_BASE64":
        return decimal_base64_sql(col, data_type)
    if convert_rule in TIME_RULES:
        return time_rule_sql(col, convert_rule)
    if convert_rule == "ARRAY_PICK":
        return array_pick_sql(raw_col, parse_convert_arg(convert_rule, arg))
    if convert_rule == "ARRAY_AT":
        return array_at_sql(raw_col, parse_convert_arg(convert_rule, arg))
    if convert_rule == "ENUM_MAP":
        return enum_map_sql(raw_col, data_type, parse_convert_arg(convert_rule, arg), CAST_FN)
    if convert_rule == "ARRAY_PROJECT":
        return array_project_sql(raw_col, parse_convert_arg(convert_rule, arg), CAST_FN)
    if convert_rule == "POS_1BASED":
        return pos_1based_sql(raw_col, data_type, CAST_FN)
    if convert_rule == "JSON_PICK":
        name = raw_col[len("_raw__"):] if raw_col.startswith("_raw__") else raw_col
        return f"CASE WHEN `_bad__{name}` THEN NULL ELSE {col} END"
    if convert_rule == "COALESCE":
        return f"{CAST_FN}({col} AS {data_type})"
    return CONVERT_RULES[convert_rule].format(cast=CAST_FN, col=col, dt=data_type)

def cast_null_sql(c) -> str:
    """Biểu thức _cn__ của 1 cột. Không khớp ARRAY_PICK không phải cast-null.

    Input : c — ColumnSpec
    Output: SQL boolean
    Ví dụ : ARRAY_PICK với raw không phải mảng -> true
    """
    rule = c.convert_rule
    if rule in {"ARRAY_PICK", "ARRAY_AT"}:
        return array_pick_cn_sql(c.raw_col)
    if rule == "ARRAY_PROJECT":
        return array_project_cn_sql(c.raw_col, parse_convert_arg(rule, c.convert_arg), CAST_FN)
    if rule == "JSON_PICK":
        return f"`_bad__{c.name}`"
    if rule == "POS_1BASED":
        return "false"
    return f"`{c.raw_col}` IS NOT NULL AND `{c.name}` IS NULL"

def compose_raw_sql(c) -> str:
    """SQL của _raw__ cho COALESCE và JSON_PICK.

    Input : c — ColumnSpec nhiều phần
    Output: SQL
    Ví dụ : COALESCE hai phần -> coalesce(`_raw__c__0`, `_raw__c__1`)
    """
    if c.convert_rule == "COALESCE":
        return coalesce_raw_sql(c.part_cols)
    if c.convert_rule == "JSON_PICK":
        return json_pick_sql(c.part_cols, parse_convert_arg(c.convert_rule, c.convert_arg))
    raise ValueError(f"compose_raw_sql không dùng cho {c.convert_rule}")

def pick_bad_sql(c) -> str:
    """SQL _bad__ của JSON_PICK. Ví dụ boolean nhận chuỗi -> true."""
    return json_pick_bad_sql(c.part_cols, parse_convert_arg(c.convert_rule, c.convert_arg))

def assert_rule_sql() -> None:
    """Tự kiểm tra rule snapshot trên hằng số, trước khi đọc bảng. Sai -> ConfigError.

    Input : không
    Output: None. Lệch kết quả -> ConfigError
    Ví dụ : ARRAY_PICK street_number -> 12 ; ENUM_MAP FREE -> 0 ; POS 0 -> 1
    """
    pick_arg = parse_convert_arg("ARRAY_PICK", '{"match":"types","values":["street_number"],"take":"longText"}')
    at_arg = parse_convert_arg("ARRAY_AT", '{"index":0,"take":"displayName"}')
    enum_arg = parse_convert_arg("ENUM_MAP", '{"map":{"PRICE_LEVEL_FREE":0,"OTHER":9}}')
    proj_arg = parse_convert_arg(
        "ARRAY_PROJECT",
        '{"fields":[{"name":"open_hour","path":"open.hour","type":"int"},'
        '{"name":"close_hour","path":"close.hour","type":"int"}],"keep_nulls":false}',
    )
    flag_arg = parse_convert_arg(
        "JSON_PICK",
        '{"members":[{"key":"takeout","kind":"boolean"},{"key":"parkingOptions","kind":"object"}]}',
    )
    pick_sql = array_pick_sql("raw_json", pick_arg).replace("`raw_json`", "raw_json")
    at_sql = array_at_sql("raw_json", at_arg).replace("`raw_json`", "raw_json")
    enum_sql = enum_map_sql("raw_token", "int", enum_arg, CAST_FN).replace("`raw_token`", "raw_token")
    enum_cn = "raw_token IS NOT NULL AND enum_value IS NULL"
    proj_sql = array_project_sql("raw_json", proj_arg, CAST_FN).replace("`raw_json`", "raw_json")
    proj_cn = array_project_cn_sql("raw_json", proj_arg, CAST_FN).replace("`raw_json`", "raw_json")
    pos_sql = pos_1based_sql("raw_pos", "int", CAST_FN).replace("`raw_pos`", "raw_pos")
    pick_cn = array_pick_cn_sql("raw_json").replace("`raw_json`", "raw_json")
    bad_sql = json_pick_bad_sql(["takeout_raw", "parking_raw"], flag_arg)
    bad_sql = bad_sql.replace("`takeout_raw`", "takeout_raw").replace("`parking_raw`", "parking_raw")
    whole_sql = json_pick_sql(["takeout_raw", "parking_raw"], flag_arg)
    whole_sql = whole_sql.replace("`takeout_raw`", "takeout_raw").replace("`parking_raw`", "parking_raw")
    query = """
        SELECT 'pick_hit' AS name, CAST(pick_value AS STRING) AS got, '12' AS expected FROM (
            SELECT """ + pick_sql + """ AS pick_value
            FROM (SELECT '[{"types":["street_number"],"longText":"12"},{"types":["route"],"longText":"x"}]' AS raw_json) s
        )
        UNION ALL
        SELECT 'pick_miss', CAST(pick_value AS STRING), CAST(NULL AS STRING) FROM (
            SELECT """ + pick_sql + """ AS pick_value
            FROM (SELECT '[{"types":["route"],"longText":"x"}]' AS raw_json) s
        )
        UNION ALL
        SELECT 'pick_bad', CAST(""" + pick_cn + """ AS STRING), 'true' FROM (
            SELECT 'not-array' AS raw_json
        )
        UNION ALL
        SELECT 'at_hit', CAST(""" + at_sql + """ AS STRING), 'a' FROM (
            SELECT '[{"displayName":"a"},{"displayName":"b"}]' AS raw_json
        )
        UNION ALL
        SELECT 'at_miss', CAST(""" + at_sql + """ AS STRING), CAST(NULL AS STRING) FROM (
            SELECT '[]' AS raw_json
        )
        UNION ALL
        SELECT 'at_bad', CAST(""" + pick_cn + """ AS STRING), 'true' FROM (
            SELECT 'not-array' AS raw_json
        )
        UNION ALL
        SELECT 'enum_hit', CAST(enum_value AS STRING), '0' FROM (
            SELECT """ + enum_sql + """ AS enum_value FROM (SELECT 'PRICE_LEVEL_FREE' AS raw_token) s
        )
        UNION ALL
        SELECT 'enum_bad', CAST(""" + enum_cn + """ AS STRING), 'true' FROM (
            SELECT """ + enum_sql + """ AS enum_value, raw_token FROM (SELECT 'UNKNOWN' AS raw_token) s
        )
        UNION ALL
        SELECT 'pos', CAST(""" + pos_sql + """ AS STRING), '1' FROM (SELECT '0' AS raw_pos) s
        UNION ALL
        SELECT 'proj', proj_value, '[{"open_hour":9}]' FROM (
            SELECT """ + proj_sql + """ AS proj_value
            FROM (SELECT '[{"open":{"hour":9}}]' AS raw_json) s
        )
        UNION ALL
        SELECT 'proj_bad_array', CAST(""" + proj_cn + """ AS STRING), 'true' FROM (
            SELECT 'not-array' AS raw_json
        )
        UNION ALL
        SELECT 'proj_bad_cast', CAST(""" + proj_cn + """ AS STRING), 'true' FROM (
            SELECT '[{"open":{"hour":"xx"}}]' AS raw_json
        )
        UNION ALL
        SELECT 'json_ok', CASE WHEN """ + bad_sql + """ THEN 'bad' ELSE """ + whole_sql + """ END,
               '{"takeout":true}'
        FROM (SELECT array('takeout') AS _top_keys, 'true' AS takeout_raw, CAST(NULL AS STRING) AS parking_raw) s
        UNION ALL
        SELECT 'json_bad', CAST(""" + bad_sql + """ AS STRING), 'true'
        FROM (SELECT array('takeout') AS _top_keys, 'yes' AS takeout_raw, CAST(NULL AS STRING) AS parking_raw) s
    """
    rows = spark.sql(query).collect()
    bad = [f"{r['name']}: got={r['got']!r} expected={r['expected']!r}" for r in rows if r["got"] != r["expected"]]
    if bad:
        raise ConfigError("rule self-check FAIL:\n  - " + "\n  - ".join(bad))
    log("rule self-check PASS")

# %% cell id=b1fa6f87
JSON_OPTIONS = {"allowUnquotedControlChars": "true", "allowSingleQuotes": "true"}
CORRUPT_COL = "__corrupt"

def parse_json_strings(json_col: Column, paths) -> Column:
    """Parse cột chuỗi JSON thành struct; mọi trường lấy dạng chuỗi (số, object con giữ nguyên văn bản JSON).
    Kèm trường __corrupt chứa chuỗi gốc nếu JSON không hợp lệ.

    Input : json_col — Column chuỗi JSON, vd F.col("after") ; paths — tên trường cấp 1, vd ["id", "meta"]
    Output: Column struct<id:string, meta:string, __corrupt:string>. Lấy trường: parsed.getField("id")
    Ví dụ : '{"id": 7, "meta": {"a": 1}}' -> {id: "7", meta: '{"a":1}', __corrupt: NULL}
            '{"id": "P8", "na'          -> {id: NULL, meta: NULL, __corrupt: '{"id": "P8", "na'}
            '' hoặc '   '               -> NULL   (chuỗi rỗng: KHÔNG có __corrupt, xem is_json_corrupt)
            NULL                        -> NULL
    """
    schema = StructType([StructField(p, StringType()) for p in sorted(set(paths))]
                        + [StructField(CORRUPT_COL, StringType())])
    return F.from_json(json_col, schema, {**JSON_OPTIONS, "columnNameOfCorruptRecord": CORRUPT_COL})

def is_json_corrupt(parsed: Column, json_col: Optional[Column] = None) -> Column:
    """Cờ JSON không parse được, dùng với kết quả của parse_json_strings.

    Input : parsed   — Column struct từ parse_json_strings
            json_col — (tuỳ chọn) Column chuỗi gốc đã đưa vào parse. Truyền vào để bắt cả chuỗi rỗng/khoảng trắng:
                       from_json trả struct NULL mà không ghi __corrupt, nên chỉ nhìn parsed sẽ không thấy.
    Output: Column boolean (True = JSON hỏng; đầu vào NULL -> False)
    Ví dụ : '{"id":'  -> True ; '' -> False nếu không truyền json_col, True nếu có ; '{}' -> False ; NULL -> False
            df.where(is_json_corrupt(F.col("_p"), F.col("after")))  -> các dòng payload hỏng
    """
    corrupt = parsed.getField(CORRUPT_COL).isNotNull()
    if json_col is None:
        return corrupt
    return corrupt | (json_col.isNotNull() & parsed.isNull())

# %% cell id=f7f9b4ba
class ConfigError(Exception):
    """Cấu hình sai: dừng ngay, chưa ghi gì."""

class CastNullError(Exception):
    """Giá trị có ở raw nhưng thành NULL khi chuyển kiểu (sai data_type/convert_rule hoặc dữ liệu nguồn lỗi).
    cast_null_policy = FAIL: bảng FAILED trước MERGE (không retry vì không phải lỗi tạm thời)."""

CAST_NULL_POLICIES = ("FAIL", "WARN")

@dataclass(frozen=True)
class ColumnSpec:
    """1 cột của bảng đích (1 dòng active trong ctrl_cfg_schema_registry).

    Ví dụ : ColumnSpec(name="id", json_path="id", data_type="string", convert_rule="NONE",
                       is_key=True, key_order=1, is_toast=False, column_order=1)
    """
    name: str
    json_path: str
    data_type: str
    convert_rule: str
    is_key: bool
    key_order: Optional[int]
    is_toast: bool
    column_order: int
    convert_arg: Optional[str] = None

    @property
    def raw_col(self) -> str:
        """Tên cột nội bộ chứa chuỗi gốc lấy từ JSON. Vd "id" -> "_raw__id"."""
        return f"_raw__{self.name}"

    @property
    def is_derived(self) -> bool:
        """[03/10 3P] Cột khoá suy ra từ nhiều giá trị (convert_rule thuộc DERIVED_RULES)."""
        return self.convert_rule in DERIVED_RULES

    @property
    def is_multi_part(self) -> bool:
        """[THÊM 14/10] json_path nhiều phần. Ví dụ COALESCE và HASH_*."""
        return self.convert_rule in MULTI_PART_RULES

    @property
    def paths(self) -> list:
        """[03/10 3P] Các đường dẫn trong json_path. Path rỗng dành cho rule do extract tính."""
        if not self.json_path:
            return []
        return [p.strip() for p in self.json_path.split(",")]

    @property
    def part_cols(self) -> list:
        """[03/10 3P] Tên cột nội bộ chứa chuỗi gốc của từng phần (cột suy ra). Vd poi_id -> ["_raw__poi_id__0", ...]."""
        return [f"{self.raw_col}__{i}" for i in range(len(self.paths))]

    @property
    def is_time(self) -> bool:
        """Cột instant dùng EPOCH_* hoặc ISO_UTC_TS."""
        return self.convert_rule in TIME_RULES

    @property
    def can_cast_null(self) -> bool:
        """Cột có thể mất giá trị khi chuyển kiểu không."""
        if self.is_derived or self.convert_rule == "POS_1BASED":
            return False
        if self.convert_rule in {"ENUM_MAP", "ARRAY_PROJECT", "ARRAY_PICK", "ARRAY_AT", "JSON_PICK"}:
            return True
        if self.convert_rule == "COALESCE":
            return self.data_type != "string"
        return not (self.data_type == "string" and self.convert_rule in ("NONE", "LOWER_TRIM"))

@dataclass(frozen=True)
class TableSpec:
    """1 bảng đích và nguồn của nó trong raw.

    Ví dụ : TableSpec(trg_schema="lh_vv_silver.dbo", trg_tbl="slv_products", src_object_schema="public",
                      src_object="products", priority=1, columns=(ColumnSpec(...), ...))
    """
    trg_schema: str
    trg_tbl: str
    src_object_schema: Optional[str]
    src_object: str
    priority: int
    columns: tuple
    load_mode: str = "CDC"
    align_path: Optional[str] = None
    dedup_order: tuple = ()

    @property
    def fq_name(self) -> str:
        """Tên đầy đủ bảng đích. Vd "lh_vv_silver.dbo.slv_products"."""
        return f"{self.trg_schema}.{self.trg_tbl}"

    @property
    def is_snapshot(self) -> bool:
        """[03/10 3P] Bảng của nguồn snapshot (3rd-party), không phải CDC."""
        return self.load_mode in SNAPSHOT_MODES

    @property
    def tech_columns(self) -> tuple:
        """[03/10 3P] Cột kỹ thuật của bảng đích theo load_mode: CDC -> TECH_COLUMNS ; snapshot -> SNAPSHOT_TECH_COLUMNS."""
        return SNAPSHOT_TECH_COLUMNS if self.is_snapshot else TECH_COLUMNS

    @property
    def key_cols(self) -> list:
        """Cột khoá theo key_order. Vd slv_business_service_i18ns -> ["business_service_id", "locale"]."""
        return [c.name for c in sorted((c for c in self.columns if c.is_key), key=lambda c: c.key_order)]

    @property
    def toast_cols(self) -> list:
        """Cột có thể nhận giá trị TOAST thay thế (không tính cột khoá)."""
        return [c.name for c in self.columns if c.is_toast and not c.is_key]

    @property
    def src_ref(self) -> tuple:
        """(schema, bảng) nguồn. Vd ("public", "products")."""
        return (self.src_object_schema, self.src_object)

    def matches(self, obj_schema: Optional[str], obj: Optional[str]) -> bool:
        """Bảng nguồn (obj_schema, obj) có thuộc bảng đích này không. src_object_schema NULL = khớp mọi schema.
        Vd spec products/public: matches("public", "products") -> True ; matches("other", "products") -> False
        """
        return obj == self.src_object and (self.src_object_schema is None or obj_schema == self.src_object_schema)

@dataclass
class RunContext:
    """Thông tin 1 lần chạy notebook. Các trường sau dấu '=' được điền dần trong lúc chạy."""
    exec_id: str
    run_id: str
    pl_name: str
    nb_name: str
    src_schema: str
    src_tbl: str
    run_mode: str
    table_filter: list
    overlap_minutes: int
    max_parallel: int
    max_retries: int
    full_reload: bool
    dry_run: bool
    stop_on_failure: bool
    running_timeout_minutes: int
    run_params: str
    started_at: datetime
    watermark_id: Optional[str] = None
    watermark_column: Optional[str] = None
    watermark_from: Optional[datetime] = None
    src_version_from: Optional[int] = None
    src_version_to: Optional[int] = None
    src_table_id_from: Optional[str] = None
    src_table_id: Optional[str] = None
    src_detail: Optional[dict] = None
    allow_full_scan: bool = False
    read_mode: Optional[str] = None
    read_note: Optional[str] = None
    cast_null_policy: str = "FAIL"
    lock_mode: Optional[str] = None

    @property
    def raw_fq(self) -> str:
        """Tên đầy đủ bảng raw. Vd "lh_vv_bronze.dbo.partner_raw_data"."""
        return f"{self.src_schema}.{self.src_tbl}"

    @property
    def updates_watermark(self) -> bool:
        """Chỉ lần chạy incremental đầy đủ (không dry_run, full_reload, table_filter) mới được đụng tới watermark."""
        return not (self.dry_run or self.full_reload or self.table_filter)

@dataclass
class Profile:
    """Số đếm sau khi đọc + phân loại raw."""
    read_rows: int = 0
    valid_rows: int = 0
    ignored_rows: int = 0
    rejected_rows: int = 0
    ignored_detail: dict = field(default_factory=dict)
    valid_by_src: dict = field(default_factory=dict)
    watermark_to: Optional[datetime] = None

    def events_for(self, spec: TableSpec) -> int:
        """Số event hợp lệ thuộc bảng đích `spec`. Vd 0 -> bảng NO_DATA, không cần chạy."""
        return sum(n for (s, o), n in self.valid_by_src.items() if spec.matches(s, o))

@dataclass
class TableResult:
    """Kết quả xử lý 1 bảng đích trong 1 lần chạy."""
    spec: TableSpec
    wave: int = 0
    status: str = "PENDING"
    attempt_no: int = 0
    input_rows: int = 0
    stale_rows: int = 0
    applicable_rows: int = 0
    entity_rows: int = 0
    upsert_event_rows: int = 0
    delete_event_rows: int = 0
    inserted_rows: int = 0
    updated_rows: int = 0
    cast_null_rows: int = 0
    rejected_rows: int = 0
    cast_null_detail: dict = field(default_factory=dict)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    error_message: Optional[str] = None
    state_df: Optional[DataFrame] = None
    reject_df: Optional[DataFrame] = None
    cached: list = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    @property
    def duration_ms(self) -> Optional[int]:
        """Thời gian xử lý (ms); None nếu chưa có đủ started_at/ended_at."""
        if self.started_at and self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds() * 1000)
        return None

    def release(self) -> None:
        """Giải phóng mọi DataFrame đã persist của bảng này."""
        for df in self.cached:
            df.unpersist()
        self.cached = []

@dataclass
class RunOutcome:
    """[03/10 3P] Kết quả cả lần chạy. Phần xử lý riêng của notebook (body của run_controlled) điền dần;
    lỗi giữa chừng thì run_controlled vẫn dùng phần đã điền để ghi run log / watermark."""
    status: str = "FAILED"
    error: Optional[str] = None
    profile: Optional[Profile] = None
    results: list = field(default_factory=list)
    cached: list = field(default_factory=list)
    extra: dict = field(default_factory=dict)

# %% cell id=c07e92e4
def table_has(table: str, *cols: str) -> bool:
    """[03/10 3P] Bảng đã có đủ các cột này chưa (cột thêm dần bằng ALTER TABLE).

    Input : table — tên đầy đủ ; cols — tên cột
    Output: bool
    Ví dụ : table_has(T_PIPELINE_CONFIG, "load_mode") -> False khi chưa chạy NB_CREATE_DDL bản 03/10
    """
    existing = {c.lower() for c in spark.table(table).columns}
    return all(c.lower() in existing for c in cols)

def snapshot_path_error(path: str, mode: str, src_object: Optional[str], align_path: Optional[str]) -> Optional[str]:
    """[03/10 3P] Kiểm tra 1 đường dẫn (1 phần của json_path) của bảng snapshot theo bảng "json_path" ở §1.

    Input : path — vd "address_line1", "_doc.source_name", "_align.time", "$" ; mode — load_mode ;
            src_object — khối nguồn của bảng ; align_path — mảng ghép theo vị trí (hoặc None)
    Output: None nếu hợp lệ, ngược lại lý do (str)
    Ví dụ : snapshot_path_error("_lang", "DOC", "poi_address", None) -> "_lang chỉ dùng với LANG / LANG_ARRAY"
            snapshot_path_error("booking_links.agoda", "DOC", "poi_contact", None) -> None
    """
    if path == "$":
        return "'$' (cả khối) không dùng khi src_object = '$' (gốc payload)" if mode == "DOC" and src_object == "$" else None
    if path == "_lang":
        return None if mode in ("LANG", "LANG_ARRAY") else "_lang chỉ dùng với LANG / LANG_ARRAY"
    if path == "_pos":
        return None if mode in ("DOC_ARRAY", "LANG_ARRAY") else "_pos chỉ dùng với DOC_ARRAY / LANG_ARRAY"
    if path == "_langs":
        return None
    head, _, rest = path.partition(".")
    if head == "_doc":
        return None if is_identifier(rest) else "_doc.<cột raw> không hợp lệ"
    if head in ("_root", "_align"):
        if not JSON_PATH_RE.fullmatch(rest or ""):
            return f"{head}.<đường dẫn> không hợp lệ"
        if head == "_align" and not align_path:
            return "_align.* cần align_path trong ctrl_mng_pipeline_config"
        return None
    if head in PATH_SCOPES:
        return f"tiền tố {head} không dùng dạng '{path}'"
    return None if JSON_PATH_RE.fullmatch(path) else "đường dẫn không hợp lệ"

def parse_dedup_order(text: Optional[str]) -> tuple:
    """[03/10 3P] Phân tích ctrl_mng_pipeline_config.dedup_order: "<cột> [ASC|DESC], ...". Thiếu chiều = ASC.

    Input : text — str | None
    Output: tuple((tên cột, desc: bool), ...) ; rỗng/None -> () ; sai cú pháp -> ValueError
    Ví dụ : parse_dedup_order("is_original DESC, created_at") -> (("is_original", True), ("created_at", False))
    """
    items = []
    for part in split_csv(text):
        tokens = part.split()
        direction = tokens[1].upper() if len(tokens) == 2 else "ASC"
        if len(tokens) not in (1, 2) or direction not in ("ASC", "DESC") \
                or not (is_identifier(tokens[0]) or tokens[0] == "_pos"):
            raise ValueError(f"dedup_order sai cú pháp ở '{part}' (đúng: <cột> [ASC|DESC], ...)")
        items.append((tokens[0], direction == "DESC"))
    return tuple(items)

def build_table_specs(pc_rows: list, reg_rows: list, table_filter: list, allowed_modes: Optional[tuple] = None) -> tuple:
    """Ghép và kiểm tra cấu hình thành danh sách TableSpec.

    Kiểm tra: trùng bảng đích; table_filter có tên lạ; bảng không có cột active; 1 bảng đích chỉ 1 bảng nguồn;
    tên cột/json_path/convert_rule/data_type hợp lệ; DECIMAL_BASE64 chỉ cho decimal; không trùng cột kỹ thuật;
    không trùng tên/column_order; có khoá và key_order không trùng.
    [03/10 3P] Thêm: load_mode hợp lệ và thuộc allowed_modes; kiểm tra riêng cho bảng snapshot (bảng ở markdown §9).

    Input : pc_rows — list[dict] từ ctrl_mng_pipeline_config (trg_schema, trg_tbl, priority; [03/10 3P] load_mode,
                      align_path, dedup_order — thiếu key = NULL), đã lọc pl_name/nguồn/active
            reg_rows — list[dict] mọi dòng ctrl_cfg_schema_registry của nguồn (kể cả is_active = false)
            table_filter — list[str] tên trg_tbl cần chạy, [] = tất cả (không phân biệt hoa thường)
            allowed_modes — [03/10 3P] tuple load_mode notebook xử lý được; None = không giới hạn
    Output: (specs, configured)
            specs — list[TableSpec] sắp theo (priority, trg_tbl)
            configured — set[(src_object_schema, src_object)] mọi bảng nguồn có trong registry
    Ví dụ : pc_rows=[{"trg_schema": "lh_vv_silver.dbo", "trg_tbl": "slv_products", "priority": 1}]
            reg_rows=[{"src_object_schema": "public", "src_object": "products", "trg_schema": "lh_vv_silver.dbo",
                       "trg_tbl": "slv_products", "trg_column": "id", "json_path": "id", "data_type": "string",
                       "convert_rule": "NONE", "is_key": True, "key_order": 1, "is_toast": False,
                       "column_order": 1, "is_active": True}]
            -> ([TableSpec(slv_products, 1 cột)], {("public", "products")})
            Thiếu cột khoá -> ConfigError("Cấu hình sai:\n  - lh_vv_silver.dbo.slv_products: không có cột khoá (is_key)")
    """
    errors = []

    unique_rows = {}
    for r in pc_rows:
        key = (r["trg_schema"], r["trg_tbl"])
        if key in unique_rows:
            errors.append(f"pipeline_config trùng bảng đích {key[0]}.{key[1]}")
        unique_rows.setdefault(key, r)
    pc_rows = list(unique_rows.values())
    if not pc_rows:
        errors.append("pipeline_config không có bảng active cho pipeline/nguồn này")

    wanted = {t.strip().lower() for t in table_filter if t.strip()}
    if wanted:
        unknown = wanted - {r["trg_tbl"].lower() for r in pc_rows}
        if unknown:
            errors.append(f"table_filter có bảng không active trong pipeline_config: {sorted(unknown)}")
        pc_rows = [r for r in pc_rows if r["trg_tbl"].lower() in wanted]

    configured = {(r["src_object_schema"], r["src_object"]) for r in reg_rows if r["src_object"]}
    reg_by_tbl: dict = {}
    for r in reg_rows:
        if r["is_active"]:
            reg_by_tbl.setdefault((r["trg_schema"], r["trg_tbl"]), []).append(r)

    specs = []
    for p in sorted(pc_rows, key=lambda r: (r["priority"] if r["priority"] is not None else 0, r["trg_tbl"])):
        tbl = f"{p['trg_schema']}.{p['trg_tbl']}"
        tbl_errors = []
        if not is_fq_name(p["trg_schema"]) or not is_identifier(p["trg_tbl"]):
            tbl_errors.append("tên schema/bảng đích không hợp lệ")
        if p["priority"] is None:
            tbl_errors.append("priority NULL")

        mode = str(p.get("load_mode") or "CDC").strip().upper()
        align = str(p.get("align_path") or "").strip() or None
        dedup_text = str(p.get("dedup_order") or "").strip() or None
        if mode not in LOAD_MODES:
            tbl_errors.append(f"load_mode không hỗ trợ '{p.get('load_mode')}' (nhận {', '.join(LOAD_MODES)})")
        elif allowed_modes is not None and mode not in allowed_modes:
            tbl_errors.append(f"load_mode {mode}: notebook này chỉ xử lý {', '.join(allowed_modes)}")
        snapshot = mode in SNAPSHOT_MODES
        if not snapshot and (align or dedup_text):
            tbl_errors.append("align_path / dedup_order chỉ dùng cho bảng snapshot (load_mode khác CDC)")
        if align and (mode not in ("DOC_ARRAY", "LANG_ARRAY") or not JSON_PATH_RE.fullmatch(align)):
            tbl_errors.append(f"align_path '{align}' không hợp lệ (chỉ cho DOC_ARRAY / LANG_ARRAY, dạng a.b)")

        rows = reg_by_tbl.get((p["trg_schema"], p["trg_tbl"]), [])
        if not rows:
            errors.append(f"{tbl}: chưa có cột active trong ctrl_cfg_schema_registry")
            continue
        sources = {(r["src_object_schema"], r["src_object"]) for r in rows}
        if len(sources) != 1:
            tbl_errors.append(f"nhiều bảng nguồn cho 1 bảng đích: {sorted(map(str, sources))}")
        src_obj = next(iter(sources))[1] if len(sources) == 1 else None
        if snapshot and src_obj is not None:
            if src_obj == "$" and mode in ("DOC_ARRAY", "LANG_ARRAY"):
                tbl_errors.append(f"src_object '$' không dùng với {mode} (cần đường dẫn tới mảng)")
            elif src_obj != "$" and not JSON_PATH_RE.fullmatch(src_obj):
                tbl_errors.append(f"src_object '{src_obj}' không hợp lệ (dạng $ hoặc a.b)")

        tech_names = {n for n, _ in (SNAPSHOT_TECH_COLUMNS if snapshot else TECH_COLUMNS)}
        columns = []
        for r in sorted(rows, key=lambda r: (r["column_order"] is None, r["column_order"])):
            col = r["trg_column"] or ""
            if not is_identifier(col):
                tbl_errors.append(f"tên cột không hợp lệ '{col}'")
                continue
            if col.lower() in tech_names:
                tbl_errors.append(f"cột '{col}' trùng cột kỹ thuật")
            rule = (r["convert_rule"] or "NONE").upper()
            if rule not in CONVERT_RULES and rule not in SNAPSHOT_ONLY_RULES:
                tbl_errors.append(f"{col}: convert_rule không hỗ trợ '{r['convert_rule']}'")
            json_path = r["json_path"] or ""
            parts = [] if not json_path else [x.strip() for x in json_path.split(",")]
            if not snapshot:
                if rule in SNAPSHOT_ONLY_RULES:
                    tbl_errors.append(f"{col}: convert_rule {rule} chỉ dùng cho bảng snapshot")
                if not JSON_PATH_RE.fullmatch(json_path):
                    tbl_errors.append(f"{col}: json_path không hợp lệ '{r['json_path']}'")
            else:
                if not json_path:
                    tbl_errors.append(f"{col}: json_path rỗng")
                if len(parts) > 1 and rule not in MULTI_PART_RULES:
                    tbl_errors.append(f"{col}: json_path nhiều phần chỉ dùng với rule {'/'.join(sorted(MULTI_PART_RULES))}")
                for part in parts:
                    why = snapshot_path_error(part, mode, src_obj, align)
                    if why:
                        tbl_errors.append(f"{col}: json_path không hợp lệ '{part}' ({why})")
                if r["is_toast"]:
                    tbl_errors.append(f"{col}: is_toast chỉ dùng cho CDC")
            try:
                data_type = canonical_type(r["data_type"])
            except ValueError as e:
                tbl_errors.append(f"{col}: {e}")
                continue
            if rule == "DECIMAL_BASE64" and not data_type.startswith("decimal("):
                tbl_errors.append(f"{col}: DECIMAL_BASE64 chỉ dùng cho kiểu decimal(p,s), đang là {data_type}")
            if (rule in DERIVED_RULES or rule == "LOWER_TRIM") and data_type != "string":
                tbl_errors.append(f"{col}: {rule} chỉ dùng cho kiểu string, đang là {data_type}")
            if rule in TIME_RULES and data_type != "timestamp":
                tbl_errors.append(f"{col}: {rule} chỉ dùng cho kiểu timestamp, đang là {data_type}")
            if rule == "DATE_DAYS" and data_type != "date":
                tbl_errors.append(f"{col}: DATE_DAYS chỉ dùng cho kiểu date, đang là {data_type}")
            arg_text = r.get("convert_arg")
            if rule in ARG_RULES:
                try:
                    parsed = parse_convert_arg(rule, arg_text)
                except ValueError as e:
                    tbl_errors.append(f"{col}: {e}")
                    continue
                if rule == "JSON_PICK" and [p.strip() for p in json_path.split(",")] != json_pick_keys(parsed):
                    tbl_errors.append(f"{col}: json_path không khớp khóa JSON_PICK")
                if rule == "ARRAY_PICK" and data_type != "string":
                    tbl_errors.append(f"{col}: ARRAY_PICK chỉ dùng cho string")
                if rule == "ARRAY_AT" and data_type != "string":
                    tbl_errors.append(f"{col}: ARRAY_AT chỉ dùng cho string")
                if rule == "ENUM_MAP" and data_type not in {"int", "bigint", "smallint"}:
                    tbl_errors.append(f"{col}: ENUM_MAP chỉ dùng cho số nguyên")
                if rule == "ARRAY_PROJECT" and data_type != "string":
                    tbl_errors.append(f"{col}: ARRAY_PROJECT chỉ dùng cho string")
                if rule == "JSON_PICK" and (data_type != "string" or not snapshot or src_obj != "$" or mode != "DOC"):
                    tbl_errors.append(f"{col}: JSON_PICK chỉ dùng cho DOC src_object $ kiểu string")
            elif arg_text not in (None, ""):
                tbl_errors.append(f"{col}: convert_arg chỉ dùng cho rule có đối số")
            if rule == "POS_1BASED" and (json_path != "_pos" or mode not in ("DOC_ARRAY", "LANG_ARRAY")):
                tbl_errors.append(f"{col}: POS_1BASED chỉ dùng với _pos trên *_ARRAY")
            if rule == "COALESCE" and len(parts) < 2:
                tbl_errors.append(f"{col}: COALESCE cần ít nhất 2 phần")
            columns.append(ColumnSpec(
                name=col, json_path=json_path, data_type=data_type, convert_rule=rule,
                is_key=bool(r["is_key"]), key_order=r["key_order"], is_toast=bool(r["is_toast"]),
                column_order=r["column_order"], convert_arg=arg_text,
            ))

        names = [c.name.lower() for c in columns]
        dup_names = sorted({n for n in names if names.count(n) > 1})
        if dup_names:
            tbl_errors.append(f"trùng tên cột {dup_names}")
        orders = [c.column_order for c in columns]
        if None in orders or len(set(orders)) != len(orders):
            tbl_errors.append("column_order NULL hoặc trùng")
        keys = [c for c in columns if c.is_key]
        key_orders = [c.key_order for c in keys]
        if not keys:
            tbl_errors.append("không có cột khoá (is_key)")
        elif None in key_orders or len(set(key_orders)) != len(key_orders):
            tbl_errors.append("key_order NULL hoặc trùng")

        dedup = ()
        if dedup_text:
            try:
                dedup = parse_dedup_order(dedup_text)
            except ValueError as e:
                tbl_errors.append(str(e))
            allowed_names = set(names) | ({"_pos"} if mode in ("DOC_ARRAY", "LANG_ARRAY") else set())
            bad = [n for n, _ in dedup if n.lower() not in allowed_names]
            if bad:
                tbl_errors.append(f"dedup_order có cột không thuộc bảng: {bad}")

        if tbl_errors:
            errors.extend(f"{tbl}: {e}" for e in tbl_errors)
            continue
        src_obj_schema, src_obj = next(iter(sources))
        specs.append(TableSpec(
            trg_schema=p["trg_schema"], trg_tbl=p["trg_tbl"],
            src_object_schema=src_obj_schema, src_object=src_obj,
            priority=int(p["priority"]), columns=tuple(columns),
            load_mode=mode, align_path=align, dedup_order=dedup,
        ))

    if errors:
        raise ConfigError("Cấu hình sai:\n  - " + "\n  - ".join(errors))
    return specs, configured

PC_OPTIONAL_COLUMNS = ("load_mode", "align_path", "dedup_order")

def load_table_specs(ctx: RunContext, allowed_modes: Optional[tuple] = ("CDC",)) -> tuple:
    """Đọc cấu hình của pipeline + nguồn từ bảng control rồi kiểm tra (build_table_specs).
    Giá trị truyền bằng tham số (:pl, :ss, :st), không ghép chuỗi.
    [03/10 3P] Đọc thêm load_mode, align_path, dedup_order (bảng chưa có cột -> NULL = CDC);
    allowed_modes: load_mode notebook gọi xử lý được, mặc định ("CDC",) = partner.

    Input : ctx — RunContext (dùng pl_name, src_schema, src_tbl, table_filter) ; allowed_modes — tuple | None
    Output: (specs, configured) như build_table_specs ; cấu hình sai -> ConfigError
    Ví dụ : load_table_specs(ctx) với partner -> (23 TableSpec, 23 bảng nguồn)
            load_table_specs(ctx, SNAPSHOT_MODES) với brz_3rd_crawler_poi_stream -> (14 TableSpec, ...)
    """
    src = {"ss": ctx.src_schema, "st": ctx.src_tbl}
    convert_arg_sql = "convert_arg" if table_has(T_REGISTRY, "convert_arg") else "CAST(NULL AS STRING) AS convert_arg"
    optional = ", ".join(c if table_has(T_PIPELINE_CONFIG, c) else f"CAST(NULL AS STRING) AS {c}"
                         for c in PC_OPTIONAL_COLUMNS)
    pc_rows = spark.sql(f"""
        SELECT trg_schema, trg_tbl, priority, {optional}
        FROM {T_PIPELINE_CONFIG}
        WHERE pl_name = :pl AND src_schema = :ss AND src_tbl = :st AND is_active = 1
    """, args={"pl": ctx.pl_name, **src}).collect()
    reg_rows = spark.sql(f"""
        SELECT src_object_schema, src_object, trg_schema, trg_tbl, trg_column, json_path, data_type,
               convert_rule, is_key, key_order, is_toast, column_order, is_active,
               {convert_arg_sql}
        FROM {T_REGISTRY}
        WHERE src_schema = :ss AND src_tbl = :st
    """, args=src).collect()
    return build_table_specs([r.asDict() for r in pc_rows], [r.asDict() for r in reg_rows], ctx.table_filter,
                             allowed_modes)

# %% cell id=199f08eb
def current_version(table: str) -> int:
    """Version mới nhất của bảng Delta.

    Input : table — tên đầy đủ, vd "lh_vv_bronze.dbo.partner_raw_data"
    Output: int
    Ví dụ : current_version("lh_vv_bronze.dbo.partner_raw_data") -> 18543
    """
    return int(DeltaTable.forName(spark, table).history(1).select("version").first()[0])

def target_ddl(spec: TableSpec, tech_columns: Optional[tuple] = None) -> str:
    """Câu CREATE TABLE cho bảng đích: cột theo column_order + cột kỹ thuật,
    bật optimizeWrite + autoCompact. Không CLUSTER BY (Runtime 1.3 không nên dùng cùng auto compaction).

    Input : spec — TableSpec ; tech_columns — ((tên, kiểu), ...) cột kỹ thuật;
            [03/10 3P] None (mặc định) = spec.tech_columns (CDC: TECH_COLUMNS như cũ ; snapshot: SNAPSHOT_TECH_COLUMNS)
    Output: str câu SQL
    Ví dụ : target_ddl(slv_products) ->
            CREATE TABLE IF NOT EXISTS `lh_vv_silver`.`dbo`.`slv_products` (
                `id` STRING, ..., `deleted` BOOLEAN, `_source_db` STRING, `created_at` TIMESTAMP, `updated_at` TIMESTAMP
            ) USING DELTA TBLPROPERTIES (...)
    """
    tech_columns = spec.tech_columns if tech_columns is None else tech_columns
    cols = [f"`{c.name}` {c.data_type.upper()}" for c in spec.columns]
    cols += [f"`{n}` {t.upper()}" for n, t in tech_columns]
    body = ",\n    ".join(cols)
    return (
        f"CREATE TABLE IF NOT EXISTS {quote_name(spec.fq_name)} (\n    {body}\n) USING DELTA\n"
        "TBLPROPERTIES ('delta.autoOptimize.optimizeWrite' = 'true', 'delta.autoOptimize.autoCompact' = 'true')"
    )

def ensure_target(spec: TableSpec, dry_run: bool, tech_columns: Optional[tuple] = None) -> Optional[str]:
    """Chuẩn bị bảng đích trước khi MERGE.
    - Chưa có bảng -> CREATE TABLE (target_ddl)
    - Cấu hình có cột mới -> ALTER TABLE ADD COLUMNS (thêm cột chỉ cần INSERT vào registry)
    - Lệch kiểu giữa bảng và cấu hình -> ConfigError
    dry_run = True: chỉ kiểm tra, không tạo/sửa.

    Input : spec — TableSpec ; dry_run — bool ; tech_columns — cột kỹ thuật, [03/10 3P] None = spec.tech_columns
    Output: str mô tả thay đổi ("tạo bảng mới", "thêm cột ['a']") hoặc None nếu không đổi gì
    Ví dụ : bảng chưa có -> "tạo bảng mới" ; registry thêm cột "tier" -> "thêm cột ['tier']"
            bảng có id BIGINT, cấu hình id STRING -> ConfigError("lệch kiểu cột: id (bảng: bigint, cấu hình: string)")
    """
    tech_columns = spec.tech_columns if tech_columns is None else tech_columns
    if not spark.catalog.tableExists(spec.fq_name):
        if not dry_run:
            spark.sql(target_ddl(spec, tech_columns))
        return "tạo bảng mới"
    existing = {f.name.lower(): f.dataType.simpleString() for f in spark.table(spec.fq_name).schema.fields}
    wanted = [(c.name, c.data_type) for c in spec.columns] + list(tech_columns)
    mismatched = [f"{n} (bảng: {existing[n.lower()]}, cấu hình: {t})"
                  for n, t in wanted if n.lower() in existing and existing[n.lower()] != t]
    if mismatched:
        raise ConfigError(f"lệch kiểu cột: {'; '.join(mismatched)}")
    missing = [(n, t) for n, t in wanted if n.lower() not in existing]
    if missing and not dry_run:
        spark.sql(f"ALTER TABLE {quote_name(spec.fq_name)} ADD COLUMNS ("
                  + ", ".join(f"`{n}` {t.upper()}" for n, t in missing) + ")")
    return f"thêm cột {[n for n, _ in missing]}" if missing else None

def run_merge(source: DataFrame, target_fq: str, build_sql: Callable, view_name: str) -> tuple:
    """Chạy MERGE (Spark SQL) từ DataFrame nguồn vào bảng Delta, trả số dòng insert/update.
    Nguồn được đăng ký thành temp view tên `view_name` (phải duy nhất giữa các luồng), xoá view khi xong.
    Số dòng lấy từ kết quả MERGE; nếu không có thì đọc commit MERGE trong history
    (auto compaction có thể tạo commit OPTIMIZE ngay sau MERGE nên không dùng history(1)).
    Yêu cầu: mỗi bảng đích chỉ 1 luồng ghi tại một thời điểm.

    Input : source — DataFrame nguồn, đã 1 dòng/khoá
            target_fq — tên đầy đủ bảng đích, vd "lh_vv_silver.dbo.slv_products"
            build_sql(target_quoted, view_name) -> str câu MERGE
            view_name — vd "_v_826b4120_slv_products"
    Output: (inserted_rows, updated_rows)
    Ví dụ : run_merge(df, "lh_vv_silver.dbo.slv_x",
                      lambda t, v: f"MERGE INTO {t} AS t USING {v} AS s ON t.id = s.id WHEN MATCHED ...",
                      "_v_826b4120_slv_x") -> (12, 108)
    """
    version_before = current_version(target_fq)
    source.createOrReplaceTempView(view_name)
    try:
        result = spark.sql(build_sql(quote_name(target_fq), view_name)).first()
    finally:
        spark.catalog.dropTempView(view_name)

    metrics = result.asDict() if result is not None else {}
    if "num_inserted_rows" in metrics:
        return int(metrics["num_inserted_rows"] or 0), int(metrics["num_updated_rows"] or 0)
    merge_commit = (
        DeltaTable.forName(spark, target_fq).history(10)
        .where((F.col("operation") == "MERGE") & (F.col("version") > version_before))
        .orderBy("version").select("operationMetrics").first()
    )
    if merge_commit is None:
        return 0, 0
    om = merge_commit["operationMetrics"] or {}
    return int(om.get("numTargetRowsInserted", 0)), int(om.get("numTargetRowsUpdated", 0))

def append_rows(table: str, rows: list) -> None:
    """Append danh sách dict vào bảng Delta theo đúng schema bảng (thứ tự + kiểu cột);
    key thiếu trong dict -> NULL. Có thử lại khi xung đột ghi.

    Input : table — tên đầy đủ ; rows — list[dict], key = tên cột
    Output: không
    Ví dụ : append_rows("lh_vv_ctrl.dbo.ctrl_log_table_run",
                        [{"exec_id": "826b...", "trg_tbl": "slv_products", "status": "SUCCESS", ...}])
    """
    if not rows:
        return
    schema = spark.table(table).schema
    df = spark.createDataFrame([tuple(r.get(f.name) for f in schema.fields) for r in rows], schema)
    with_retry(lambda: df.write.format("delta").mode("append").saveAsTable(table), table)

class DeltaReadUnsupported(Exception):
    """Không đọc theo version được: log đã bị dọn, file đã bị VACUUM, bảng không còn append-only,
    hoặc bảng dùng tính năng cần Delta reader (deletion vector, column mapping, partition).
    read_incremental: dừng run (VersionGapError), hoặc đọc FULL nếu allow_full_scan."""

class VersionGapError(Exception):
    """Không xác định được đủ các commit raw cần đọc (chưa có last_src_version, log/file đã bị dọn,
    raw bị sửa/xoá hoặc bị tạo lại). Dừng run để không tiến watermark qua dữ liệu chưa đọc.
    Xử lý: chạy lại 1 lần với allow_full_scan = True (đọc toàn bộ raw, state lọc event đã áp dụng)."""

DELTA_LOG_SCHEMA = StructType([
    StructField("add", StructType([
        StructField("path", StringType()),
        StructField("size", LongType()),
        StructField("dataChange", BooleanType()),
        StructField("deletionVector", StructType([StructField("storageType", StringType())])),
    ])),
    StructField("remove", StructType([
        StructField("path", StringType()),
        StructField("dataChange", BooleanType()),
    ])),
    StructField("metaData", StructType([
        StructField("id", StringType()),
        StructField("partitionColumns", ArrayType(StringType())),
        StructField("configuration", MapType(StringType(), StringType())),
    ])),
    StructField("protocol", StructType([StructField("minReaderVersion", IntegerType())])),
])

def table_detail(table: str) -> dict:
    """Thông tin bảng Delta từ DESCRIBE DETAIL.

    Input : table — tên đầy đủ, vd "lh_vv_bronze.dbo.partner_raw_data"
    Output: dict, các khoá hay dùng: location, partitionColumns, minReaderVersion, numFiles, properties
    Ví dụ : table_detail("lh_vv_bronze.dbo.partner_raw_data")["location"]
            -> "abfss://68c8...@onelake.dfs.fabric.microsoft.com/8edc.../Tables/dbo/partner_raw_data"
    """
    return spark.sql(f"DESCRIBE DETAIL {quote_name(table)}").first().asDict()

def delta_added_files(detail: dict, v_from: int, v_to: int) -> list:
    """File dữ liệu được thêm (add, dataChange = true) trong các commit (v_from, v_to], đọc thẳng
    _delta_log/<version 20 chữ số>.json. Commit bảo trì (OPTIMIZE, auto compaction: dataChange = false) bị bỏ qua.
    Chỉ dùng cho bảng append-only; trường hợp đọc file trực tiếp không còn đúng -> DeltaReadUnsupported:
      - thiếu file log trong khoảng (log quá delta.logRetentionDuration đã bị dọn)
      - có remove dataChange = true (DELETE/UPDATE/MERGE/RESTORE trên bảng)
      - có deletion vector, protocol nâng reader version, bật column mapping, bảng có partition

    Input : detail — kết quả table_detail ; v_from — version đã xử lý ; v_to — version đã chốt
    Output: list[(path tương đối, size byte)] theo thứ tự commit; [] nếu v_to <= v_from
    Ví dụ : delta_added_files(detail, 18540, 18543)
            -> [("part-00000-1a2b...-c000.snappy.parquet", 11314), ("part-00000-3c4d...parquet", 9876), ...]
    """
    if v_to <= v_from:
        return []
    if detail.get("partitionColumns"):
        raise DeltaReadUnsupported(f"bảng có partition {detail['partitionColumns']}")
    if (detail.get("minReaderVersion") or 1) > 1:
        raise DeltaReadUnsupported(f"minReaderVersion = {detail['minReaderVersion']} (có thể dùng deletion vector / column mapping)")
    location = detail["location"].rstrip("/")
    log_paths = [f"{location}/_delta_log/{v:020d}.json" for v in range(v_from + 1, v_to + 1)]
    try:
        actions = spark.read.schema(DELTA_LOG_SCHEMA).json(log_paths)
    except AnalysisException as e:
        raise DeltaReadUnsupported(
            f"thiếu file _delta_log trong khoảng v{v_from + 1}..v{v_to} (đã bị dọn?): {short_error(e, 300)}") from e
    rows = (
        actions.where("add IS NOT NULL OR remove IS NOT NULL OR metaData IS NOT NULL OR protocol IS NOT NULL")
        .select(
            F.input_file_name().alias("log_file"),
            F.col("add.path").alias("path"), F.col("add.size").alias("size"),
            F.col("add.dataChange").alias("data_change"),
            F.col("add.deletionVector").isNotNull().alias("has_dv"),
            F.col("remove.dataChange").alias("remove_data_change"),
            F.col("metaData.partitionColumns").alias("partition_columns"),
            F.col("metaData.configuration").alias("configuration"),
            F.col("protocol.minReaderVersion").alias("reader_version"),
        )
        .collect()
    )
    files = []
    for r in sorted(rows, key=lambda x: x["log_file"]):
        version = r["log_file"].rsplit("/", 1)[-1][:20]
        if r["remove_data_change"]:
            raise DeltaReadUnsupported(f"v{int(version)} xoá/sửa dữ liệu (remove dataChange=true): bảng không còn append-only")
        if r["has_dv"]:
            raise DeltaReadUnsupported(f"v{int(version)} có deletion vector")
        if (r["reader_version"] or 1) > 1:
            raise DeltaReadUnsupported(f"v{int(version)} nâng minReaderVersion = {r['reader_version']}")
        if r["partition_columns"]:
            raise DeltaReadUnsupported(f"v{int(version)} đổi partition {r['partition_columns']}")
        if (r["configuration"] or {}).get("delta.columnMapping.mode", "none") != "none":
            raise DeltaReadUnsupported(f"v{int(version)} bật column mapping")
        if r["path"] is not None and r["data_change"]:
            files.append((r["path"], int(r["size"] or 0)))
    return files

def read_delta_files(table: str, location: str, paths: list) -> DataFrame:
    """Đọc trực tiếp các file parquet của bảng Delta (không qua Delta reader) theo schema hiện tại của bảng.
    Chỉ đúng khi delta_added_files đã kiểm tra (không deletion vector, column mapping, partition).
    File thiếu cột mới thêm sau này -> cột đó NULL.

    Input : table — tên đầy đủ (lấy schema) ; location — table_detail()["location"] ; paths — path từ delta_added_files
    Output: DataFrame đủ cột của bảng
    Ví dụ : read_delta_files("lh_vv_bronze.dbo.partner_raw_data", loc, ["part-00000-1a2b...parquet"])
            -> DataFrame(before, after, source, op, ..., EventProcessedUtcTime, ...)
            File đã bị VACUUM -> DeltaReadUnsupported
    """
    base = location.rstrip("/")
    full = [p if "://" in p else f"{base}/{unquote(p)}" for p in paths]
    try:
        return spark.read.schema(spark.table(table).schema).parquet(*full)
    except AnalysisException as e:
        raise DeltaReadUnsupported(f"file dữ liệu không còn (đã VACUUM?): {short_error(e, 300)}") from e

# %% cell id=6c9f44c8
def load_watermark(ctx: RunContext) -> None:
    """Đọc đúng 1 dòng watermark cấp nguồn (trg_tbl IS NULL) và điền vào ctx:
    watermark_id, watermark_column, watermark_from, src_version_from, src_table_id_from.
    src_version_from (last_src_version) là con trỏ đọc chính; last_src_table_id dùng phát hiện raw bị tạo lại
    (cột thêm 02/10 — bảng chưa có cột thì bỏ qua).

    Input : ctx — RunContext (src_schema, src_tbl)
    Output: không (cập nhật ctx). Không đúng 1 dòng hoặc watermark_column không hợp lệ -> ConfigError
    Ví dụ : -> ctx.src_version_from = 18543, ctx.src_table_id_from = "65f3fbf1-...", ctx.watermark_column = "EventProcessedUtcTime"
    """
    has_tid = watermark_has("last_src_table_id")
    rows = spark.sql(f"""
        SELECT watermark_id, watermark_column, watermark_value, last_src_version,
               {"last_src_table_id" if has_tid else "CAST(NULL AS STRING)"} AS last_src_table_id
        FROM {T_WATERMARK}
        WHERE src_schema = :ss AND src_tbl = :st AND trg_tbl IS NULL
    """, args={"ss": ctx.src_schema, "st": ctx.src_tbl}).collect()
    if len(rows) != 1:
        raise ConfigError(f"ctrl_mng_watermark cần đúng 1 dòng cấp nguồn cho {ctx.raw_fq}, đang có {len(rows)}")
    wm = rows[0]
    if not is_identifier(wm["watermark_column"]):
        raise ConfigError(f"watermark_column không hợp lệ: {wm['watermark_column']}")
    ctx.watermark_id = wm["watermark_id"]
    ctx.watermark_column = wm["watermark_column"]
    ctx.watermark_from = wm["watermark_value"]
    ctx.src_version_from = wm["last_src_version"]
    ctx.src_table_id_from = wm["last_src_table_id"]

def pin_snapshot(ctx: RunContext) -> None:
    """Chốt version hiện tại + Delta table id của bảng raw vào ctx.
    Dữ liệu ghi vào raw trong lúc chạy không lẫn vào lần này; version này cũng là last_src_version
    để pre-check Get Metadata biết lần sau có commit mới hay không.

    Input : ctx — RunContext
    Output: không (ctx.src_version_to, ctx.src_table_id, ctx.src_detail)
    Ví dụ : pin_snapshot(ctx) -> ctx.src_version_to = 18543, ctx.src_table_id = "65f3fbf1-a67f-4580-9e87-00cd798a2196"
    """
    ctx.src_version_to = current_version(ctx.raw_fq)
    ctx.src_detail = table_detail(ctx.raw_fq)
    ctx.src_table_id = ctx.src_detail.get("id")

def version_gap_reason(ctx: RunContext) -> Optional[str]:
    """Lý do không thể đọc theo version (chỉ xét thông tin watermark, chưa đọc _delta_log). None = đọc VERSION được.

    Input : ctx — RunContext đã qua load_watermark + pin_snapshot
    Output: str | None
    Ví dụ : last_src_version NULL -> "chưa có last_src_version (lần đầu / sau reset / sau cutover)"
            table id lưu "a1..." khác hiện tại "b2..." -> "bảng raw đã bị tạo lại ..."
            last_src_version 18600, version chốt 18543 -> "version raw 18543 nhỏ hơn last_src_version 18600 ..."
    """
    if ctx.src_version_from is None:
        return "chưa có last_src_version (lần đầu / sau reset / sau cutover)"
    if ctx.src_table_id_from and ctx.src_table_id and ctx.src_table_id_from != ctx.src_table_id:
        return f"bảng raw đã bị tạo lại (table id {ctx.src_table_id_from} -> {ctx.src_table_id})"
    if ctx.src_version_to < ctx.src_version_from:
        return f"version raw {ctx.src_version_to} nhỏ hơn last_src_version {ctx.src_version_from} (bảng raw bị tạo lại?)"
    return None

def _gap(ctx: RunContext, reason: str) -> tuple:
    """Có khoảng trống: cho phép FULL thì trả ("FULL", lý do), không thì raise VersionGapError."""
    if ctx.allow_full_scan:
        return "FULL", f"{reason} | allow_full_scan"
    raise VersionGapError(f"{reason}. Không tiến watermark khi chưa đọc đủ dữ liệu: chạy lại 1 lần với "
                          f"allow_full_scan = True (đọc toàn bộ raw, state lọc event đã áp dụng).")

def choose_read_mode(ctx: RunContext) -> tuple:
    """Chọn cách đọc raw cho lần chạy (gọi sau load_watermark + pin_snapshot). Không có kiểu lọc theo thời gian:
    lọc theo EventProcessedUtcTime có thể bỏ sót event commit trễ rồi vẫn tiến watermark qua chúng.
    - VERSION: đọc file thêm trong các commit (last_src_version, version đã chốt]
    - FULL   : full_reload, hoặc có khoảng trống (version_gap_reason) và allow_full_scan = True
    - Có khoảng trống, allow_full_scan = False -> VersionGapError (run FAILED, watermark giữ nguyên)

    Input : ctx — RunContext (full_reload, allow_full_scan, src_version_from/to, src_table_id_from/src_table_id)
    Output: (mode, lý do hoặc None)
    Ví dụ : last_src_version 18500, version chốt 18543 -> ("VERSION", None)
            last_src_version NULL, allow_full_scan False -> VersionGapError
            last_src_version NULL, allow_full_scan True  -> ("FULL", "chưa có last_src_version ... | allow_full_scan")
    """
    if ctx.full_reload:
        return "FULL", "full_reload"
    reason = version_gap_reason(ctx)
    if reason:
        return _gap(ctx, reason)
    return "VERSION", None

def read_incremental(ctx: RunContext, columns: list, wm_alias: str = "_wm") -> DataFrame:
    """Đọc phần raw cần xử lý của lần chạy, trả các cột `columns` + cột watermark (ép TIMESTAMP, tên wm_alias).
    Cách đọc theo choose_read_mode. VERSION gặp DeltaReadUnsupported (thiếu log, file đã VACUUM, raw bị sửa/xoá…):
    allow_full_scan -> đọc FULL (log WARN); không -> VersionGapError. Ghi ctx.read_mode, ctx.read_note (ctrl_log_run).

    | Cách    | Đọc gì                                                       | Chi phí                  |
    |---------|--------------------------------------------------------------|--------------------------|
    | VERSION | File add (dataChange) trong commit (last_src_version, v_to]  | Theo lượng dữ liệu mới   |
    | FULL    | VERSION AS OF v_to, toàn bộ (state vẫn lọc event đã áp dụng) | Quét cả bảng             |

    Input : ctx — RunContext đã qua load_watermark + pin_snapshot ; columns — cột cần lấy ; wm_alias — tên cột watermark
    Output: DataFrame(columns..., wm_alias)
    Ví dụ : read_incremental(ctx, ["before", "after", "source", "op"], "_raw_ingested_at")
            -> ctx.read_mode = "VERSION", ctx.read_note = "v18501..v18543: 43 commit, 41 file, 6.2 MB"
    """
    def project(df: DataFrame) -> DataFrame:
        return df.select(*[F.col(c) for c in columns],
                         F.col(ctx.watermark_column).cast("timestamp").alias(wm_alias))

    mode, note = choose_read_mode(ctx)
    if mode == "VERSION":
        try:
            detail = ctx.src_detail or table_detail(ctx.raw_fq)
            files = delta_added_files(detail, ctx.src_version_from, ctx.src_version_to)
            note = (f"v{ctx.src_version_from + 1}..v{ctx.src_version_to}: "
                    f"{ctx.src_version_to - ctx.src_version_from} commit, {len(files)} file, "
                    f"{sum(sz for _, sz in files) / 1e6:.1f} MB"
                    if ctx.src_version_to > ctx.src_version_from
                    else f"không có commit mới (v{ctx.src_version_to})")
            if files:
                df = project(read_delta_files(ctx.raw_fq, detail["location"], [p for p, _ in files]))
            else:
                df = spark.createDataFrame([], project(spark.table(ctx.raw_fq)).schema)
            ctx.read_mode, ctx.read_note = "VERSION", note
            return df
        except DeltaReadUnsupported as e:
            mode, note = _gap(ctx, f"không đọc theo version được: {e}")
            log(f"đọc FULL: {note}", "WARN")

    ctx.read_mode, ctx.read_note = mode, note
    return project(spark.sql(f"SELECT * FROM {quote_name(ctx.raw_fq)} VERSION AS OF {int(ctx.src_version_to)}"))

LOCK_COLUMNS = ("lock_exec_id", "lock_at")

def watermark_has(*cols: str) -> bool:
    """ctrl_mng_watermark đã có đủ các cột này chưa (cột thêm dần bằng ALTER TABLE: last_src_table_id 02/10, khoá 03/10).

    Input : cols — tên cột
    Output: bool
    Ví dụ : watermark_has("lock_exec_id", "lock_at") -> False khi chưa chạy ALTER TABLE ... ADD COLUMNS
    """
    existing = set(spark.table(T_WATERMARK).columns)
    return all(c in existing for c in cols)

def _abandon_stale_runs(ctx: RunContext) -> list:
    """Run log RUNNING của nguồn (khác run này) quá running_timeout_minutes -> ABANDONED (notebook đã chết mà không
    đóng log). Trả exec_id RUNNING còn trong hạn.

    Input : ctx — RunContext (exec_id, src_schema, src_tbl, running_timeout_minutes)
    Output: list[str]
    Ví dụ : 1 run RUNNING bắt đầu 3 giờ trước (timeout 60) -> run đó thành ABANDONED, trả []
    """
    rows = spark.sql(f"""
        SELECT exec_id, started_at FROM {T_LOG_RUN}
        WHERE src_schema = :ss AND src_tbl = :st AND status = 'RUNNING' AND exec_id <> :me
    """, args={"ss": ctx.src_schema, "st": ctx.src_tbl, "me": ctx.exec_id}).collect()
    cutoff = utc_now() - timedelta(minutes=ctx.running_timeout_minutes)
    abandoned = [r["exec_id"] for r in rows if r["started_at"] is None or r["started_at"] < cutoff]
    if abandoned:
        with_retry(lambda: DeltaTable.forName(spark, T_LOG_RUN).update(
            F.col("exec_id").isin(abandoned),
            {
                "status": F.lit("ABANDONED"),
                "ended_at": F.current_timestamp(),
                "error_message": F.lit(f"RUNNING quá {ctx.running_timeout_minutes} phút, coi như đã dừng"),
            },
        ), "ctrl_log_run")
        log(f"Đánh dấu ABANDONED: {abandoned}", "WARN")
    return [r["exec_id"] for r in rows if r["exec_id"] not in abandoned]

def claim_run(ctx: RunContext) -> bool:
    """Chống chạy chồng bằng run log — chỉ dùng khi ctrl_mng_watermark chưa có cột khoá (acquire_lock tự chuyển sang).
    Không nguyên tử: 2 run khởi động cùng lúc đều có thể thấy "không có run RUNNING" và cùng chạy.

    Input : ctx — RunContext (src_schema, src_tbl, running_timeout_minutes)
    Output: bool — True = được chạy
    Ví dụ : có run RUNNING bắt đầu 5 phút trước -> False
    """
    active = _abandon_stale_runs(ctx)
    if active:
        log(f"Đang có lần chạy khác: {active} -> bỏ qua", "WARN")
        return False
    return True

def update_watermark(ctx: RunContext, values: dict, condition: Optional[Column] = None) -> None:
    """Cập nhật dòng watermark của nguồn (thêm điều kiện nếu có); luôn ghi thêm updated_at = now.
    Lỗi xung đột ghi -> with_retry chạy lại; điều kiện được xét lại trên snapshot mới nên thử lại vẫn an toàn.

    Input : ctx — RunContext (watermark_id) ; values — {tên cột: Column} ; condition — Column bool hoặc None
    Output: không (không biết số dòng đã sửa -> hàm gọi tự đọc lại nếu cần)
    Ví dụ : update_watermark(ctx, {"status": F.lit("FAILED")}, F.col("lock_exec_id") == F.lit(ctx.exec_id))
    """
    cond = F.col("watermark_id") == F.lit(ctx.watermark_id)
    if condition is not None:
        cond = cond & condition
    with_retry(lambda: DeltaTable.forName(spark, T_WATERMARK).update(
        cond, {**values, "updated_at": F.current_timestamp()}), "ctrl_mng_watermark")

def _lock_expired_sql(ctx: RunContext) -> str:
    """Biểu thức SQL: khoá đã quá running_timeout_minutes (lock_at NULL coi như quá hạn). Tính bằng current_timestamp()
    giống lúc ghi lock_at nên không phụ thuộc múi giờ session."""
    return f"coalesce(lock_at < current_timestamp() - INTERVAL {int(ctx.running_timeout_minutes)} MINUTES, true)"

def read_lock(ctx: RunContext):
    """Khoá hiện tại trên dòng watermark: Row(lock_exec_id, lock_at, expired)."""
    return spark.sql(f"""
        SELECT lock_exec_id, lock_at, {_lock_expired_sql(ctx)} AS expired
        FROM {T_WATERMARK} WHERE watermark_id = :wid
    """, args={"wid": ctx.watermark_id}).first()

def acquire_lock(ctx: RunContext, extra: Optional[dict] = None) -> tuple:
    """Nhận khoá chạy của nguồn trên chính dòng watermark (nguyên tử nhờ Delta optimistic concurrency):
      UPDATE SET lock_exec_id = <exec_id>, lock_at = now [, extra]
      WHERE watermark_id = … AND (lock_exec_id IS NULL OR lock_at quá running_timeout_minutes)
    rồi đọc lại: lock_exec_id = exec_id của run này mới là nhận được. 2 run cùng UPDATE thì 1 run bị xung đột ghi,
    thử lại thấy khoá đã có chủ -> không sửa gì -> đọc lại thấy exec_id khác -> không chạy.
    Khoá quá hạn (run trước chết không nhả) được lấy lại; run log RUNNING quá hạn -> ABANDONED.
    Bảng chưa có cột lock_exec_id/lock_at -> WARN, dùng claim_run (run log, không nguyên tử).

    Input : ctx — RunContext (watermark_id, exec_id, running_timeout_minutes) ;
            extra — cột ghi cùng lúc khi nhận được khoá, vd {"status": F.lit("RUNNING"), "last_run_id": ...}
    Output: (True, None) | (False, "ai đang giữ khoá"). Ghi ctx.lock_mode = WATERMARK | RUN_LOG
    Ví dụ : khoá trống -> (True, None)
            exec_id "9f1c..." giữ từ 08:00, timeout 60, bây giờ 08:20 -> (False, "exec_id 9f1c... đang giữ khoá từ ...")
    """
    if not watermark_has(*LOCK_COLUMNS):
        ctx.lock_mode = "RUN_LOG"
        log(f"{T_WATERMARK} chưa có cột {', '.join(LOCK_COLUMNS)} -> chống chạy chồng bằng run log (không nguyên tử). "
            f"Thêm cột: ALTER TABLE {T_WATERMARK} ADD COLUMNS (lock_exec_id STRING, lock_at TIMESTAMP)", "WARN")
        if not claim_run(ctx):
            return False, "đang có run RUNNING khác trong ctrl_log_run"
        if extra:
            update_watermark(ctx, extra)
        return True, None

    ctx.lock_mode = "WATERMARK"
    before = read_lock(ctx)
    if before["lock_exec_id"] and not before["expired"]:
        return False, f"exec_id {before['lock_exec_id']} đang giữ khoá từ {before['lock_at']}"
    free = F.col("lock_exec_id").isNull() | F.expr(_lock_expired_sql(ctx))
    update_watermark(ctx, {"lock_exec_id": F.lit(ctx.exec_id), "lock_at": F.current_timestamp(), **(extra or {})}, free)
    after = read_lock(ctx)
    if after["lock_exec_id"] != ctx.exec_id:
        return False, f"exec_id {after['lock_exec_id']} nhận khoá trước (từ {after['lock_at']})"
    if before["lock_exec_id"]:
        log(f"Lấy lại khoá quá hạn của exec_id {before['lock_exec_id']} (giữ từ {before['lock_at']})", "WARN")
    active = _abandon_stale_runs(ctx)
    if active:
        log(f"Run log còn RUNNING trong hạn nhưng không giữ khoá: {active}", "WARN")
    return True, None

def release_lock(ctx: RunContext) -> None:
    """Nhả khoá (chỉ khi run này đang giữ: WHERE lock_exec_id = exec_id). Gọi trong finally, sau khi đóng run log.
    Khoá đã bị run khác lấy lại (quá hạn) -> không sửa gì.

    Input : ctx — RunContext (lock_mode, exec_id)
    Output: không
    """
    if ctx.lock_mode != "WATERMARK":
        return
    update_watermark(ctx, {"lock_exec_id": F.lit(None).cast("string"), "lock_at": F.lit(None).cast("timestamp")},
                     F.col("lock_exec_id") == F.lit(ctx.exec_id))

def finalize_watermark(ctx: RunContext, status: str, watermark_to: Optional[datetime],
                       error: Optional[str]) -> Optional[str]:
    """Cập nhật watermark cuối run. Chỉ khi ctx.updates_watermark (incremental đầy đủ). Có khoá (WATERMARK) thì chỉ ghi
    khi run này còn giữ khoá.
    - SUCCESS / NO_DATA: watermark_value = max(cũ, watermark_to), last_src_version = version đã chốt, last_success_at,
      status SUCCESS. Chỉ tiến, không lùi: ghi khi last_src_version NULL / ≤ version chốt / raw bị tạo lại
      (last_src_table_id NULL hoặc khác). Ghi cùng lúc vì pre-check dùng cả last_src_version và last_success_at.
    - Trạng thái khác: giữ nguyên watermark, chỉ ghi status FAILED + lỗi -> lần sau đọc lại cùng khoảng.
    Đọc lại dòng sau khi ghi; không ghi được (mất khoá, run khác đã tiến xa hơn) -> trả cảnh báo.

    Input : ctx — RunContext ; status — trạng thái run ; watermark_to — max thời điểm ingest đã đọc ; error — lỗi
    Output: None | cảnh báo (str) — hàm gọi ghi vào error_message của run log
    Ví dụ : status "SUCCESS", version chốt 120, dòng đang 110 -> last_src_version = 120, trả None
            status "SUCCESS", version chốt 110, dòng đang 120 -> không ghi, trả "không tiến watermark: ..."
    """
    if not ctx.updates_watermark:
        return None
    own = (F.col("lock_exec_id") == F.lit(ctx.exec_id)) if ctx.lock_mode == "WATERMARK" else F.lit(True)
    success = status in ("SUCCESS", "NO_DATA")
    if success:
        values = {
            "status": F.lit("SUCCESS"),
            "last_success_at": F.current_timestamp(),
            "last_src_version": F.lit(ctx.src_version_to).cast("bigint"),
            "last_run_id": F.lit(ctx.run_id),
            "flow_name": F.lit(ctx.nb_name),
            "error_message": F.lit(None).cast("string"),
        }
        forward = F.col("last_src_version").isNull() | (F.col("last_src_version") <= F.lit(ctx.src_version_to))
        if watermark_has("last_src_table_id"):
            values["last_src_table_id"] = F.lit(ctx.src_table_id).cast("string")
            forward = (forward | F.col("last_src_table_id").isNull()
                       | (F.col("last_src_table_id") != F.lit(ctx.src_table_id)))
        candidates = [t for t in (ctx.watermark_from, watermark_to) if t is not None]
        if candidates:
            values["watermark_value"] = F.lit(max(candidates)).cast("timestamp")
        update_watermark(ctx, values, own & forward)
    else:
        update_watermark(ctx, {
            "status": F.lit("FAILED"),
            "last_run_id": F.lit(ctx.run_id),
            "error_message": F.lit(error).cast("string"),
        }, own)

    lock_col = "lock_exec_id" if ctx.lock_mode == "WATERMARK" else "CAST(NULL AS STRING)"
    row = spark.sql(f"""
        SELECT status, last_run_id, last_src_version, {lock_col} AS lock_exec_id
        FROM {T_WATERMARK} WHERE watermark_id = :wid
    """, args={"wid": ctx.watermark_id}).first()
    if ctx.lock_mode == "WATERMARK" and row["lock_exec_id"] != ctx.exec_id:
        note = (f"không ghi watermark: run đã mất khoá (lock_exec_id hiện tại {row['lock_exec_id']}; "
                f"run chạy quá running_timeout_minutes?)")
    elif success and not (row["status"] == "SUCCESS" and row["last_run_id"] == ctx.run_id
                          and row["last_src_version"] == ctx.src_version_to):
        note = (f"không tiến watermark: last_src_version hiện tại {row['last_src_version']} > version run này "
                f"{ctx.src_version_to} (run khác đã xử lý tới version mới hơn)")
    else:
        return None
    log(note, "WARN")
    return note

def run_log_row(ctx: RunContext, status: str, profile: Optional[Profile] = None, results: Optional[list] = None,
                error: Optional[str] = None, ended_at: Optional[datetime] = None) -> dict:
    """Dựng 1 dòng ctrl_log_run (đủ cột) từ trạng thái hiện tại của lần chạy.

    Input : ctx ; status — RUNNING | SUCCESS | PARTIAL_FAILED | FAILED | NO_DATA | SKIPPED_CONCURRENT
            profile — Profile (None khi chưa đọc raw) ; results — list[TableResult] ; error ; ended_at
    Output: dict {tên cột: giá trị}
    Ví dụ : run_log_row(ctx, "RUNNING") -> {"exec_id": "826b...", "status": "RUNNING", "read_rows": None, ...}
    """
    results = results or []
    counts = Counter(r.status for r in results)
    return {
        "exec_id": ctx.exec_id, "run_id": ctx.run_id, "pl_name": ctx.pl_name, "nb_name": ctx.nb_name,
        "src_schema": ctx.src_schema, "src_tbl": ctx.src_tbl, "watermark_id": ctx.watermark_id,
        "run_mode": ctx.run_mode, "table_filter": ",".join(ctx.table_filter) or None,
        "src_version_from": ctx.src_version_from, "src_version_to": ctx.src_version_to,
        "watermark_from": ctx.watermark_from, "watermark_to": profile.watermark_to if profile else None,
        "overlap_minutes": ctx.overlap_minutes,
        "read_mode": ctx.read_mode, "read_note": ctx.read_note,
        "read_rows": profile.read_rows if profile else None,
        "valid_rows": profile.valid_rows if profile else None,
        "ignored_rows": profile.ignored_rows if profile else None,
        "rejected_rows": (profile.rejected_rows + sum(r.rejected_rows for r in results if r.status == "SUCCESS"))
                         if profile else None,
        "ignored_detail": json.dumps(profile.ignored_detail, ensure_ascii=False)
                          if profile and profile.ignored_detail else None,
        "tbl_total_count": len(results) if results else None,
        "tbl_success_count": counts["SUCCESS"] if results else None,
        "tbl_failed_count": counts["FAILED"] + counts["SKIPPED"] if results else None,
        "tbl_no_data_count": counts["NO_DATA"] if results else None,
        "status": status, "started_at": ctx.started_at, "ended_at": ended_at,
        "duration_ms": int((ended_at - ctx.started_at).total_seconds() * 1000) if ended_at else None,
        "run_params": ctx.run_params, "error_message": error,
    }

def write_run_log(row: dict) -> None:
    """Ghi dòng run log bằng MERGE theo exec_id: lần đầu insert (RUNNING), lần sau update cùng dòng.

    Input : row — dict từ run_log_row
    Output: không
    Ví dụ : write_run_log(run_log_row(ctx, "RUNNING")) ... write_run_log(run_log_row(ctx, "SUCCESS", ...))
            -> ctrl_log_run chỉ có 1 dòng cho exec_id này, status cuối = SUCCESS
    """
    schema = spark.table(T_LOG_RUN).schema
    df = spark.createDataFrame([tuple(row.get(f.name) for f in schema.fields)], schema)
    with_retry(lambda: (
        DeltaTable.forName(spark, T_LOG_RUN).alias("t")
        .merge(df.alias("s"), "t.exec_id = s.exec_id")
        .whenMatchedUpdateAll()
        .whenNotMatchedInsertAll()
        .execute()
    ), "ctrl_log_run")

def table_log_row(res: TableResult, ctx: RunContext) -> dict:
    """Dựng 1 dòng ctrl_log_table_run từ kết quả 1 bảng. Bảng thành công có NULL do chuyển kiểu
    thì ghi chi tiết theo cột vào error_message dạng JSON.

    Input : res — TableResult ; ctx — RunContext
    Output: dict {tên cột: giá trị}
    Ví dụ : -> {"exec_id": "826b...", "trg_tbl": "slv_orders", "status": "SUCCESS", "inserted_rows": 2,
                "cast_null_rows": 82, "error_message": '{"cast_null": {"total_payment": 82}}', ...}
    """
    return {
        "exec_id": ctx.exec_id, "run_id": ctx.run_id, "pl_name": ctx.pl_name,
        "src_schema": ctx.src_schema, "src_tbl": ctx.src_tbl, "src_object": res.spec.src_object,
        "trg_schema": res.spec.trg_schema, "trg_tbl": res.spec.trg_tbl,
        "priority": res.spec.priority, "attempt_no": res.attempt_no,
        "input_rows": res.input_rows, "stale_rows": res.stale_rows, "applicable_rows": res.applicable_rows,
        "entity_rows": res.entity_rows, "upsert_event_rows": res.upsert_event_rows,
        "delete_event_rows": res.delete_event_rows, "inserted_rows": res.inserted_rows,
        "updated_rows": res.updated_rows, "cast_null_rows": res.cast_null_rows,
        "rejected_rows": res.rejected_rows, "status": res.status,
        "started_at": res.started_at, "ended_at": res.ended_at, "duration_ms": res.duration_ms,
        "error_message": res.error_message
                         or (json.dumps({"cast_null": res.cast_null_detail}) if res.cast_null_detail else None),
    }

def decide_status(results: list) -> str:
    """Trạng thái lần chạy từ trạng thái các bảng.

    Input : results — list[TableResult]
    Output: FAILED | PARTIAL_FAILED | NO_DATA | SUCCESS
    Ví dụ : [SUCCESS, NO_DATA] -> SUCCESS ; [SUCCESS, FAILED] -> PARTIAL_FAILED
            [FAILED, SKIPPED, NO_DATA] -> FAILED ; [NO_DATA] hoặc [] -> NO_DATA
    """
    processed = [r for r in results if r.status != "NO_DATA"]
    failed = [r for r in results if r.status in ("FAILED", "SKIPPED")]
    if failed:
        return "FAILED" if len(failed) == len(processed) else "PARTIAL_FAILED"
    return "SUCCESS" if processed else "NO_DATA"

def build_summary(ctx: RunContext, status: str, profile: Optional[Profile], results: list,
                  error: Optional[str]) -> dict:
    """JSON tóm tắt lần chạy, dùng làm exit value cho pipeline.

    Input : ctx ; status ; profile ; results — list[TableResult] ; error
    Output: dict
    Ví dụ : {"status": "SUCCESS", "exec_id": "...", "src_version": 18543,
             "tables": {"total": 23, "ok": 14, "failed": 0, "skipped": 0, "no_data": 9},
             "rows": {"read": 1588, "valid": 1568, "inserted": 664, ...}, "duration_s": 312.5, ...}
    """
    counts = Counter(r.status for r in results)
    ok = [r for r in results if r.status == "SUCCESS"]
    return {
        "status": status, "exec_id": ctx.exec_id, "run_id": ctx.run_id, "run_mode": ctx.run_mode,
        "src": ctx.raw_fq, "src_version_from": ctx.src_version_from, "src_version": ctx.src_version_to,
        "read_mode": ctx.read_mode, "read_note": ctx.read_note,
        "watermark_from": ctx.watermark_from, "watermark_to": profile.watermark_to if profile else None,
        "tables": {"total": len(results), "ok": counts["SUCCESS"], "failed": counts["FAILED"],
                   "skipped": counts["SKIPPED"], "no_data": counts["NO_DATA"]},
        "failed_tables": [r.spec.trg_tbl for r in results if r.status in ("FAILED", "SKIPPED")],
        "rows": {
            "read": profile.read_rows if profile else 0,
            "valid": profile.valid_rows if profile else 0,
            "ignored": profile.ignored_rows if profile else 0,
            "rejected": (profile.rejected_rows if profile else 0) + sum(r.rejected_rows for r in ok),
            "inserted": sum(r.inserted_rows for r in ok),
            "updated": sum(r.updated_rows for r in ok),
            "cast_null": sum(r.cast_null_rows for r in ok),
        },
        "duration_s": round((utc_now() - ctx.started_at).total_seconds(), 1),
        "error": error,
    }

# %% cell id=a26aa5fe
def run_in_waves(items_by_priority: dict, worker: Callable, max_parallel: int, results: list,
                 is_failed: Callable = lambda r: False, on_skip: Optional[Callable] = None,
                 stop_on_failure: bool = False, label: Callable = str) -> None:
    """Chạy các việc theo wave: priority nhỏ trước; trong 1 wave chạy song song tối đa max_parallel luồng.

    Input : items_by_priority — {priority: [item, ...]}
            worker(item, wave) -> result: xử lý 1 việc; nên tự bắt lỗi (không raise) để không làm hỏng cả wave
            max_parallel — số luồng tối đa trong 1 wave
            results — list nhận kết quả; truyền từ ngoài vào để vẫn giữ kết quả nếu có lỗi bất ngờ
            is_failed(result) -> bool: kết quả có tính là lỗi không (dùng cho stop_on_failure)
            on_skip(item, wave) -> result: tạo kết quả cho việc bị bỏ qua khi stop_on_failure
            stop_on_failure — True: wave có việc lỗi thì không chạy các wave sau
            label(item) -> str: tên việc để ghi log
    Output: không (kết quả thêm vào `results` theo thứ tự wave, trong wave theo thứ tự item)
    Ví dụ : out = []
            run_in_waves({1: ["a", "b"], 2: ["c"]}, lambda x, w: f"{x}@w{w}", 2, out)
            out -> ["a@w1", "b@w1", "c@w2"]   (a, b chạy song song; c chạy sau)
    """
    stop = False
    for priority in sorted(items_by_priority):
        batch = items_by_priority[priority]
        if stop:
            if on_skip is not None:
                results += [on_skip(item, priority) for item in batch]
            continue
        log(f"priority {priority}: {len(batch)} việc {[label(i) for i in batch]}", wave=priority)
        run_one = inheritable_thread_target(lambda item: worker(item, priority))
        with ThreadPoolExecutor(max_workers=max(1, min(max_parallel, len(batch))),
                                thread_name_prefix=f"w{priority}") as pool:
            wave_results = list(pool.map(run_one, batch))
        results += wave_results
        if stop_on_failure and any(is_failed(r) for r in wave_results):
            log("có việc lỗi, dừng các wave sau (stop_on_failure)", "WARN", priority)
            stop = True

# %% cell id=86d1585b
STATE_COLUMNS = ["trg_schema", "trg_tbl", "entity_key", "src_schema", "src_tbl", "src_object", "cdc_op",
                 "cdc_ts_ms", "cdc_lsn", "raw_ingested_at", "is_deleted", "src_version", "last_run_id", "updated_at"]

def event_order() -> Column:
    """Thứ tự event: (_cdc_ts_ms, _cdc_lsn, _raw_ingested_at, _is_delete); NULL thay bằng -1 / MIN_TS.
    Cùng kiểu và tên trường với state (_st_order của load_state) để so sánh struct trực tiếp; trường "del":
    trùng thứ tự thì event xoá được coi là mới hơn (giống ORDER_ASC/DESC của partner).

    Input : không (dùng các cột event của DataFrame đang xử lý)
    Output: Column struct<ts, lsn, ing, del>
    Ví dụ : df.where(event_order() > F.col("_st_order"))  -> event mới hơn state
    """
    return F.struct(
        F.col("_cdc_ts_ms").alias("ts"),
        F.coalesce(F.col("_cdc_lsn"), F.lit(-1).cast("bigint")).alias("lsn"),
        F.coalesce(F.col("_raw_ingested_at"), F.lit(MIN_TS).cast("timestamp")).alias("ing"),
        F.col("_is_delete").cast("int").alias("del"),
    )

def load_state(specs: list) -> DataFrame:
    """State (entity_key + thứ tự event đã áp dụng) của các bảng trong phạm vi chạy.

    Input : specs — list[TableSpec]
    Output: DataFrame(trg_schema, trg_tbl, _st_key, _st_order) — lazy, hàm gọi tự persist
    Ví dụ : load_state(specs).where("trg_tbl = 'slv_pn_products'")
    """
    targets = [f"{s.trg_schema}|{s.trg_tbl}" for s in specs]
    return (
        spark.table(T_CDC_STATE)
        .where(F.concat_ws("|", "trg_schema", "trg_tbl").isin(targets))
        .select(
            "trg_schema", "trg_tbl",
            F.col("entity_key").alias("_st_key"),
            F.struct(
                F.coalesce("cdc_ts_ms", F.lit(-1).cast("bigint")).alias("ts"),
                F.coalesce("cdc_lsn", F.lit(-1).cast("bigint")).alias("lsn"),
                F.coalesce("raw_ingested_at", F.lit(MIN_TS).cast("timestamp")).alias("ing"),
                F.coalesce(F.col("is_deleted").cast("int"), F.lit(0)).alias("del"),
            ).alias("_st_order"),
        )
    )

def state_rows(spec: TableSpec, latest: DataFrame, ctx: RunContext) -> DataFrame:
    """Dòng ctrl_cdc_state mới cho các entity vừa áp dụng (lazy, chỉ commit nếu bảng SUCCESS).
    [03/10 3P] is_deleted = coalesce(_op = 'd', false): nguồn snapshot có _op NULL -> false.

    Input : spec ; latest — DataFrame 1 dòng / _entity_key, có cột event ; ctx
    Output: DataFrame theo STATE_COLUMNS
    """
    return latest.select(
        F.lit(spec.trg_schema).alias("trg_schema"),
        F.lit(spec.trg_tbl).alias("trg_tbl"),
        F.col("_entity_key").alias("entity_key"),
        F.lit(ctx.src_schema).alias("src_schema"),
        F.lit(ctx.src_tbl).alias("src_tbl"),
        F.lit(spec.src_object).alias("src_object"),
        F.col("_op").alias("cdc_op"),
        F.col("_cdc_ts_ms").alias("cdc_ts_ms"),
        F.col("_cdc_lsn").alias("cdc_lsn"),
        F.col("_raw_ingested_at").alias("raw_ingested_at"),
        F.coalesce(F.col("_op") == "d", F.lit(False)).alias("is_deleted"),
        F.lit(ctx.src_version_to).cast("bigint").alias("src_version"),
        F.lit(ctx.run_id).alias("last_run_id"),
        F.current_timestamp().alias("updated_at"),
    )

def state_order_sql(alias: str) -> str:
    """Thứ tự event của dòng state dạng SQL — cùng quy tắc với event_order()/load_state (NULL -> -1 / MIN_TS, del).
    Vd state_order_sql("s") -> "struct(coalesce(s.cdc_ts_ms, -1L), ...)" """
    return (f"struct(coalesce({alias}.cdc_ts_ms, -1L), coalesce({alias}.cdc_lsn, -1L), "
            f"coalesce({alias}.raw_ingested_at, TIMESTAMP'{MIN_TS:%Y-%m-%d %H:%M:%S}'), "
            f"coalesce(cast({alias}.is_deleted AS INT), 0))")

STATE_NOT_OLDER = f"{state_order_sql('s')} >= {state_order_sql('t')}"

def src_partition_cond(src_tbl: Optional[str]) -> str:
    """[03/10 3P] Điều kiện thêm vào MERGE bảng control partition theo src_tbl (ctrl_cdc_state, ctrl_cdc_reject):
    MERGE chỉ đọc partition của nguồn mình -> 2 nguồn ghi song song không xung đột (Delta xét xung đột theo partition).
    Vd src_partition_cond("brz_3rd_crawler_poi_stream") -> " AND t.src_tbl = 'brz_3rd_crawler_poi_stream'" ; None -> "" (như cũ)"""
    if not src_tbl:
        return ""
    if not is_identifier(src_tbl):
        raise ValueError(f"src_tbl không hợp lệ: {src_tbl!r}")
    return f" AND t.src_tbl = '{src_tbl}'"

def commit_state(results: list, src_tbl: Optional[str] = None) -> None:
    """1 MERGE state của các bảng SUCCESS. Bảng lỗi không ghi state -> lần sau xử lý lại toàn bộ event của bảng đó.
    Dòng khớp chỉ cập nhật khi thứ tự event mới ≥ thứ tự đang lưu (STATE_NOT_OLDER): run cũ/chậm commit sau
    không kéo state lùi về event cũ hơn.
    [03/10 3P] src_tbl: thêm điều kiện partition (src_partition_cond); None = như cũ.

    Input : results — list[TableResult] (dùng state_df của bảng SUCCESS) ; src_tbl — nguồn của lần chạy
    Output: không
    """
    parts = [r.state_df for r in results if r.status == "SUCCESS" and r.state_df is not None]
    if not parts:
        return
    source = reduce(DataFrame.unionByName, parts).select(*STATE_COLUMNS)
    cond = "t.trg_schema = s.trg_schema AND t.trg_tbl = s.trg_tbl AND t.entity_key = s.entity_key" + src_partition_cond(src_tbl)
    with_retry(lambda: (
        DeltaTable.forName(spark, T_CDC_STATE).alias("t")
        .merge(source.alias("s"), cond)
        .whenMatchedUpdateAll(condition=STATE_NOT_OLDER)
        .whenNotMatchedInsertAll()
        .execute()
    ), "ctrl_cdc_state")
    log(f"ctrl_cdc_state: MERGE {len(parts)} bảng")

def merge_rejects(parts: list, note: str = "", src_tbl: Optional[str] = None) -> None:
    """[03/10 3P] MERGE event lỗi vào ctrl_cdc_reject theo event_hash (phần dùng chung của commit_rejects partner).
    Event đã có (đọc lại) -> reject_count + 1, cập nhật lần gần nhất/lý do; không sinh dòng trùng.
    src_tbl: thêm điều kiện partition (src_partition_cond); None = chỉ theo event_hash.

    Input : parts — list[DataFrame] đúng cột ctrl_cdc_reject (None bị bỏ qua) ; note — ghi thêm vào log ; src_tbl
    Output: không
    Ví dụ : merge_rejects([reject_df_bang_a, reject_df_phan_loai], "phân loại=3, theo bảng=1")
    """
    parts = [p for p in parts if p is not None]
    if not parts:
        return
    source = reduce(DataFrame.unionByName, parts).dropDuplicates(["event_hash"])
    with_retry(lambda: (
        DeltaTable.forName(spark, T_CDC_REJECT).alias("t")
        .merge(source.alias("s"), "t.event_hash = s.event_hash" + src_partition_cond(src_tbl))
        .whenMatchedUpdate(set={
            "last_run_id": "s.last_run_id",
            "reject_count": "t.reject_count + 1",
            "last_rejected_at": "s.last_rejected_at",
            "reject_reason": "s.reject_reason",
            "reject_detail": "s.reject_detail",
        })
        .whenNotMatchedInsertAll()
        .execute()
    ), "ctrl_cdc_reject")
    log(f"ctrl_cdc_reject: MERGE ({note})" if note else "ctrl_cdc_reject: MERGE")

# %% cell id=b8ace127
def process_with_retry(spec: TableSpec, wave: int, ctx: RunContext, body: Callable) -> TableResult:
    """Chạy body(res) cho 1 bảng trong luồng của wave. Lỗi tạm thời -> thử lại (ctx.max_retries); lỗi khác -> FAILED.
    Không bao giờ raise: bảng lỗi không làm dừng bảng khác. Lỗi thì giải phóng cache, bỏ state/reject chờ commit.

    Input : spec ; wave ; ctx ; body(res: TableResult) -> None — các bước của 1 bảng, ghi số đếm vào res, lỗi thì raise
    Output: TableResult (SUCCESS | FAILED)
    Ví dụ : process_with_retry(spec, 1, ctx, lambda res: _run_table(res, valid_df, state_df, ctx))
    """
    res = TableResult(spec=spec, wave=wave, started_at=utc_now())
    spark.sparkContext.setJobDescription(f"{ctx.nb_name} | w{wave} | {spec.trg_tbl}")
    try:
        for attempt in range(1, ctx.max_retries + 2):
            res.attempt_no = attempt
            try:
                body(res)
                res.status, res.error_message = "SUCCESS", None
                break
            except Exception as e:
                res.release()
                res.state_df = res.reject_df = None
                res.error_message = short_error(e)
                if attempt <= ctx.max_retries and is_transient(e):
                    log(f"lỗi tạm thời, thử lại lần {attempt + 1}: {res.error_message[:300]}", "WARN", wave, spec.trg_tbl)
                    time.sleep(5 * attempt)
                    continue
                res.status = "FAILED"
                log(f"FAILED: {res.error_message[:1000]}", "ERROR", wave, spec.trg_tbl)
                break
    finally:
        res.ended_at = utc_now()
        spark.sparkContext.setJobDescription(None)

    if res.status == "SUCCESS":
        log(f"ok  in={res.input_rows} stale={res.stale_rows} apply={res.applicable_rows} "
            f"ins={res.inserted_rows} upd={res.updated_rows} del={res.delete_event_rows} "
            f"rej={res.rejected_rows} null_cast={res.cast_null_rows}  {res.duration_ms / 1000:.1f}s",
            wave=wave, table=spec.trg_tbl)
    return res

def run_tables(specs: list, events_for: Callable, worker: Callable, ctx: RunContext, results: list) -> None:
    """Bảng không có event -> NO_DATA (không tốn job). Bảng còn lại chạy theo wave priority (run_in_waves);
    stop_on_failure: wave có bảng lỗi thì các wave sau SKIPPED.

    Input : specs ; events_for(spec) -> int: số event/tài liệu thuộc bảng ; worker(spec, wave) -> TableResult ;
            ctx ; results — list nhận kết quả
    Output: không (thêm vào results)
    Ví dụ : run_tables(specs, profile.events_for, lambda s, w: process_table(s, valid_df, state_df, ctx, w), ctx, out)
    """
    waves = {}
    for spec in specs:
        if events_for(spec) == 0:
            now = utc_now()
            results.append(TableResult(spec=spec, status="NO_DATA", started_at=now, ended_at=now))
        else:
            waves.setdefault(spec.priority, []).append(spec)

    def skipped(spec: TableSpec, wave: int) -> TableResult:
        now = utc_now()
        return TableResult(spec=spec, wave=wave, status="SKIPPED", started_at=now, ended_at=now,
                           error_message="Không chạy do wave trước lỗi (stop_on_failure)")

    run_in_waves(
        waves,
        worker=worker,
        max_parallel=ctx.max_parallel,
        results=results,
        is_failed=lambda r: r.status == "FAILED",
        on_skip=skipped,
        stop_on_failure=ctx.stop_on_failure,
        label=lambda spec: spec.trg_tbl,
    )

def run_controlled(ctx: RunContext, body: Callable) -> dict:
    """Luồng điều khiển 1 lần chạy (gọi sau load_table_specs + load_watermark):
    nhận khoá -> run log RUNNING -> chốt version raw (pin_snapshot) -> body(out) -> finalize_watermark -> run log
    -> nhả khoá -> giải phóng cache. dry_run: không khoá, không ghi control. Không nhận được khoá -> SKIPPED_CONCURRENT.
    Lỗi trong body -> FAILED (watermark giữ nguyên), vẫn đóng run log và nhả khoá.

    Input : ctx ; body(out: RunOutcome) -> None — phần riêng của notebook (đọc, xử lý, commit), đặt out.status
    Output: dict JSON tóm tắt (build_summary + out.extra)
    Ví dụ : RUN_SUMMARY = run_controlled(ctx, lambda out: process_run(ctx, specs, out))
    """
    log(f"ctrl={CTRL_SCHEMA}")
    if not ctx.dry_run:
        running = {"status": F.lit("RUNNING"), "last_run_id": F.lit(ctx.run_id)} if ctx.updates_watermark else None
        try:
            acquired, holder = acquire_lock(ctx, running)
        except Exception:
            release_lock(ctx)
            raise
        if not acquired:
            msg = f"Đang có lần chạy khác: {holder}"
            log(f"{msg} -> bỏ qua", "WARN")
            write_run_log(run_log_row(ctx, "SKIPPED_CONCURRENT", error=msg, ended_at=utc_now()))
            return build_summary(ctx, "SKIPPED_CONCURRENT", None, [], msg)
        log(f"nhận khoá ({ctx.lock_mode})")

    out = RunOutcome()
    t0 = time.time()
    try:
        if not ctx.dry_run:
            write_run_log(run_log_row(ctx, "RUNNING"))
        pin_snapshot(ctx)
        log(f"mở run log, chốt version {ctx.src_version_to} ({time.time() - t0:.0f}s)")
        body(out)
        failed = [r for r in out.results if r.status in ("FAILED", "SKIPPED")]
        out.error = "; ".join(f"{r.spec.trg_tbl}: {(r.error_message or '')[:300]}" for r in failed)[:4000] or None
    except Exception as e:
        out.status, out.error = "FAILED", short_error(e)
        log(traceback.format_exc(), "ERROR")
    finally:
        if not ctx.dry_run:
            try:
                note = finalize_watermark(ctx, out.status, out.profile.watermark_to if out.profile else None, out.error)
                if note:
                    out.error = f"{out.error} | {note}" if out.error else note
            except Exception as e:
                out.status, out.error = "FAILED", f"{out.error or ''} | ghi watermark lỗi: {short_error(e, 1000)}"
                log(traceback.format_exc(), "ERROR")
            try:
                write_run_log(run_log_row(ctx, out.status, out.profile, out.results, out.error, ended_at=utc_now()))
            except Exception as e:
                out.status, out.error = "FAILED", f"{out.error or ''} | ghi run log lỗi: {short_error(e, 1000)}"
                log(traceback.format_exc(), "ERROR")
            try:
                release_lock(ctx)
            except Exception as e:
                out.error = f"{out.error or ''} | nhả khoá lỗi (khoá tự hết hạn sau {ctx.running_timeout_minutes} phút): " \
                            f"{short_error(e, 1000)}"
                log(traceback.format_exc(), "ERROR")
        for r in out.results:
            r.release()
        for df in out.cached:
            if df is not None:
                df.unpersist()

    summary = build_summary(ctx, out.status, out.profile, out.results, out.error)
    summary.update(out.extra)
    return summary
