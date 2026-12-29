-- DDL portal master (6 bảng): amenity, amenity_map_source, policy, business_sector, business_category, amenity_group.
-- Quyền sở hữu (D-06): team Portal sở hữu toàn bộ DDL & seed Portal (Flyway V202612152155 tạo 3 bảng mới).
-- Repo Data giữ file này làm hợp đồng tham chiếu đầy đủ & chạy được trên môi trường mới (chịu được cả 2 thứ tự chạy với Flyway).
-- Thứ tự môi trường mới: portal_master_ddl.pg.sql -> patch_pm_updated_at_trigger.pg.sql -> portal_master_seed.pg.sql.
-- Môi trường đã init (DEV): KHÔNG chạy lại file này; chạy sql/portal/patch_reconcile_amenity_business_category.pg.sql qua psql (pgadmin).
-- Chạy cả file trong một script (schema poi_mgmt đã có). Không có lệnh psql bắt đầu bằng \.
-- Không GRANT, không DROP, không ALTER, không tạo schema.
BEGIN;
SET LOCAL search_path TO poi_mgmt;

DO $$
BEGIN
    IF current_schema() IS NULL THEN
        RAISE EXCEPTION 'pm_ddl: schema trong search_path không tồn tại';
    END IF;
    IF current_setting('server_version_num')::int < 130000 THEN
        RAISE EXCEPTION 'pm_ddl: cần PostgreSQL >= 13 (gen_random_uuid)';
    END IF;
    IF current_setting('server_encoding') <> 'UTF8' THEN
        RAISE EXCEPTION 'pm_ddl: server_encoding phải là UTF8 (md5 của hash)';
    END IF;
    IF to_regclass('amenity') IS NOT NULL OR to_regclass('amenity_map_source') IS NOT NULL
       OR to_regclass('policy') IS NOT NULL THEN
        RAISE EXCEPTION 'pm_ddl: đối tượng đã tồn tại trong schema %', current_schema();
    END IF;
END $$;

CREATE TABLE amenity (
    amenity_id           text        NOT NULL DEFAULT gen_random_uuid()::text,
    lang                 text        NOT NULL,
    business_sector_code text        NOT NULL,
    business_sector      text        NOT NULL,
    category_group_code  text        NOT NULL,
    category_group       text        NOT NULL,
    enum_group_code      text        NOT NULL,
    amenity_group        text        NOT NULL,
    enum_code            text        NOT NULL,
    enum_label           text        NOT NULL,
    amenity_hash         text        NOT NULL,
    is_active            boolean     NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT amenity_pkey PRIMARY KEY (amenity_id, lang),
    CONSTRAINT amenity_hash_key UNIQUE (amenity_hash),
    CONSTRAINT amenity_hash_formula_ck CHECK (amenity_hash = md5(
        business_sector_code || '|' || category_group_code || '|' || enum_group_code
        || '|' || enum_code || '|' || lang)::uuid::text)
);
CREATE INDEX amenity_updated_at_idx ON amenity (updated_at);

CREATE TABLE amenity_map_source (
    enum_map_id     text        NOT NULL DEFAULT gen_random_uuid()::text,
    source          text        NOT NULL,
    map_type        text        NOT NULL,
    enum_map_value  text        NOT NULL,
    enum_group_code text        NOT NULL,
    enum_code       text        NOT NULL,
    is_active       boolean     NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT amenity_map_source_pkey PRIMARY KEY (enum_map_id),
    CONSTRAINT amenity_map_source_bk_key
        UNIQUE (source, map_type, enum_map_value, enum_group_code, enum_code),
    CONSTRAINT amenity_map_source_type_ck CHECK (
        (source = 'partner' AND map_type = 'enum')
        OR (source = 'google' AND map_type IN ('gg_type', 'gg_bool')))
);
CREATE INDEX amenity_map_source_updated_at_idx ON amenity_map_source (updated_at);

