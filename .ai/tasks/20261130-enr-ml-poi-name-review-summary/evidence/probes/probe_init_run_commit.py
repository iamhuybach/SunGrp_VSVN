# Môi trường: Fabric DEV. Notebook đọc được lh_vv_gold. Chỉ đọc. Không ghi, MERGE, OPTIMIZE.
# Đọc: history và hai version của gld_srv_poi_multi_lang; history của info, review, media, amenity.
# Tham số: không có. Version lấy từ RUN lgp-211f8d114fbe4aea9308a4eed5ef0ff8.
# Bước 1: Mở notebook Fabric DEV trên lh_vv_gold.
# Bước 2: Dán cả file này vào một cell và chạy.
# Bước 3: Copy toàn bộ phần in, kể cả khi CHECK = FAIL.
# Đạt: CHECK = PASS. Dòng load_origin null của multi_lang không đổi giữa version 28 và 29.
# Dòng LEGACY_INIT không còn review_summary chỉ gồm khoảng trắng. Commit 29 có metadata LEGACY_INIT của exec này và inserted 0.
# Không đạt: exception hoặc CHECK = FAIL. Dán cả text lỗi.
# Dán vào: .ai/tasks/20261130-enr-ml-poi-name-review-summary/evidence/results/probe_init_run_commit.txt
# Giới hạn: count và metric của commit. Không nội dung review, không tên. Tối đa 50 dòng.
# Quyết định: RUN init có sửa dòng pipeline của multi_lang hay để review_summary rỗng trên dòng LEGACY_INIT.

from pyspark.sql import functions as F

EXEC = "lgp-211f8d114fbe4aea9308a4eed5ef0ff8"
ML = "lh_vv_gold.dbo.gld_srv_poi_multi_lang"
OTHERS = (
    ("gld_srv_poi_info", 36),
    ("gld_srv_poi_review", 16),
    ("gld_srv_poi_media_gallery", 17),
    ("gld_srv_poi_amenity", 16),
)
KEYS = ("numTargetRowsInserted", "numTargetRowsUpdated", "numTargetRowsDeleted", "numOutputRows")

def metrics(table, version):
    row = spark.sql(f"DESCRIBE HISTORY {table}").where(F.col("version") == version).collect()
    if not row:
        print(f"{table}\t{version}\tMISSING")
        return None
    item = row[0]
    values = item["operationMetrics"] or {}
    picked = " ".join(f"{key}={values.get(key)}" for key in KEYS)
    print(f"{table}\t{version}\t{item['operation']}\t{item['userMetadata']}\t{picked}")
    return item

def at(version):
    return spark.sql(
        "SELECT poi_id, lang, load_origin, review_summary, row_hash, deleted_at "
        f"FROM {ML} VERSION AS OF {version}")

print("## HISTORY")
ml_commit = metrics(ML, 29)
for name, version in OTHERS:
    metrics(f"lh_vv_gold.dbo.{name}", version)

before = at(28).alias("b")
after = at(29).alias("a")
pipeline = (before.where("load_origin IS NULL")
            .join(after.where("load_origin IS NULL"), ["poi_id", "lang"], "full"))
pipeline_changed = pipeline.where(
    ~F.col("b.row_hash").eqNullSafe(F.col("a.row_hash"))
    | ~F.col("b.review_summary").eqNullSafe(F.col("a.review_summary"))
    | ~F.col("b.deleted_at").eqNullSafe(F.col("a.deleted_at"))
    | F.col("b.poi_id").isNull() | F.col("a.poi_id").isNull()).count()
legacy = after.where("deleted_at IS NULL AND load_origin = 'LEGACY_INIT'")
legacy_n = legacy.count()
blank_n = legacy.where("review_summary IS NOT NULL AND trim(review_summary) = ''").count()
filled_n = legacy.where("review_summary IS NOT NULL").count()
meta_ok = ml_commit is not None and (ml_commit["userMetadata"] or "").find(f"LEGACY_INIT:{EXEC}") >= 0
inserted = (ml_commit["operationMetrics"] or {}).get("numTargetRowsInserted") if ml_commit else None

print("## COUNTS")
print(f"pipeline_changed_n\t{pipeline_changed}")
print(f"legacy_n\t{legacy_n}")
print(f"legacy_blank_n\t{blank_n}")
print(f"legacy_filled_n\t{filled_n}")
print(f"ml_inserted\t{inserted}")
print("## CHECK")
print("PASS" if meta_ok and inserted in ("0", 0) and pipeline_changed == 0 and blank_n == 0 else "FAIL")
print("## STOP")
