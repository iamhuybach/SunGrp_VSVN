# Môi trường: Fabric DEV, một cell PySpark. Chỉ đọc. Chạy sau khi ENR_15M (p_force_run=true) SUCCESS.
# Mục đích: R1-R7 (runtime-runbook.md "Kiểm tra kết quả"), cộng trạng thái lần chạy ENR vừa xong.
# Kết quả: copy toàn bộ output vào evidence/results/r02_enr_checks.txt. Chỉ số đếm, mã ngành/place type; không dữ liệu cá nhân.
import json

print("===== Lần chạy gần nhất của các node ENR_15M =====")
for r in spark.sql(
    "SELECT trg_tbl, exec_id, status, CAST(started_at AS STRING) s, CAST(ended_at AS STRING) e "
    "FROM (SELECT *, row_number() OVER (PARTITION BY trg_tbl ORDER BY started_at DESC) rn "
    "FROM lh_vv_ctrl.dbo.ctrl_log_table_run WHERE trg_tbl IN "
    "('slv_ref_dictionary_amenities', 'slv_poi_entity_non_enrich', 'slv_poi_amenity', 'gld_enr_poi_info')) "
    "WHERE rn = 1 ORDER BY trg_tbl").collect():
    print(json.dumps(r.asDict(), ensure_ascii=False))

CHECKS = [
    ('R1. Google place type: backup so với entity mới (dòng live)',
     """WITH o AS (SELECT poi_id, language_code, business_category FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich_bak_20261210
           WHERE deleted_at IS NULL AND source_name <> 'partner'),
     n AS (SELECT poi_id, language_code, business_sector, business_category_code FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
           WHERE deleted_at IS NULL AND source_name <> 'partner')
SELECT CASE WHEN o.business_category = 'other' THEN 'old_other' ELSE 'old_real' END AS old_side,
       CASE WHEN n.business_category_code <=> n.business_sector THEN 'fallback' ELSE 'match' END AS new_side,
       count(*) AS n
FROM o JOIN n USING (poi_id, language_code)
GROUP BY 1, 2 ORDER BY 1, 2"""),
    ('R2a. Partner place type: qg_json của node entity lần ENR gần nhất',
     """
SELECT exec_id, trg_tbl, qg_json FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'slv_poi_entity_non_enrich' ORDER BY started_at DESC LIMIT 1"""),
    ('R2b. Partner: top 50 (business_sector, primary_type) rơi fallback',
     """SELECT business_sector, primary_type, count(*) n FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
WHERE deleted_at IS NULL AND source_name = 'partner' AND business_category_code <=> business_sector
GROUP BY 1, 2 ORDER BY n DESC LIMIT 50"""),
    ("R3. POI mất toàn bộ amenity so với backup, theo nguyên nhân ('unexplained' kỳ vọng 0)",
     """
WITH lost AS (
  SELECT DISTINCT poi_id FROM lh_vv_silver.dbo.slv_poi_amenity_bak_20261210 WHERE deleted_at IS NULL
  EXCEPT SELECT DISTINCT poi_id FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL),
     e AS (SELECT poi_id, max(source_name) src, max(business_sector) sector,
                  max(CAST(business_category_code <=> business_sector AS INT)) fb
           FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL GROUP BY poi_id)
SELECT coalesce(e.src, 'no_entity') src,
       CASE WHEN e.sector = 'other' OR e.fb = 1 THEN 'sector_other_or_fallback(D-92/D-87)'
            WHEN e.src = 'partner' THEN 'partner_free_labels(D-32)'
            WHEN e.src IS NOT NULL THEN 'google_unmapped_keys(D-87)'
            ELSE 'unexplained' END AS reason,
       count(*) n
FROM lost l LEFT JOIN e USING (poi_id) GROUP BY 1, 2 ORDER BY n DESC"""),
    ('R4. Số dòng (poi_id, enum_group_code, enum_code) khác số lang từ điển (kỳ vọng 0)',
     """
WITH d AS (SELECT business_sector_code, enum_group_code, enum_code, count(DISTINCT lang) lang_n
           FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL AND NOT is_category
           GROUP BY 1, 2, 3),
     a AS (SELECT poi_id, business_sector, enum_group_code, enum_code, count(*) n
           FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL GROUP BY 1, 2, 3, 4)
SELECT count(*) AS mismatch_n FROM a LEFT JOIN d
  ON d.business_sector_code = a.business_sector AND d.enum_group_code = a.enum_group_code AND d.enum_code = a.enum_code
WHERE d.lang_n IS NULL OR d.lang_n <> a.n"""),
    ('R5. Dòng amenity là mã danh mục is_category (kỳ vọng 0)',
     """
SELECT count(*) AS category_rows FROM lh_vv_silver.dbo.slv_poi_amenity a
WHERE a.deleted_at IS NULL AND EXISTS (
  SELECT 1 FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities d
  WHERE d.deleted_at IS NULL AND d.is_category AND d.enum_group_code = a.enum_group_code AND d.enum_code = a.enum_code)"""),
    ('R6. Ngành amenity khác ngành entity (kỳ vọng 0)',
     """
SELECT count(*) AS mismatch_n FROM (SELECT DISTINCT poi_id, business_sector FROM lh_vv_silver.dbo.slv_poi_amenity
                                    WHERE deleted_at IS NULL) a
JOIN (SELECT DISTINCT poi_id, business_sector FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL) e
  USING (poi_id)
WHERE NOT (a.business_sector <=> e.business_sector)"""),
    ('R7. ENR = entity (enr_n = entity_n, code_mismatch_n = 0)',
     """
SELECT (SELECT count(*) FROM lh_vv_gold.enr.gld_enr_poi_info WHERE deleted_at IS NULL) AS enr_n,
       (SELECT count(*) FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL) AS entity_n,
       (SELECT count(*) FROM lh_vv_gold.enr.gld_enr_poi_info r
          JOIN lh_vv_silver.dbo.slv_poi_entity_non_enrich e USING (poi_id, language_code)
         WHERE r.deleted_at IS NULL AND e.deleted_at IS NULL
           AND NOT (r.business_category_code <=> e.business_category_code)) AS code_mismatch_n"""),
]

for label, sql in CHECKS:
    print(f"\n===== {label} =====")
    for r in spark.sql(sql).collect():
        print(json.dumps(r.asDict(), ensure_ascii=False, default=str))
