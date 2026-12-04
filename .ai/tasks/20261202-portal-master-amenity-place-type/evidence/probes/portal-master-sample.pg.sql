-- Environment: any PostgreSQL the user chooses. Not Fabric. Not schema apps.
-- Decision: let the user run the recommended portal master shape and 20 sample values.
-- Sample values are invented for this evaluation. They are not the master data the user will supply.
-- Schema: eval_portal_master. Rerun drops and recreates only that schema.
-- Save notes to: .ai/tasks/20261202-portal-master-amenity-place-type/evidence/results/portal-master-sample.pg.txt
-- Pass: script finishes, and the three count queries at the end return 4, 20, and the publish counts below.

DROP SCHEMA IF EXISTS eval_portal_master CASCADE;
CREATE SCHEMA eval_portal_master;

-- Portal. One field of one sector.
CREATE TABLE eval_portal_master.master_value_set (
    value_set_id     uuid PRIMARY KEY,
    business_sector  text NOT NULL,
    field_code       text NOT NULL,
    dictionary_target text NOT NULL CHECK (dictionary_target IN ('place_type', 'amenity')),
    amenity_group    text NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_master_value_set_sector_field UNIQUE (business_sector, field_code),
    CONSTRAINT ck_amenity_group CHECK (
        (dictionary_target = 'amenity' AND amenity_group IS NOT NULL)
        OR (dictionary_target = 'place_type' AND amenity_group IS NULL)
    )
);

-- Portal. One stored value. payload_value is immutable after insert.
CREATE TABLE eval_portal_master.master_value (
    value_id         uuid PRIMARY KEY,
    value_set_id     uuid NOT NULL REFERENCES eval_portal_master.master_value_set (value_set_id),
    payload_value    text NOT NULL,
    value_code       text NOT NULL,
    is_active        boolean NOT NULL,
    display_order    integer NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_master_value_payload UNIQUE (value_set_id, payload_value),
    CONSTRAINT uq_master_value_code UNIQUE (value_set_id, value_code),
    CONSTRAINT ck_payload_trimmed CHECK (payload_value = btrim(payload_value) AND payload_value <> '')
);

-- Portal. One label per value and language.
CREATE TABLE eval_portal_master.master_value_i18n (
    value_id         uuid NOT NULL REFERENCES eval_portal_master.master_value (value_id),
    lang             text NOT NULL CHECK (lang IN ('vi', 'en', 'ko')),
    label            text NOT NULL,
    PRIMARY KEY (value_id, lang)
);

-- Daily full copy lands here. copied_at belongs to the landing, not to the Portal.
CREATE TABLE eval_portal_master.portal_master_value_set (
    value_set_id      uuid PRIMARY KEY,
    business_sector   text NOT NULL,
    field_code        text NOT NULL,
    dictionary_target text NOT NULL,
    amenity_group     text NULL,
    created_at        timestamptz NOT NULL,
    copied_at         timestamptz NOT NULL
);
CREATE TABLE eval_portal_master.portal_master_value (
    value_id       uuid PRIMARY KEY,
    value_set_id   uuid NOT NULL,
    payload_value  text NOT NULL,
    value_code     text NOT NULL,
    is_active      boolean NOT NULL,
    display_order  integer NULL,
    created_at     timestamptz NOT NULL,
    copied_at      timestamptz NOT NULL
);
CREATE TABLE eval_portal_master.portal_master_value_i18n (
    value_id   uuid NOT NULL,
    lang       text NOT NULL,
    label      text NOT NULL,
    copied_at  timestamptz NOT NULL,
    PRIMARY KEY (value_id, lang)
);

