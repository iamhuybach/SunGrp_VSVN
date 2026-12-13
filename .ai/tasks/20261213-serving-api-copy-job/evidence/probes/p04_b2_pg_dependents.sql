-- Probe P04 + B-2 + b1b C: baseline, đối tượng phụ thuộc và lần ghi cuối trên apps.srv_poi_amenity, apps.srv_poi_info,
--   apps.srv_poi_multi_lang. Môi trường: PostgreSQL DEV (DB serving). Một câu SELECT duy nhất, chỉ đọc, không lệnh psql.
-- Tập cha của P04 trong runtime-runbook.md của 20261211-d13-label-code-contract (đếm, view/rule, index, constraint, trigger)
--   và thêm cột, grant, owner, default privilege, RLS/policy, publication, function nhắc tên bảng, sequence, statistics,
--   comment, DDL tạo lại của đối tượng phụ thuộc, lần ghi cuối, business_category là nhãn hay mã.
-- Chạy trên DBeaver: mở SQL editor của kết nối PostgreSQL DEV, dán cả file, đặt con trỏ trong câu lệnh, Ctrl+Enter.
--   Kết quả: một lưới 3 cột (sec, obj, info), khoảng 40-60 dòng. Bấm "Fetch all rows" nếu DBeaver chỉ tải một phần.
--   Gửi lại: chọn toàn bộ lưới (Ctrl+A), Ctrl+Shift+C (Advanced copy, có header), dán vào chat.
-- Trước khi gửi: tên role là tên người thật thay bằng <user>; không có host/connection string trong kết quả.
-- Không đọc dữ liệu dòng, chỉ đếm và metadata.
WITH tbl AS (
    SELECT c.oid, c.relname::text AS relname
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'apps' AND c.relname IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
),
all_rows AS (
    SELECT '00_server'::text AS sec, 'pg'::text AS obj, concat(version(), ' | now=', now()) AS info
    UNION ALL
    SELECT '01_count', 'srv_poi_info', concat('n=', count(*), ' live=', count(*) FILTER (WHERE deleted_at IS NULL),
           ' max_upd=', max(updated_at), ' max_ing=', max(ingestion_ts)) FROM apps.srv_poi_info
    UNION ALL
    SELECT '01_count', 'srv_poi_multi_lang', concat('n=', count(*), ' live=', count(*) FILTER (WHERE deleted_at IS NULL),
           ' max_upd=', max(updated_at), ' max_ing=', max(ingestion_ts)) FROM apps.srv_poi_multi_lang
    UNION ALL
    SELECT '01_count', 'srv_poi_amenity', concat('n=', count(*), ' live=', count(*) FILTER (WHERE deleted_at IS NULL),
           ' max_upd=', max(updated_at), ' max_ing=', max(ingestion_ts)) FROM apps.srv_poi_amenity
    UNION ALL
    SELECT '02_column', table_name::text, concat(lpad(ordinal_position::text, 2, '0'), ' ', column_name, ' ', data_type,
           CASE WHEN is_nullable = 'NO' THEN ' NOT NULL' ELSE '' END,
           CASE WHEN column_default IS NOT NULL THEN ' DEFAULT ' || column_default ELSE '' END)
    FROM information_schema.columns
    WHERE table_schema = 'apps' AND table_name IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '03_migrate_state', 'apps', concat(
           'amenity_has_col_amenity=', (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'apps' AND table_name = 'srv_poi_amenity' AND column_name = 'amenity'),
           ' bak_amenity=', coalesce(to_regclass('apps.srv_poi_amenity_bak_20261211')::text, 'none'),
           ' bak_info=', coalesce(to_regclass('apps.srv_poi_info_bak_20261211')::text, 'none'),
           ' bak_multi_lang=', coalesce(to_regclass('apps.srv_poi_multi_lang_bak_20261211')::text, 'none'),
           ' info_has_business_category_code=', (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'apps' AND table_name = 'srv_poi_info' AND column_name = 'business_category_code'),
           ' multi_lang_label_cols=', (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'apps' AND table_name = 'srv_poi_multi_lang' AND column_name IN ('business_sector_label', 'business_category_label')))
    UNION ALL
    SELECT DISTINCT '04_view_dep', concat(dn.nspname, '.', dc.relname, ' ON ', sc.relname),
           concat('kind=', dc.relkind, CASE WHEN dc.relkind IN ('v', 'm') THEN ' def=' || pg_get_viewdef(dc.oid, true) ELSE '' END)
    FROM pg_depend d
    JOIN pg_rewrite r ON d.objid = r.oid
    JOIN pg_class dc ON r.ev_class = dc.oid
    JOIN pg_namespace dn ON dn.oid = dc.relnamespace
    JOIN tbl sc ON d.refobjid = sc.oid
    WHERE dc.oid <> sc.oid
    UNION ALL
    SELECT DISTINCT '04b_view_col_dep', concat(dc.relname, ' ON ', sc.relname), a.attname::text
    FROM pg_depend d
    JOIN pg_rewrite r ON d.objid = r.oid
    JOIN pg_class dc ON r.ev_class = dc.oid
    JOIN tbl sc ON d.refobjid = sc.oid
    JOIN pg_attribute a ON a.attrelid = sc.oid AND a.attnum = d.refobjsubid
    WHERE dc.oid <> sc.oid
    UNION ALL
    SELECT '05_index', tablename::text, concat(indexname, ': ', indexdef)
    FROM pg_indexes WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '06_constraint', conrelid::regclass::text,
           concat(conname, ' type=', contype, CASE WHEN confrelid <> 0 THEN ' ref=' || confrelid::regclass::text ELSE '' END,
                  ' def=', pg_get_constraintdef(oid))
    FROM pg_constraint
    WHERE conrelid IN (SELECT oid FROM tbl) OR confrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '07_trigger', tgrelid::regclass::text, pg_get_triggerdef(oid)
    FROM pg_trigger WHERE NOT tgisinternal AND tgrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '08_owner_rls', c.relname::text,
           concat('owner=', pg_get_userbyid(c.relowner), ' rls=', c.relrowsecurity, ' force_rls=', c.relforcerowsecurity,
                  ' replident=', c.relreplident, ' kind=', c.relkind, ' reloptions=', coalesce(array_to_string(c.reloptions, ','), ''),
                  ' acl_null=', c.relacl IS NULL)
    FROM pg_class c JOIN tbl ON tbl.oid = c.oid
    UNION ALL
    SELECT '09_grant', c.relname::text,
           concat(CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type,
                  CASE WHEN a.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END, ' (grantor=', pg_get_userbyid(a.grantor), ')')
    FROM pg_class c JOIN tbl ON tbl.oid = c.oid CROSS JOIN LATERAL aclexplode(c.relacl) a
    UNION ALL
    SELECT '09b_column_grant', concat(tbl.relname, '.', att.attname),
           concat(CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type)
    FROM pg_attribute att JOIN tbl ON tbl.oid = att.attrelid CROSS JOIN LATERAL aclexplode(att.attacl) a
    WHERE att.attacl IS NOT NULL
    UNION ALL
    SELECT '10_default_acl', coalesce(n.nspname::text, '<all schemas>'),
           concat('for_role=', pg_get_userbyid(d.defaclrole), ' objtype=', d.defaclobjtype, ' grantee=',
                  CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type)
    FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace CROSS JOIN LATERAL aclexplode(d.defaclacl) a
    WHERE n.nspname = 'apps' OR d.defaclnamespace = 0
    UNION ALL
    SELECT '11_policy', tablename::text,
           concat(policyname, ' cmd=', cmd, ' roles=', array_to_string(roles, ','), ' qual=', coalesce(qual, ''), ' check=', coalesce(with_check, ''))
    FROM pg_policies WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '12_publication', pubname::text, concat(schemaname, '.', tablename)
    FROM pg_publication_tables WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '12_publication_all_tables', pubname::text, 'puballtables=true' FROM pg_publication WHERE puballtables
    UNION ALL
    SELECT '13_function', concat(n.nspname, '.', p.proname),
           concat('kind=', p.prokind, ' amenity=', p.prosrc ILIKE '%srv_poi_amenity%', ' info=', p.prosrc ILIKE '%srv_poi_info%',
                  ' multi_lang=', p.prosrc ILIKE '%srv_poi_multi_lang%')
    FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
      AND (p.prosrc ILIKE '%srv_poi_amenity%' OR p.prosrc ILIKE '%srv_poi_info%' OR p.prosrc ILIKE '%srv_poi_multi_lang%')
    UNION ALL
    SELECT '14_owned_sequence', s.relname::text, concat('ON ', t.relname)
    FROM pg_depend d JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S' JOIN tbl t ON t.oid = d.refobjid
    UNION ALL
    SELECT '14_ext_statistics', stxname::text, stxrelid::regclass::text
    FROM pg_statistic_ext WHERE stxrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '14_comment', t.relname, concat('col#', d.objsubid, ': ', d.description)
    FROM pg_description d JOIN tbl t ON t.oid = d.objoid WHERE d.classoid = 'pg_class'::regclass
    UNION ALL
    SELECT '15_apps_relation', c.relname::text, concat('kind=', c.relkind)
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'apps' AND c.relkind IN ('r', 'v', 'm', 'p', 'f')
    UNION ALL
    SELECT '16_info_business_category', 'srv_poi_info',
           concat('n_distinct=', count(DISTINCT business_category),
                  ' looks_like_code=', count(*) FILTER (WHERE business_category ~ '^[a-z0-9_]+$'),
                  ' not_null=', count(business_category))
    FROM apps.srv_poi_info
)
SELECT sec, obj, string_agg(info, ' || ' ORDER BY info) AS info
FROM all_rows
GROUP BY sec, obj
ORDER BY sec, obj;
