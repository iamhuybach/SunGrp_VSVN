-- Patch portal: trigger BEFORE UPDATE gán updated_at = now() cho 6 bảng master (D-102, D-06).
-- Môi trường: PostgreSQL Web Portal, schema poi_mgmt. Không phải database serving.
-- Thứ tự môi trường mới: sql/portal/init/portal_master_ddl.pg.sql, file này, sql/portal/init/portal_master_seed.pg.sql.
-- Môi trường đã init (portal DEV): KHÔNG chạy lại file này; 3 trigger mới nằm trong sql/portal/patch_reconcile_amenity_business_category.pg.sql.
-- Một transaction. Không DROP, không GRANT, không tạo schema. Chạy lại sẽ raise ở preflight và không đổi gì.
-- Không có lệnh psql bắt đầu bằng \.
BEGIN;
SET LOCAL search_path TO poi_mgmt;

DO $$
BEGIN
    IF current_schema() IS NULL THEN
        RAISE EXCEPTION 'pm_updated_at: schema trong search_path không tồn tại';
    END IF;
    IF current_setting('server_version_num')::int < 140000 THEN
        RAISE EXCEPTION 'pm_updated_at: cần PostgreSQL >= 14 (EXECUTE FUNCTION)';
    END IF;
    IF to_regclass('amenity') IS NULL
       OR to_regclass('amenity_map_source') IS NULL
       OR to_regclass('policy') IS NULL
       OR to_regclass('business_sector') IS NULL
       OR to_regclass('business_category') IS NULL
       OR to_regclass('amenity_group') IS NULL THEN
        RAISE EXCEPTION 'pm_updated_at: chạy portal_master_ddl.pg.sql trước';
    END IF;
    IF to_regprocedure('pm_set_updated_at()') IS NOT NULL THEN
        RAISE EXCEPTION 'pm_updated_at: function pm_set_updated_at đã có, patch đã chạy';
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_trigger AS t
        WHERE NOT t.tgisinternal
          AND t.tgrelid IN (
              'amenity'::regclass, 'amenity_map_source'::regclass, 'policy'::regclass,
              'business_sector'::regclass, 'business_category'::regclass, 'amenity_group'::regclass
          )
    ) THEN
        RAISE EXCEPTION 'pm_updated_at: sáu bảng đã có trigger, dừng để không chồng trigger';
    END IF;
END $$;

CREATE FUNCTION pm_set_updated_at() RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END
$$;

CREATE TRIGGER amenity_set_updated_at
    BEFORE UPDATE ON amenity
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

CREATE TRIGGER amenity_map_source_set_updated_at
    BEFORE UPDATE ON amenity_map_source
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

CREATE TRIGGER policy_set_updated_at
    BEFORE UPDATE ON policy
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

CREATE TRIGGER business_sector_set_updated_at
    BEFORE UPDATE ON business_sector
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

CREATE TRIGGER business_category_set_updated_at
    BEFORE UPDATE ON business_category
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

CREATE TRIGGER amenity_group_set_updated_at
    BEFORE UPDATE ON amenity_group
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

-- Post-verify: đúng 6 trigger BEFORE UPDATE FOR EACH ROW gọi pm_set_updated_at.
DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n
    FROM pg_trigger AS t
    WHERE NOT t.tgisinternal
      AND t.tgfoid = 'pm_set_updated_at()'::regprocedure
      AND t.tgname IN (
          'amenity_set_updated_at', 'amenity_map_source_set_updated_at', 'policy_set_updated_at',
          'business_sector_set_updated_at', 'business_category_set_updated_at', 'amenity_group_set_updated_at'
      )
      AND t.tgrelid IN (
          'amenity'::regclass, 'amenity_map_source'::regclass, 'policy'::regclass,
          'business_sector'::regclass, 'business_category'::regclass, 'amenity_group'::regclass
      )
      AND (t.tgtype & 2) <> 0     -- BEFORE
      AND (t.tgtype & 1) <> 0     -- FOR EACH ROW
      AND (t.tgtype & 16) <> 0    -- UPDATE
      AND (t.tgtype & 4) = 0;     -- không INSERT
    IF n <> 6 THEN
        RAISE EXCEPTION 'pm_updated_at: cần 6 trigger BEFORE UPDATE, có %', n;
    END IF;
END $$;

COMMIT;
