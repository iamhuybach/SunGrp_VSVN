# Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark gắn lh_vv_gold. Chỉ đọc.
# 1) Hiện 3 ảnh cover mỗi host Azure Storage bằng displayHTML: trình duyệt tự tải ảnh, giống client của API. Không gửi URL cho Main.
# 2) In JSON số đếm giải thích hai điểm lệch của R-D13-3, R-D13-4: chép JSON gửi Main.
import html
import json
G, S = "lh_vv_gold.dbo", "lh_vv_silver.dbo"
pics = spark.sql(f"""SELECT host, url FROM (SELECT parse_url(trim(blob_url), 'HOST') AS host, trim(blob_url) AS url,
row_number() OVER (PARTITION BY parse_url(trim(blob_url), 'HOST') ORDER BY md5(media_id)) AS rn
FROM {G}.gld_srv_poi_media_gallery WHERE deleted_at IS NULL AND is_cover AND blob_url LIKE '%.blob.core.windows.net/%') x
WHERE rn <= 3 ORDER BY host, rn""").collect()
displayHTML("".join(f'<div style="margin:8px"><b>{html.escape(r["host"])}</b><br><img src="{html.escape(r["url"], quote=True)}" '  # noqa: F821
                    'height="120" alt="KHÔNG TẢI ĐƯỢC"></div>' for r in pics))


def many(sql):
    return [r.asDict() for r in spark.sql(sql).collect()]


out = {"blank_sector": many(f"""SELECT source_name, count(*) AS n, count_if(business_category_code = '') AS blank_category_n
FROM {S}.slv_poi_entity_non_enrich WHERE deleted_at IS NULL AND business_sector = '' GROUP BY 1"""),
       "null_label_rows": many(f"""SELECT m.lang, coalesce(i.load_origin, 'NODE') AS info_owner, e.poi_id IS NOT NULL AS has_entity, count(*) AS n
FROM {G}.gld_srv_poi_multi_lang m LEFT JOIN {G}.gld_srv_poi_info i ON i.poi_id = m.poi_id AND i.deleted_at IS NULL
LEFT JOIN {S}.slv_poi_entity_non_enrich e ON e.poi_id = m.poi_id
WHERE m.deleted_at IS NULL AND m.load_origin IS NULL AND m.business_sector_label IS NULL AND NOT (coalesce(e.business_sector, 'x') = '')
AND (e.poi_id IS NULL OR e.business_sector IS NOT NULL) GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")}
print(json.dumps(out, ensure_ascii=False, indent=1))
