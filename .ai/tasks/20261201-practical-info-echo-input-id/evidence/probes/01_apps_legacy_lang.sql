-- Target: PostgreSQL schema apps, database serving DEV (read-only).
-- Prerequisite: role can SELECT information_schema.columns, apps.srv_poi_legacy_id_map, apps.srv_poi_info, apps.srv_poi_multi_lang.
-- Output: aggregates only. No ids, no text content. At most 50 groups per statement.
-- Resolves: P1 column presence; P2 blank lang; P3 exact vs normalized multi_lang match (architecture.md G3).

BEGIN READ ONLY;
-- P1: cột thật
SELECT ordinal_position, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'apps' AND table_name = 'srv_poi_legacy_id_map'
ORDER BY ordinal_position;

-- P2: null, trống và dạng giá trị
SELECT poi_id_status, lang,
       (lang IS NULL OR btrim(lang) = '') AS blank_lang,
       (lang IS NOT NULL AND lang <> lower(btrim(lang))) AS non_canonical,
       count(*) AS n
FROM apps.srv_poi_legacy_id_map
GROUP BY 1, 2, 3, 4 ORDER BY n DESC LIMIT 50;

-- P3: lang của map có dòng multi_lang khớp đúng chữ hay không
SELECT m.lang, count(*) AS ok_rows, count(i.poi_id) AS live_poi,
       count(ml.poi_id) AS exact_lang_row,
       count(*) FILTER (WHERE i.poi_id IS NOT NULL AND ml.poi_id IS NULL AND EXISTS (
         SELECT 1 FROM apps.srv_poi_multi_lang x
         WHERE x.poi_id = m.poi_id AND x.deleted_at IS NULL
           AND lower(btrim(x.lang)) = lower(btrim(m.lang)))) AS only_normalized_match
FROM apps.srv_poi_legacy_id_map m
LEFT JOIN apps.srv_poi_info i ON i.poi_id = m.poi_id AND i.deleted_at IS NULL
LEFT JOIN apps.srv_poi_multi_lang ml
  ON ml.poi_id = i.poi_id AND ml.lang = m.lang AND ml.deleted_at IS NULL
WHERE m.poi_id_status = 'OK' AND m.poi_id IS NOT NULL
GROUP BY m.lang ORDER BY ok_rows DESC LIMIT 50;
ROLLBACK;