-- Silver L1. Names are the working slv_pn_ names. Technical columns are the snapshot set.
CREATE TABLE eval_portal_master.slv_pn_master_value_set (
    value_set_id     uuid NOT NULL,
    business_sector  text NOT NULL,
    field_code       text NOT NULL,
    dictionary_target text NOT NULL,
    amenity_group    text NULL,
    src_created_at   timestamptz NOT NULL,
    row_hash         text NOT NULL,
    created_at       timestamptz NOT NULL,
    updated_at       timestamptz NOT NULL,
    deleted_at       timestamptz NULL,
    PRIMARY KEY (value_set_id)
);
CREATE TABLE eval_portal_master.slv_pn_master_value (
    value_id         uuid NOT NULL,
    value_set_id     uuid NOT NULL,
    payload_value    text NOT NULL,
    value_code       text NOT NULL,
    is_active        boolean NOT NULL,
    display_order    integer NULL,
    src_created_at   timestamptz NOT NULL,
    row_hash         text NOT NULL,
    created_at       timestamptz NOT NULL,
    updated_at       timestamptz NOT NULL,
    deleted_at       timestamptz NULL,
    PRIMARY KEY (value_id)
);
CREATE TABLE eval_portal_master.slv_pn_master_value_i18n (
    value_id         uuid NOT NULL,
    lang             text NOT NULL,
    label            text NOT NULL,
    row_hash         text NOT NULL,
    created_at       timestamptz NOT NULL,
    updated_at       timestamptz NOT NULL,
    deleted_at       timestamptz NULL,
    PRIMARY KEY (value_id, lang)
);

-- Data-platform attributes used only so the sample can show which place types publish.
-- This is not a Portal table.
CREATE TABLE eval_portal_master.platform_place_type_attr (
    place_type       text PRIMARY KEY,
    category_group   text NOT NULL,
    business_category text NOT NULL,
    business_category_vi text NOT NULL
);

INSERT INTO eval_portal_master.master_value_set
    (value_set_id, business_sector, field_code, dictionary_target, amenity_group)
VALUES
    ('11111111-1111-4111-8111-000000000001', 'demo_stay', 'main_category', 'place_type', NULL),
    ('11111111-1111-4111-8111-000000000002', 'demo_stay', 'facilities.specialty_tags', 'amenity', 'specialty_tags'),
    ('11111111-1111-4111-8111-000000000003', 'demo_food', 'main_category', 'place_type', NULL),
    ('11111111-1111-4111-8111-000000000004', 'demo_food', 'facilities.specialty_tags', 'amenity', 'specialty_tags');

-- Twenty master values. Codes are fixed so a rerun is comparable.
INSERT INTO eval_portal_master.master_value
    (value_id, value_set_id, payload_value, value_code, is_active, display_order)
VALUES
    ('22222222-2222-4222-8222-000000000001', '11111111-1111-4111-8111-000000000001', 'hotel', 'hotel', true, 1),
    ('22222222-2222-4222-8222-000000000002', '11111111-1111-4111-8111-000000000001', 'resort', 'resort', true, 2),
    ('22222222-2222-4222-8222-000000000003', '11111111-1111-4111-8111-000000000001', 'inn', 'inn', true, 3),
    ('22222222-2222-4222-8222-000000000004', '11111111-1111-4111-8111-000000000001', 'hostel', 'hostel', true, 4),
    ('22222222-2222-4222-8222-000000000005', '11111111-1111-4111-8111-000000000001', 'lodge', 'lodge', false, 5),
    ('22222222-2222-4222-8222-000000000006', '11111111-1111-4111-8111-000000000002', 'wifi', 'wifi', true, 1),
    ('22222222-2222-4222-8222-000000000007', '11111111-1111-4111-8111-000000000002', 'pool', 'pool', true, 2),
    ('22222222-2222-4222-8222-000000000008', '11111111-1111-4111-8111-000000000002', 'parking', 'parking', true, 3),
    ('22222222-2222-4222-8222-000000000009', '11111111-1111-4111-8111-000000000002', 'breakfast', 'breakfast', true, 4),
    ('22222222-2222-4222-8222-000000000010', '11111111-1111-4111-8111-000000000002', 'spa', 'spa', true, 5),
    ('22222222-2222-4222-8222-000000000011', '11111111-1111-4111-8111-000000000003', 'restaurant', 'restaurant', true, 1),
    ('22222222-2222-4222-8222-000000000012', '11111111-1111-4111-8111-000000000003', 'cafe', 'cafe', true, 2),
    ('22222222-2222-4222-8222-000000000013', '11111111-1111-4111-8111-000000000003', 'bar', 'bar', true, 3),
    ('22222222-2222-4222-8222-000000000014', '11111111-1111-4111-8111-000000000003', 'bakery', 'bakery', true, 4),
    ('22222222-2222-4222-8222-000000000015', '11111111-1111-4111-8111-000000000003', 'kiosk', 'kiosk', true, 5),
    ('22222222-2222-4222-8222-000000000016', '11111111-1111-4111-8111-000000000004', 'takeaway', 'takeaway', true, 1),
    ('22222222-2222-4222-8222-000000000017', '11111111-1111-4111-8111-000000000004', 'delivery', 'delivery', true, 2),
    ('22222222-2222-4222-8222-000000000018', '11111111-1111-4111-8111-000000000004', 'outdoor', 'outdoor', true, 3),
    ('22222222-2222-4222-8222-000000000019', '11111111-1111-4111-8111-000000000004', 'vegetarian', 'vegetarian', true, 4),
    ('22222222-2222-4222-8222-000000000020', '11111111-1111-4111-8111-000000000004', 'halal', 'halal', true, 5);