CREATE TABLE policy (
    policy_id            text        NOT NULL DEFAULT gen_random_uuid()::text,
    lang                 text        NOT NULL,
    business_sector_code text        NOT NULL,
    business_sector      text        NOT NULL,
    category_group_code  text        NOT NULL,
    category_group       text,
    policy_group_code    text        NOT NULL,
    policy_group         text        NOT NULL,
    group_policy_code    text        NOT NULL,
    group_policy         text,
    policy_code          text        NOT NULL,
    policy               text,
    enum                 text,
    sort_order           integer,
    policy_hash          text        NOT NULL,
    is_active            boolean     NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT policy_pkey PRIMARY KEY (policy_id, lang),
    CONSTRAINT policy_hash_key UNIQUE (policy_hash),
    CONSTRAINT policy_hash_formula_ck CHECK (policy_hash = md5(
        business_sector_code || '|' || category_group_code || '|' || policy_group_code
        || '|' || group_policy_code || '|' || policy_code || '|' || lang)::uuid::text)
);
CREATE INDEX policy_updated_at_idx ON policy (updated_at);

CREATE TABLE IF NOT EXISTS business_sector (
    id         uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    code       varchar(64) NOT NULL UNIQUE,
    labels     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    is_active  boolean     NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_business_sector_active_order
    ON business_sector (is_active, code);

CREATE INDEX IF NOT EXISTS idx_business_sector_updated_at
    ON business_sector (updated_at);

CREATE TABLE IF NOT EXISTS business_category (
    id                   uuid         PRIMARY KEY DEFAULT gen_random_uuid(),
    business_sector_code varchar(64)  NOT NULL REFERENCES business_sector (code),
    group_code           varchar(64),
    code                 varchar(128) NOT NULL,
    labels               jsonb        NOT NULL DEFAULT '{}'::jsonb,
    is_active            boolean      NOT NULL DEFAULT true,
    created_at           timestamptz  NOT NULL DEFAULT now(),
    updated_at           timestamptz  NOT NULL DEFAULT now(),
    UNIQUE (business_sector_code, code)
);

CREATE INDEX IF NOT EXISTS idx_business_category_active_order
    ON business_category (business_sector_code, is_active, code);

CREATE INDEX IF NOT EXISTS idx_business_category_group_code
    ON business_category (group_code);

CREATE INDEX IF NOT EXISTS idx_business_category_updated_at
    ON business_category (updated_at);

CREATE TABLE IF NOT EXISTS amenity_group (
    id         uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    code       varchar(64) NOT NULL UNIQUE,
    labels     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    is_active  boolean     NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_amenity_group_active_order
    ON amenity_group (is_active, code);

CREATE INDEX IF NOT EXISTS idx_amenity_group_updated_at
    ON amenity_group (updated_at);

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n FROM information_schema.columns
     WHERE table_schema = current_schema()
       AND table_name IN (
           'amenity', 'amenity_map_source', 'policy',
           'business_sector', 'business_category', 'amenity_group'
       );
    IF n <> 61 THEN RAISE EXCEPTION 'pm_ddl: cần 61 cột, có %', n; END IF;
    SELECT count(*) INTO n FROM information_schema.columns
     WHERE table_schema = current_schema()
       AND column_name IN ('amenity_hash', 'policy_hash') AND is_generated = 'ALWAYS';
    IF n <> 0 THEN RAISE EXCEPTION 'pm_ddl: hash explicit cần 0 cột generated, có %', n; END IF;
    SELECT count(*) INTO n FROM information_schema.check_constraints
     WHERE constraint_schema = current_schema()
       AND constraint_name IN ('amenity_hash_formula_ck', 'policy_hash_formula_ck');
    IF n <> 2 THEN RAISE EXCEPTION 'pm_ddl: CHECK công thức hash cần 2, có %', n; END IF;
    SELECT count(*) INTO n FROM information_schema.triggers
     WHERE trigger_schema = current_schema()
       AND event_object_table IN (
           'amenity', 'amenity_map_source', 'policy',
           'business_sector', 'business_category', 'amenity_group'
       );
    IF n <> 0 THEN RAISE EXCEPTION 'pm_ddl: không tạo trigger, có %', n; END IF;
END $$;

COMMIT;
