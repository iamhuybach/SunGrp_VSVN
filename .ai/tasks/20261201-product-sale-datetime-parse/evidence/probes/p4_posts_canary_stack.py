# Session mới sau apply. Không chạy pnepochpy. Không đặt timeParserPolicy.
# Chỉ đọc slv_pn_product_posts. Không VACUUM, không ghi.

fq = "lh_vv_silver.dbo.slv_pn_product_posts"
print("policy=" + spark.conf.get("spark.sql.legacy.timeParserPolicy"))
detail = spark.sql(f"DESCRIBE DETAIL {fq}").first().asDict()
head = spark.sql(f"DESCRIBE HISTORY {fq} LIMIT 1").first()
print("version", int(head["version"]), "operation", head["operation"], "userMetadata", head["userMetadata"])
print("numFiles", detail["numFiles"], "location", detail["location"])

print("--- delta properties")
for row in spark.sql(f"SHOW TBLPROPERTIES {fq}").collect():
    key = row[0]
    if str(key).startswith("delta."):
        print(key, row[1])

print("--- _delta_log children")
log = detail["location"].rstrip("/") + "/_delta_log"
for item in mssparkutils.fs.ls(log):
    kind = "dir" if item.isDir else "file"
    print(kind, item.name)

print("--- count star")
try:
    print(spark.sql(f"SELECT COUNT(*) AS n FROM (SELECT * FROM {fq} LIMIT 1)").collect())
    print("COUNT_OK")
except Exception as exc:
    print("COUNT_FAIL")
    print(repr(exc))
    java = getattr(exc, "java_exception", None)
    if java is not None:
        java.printStackTrace()