INSERT INTO eval_portal_master.master_value_i18n (value_id, lang, label)
VALUES
    ('22222222-2222-4222-8222-000000000001', 'vi', 'Khách sạn'),
    ('22222222-2222-4222-8222-000000000001', 'en', 'Hotel'),
    ('22222222-2222-4222-8222-000000000001', 'ko', '호텔'),
    ('22222222-2222-4222-8222-000000000002', 'vi', 'Khu nghỉ dưỡng'),
    ('22222222-2222-4222-8222-000000000002', 'en', 'Resort'),
    ('22222222-2222-4222-8222-000000000003', 'vi', 'Nhà nghỉ'),
    ('22222222-2222-4222-8222-000000000003', 'en', 'Inn'),
    ('22222222-2222-4222-8222-000000000004', 'vi', 'Nhà trọ'),
    ('22222222-2222-4222-8222-000000000004', 'en', 'Hostel'),
    ('22222222-2222-4222-8222-000000000005', 'vi', 'Lodge'),
    ('22222222-2222-4222-8222-000000000005', 'en', 'Lodge'),
    ('22222222-2222-4222-8222-000000000006', 'vi', 'Wifi'),
    ('22222222-2222-4222-8222-000000000006', 'en', 'Wifi'),
    ('22222222-2222-4222-8222-000000000007', 'vi', 'Hồ bơi'),
    ('22222222-2222-4222-8222-000000000007', 'en', 'Pool'),
    ('22222222-2222-4222-8222-000000000008', 'vi', 'Bãi đỗ xe'),
    ('22222222-2222-4222-8222-000000000008', 'en', 'Parking'),
    ('22222222-2222-4222-8222-000000000009', 'vi', 'Bữa sáng'),
    ('22222222-2222-4222-8222-000000000009', 'en', 'Breakfast'),
    ('22222222-2222-4222-8222-000000000010', 'vi', 'Spa'),
    ('22222222-2222-4222-8222-000000000010', 'en', 'Spa'),
    ('22222222-2222-4222-8222-000000000011', 'vi', 'Nhà hàng'),
    ('22222222-2222-4222-8222-000000000011', 'en', 'Restaurant'),
    ('22222222-2222-4222-8222-000000000012', 'vi', 'Quán cà phê'),
    ('22222222-2222-4222-8222-000000000012', 'en', 'Cafe'),
    ('22222222-2222-4222-8222-000000000013', 'vi', 'Quầy bar'),
    ('22222222-2222-4222-8222-000000000013', 'en', 'Bar'),
    ('22222222-2222-4222-8222-000000000014', 'vi', 'Tiệm bánh'),
    ('22222222-2222-4222-8222-000000000014', 'en', 'Bakery'),
    ('22222222-2222-4222-8222-000000000015', 'vi', 'Ki-ốt'),
    ('22222222-2222-4222-8222-000000000015', 'en', 'Kiosk'),
    ('22222222-2222-4222-8222-000000000016', 'vi', 'Mang đi'),
    ('22222222-2222-4222-8222-000000000016', 'en', 'Takeaway'),
    ('22222222-2222-4222-8222-000000000017', 'vi', 'Giao hàng'),
    ('22222222-2222-4222-8222-000000000017', 'en', 'Delivery'),
    ('22222222-2222-4222-8222-000000000018', 'vi', 'Ngoài trời'),
    ('22222222-2222-4222-8222-000000000018', 'en', 'Outdoor'),
    ('22222222-2222-4222-8222-000000000019', 'vi', 'Chay'),
    ('22222222-2222-4222-8222-000000000019', 'en', 'Vegetarian'),
    ('22222222-2222-4222-8222-000000000020', 'vi', 'Halal');

