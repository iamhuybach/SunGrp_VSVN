# Probe e1 (read-only). Môi trường: Fabric DEV, notebook tạm gắn lh_vv_silver.
# Câu hỏi: sidecar _delta_log/_stats của slv_pn_product_posts có chứa chuỗi 58774 không.
# Không ghi, không xoá file, không đổi property, không VACUUM, không đặt timeParserPolicy.
# Lưu toàn bộ output vào evidence/results/e1_posts_stats_sidecar.txt (không có dữ liệu cá nhân).

import re

fq = "lh_vv_silver.dbo.slv_pn_product_posts"
NEEDLE = "58774"
MAX_READ_BYTES = 20 * 1024 * 1024   # file lớn hơn mức này chỉ báo kích thước, không đọc
MAX_FILES = 200
MAX_HITS_PER_FILE = 5
CTX = 60                            # ký tự ngữ cảnh mỗi bên, chỉ để nhận diện cấu trúc stats

try:
    print("policy=" + str(spark.conf.get("spark.sql.legacy.timeParserPolicy")))
except Exception as exc:  # SQL_CONF_NOT_FOUND là kết quả hợp lệ
    print("policy=<unset>", type(exc).__name__)

detail = spark.sql(f"DESCRIBE DETAIL {fq}").first().asDict()
head = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
print("version", int(head["version"]), "operation", head["operation"])
location = detail["location"].rstrip("/")
stats_root = location + "/_delta_log/_stats"
print("location", location)
print("stats_root", stats_root)


def walk(path, out):
    for item in mssparkutils.fs.ls(path):
        if item.isDir:
            walk(item.path, out)
        else:
            out.append(item)
        if len(out) >= MAX_FILES:
            return


files = []
try:
    walk(stats_root, files)
except Exception as exc:
    print("STATS_LS_FAIL", repr(exc))

print("--- files under _stats:", len(files))
total_hits = 0
for item in files:
    rel = item.path.replace(location, "")
    print("FILE", rel, "size", item.size)
    if item.size == 0 or item.size > MAX_READ_BYTES:
        print("  skip_read (empty or > MAX_READ_BYTES)")
        continue
    # magic bytes: nhận diện parquet (PAR1), gzip (1f8b), json (7b) mà không in nội dung
    try:
        magic = (
            spark.read.format("binaryFile").load(item.path)
            .selectExpr("hex(substring(content, 1, 8)) AS magic8").first()["magic8"]
        )
        print("  magic8_hex", magic)
    except Exception as exc:
        print("  magic_fail", type(exc).__name__)
    text = mssparkutils.fs.head(item.path, int(item.size))
    hits = [m.start() for m in re.finditer(NEEDLE, text)]
    total_hits += len(hits)
    print("  needle_hits", len(hits))
    for pos in hits[:MAX_HITS_PER_FILE]:
        snippet = text[max(0, pos - CTX): pos + len(NEEDLE) + CTX]
        print("  at", pos, repr(snippet))

print("--- TOTAL_NEEDLE_HITS", total_hits, "files", len(files))

# Chỉ in schema nếu sidecar là parquet. Không chạy action nào để tránh ném lỗi parse.
for item in files[:5]:
    if item.name.endswith(".parquet"):
        try:
            print("SCHEMA", item.path.replace(location, ""))
            spark.read.parquet(item.path).printSchema()
        except Exception as exc:
            print("  schema_fail", type(exc).__name__)
print("E1_DONE")
