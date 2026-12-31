BEGIN;

CREATE TABLE apps.srv_poi_multi_lang (
    poi_id text NOT NULL,
    lang text NOT NULL,
    poi_name text,
    source_name text,
    time_to_spend text,
    best_time text,
    cost text,
    description text,
    experience text,
    business_sector_label text,
    business_category_label text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, lang)
);

CREATE TABLE apps.srv_poi_info (
    poi_id text NOT NULL,
    poi_name text,
    source_name text,
    source_id text,
    business_sector text,
    business_category text,
    subcategory_tags text,
    destination_id text,
    destination_portal_id text,
    destination_name text,
    full_address text,
    street text,
    ward text,
    district text,
    city text,
    country_code text,
    postal_code text,
    lat double precision,
    lng double precision,
    phone text,
    email text,
    website_url text,
    operating_status text,
    is_verified boolean,
    is_recommended boolean,
    is_bookable boolean,
    is_active boolean,
    booking_status text,
    booking_method text,
    booking_url text,
    partner_id text,
    operating_hours text,
    holiday_exceptions text,
    rating_overall numeric(4, 2),
    rating_count integer,
    review_count integer,
    cover_id text,
    cover_blob_url text,
    cover_cdn_url text,
    cover_file_id text,
    cover_blur_hash text,
    cover_width_px integer,
    cover_height_px integer,
    cover_mime_type text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id)
);

CREATE TABLE apps.srv_poi_media_gallery (
    media_id text NOT NULL,
    poi_id text NOT NULL,
    source_name text,
    photo_api_uri text,
    display_order integer,
    width_px integer,
    height_px integer,
    photographer text,
    blob_url text,
    cdn_url text,
    file_id text,
    blur_hash text,
    mime_type text,
    thumbnail_url text,
    is_cover boolean,
    is_active boolean,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (media_id, poi_id)
);

CREATE INDEX idx_srv_poi_media_gallery_poi_cover ON apps.srv_poi_media_gallery (poi_id, is_cover, display_order, media_id)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_srv_poi_media_gallery_poi_cdn_active ON apps.srv_poi_media_gallery (poi_id, display_order, media_id)
    WHERE deleted_at IS NULL AND (is_active IS NULL OR is_active = true) AND cdn_url IS NOT NULL;

CREATE TABLE apps.srv_poi_amenity (
    poi_id text NOT NULL,
    business_sector text,
    category_group text,
    amenity_group text NOT NULL,
    amenity text NOT NULL,
    lang text NOT NULL,
    category_group_label text,
    amenity_group_label text,
    amenity_label text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, amenity_group, amenity, lang)
);

CREATE TABLE apps.srv_poi_review (
    review_id text NOT NULL,
    poi_id text,
    rating_overall numeric(4, 2),
    rating_count int8,
    title text,
    review_text text,
    rating numeric(4, 2),
    review_date text,
    author_name text,
    source_name text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (review_id)
);

CREATE INDEX idx_srv_poi_review_poi_id ON apps.srv_poi_review (poi_id, review_date)
    WHERE deleted_at IS NULL;

CREATE TABLE apps.srv_poi_legacy_id_map (
    legacy_poi_id text NOT NULL,
    lang text,
    legacy_ingestion_source text,
    source_id text,
    source_name text,
    poi_id text,
    poi_id_status text NOT NULL,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (legacy_poi_id)
);

CREATE INDEX idx_srv_poi_legacy_id_map_poi_id ON apps.srv_poi_legacy_id_map (poi_id)
    WHERE poi_id_status = 'OK' AND poi_id IS NOT NULL;

COMMIT;