INSERT INTO eval_portal_master.platform_place_type_attr
    (place_type, category_group, business_category, business_category_vi)
VALUES
    ('hotel', 'stay', 'Hotel', 'Khách sạn'),
    ('resort', 'stay', 'Resort', 'Khu nghỉ dưỡng'),
    ('restaurant', 'food', 'Restaurant', 'Nhà hàng'),
    ('cafe', 'food', 'Cafe', 'Quán cà phê');

-- Stand-in for one daily Copy Data Activity.
INSERT INTO eval_portal_master.portal_master_value_set
SELECT s.*, timestamptz '2026-12-02 09:00+07' FROM eval_portal_master.master_value_set AS s;
INSERT INTO eval_portal_master.portal_master_value
SELECT v.*, timestamptz '2026-12-02 09:00+07' FROM eval_portal_master.master_value AS v;
INSERT INTO eval_portal_master.portal_master_value_i18n
SELECT i.*, timestamptz '2026-12-02 09:00+07' FROM eval_portal_master.master_value_i18n AS i;

INSERT INTO eval_portal_master.slv_pn_master_value_set
SELECT value_set_id, business_sector, field_code, dictionary_target, amenity_group, created_at,
       md5(concat_ws('|', business_sector, field_code, dictionary_target, coalesce(amenity_group, ''))),
       copied_at, copied_at, NULL
FROM eval_portal_master.portal_master_value_set;
INSERT INTO eval_portal_master.slv_pn_master_value
SELECT value_id, value_set_id, payload_value, value_code, is_active, display_order, created_at,
       md5(concat_ws('|', value_set_id::text, payload_value, value_code, is_active::text)),
       copied_at, copied_at, NULL
FROM eval_portal_master.portal_master_value;
INSERT INTO eval_portal_master.slv_pn_master_value_i18n
SELECT value_id, lang, label, md5(concat_ws('|', value_id::text, lang, label)),
       copied_at, copied_at, NULL
FROM eval_portal_master.portal_master_value_i18n;

-- Partner place-type rows that are allowed to reach the dictionary.
CREATE VIEW eval_portal_master.v_partner_place_type AS
SELECT 'partner'::text AS source_name,
       v.payload_value AS place_type,
       s.business_sector,
       a.business_category,
       a.business_category_vi,
       a.category_group,
       v.is_active,
       v.updated_at
FROM eval_portal_master.slv_pn_master_value AS v
JOIN eval_portal_master.slv_pn_master_value_set AS s ON s.value_set_id = v.value_set_id
JOIN eval_portal_master.platform_place_type_attr AS a ON a.place_type = v.payload_value
WHERE s.dictionary_target = 'place_type'
  AND v.is_active
  AND v.deleted_at IS NULL;

-- Partner amenity rows. A value with no English label stays out.
CREATE VIEW eval_portal_master.v_partner_amenity AS
SELECT 'partner'::text AS source_name,
       s.business_sector,
       s.amenity_group,
       v.payload_value AS amenity_raw,
       v.value_code AS amenity,
       en.label AS amenity_en,
       vi.label AS amenity_vi,
       NULL::text AS service_flags,
       v.is_active,
       v.updated_at
FROM eval_portal_master.slv_pn_master_value AS v
JOIN eval_portal_master.slv_pn_master_value_set AS s ON s.value_set_id = v.value_set_id
JOIN eval_portal_master.slv_pn_master_value_i18n AS en
  ON en.value_id = v.value_id AND en.lang = 'en'
JOIN eval_portal_master.slv_pn_master_value_i18n AS vi
  ON vi.value_id = v.value_id AND vi.lang = 'vi'
WHERE s.dictionary_target = 'amenity'
  AND v.is_active
  AND v.deleted_at IS NULL;

-- Expected: sets 4, values 20, place type published 4, amenity published 9.
SELECT 'master_value_set' AS item, count(*) AS row_count FROM eval_portal_master.master_value_set
UNION ALL
SELECT 'master_value', count(*) FROM eval_portal_master.master_value
UNION ALL
SELECT 'partner_place_type', count(*) FROM eval_portal_master.v_partner_place_type
UNION ALL
SELECT 'partner_amenity', count(*) FROM eval_portal_master.v_partner_amenity
ORDER BY item;
