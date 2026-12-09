-- Patch portal: trigger BEFORE UPDATE gán updated_at = now() (D-102).
-- Môi trường: PostgreSQL Web Portal, schema poi_mgmt. Không phải database serving.
-- Thứ tự môi trường mới: sql/portal/init/portal_master_ddl.pg.sql, file này, sql/portal/init/portal_master_seed.pg.sql.
-- Môi trường đã init (portal DEV): chạy file này. Không sửa file DDL init đã chạy.
-- Chạy lại được: CREATE OR REPLACE và DROP TRIGGER IF EXISTS, rồi tạo lại. Không DROP TABLE, không GRANT, không tạo schema.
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
       OR to_regclass('policy') IS NULL THEN
        RAISE EXCEPTION 'pm_updated_at: chạy portal_master_ddl.pg.sql trước';
    END IF;
END $$;

CREATE OR REPLACE FUNCTION pm_set_updated_at() RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
    NEW.updated_at := now();
    NEW.created_at := OLD.created_at;
    RETURN NEW;
END
$$;

DROP TRIGGER IF EXISTS amenity_set_updated_at ON amenity;
CREATE TRIGGER amenity_set_updated_at
    BEFORE UPDATE ON amenity
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

DROP TRIGGER IF EXISTS amenity_map_source_set_updated_at ON amenity_map_source;
CREATE TRIGGER amenity_map_source_set_updated_at
    BEFORE UPDATE ON amenity_map_source
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

DROP TRIGGER IF EXISTS policy_set_updated_at ON policy;
CREATE TRIGGER policy_set_updated_at
    BEFORE UPDATE ON policy
    FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n
    FROM information_schema.triggers
    WHERE trigger_schema = current_schema()
      AND event_manipulation = 'UPDATE'
      AND action_timing = 'BEFORE'
      AND trigger_name IN (
          'amenity_set_updated_at',
          'amenity_map_source_set_updated_at',
          'policy_set_updated_at');
    IF n <> 3 THEN
        RAISE EXCEPTION 'pm_updated_at: cần 3 trigger BEFORE UPDATE, có %', n;
    END IF;
END $$;

COMMIT;
