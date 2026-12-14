WITH tbl AS (
    SELECT c.oid, CAST(c.relname AS text) AS relname
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'apps' AND c.relname IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
),
all_rows AS (
    SELECT CAST('00_server' AS text) AS sec, CAST('pg' AS text) AS obj, concat(version(), ' | now=', now()) AS info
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
    SELECT '02_column', CAST(table_name AS text), concat(lpad(CAST(ordinal_position AS text), 2, '0'), ' ', column_name, ' ', data_type,
           CASE WHEN is_nullable = 'NO' THEN ' NOT NULL' ELSE '' END,
           CASE WHEN column_default IS NOT NULL THEN ' DEFAULT ' || column_default ELSE '' END)
    FROM information_schema.columns
    WHERE table_schema = 'apps' AND table_name IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '03_migrate_state', 'apps', concat(
           'amenity_has_col_amenity=', (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'apps' AND table_name = 'srv_poi_amenity' AND column_name = 'amenity'),
           ' bak_amenity=', coalesce(CAST(to_regclass('apps.srv_poi_amenity_bak_20261211') AS text), 'none'),
           ' bak_info=', coalesce(CAST(to_regclass('apps.srv_poi_info_bak_20261211') AS text), 'none'),
           ' bak_multi_lang=', coalesce(CAST(to_regclass('apps.srv_poi_multi_lang_bak_20261211') AS text), 'none'),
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
    SELECT DISTINCT '04b_view_col_dep', concat(dc.relname, ' ON ', sc.relname), CAST(a.attname AS text)
    FROM pg_depend d
    JOIN pg_rewrite r ON d.objid = r.oid
    JOIN pg_class dc ON r.ev_class = dc.oid
    JOIN tbl sc ON d.refobjid = sc.oid
    JOIN pg_attribute a ON a.attrelid = sc.oid AND a.attnum = d.refobjsubid
    WHERE dc.oid <> sc.oid
    UNION ALL
    SELECT '05_index', CAST(tablename AS text), concat(indexname, ': ', indexdef)
    FROM pg_indexes WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '06_constraint', CAST(CAST(conrelid AS regclass) AS text),
           concat(conname, ' type=', contype, CASE WHEN confrelid <> 0 THEN ' ref=' || CAST(CAST(confrelid AS regclass) AS text) ELSE '' END,
                  ' def=', pg_get_constraintdef(oid))
    FROM pg_constraint
    WHERE conrelid IN (SELECT oid FROM tbl) OR confrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '07_trigger', CAST(CAST(tgrelid AS regclass) AS text), pg_get_triggerdef(oid)
    FROM pg_trigger WHERE NOT tgisinternal AND tgrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '08_owner_rls', CAST(c.relname AS text),
           concat('owner=', pg_get_userbyid(c.relowner), ' rls=', c.relrowsecurity, ' force_rls=', c.relforcerowsecurity,
                  ' replident=', c.relreplident, ' kind=', c.relkind, ' reloptions=', coalesce(array_to_string(c.reloptions, ','), ''),
                  ' acl_null=', c.relacl IS NULL)
    FROM pg_class c JOIN tbl ON tbl.oid = c.oid
    UNION ALL
    SELECT '09_grant', CAST(c.relname AS text),
           concat(CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type,
                  CASE WHEN a.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END, ' (grantor=', pg_get_userbyid(a.grantor), ')')
    FROM pg_class c JOIN tbl ON tbl.oid = c.oid CROSS JOIN LATERAL aclexplode(c.relacl) a
    UNION ALL
    SELECT '09b_column_grant', concat(tbl.relname, '.', att.attname),
           concat(CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type)
    FROM pg_attribute att JOIN tbl ON tbl.oid = att.attrelid CROSS JOIN LATERAL aclexplode(att.attacl) a
    WHERE att.attacl IS NOT NULL
    UNION ALL
    SELECT '10_default_acl', coalesce(CAST(n.nspname AS text), '<all schemas>'),
           concat('for_role=', pg_get_userbyid(d.defaclrole), ' objtype=', d.defaclobjtype, ' grantee=',
                  CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, ' ', a.privilege_type)
    FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace CROSS JOIN LATERAL aclexplode(d.defaclacl) a
    WHERE n.nspname = 'apps' OR d.defaclnamespace = 0
    UNION ALL
    SELECT '11_policy', CAST(tablename AS text),
           concat(policyname, ' cmd=', cmd, ' roles=', array_to_string(roles, ','), ' qual=', coalesce(qual, ''), ' check=', coalesce(with_check, ''))
    FROM pg_policies WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '12_publication', CAST(pubname AS text), concat(schemaname, '.', tablename)
    FROM pg_publication_tables WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity', 'srv_poi_info', 'srv_poi_multi_lang')
    UNION ALL
    SELECT '12_publication_all_tables', CAST(pubname AS text), 'puballtables=true' FROM pg_publication WHERE puballtables
    UNION ALL
    SELECT '13_function', concat(n.nspname, '.', p.proname),
           concat('kind=', p.prokind, ' amenity=', p.prosrc ILIKE '%srv_poi_amenity%', ' info=', p.prosrc ILIKE '%srv_poi_info%',
                  ' multi_lang=', p.prosrc ILIKE '%srv_poi_multi_lang%')
    FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
      AND (p.prosrc ILIKE '%srv_poi_amenity%' OR p.prosrc ILIKE '%srv_poi_info%' OR p.prosrc ILIKE '%srv_poi_multi_lang%')
    UNION ALL
    SELECT '14_owned_sequence', CAST(s.relname AS text), concat('ON ', t.relname)
    FROM pg_depend d JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S' JOIN tbl t ON t.oid = d.refobjid
    UNION ALL
    SELECT '14_ext_statistics', CAST(stxname AS text), CAST(CAST(stxrelid AS regclass) AS text)
    FROM pg_statistic_ext WHERE stxrelid IN (SELECT oid FROM tbl)
    UNION ALL
    SELECT '14_comment', t.relname, concat('col#', d.objsubid, ': ', d.description)
    FROM pg_description d JOIN tbl t ON t.oid = d.objoid WHERE d.classoid = CAST('pg_class' AS regclass)
    UNION ALL
    SELECT '15_apps_relation', CAST(c.relname AS text), concat('kind=', c.relkind)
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
