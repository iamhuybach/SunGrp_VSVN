# Môi trường: Fabric DEV, NB_SETUP_INITIAL_DDL (p_apply = "false"). Chạy init_param, init_run, init_tables, rồi dán cell này
#   thành cell tạm ngay sau init_tables (KHÔNG lưu vào notebook). Chỉ đọc.
# Mục đích: R-D13-8. init_plan raise ConfigError gộp mọi schema_issues trong một thông báo dài (UI Fabric cắt bớt). Cell này in
#   đủ danh sách, phân loại: liên quan D-13 (cột của task) hay có từ trước (load_origin của legacy, nullability cũ).
# Kết quả: copy output JSON vào evidence/results/r02_installers.json (mục initial_ddl.schema_issues_full).
import json

D13_COLS = {
    "business_category_code", "business_sector_label", "business_category_label", "category_group_code", "category_group",
    "category_group_label", "amenity_group", "amenity_group_label", "amenity", "amenity_label", "enum_group_code",
    "enum_code", "enum_label",
}
issues = {}
for spec in TABLE_SPECS:
    if not table_exists(spec["fq"]):
        issues[spec["fq"]] = ["MISSING"]
        continue
    parts = list(spark.sql(f"DESCRIBE DETAIL {spec['fq']}").first()["partitionColumns"] or [])
    got = schema_diff(spec, spark.table(spec["fq"]).schema.fields, parts)
    if got:
        issues[spec["fq"]] = got


def _col(item):
    item = item.replace("thiếu ", "").replace("thừa ", "")
    return item.split(":")[0].strip()


d13 = {fq: [i for i in v if _col(i) in D13_COLS] for fq, v in issues.items()}
d13 = {fq: v for fq, v in d13.items() if v}

# D-20: với mỗi cột lệch nullability (có nullable, spec NOT NULL) đếm dòng NULL, để quyết SET NOT NULL được hay không.
null_counts = {}
for fq, items in issues.items():
    for item in items:
        if ": có (" in item and "True), cần (" in item and "False)" in item:
            col = _col(item)
            n = spark.table(fq).where(f"`{col}` IS NULL").count()
            null_counts.setdefault(fq, {})[col] = n
# Cột thừa/thiếu: tên cột theo bảng (để sửa spec).
extra = {fq: [_col(i) for i in v if i.startswith("thừa ")] for fq, v in issues.items()}
missing = {fq: [_col(i) for i in v if i.startswith("thiếu ")] for fq, v in issues.items()}
print(json.dumps({"schema_issues_full": issues, "d13_related": d13, "d13_related_n": sum(len(v) for v in d13.values()),
                  "null_counts": null_counts, "extra": {k: v for k, v in extra.items() if v},
                  "missing": {k: v for k, v in missing.items() if v}},
                 ensure_ascii=False, indent=1))
