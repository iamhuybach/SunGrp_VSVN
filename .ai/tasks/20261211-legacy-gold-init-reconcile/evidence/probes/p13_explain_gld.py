    # Môi trường: Fabric DEV (sgr_visitvn_dev), một cell PySpark trong notebook kiểm tra riêng gắn lh_vv_gold. Chỉ đọc, chỉ tạo temp view.
    # Mục đích: giải thích ba số của p11 scope gld sau RUN 7.3: C (POI nhiều cover), L (nhãn loại 'other'), R (114 review đổi poi_id).
    # JSON chỉ có số đếm: chép vào evidence/results/r09b_explain_gld.json.
    # K0. View kiểm tra. Đặt SCOPE và PINS đúng theo summary đang xét.
    import json
    SCOPE = "gld"   # "gld_init" đã kiểm sau RUN 7.1; "gld" kiểm sau RUN 7.3
    PINS = {
        "gld_init": {"sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1},
        "gld": {"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1},
    }[SCOPE]
    PRD, DEV = "sgr_visitvn_prd_batch", "sgr_visitvn_dev"
    SOURCES = [DEV] if SCOPE == "gld_init" else [PRD, DEV]
    G = "lh_vv_gold.dbo"
    PFX = "gld_init_" if SCOPE == "gld_init" else "gld_"
    T = {k: f"{G}.{PFX}{v}" for k, v in {
        "map": "poi_legacy_id_map", "info": "srv_poi_info", "ml": "srv_poi_multi_lang",
        "review": "srv_poi_review", "media": "srv_poi_media_gallery", "amenity": "srv_poi_amenity"}.items()}
    MS = ("STRUCT<cover:STRUCT<media_id:STRING,blob_url:STRING>,"
          "gallery:ARRAY<STRUCT<media_id:STRING,blob_url:STRING>>>")

    def pinned(table, cols):
        return " UNION ALL ".join(
            f"SELECT {i} AS pr, {cols} FROM {ws}.lh_vv_gold.dbo.{table} VERSION AS OF {int(PINS[ws][table])}"
            for i, ws in enumerate(SOURCES, start=1))

    spark.sql(pinned("poi_master", "poi_id AS legacy_poi_id, lang, ingestion_source, source_id, created_at, is_active, is_recommended, business_category")
              ).createOrReplaceTempView("chk_pm")
    spark.sql(pinned("poi_enrichment_display", "poi_id AS legacy_poi_id")).createOrReplaceTempView("chk_disp")

    # Mỗi dòng cũ: USED (được dùng), LOST_SOURCE (thua nguồn ưu tiên), LOST_VI (thua vi_key).
    spark.sql(f"""
    WITH ids AS (SELECT DISTINCT source_id, legacy_ingestion_source, source_name, poi_id
                 FROM {T['map']} WHERE poi_id_status = 'OK'),
    m AS (SELECT p.*, i.source_name, i.poi_id FROM chk_pm p
          JOIN ids i ON p.source_id = i.source_id AND p.ingestion_source = i.legacy_ingestion_source),
    hl AS (SELECT DISTINCT legacy_poi_id AS h_legacy FROM chk_pm WHERE pr = 1),
    hn AS (SELECT DISTINCT poi_id AS h_new FROM m WHERE pr = 1),
    w AS (SELECT m.*, (m.pr = 1 OR (hl.h_legacy IS NULL AND hn.h_new IS NULL)) AS win
          FROM m LEFT JOIN hl ON m.legacy_poi_id = hl.h_legacy LEFT JOIN hn ON m.poi_id = hn.h_new),
    r AS (SELECT w.*, row_number() OVER (PARTITION BY poi_id, win, lang
                                         ORDER BY created_at DESC NULLS LAST, legacy_poi_id DESC) AS rn FROM w)
    SELECT pr, legacy_poi_id, poi_id, source_name, lang, is_active, is_recommended, business_category,
           CASE WHEN NOT win THEN 'LOST_SOURCE' WHEN lang = 'vi' AND rn > 1 THEN 'LOST_VI' ELSE 'USED' END AS row_status
    FROM r
    """).createOrReplaceTempView("chk_row")

    def one(sql):
        return {k: (int(v) if v is not None else None) for k, v in spark.sql(sql).first().asDict().items()}

    def many(sql):
        return [r.asDict() for r in spark.sql(sql).collect()]

    out = {"scope": SCOPE, "cover": {}}

    # C. POI có nhiều cover sống, trước (v22) và sau (v23) RUN 7.2. API chọn display_order nhỏ nhất (NULL cuối), rồi media_id.
    for tag, v in (("before_72_v22", 22), ("after_72_v23", 23)):
        spark.sql(f"""
        SELECT poi_id, media_id, blob_url, load_origin, is_cover, display_order,
               row_number() OVER (PARTITION BY poi_id ORDER BY display_order ASC NULLS LAST, media_id) AS rn
        FROM {T['media']} VERSION AS OF {v}
        WHERE deleted_at IS NULL AND is_cover AND coalesce(is_active, true)
        """).createOrReplaceTempView(f"chk_cov_{v}")
        out["cover"][tag] = one(f"""
        SELECT count(*) AS poi_with_cover_n, count_if(n > 1) AS multi_n,
               count_if(n > 1 AND legacy_n = 1 AND node_n = 1) AS legacy1_node1_n,
               count_if(node_n > 1) AS node_multi_n, count_if(legacy_n > 1) AS legacy_multi_n,
               count_if(n > 1 AND blob_n = 1) AS multi_same_blob_n, count_if(n > 1 AND null_blob_n > 0) AS multi_null_blob_n,
               count_if(n > 1 AND pick_legacy = 1) AS multi_api_picks_legacy_n,
               count_if(n > 1 AND pick_null_blob = 1) AS multi_api_picks_null_blob_n,
               count_if(n > 1 AND order_n = 1) AS multi_order_tie_n, max(n) AS max_cover_per_poi
        FROM (SELECT poi_id, count(*) AS n, count_if(load_origin = 'LEGACY_INIT') AS legacy_n,
                     count_if(load_origin IS NULL) AS node_n, count(DISTINCT blob_url) AS blob_n,
                     count_if(blob_url IS NULL) AS null_blob_n, count(DISTINCT coalesce(display_order, -1)) AS order_n,
                     max(CASE WHEN rn = 1 AND load_origin = 'LEGACY_INIT' THEN 1 ELSE 0 END) AS pick_legacy,
                     max(CASE WHEN rn = 1 AND blob_url IS NULL THEN 1 ELSE 0 END) AS pick_null_blob
              FROM chk_cov_{v} GROUP BY poi_id)""")
    out["cover"]["api_pick_changed_by_72"] = one("""
    SELECT count_if(a.media_id IS NULL) AS new_pick_n, count_if(b.media_id IS NULL) AS lost_pick_n,
           count_if(a.media_id <> b.media_id) AS changed_pick_n
    FROM (SELECT * FROM chk_cov_22 WHERE rn = 1) a FULL JOIN (SELECT * FROM chk_cov_23 WHERE rn = 1) b ON a.poi_id = b.poi_id""")
    out["cover"]["multi_by_info_owner"] = many(f"""
    SELECT coalesce(i.load_origin, 'NODE') AS info_owner, count(*) AS poi_n
    FROM (SELECT poi_id FROM chk_cov_23 GROUP BY poi_id HAVING count(*) > 1) c
    JOIN {T['info']} i ON i.poi_id = c.poi_id AND i.deleted_at IS NULL GROUP BY 1 ORDER BY 1""")

    # L. Dòng multi_lang có mã 'other' và có nhãn loại cũ, theo chủ sở hữu dòng. Kỳ vọng tổng gần 5299 (category_from_legacy_n).
    out["label_other_candidates"] = many(f"""
    WITH o AS (SELECT DISTINCT r.poi_id, r.lang FROM chk_row r WHERE r.row_status = 'USED' AND trim(r.business_category) <> ''),
    d AS (SELECT DISTINCT r.poi_id, r.lang FROM chk_row r JOIN chk_disp x ON x.pr = r.pr AND x.legacy_poi_id = r.legacy_poi_id
          WHERE r.row_status = 'USED')
    SELECT coalesce(m.load_origin, 'NODE') AS ml_owner, coalesce(i.load_origin, 'NODE') AS info_owner, count(*) AS n
    FROM {T['ml']} m JOIN {T['info']} i ON i.poi_id = m.poi_id AND i.deleted_at IS NULL
    JOIN o ON o.poi_id = m.poi_id AND o.lang = m.lang JOIN d ON d.poi_id = m.poi_id AND d.lang = m.lang
    WHERE m.deleted_at IS NULL AND i.business_category = 'other' GROUP BY 1, 2 ORDER BY 1, 2""")

    # R. 114 review đổi poi_id ở RUN 7.2.
    spark.sql(f"""
    SELECT o.review_id, o.poi_id AS old_poi, n.poi_id AS new_poi, n.source_name, n.load_origin
    FROM {T['review']} VERSION AS OF 20 o JOIN {T['review']} VERSION AS OF 21 n ON n.review_id = o.review_id
    WHERE NOT (o.poi_id <=> n.poi_id)""").createOrReplaceTempView("chk_rev")
    out["review_moved"] = one(f"""
    SELECT count(*) AS review_n, count(DISTINCT old_poi) AS old_poi_n, count(DISTINCT new_poi) AS new_poi_n,
           count_if(r.load_origin = 'LEGACY_INIT') AS legacy_row_n,
           count_if(n4.poi_id IS NULL) AS new_poi_not_live_n, count_if(n3.poi_id IS NULL) AS new_poi_inserted_by_72_n,
           count_if(o4.poi_id IS NOT NULL) AS old_poi_still_live_n, count_if(u.poi_id IS NOT NULL) AS old_poi_still_in_source_n,
           count_if(v.poi_id IS NOT NULL) AS new_poi_in_source_n
    FROM chk_rev r
    LEFT JOIN (SELECT poi_id FROM {T['info']} VERSION AS OF 4 WHERE deleted_at IS NULL) n4 ON n4.poi_id = r.new_poi
    LEFT JOIN (SELECT poi_id FROM {T['info']} VERSION AS OF 3 WHERE deleted_at IS NULL) n3 ON n3.poi_id = r.new_poi
    LEFT JOIN (SELECT poi_id FROM {T['info']} VERSION AS OF 4 WHERE deleted_at IS NULL) o4 ON o4.poi_id = r.old_poi
    LEFT JOIN (SELECT DISTINCT poi_id FROM chk_row WHERE row_status = 'USED') u ON u.poi_id = r.old_poi
    LEFT JOIN (SELECT DISTINCT poi_id FROM chk_row WHERE row_status = 'USED') v ON v.poi_id = r.new_poi""")

    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
