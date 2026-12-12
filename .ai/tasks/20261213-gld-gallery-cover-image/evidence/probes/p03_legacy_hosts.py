# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc. In tên host và số đếm, không in URL.
# Mục đích: sau khi sửa, khoảng 52500 POI dùng cover legacy. p01 thấy ảnh legacy google nằm ở 4 host, ảnh node chỉ 1 host:
# cần biết host nào, bao nhiêu POI, để thử mở ảnh trước khi tin là API hiện được ảnh.
# Lưu JSON vào evidence/results/r01b_legacy_hosts.json.
import json
G = "lh_vv_gold.dbo.gld_srv_poi_media_gallery"
V = int(spark.sql(f"DESCRIBE HISTORY {G} LIMIT 1").first()["version"])
rows = [r.asDict() for r in spark.sql(f"""
SELECT CASE WHEN load_origin = 'LEGACY_INIT' THEN 'LEGACY_INIT' ELSE 'NODE' END AS owner, source_name,
       coalesce(parse_url(trim(blob_url), 'HOST'), '(key, không phải URL)') AS host,
       count(*) AS img_n, count(DISTINCT CASE WHEN is_cover THEN poi_id END) AS cover_poi_n,
       count_if(lower(blob_url) LIKE '%sig=%' OR lower(blob_url) LIKE '%signature=%') AS signed_n
FROM {G} VERSION AS OF {V}
WHERE deleted_at IS NULL AND coalesce(is_active, true) AND coalesce(trim(blob_url), '') <> ''
GROUP BY 1, 2, 3 ORDER BY 1, 2, 4 DESC LIMIT 50""").collect()]
print(json.dumps({"version": V, "hosts": rows}, ensure_ascii=False, indent=1))
