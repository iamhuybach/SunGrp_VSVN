-- One-off idempotent migration: remap 4 destination strapi_document_id values in apps.srv_poi_info.
-- Task: 20261223-update-destination-strapi-id (Tier 2).
-- Run order (MANDATORY): pause the Fabric -> PostgreSQL Copy Job before running, and run AFTER Fabric
--   migration 20261223_01_update_destination_strapi_id is APPLIED so re-enabling Copy Job converges cleanly.
-- Execution: psql -v ON_ERROR_STOP=1 -f sql/postgres/20261223_01_update_destination_strapi_id.pg.sql
-- Scope: updates ONLY apps.srv_poi_info.destination_id and updated_at via compare-and-swap under REPEATABLE READ.
--   Leaves cover_* CDN columns, cover_id, cover_blob_url, created_at, deleted_at, ingestion_ts untouched
--   so trg_srv_poi_info_invalidate_cdn does not fire. row_hash is left for the Copy Job to align from gold.
-- Idempotency: rerunning (including in the same psql session) updates 0 rows and commits cleanly.

BEGIN;

SET LOCAL transaction_isolation = 'repeatable read';
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '120s';
SET LOCAL timezone = 'UTC';

LOCK TABLE apps.srv_poi_info IN SHARE ROW EXCLUSIVE MODE;

CREATE OR REPLACE FUNCTION pg_temp.try_jsonb(raw_text text)
RETURNS jsonb
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    RETURN raw_text::jsonb;
EXCEPTION
    WHEN invalid_text_representation OR untranslatable_character THEN
        RETURN NULL;
END;
$$;

CREATE TEMP TABLE tmp_dest_strapi_id_map (
    old_id text PRIMARY KEY,
    new_id text NOT NULL
) ON COMMIT DROP;

INSERT INTO tmp_dest_strapi_id_map (old_id, new_id) VALUES
    ('u7yat2bqh1nt6fsr0n1oetxi', 'qvmhgxzoo374tri8vgv32ovs'),
    ('bp8qiwiqxt7ewmytbcj7xpux', 'z5ijlxf358vecs043y36w6s2'),
    ('a1c4sgog7dla67o3g5sax1su', 'nwzsg28kmk8h4xkai5udjwy7'),
    ('w19enljopssk76xuywtxg835', 'fh2ik0okgqebb0cfcds25e46');

CREATE TEMP TABLE tmp_dest_8id_scan ON COMMIT DROP AS
SELECT
    t.poi_id,
    t.destination_id AS old_text,
    t.cover_cdn_url,
    t.cover_file_id,
    pg_temp.try_jsonb(t.destination_id) AS parsed,
    (
        t.destination_id LIKE '%u7yat2bqh1nt6fsr0n1oetxi%'
        OR t.destination_id LIKE '%bp8qiwiqxt7ewmytbcj7xpux%'
        OR t.destination_id LIKE '%a1c4sgog7dla67o3g5sax1su%'
        OR t.destination_id LIKE '%w19enljopssk76xuywtxg835%'
    ) AS has_old_substring
FROM apps.srv_poi_info AS t
WHERE
    t.destination_id LIKE '%u7yat2bqh1nt6fsr0n1oetxi%'
    OR t.destination_id LIKE '%bp8qiwiqxt7ewmytbcj7xpux%'
    OR t.destination_id LIKE '%a1c4sgog7dla67o3g5sax1su%'
    OR t.destination_id LIKE '%w19enljopssk76xuywtxg835%'
    OR t.destination_id LIKE '%qvmhgxzoo374tri8vgv32ovs%'
    OR t.destination_id LIKE '%z5ijlxf358vecs043y36w6s2%'
    OR t.destination_id LIKE '%nwzsg28kmk8h4xkai5udjwy7%'
    OR t.destination_id LIKE '%fh2ik0okgqebb0cfcds25e46%';

CREATE TEMP TABLE tmp_dest_pre_stats ON COMMIT DROP AS
WITH elems AS (
    SELECT
        sc.poi_id,
        e.elem #>> '{}' AS elem_text
    FROM tmp_dest_8id_scan AS sc
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN sc.parsed IS NOT NULL AND jsonb_typeof(sc.parsed) = 'array' THEN sc.parsed
            ELSE '[]'::jsonb
        END
    ) AS e (elem)
    WHERE jsonb_typeof(e.elem) = 'string'
)
SELECT
    (SELECT COUNT(*) FROM apps.srv_poi_info) AS pre_row_count,
    COALESCE((
        SELECT COUNT(*)
        FROM elems AS el
        INNER JOIN tmp_dest_strapi_id_map AS m
            ON el.elem_text = m.old_id
    ), 0) AS pre_old_occ,
    COALESCE((
        SELECT COUNT(*)
        FROM elems AS el
        INNER JOIN tmp_dest_strapi_id_map AS m
            ON el.elem_text = m.new_id
    ), 0) AS pre_new_occ;

CREATE TEMP TABLE tmp_dest_candidates (
    poi_id text PRIMARY KEY,
    old_text text,
    cover_cdn_url text,
    cover_file_id text,
    parsed jsonb
) ON COMMIT DROP;

INSERT INTO tmp_dest_candidates (poi_id, old_text, cover_cdn_url, cover_file_id, parsed)
SELECT
    sc.poi_id,
    sc.old_text,
    sc.cover_cdn_url,
    sc.cover_file_id,
    sc.parsed
FROM tmp_dest_8id_scan AS sc
WHERE sc.has_old_substring;

CREATE TEMP TABLE tmp_dest_evaluated (
    poi_id text PRIMARY KEY,
    old_text text,
    cover_cdn_url text,
    cover_file_id text,
    is_valid_shape boolean NOT NULL,
    matched_old_elements bigint NOT NULL,
    canonical_old_text text NOT NULL,
    new_text text NOT NULL
) ON COMMIT DROP;

INSERT INTO tmp_dest_evaluated (
    poi_id,
    old_text,
    cover_cdn_url,
    cover_file_id,
    is_valid_shape,
    matched_old_elements,
    canonical_old_text,
    new_text
)
WITH elem_eval AS (
    SELECT
        c.poi_id,
        e.ord,
        jsonb_typeof(e.elem) AS elem_type,
        e.elem #>> '{}' AS elem_str,
        m.old_id AS matched_old_id,
        COALESCE(m.new_id, e.elem #>> '{}') AS mapped_str
    FROM tmp_dest_candidates AS c
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN c.parsed IS NOT NULL AND jsonb_typeof(c.parsed) = 'array' THEN c.parsed
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS e (elem, ord)
    LEFT JOIN tmp_dest_strapi_id_map AS m
        ON jsonb_typeof(e.elem) = 'string'
        AND (e.elem #>> '{}') = m.old_id
),
rebuilt AS (
    SELECT
        ee.poi_id,
        BOOL_AND(ee.elem_type IN ('string', 'null')) AS all_string_or_null,
        COUNT(ee.matched_old_id) AS matched_old_elements,
        '[' || COALESCE(
            STRING_AGG(
                CASE
                    WHEN ee.elem_type = 'null' THEN 'null'
                    ELSE to_jsonb(ee.elem_str)::text
                END,
                ',' ORDER BY ee.ord ASC
            ),
            ''
        ) || ']' AS canonical_old_text,
        '[' || COALESCE(
            STRING_AGG(
                CASE
                    WHEN ee.elem_type = 'null' THEN 'null'
                    ELSE to_jsonb(ee.mapped_str)::text
                END,
                ',' ORDER BY ee.ord ASC
            ),
            ''
        ) || ']' AS new_text
    FROM elem_eval AS ee
    GROUP BY ee.poi_id
)
SELECT
    c.poi_id,
    c.old_text,
    c.cover_cdn_url,
    c.cover_file_id,
    (
        c.parsed IS NOT NULL
        AND jsonb_typeof(c.parsed) = 'array'
        AND COALESCE(rb.all_string_or_null, TRUE)
    ) AS is_valid_shape,
    COALESCE(rb.matched_old_elements, 0) AS matched_old_elements,
    COALESCE(rb.canonical_old_text, '[]') AS canonical_old_text,
    COALESCE(rb.new_text, '[]') AS new_text
FROM tmp_dest_candidates AS c
LEFT JOIN rebuilt AS rb
    ON c.poi_id = rb.poi_id;

DO $$
DECLARE
    v_bad_shape bigint;
    v_non_canonical bigint;
BEGIN
    SELECT COUNT(*)
    INTO v_bad_shape
    FROM tmp_dest_evaluated
    WHERE NOT is_valid_shape;

    IF v_bad_shape > 0 THEN
        RAISE EXCEPTION
            'Pre-flight gate failed on apps.srv_poi_info: % candidate row(s) have invalid JSON or non-array/non-string-null destination_id',
            v_bad_shape;
    END IF;

    SELECT COUNT(*)
    INTO v_non_canonical
    FROM tmp_dest_evaluated
    WHERE matched_old_elements > 0
      AND canonical_old_text IS DISTINCT FROM old_text;

    IF v_non_canonical > 0 THEN
        RAISE EXCEPTION
            'Pre-flight canonical gate failed on apps.srv_poi_info: % row(s) differ from compact JSON serialization',
            v_non_canonical;
    END IF;
END;
$$;

CREATE TEMP TABLE tmp_dest_touched (
    poi_id text PRIMARY KEY,
    old_text text NOT NULL,
    new_text text NOT NULL,
    cover_cdn_url text,
    cover_file_id text
) ON COMMIT DROP;

INSERT INTO tmp_dest_touched (poi_id, old_text, new_text, cover_cdn_url, cover_file_id)
SELECT
    ev.poi_id,
    ev.old_text,
    ev.new_text,
    ev.cover_cdn_url,
    ev.cover_file_id
FROM tmp_dest_evaluated AS ev
WHERE ev.matched_old_elements > 0;

ANALYZE tmp_dest_touched;

CREATE TEMP TABLE tmp_dest_updated_ids (
    poi_id text PRIMARY KEY,
    post_cover_cdn_url text,
    post_cover_file_id text
) ON COMMIT DROP;

WITH updated AS (
    UPDATE apps.srv_poi_info AS t
    SET
        destination_id = u.new_text,
        updated_at = NOW()
    FROM tmp_dest_touched AS u
    WHERE
        t.poi_id = u.poi_id
        AND t.destination_id = u.old_text
    RETURNING
        t.poi_id,
        t.cover_cdn_url,
        t.cover_file_id
)
INSERT INTO tmp_dest_updated_ids (poi_id, post_cover_cdn_url, post_cover_file_id)
SELECT
    up.poi_id,
    up.cover_cdn_url,
    up.cover_file_id
FROM updated AS up;

DO $$
DECLARE
    v_pre_rows bigint;
    v_post_rows bigint;
    v_touched bigint;
    v_updated bigint;
    v_pre_old_occ bigint;
    v_pre_new_occ bigint;
    v_post_old_occ bigint;
    v_post_new_occ bigint;
    v_cdn_drift bigint;
BEGIN
    SELECT pre_row_count, pre_old_occ, pre_new_occ
    INTO v_pre_rows, v_pre_old_occ, v_pre_new_occ
    FROM tmp_dest_pre_stats;

    SELECT COUNT(*) INTO v_touched FROM tmp_dest_touched;
    SELECT COUNT(*) INTO v_updated FROM tmp_dest_updated_ids;

    IF v_updated <> v_touched THEN
        RAISE EXCEPTION 'Post-verify failed: updated rows (%) <> touched rows (%)', v_updated, v_touched;
    END IF;

    IF v_touched = 0 AND v_pre_old_occ = 0 THEN
        RAISE NOTICE 'apps.srv_poi_info destination_id remap no-op: 0 touched rows, 0 old occurrences';
        RETURN;
    END IF;

    SELECT COUNT(*) INTO v_post_rows FROM apps.srv_poi_info;

    IF v_post_rows <> v_pre_rows THEN
        RAISE EXCEPTION 'Post-verify failed: apps.srv_poi_info row count changed from % to %', v_pre_rows, v_post_rows;
    END IF;

    WITH post_arrays AS (
        SELECT
            t.poi_id,
            pg_temp.try_jsonb(t.destination_id) AS j
        FROM apps.srv_poi_info AS t
        WHERE
            t.destination_id LIKE '%u7yat2bqh1nt6fsr0n1oetxi%'
            OR t.destination_id LIKE '%bp8qiwiqxt7ewmytbcj7xpux%'
            OR t.destination_id LIKE '%a1c4sgog7dla67o3g5sax1su%'
            OR t.destination_id LIKE '%w19enljopssk76xuywtxg835%'
            OR t.destination_id LIKE '%qvmhgxzoo374tri8vgv32ovs%'
            OR t.destination_id LIKE '%z5ijlxf358vecs043y36w6s2%'
            OR t.destination_id LIKE '%nwzsg28kmk8h4xkai5udjwy7%'
            OR t.destination_id LIKE '%fh2ik0okgqebb0cfcds25e46%'
    ),
    post_elems AS (
        SELECT e.elem #>> '{}' AS elem_text
        FROM post_arrays AS pa
        CROSS JOIN LATERAL jsonb_array_elements(
            CASE
                WHEN pa.j IS NOT NULL AND jsonb_typeof(pa.j) = 'array' THEN pa.j
                ELSE '[]'::jsonb
            END
        ) AS e (elem)
        WHERE jsonb_typeof(e.elem) = 'string'
    )
    SELECT
        COALESCE((
            SELECT COUNT(*)
            FROM post_elems AS pe
            INNER JOIN tmp_dest_strapi_id_map AS m
                ON pe.elem_text = m.old_id
        ), 0),
        COALESCE((
            SELECT COUNT(*)
            FROM post_elems AS pe
            INNER JOIN tmp_dest_strapi_id_map AS m
                ON pe.elem_text = m.new_id
        ), 0)
    INTO v_post_old_occ, v_post_new_occ;

    IF v_post_old_occ > 0 THEN
        RAISE EXCEPTION 'Post-verify failed: % residual old destination_id element(s) remain in apps.srv_poi_info', v_post_old_occ;
    END IF;

    IF v_post_new_occ <> v_pre_new_occ + v_pre_old_occ THEN
        RAISE EXCEPTION 'Post-verify failed: new-id conservation mismatch (after=%, expected=%)',
            v_post_new_occ, v_pre_new_occ + v_pre_old_occ;
    END IF;

    SELECT COUNT(*)
    INTO v_cdn_drift
    FROM tmp_dest_touched AS u
    INNER JOIN tmp_dest_updated_ids AS p
        ON p.poi_id = u.poi_id
    WHERE
        p.post_cover_cdn_url IS DISTINCT FROM u.cover_cdn_url
        OR p.post_cover_file_id IS DISTINCT FROM u.cover_file_id;

    IF v_cdn_drift > 0 THEN
        RAISE EXCEPTION 'Post-verify failed: % touched row(s) had cover_cdn_url/cover_file_id modified', v_cdn_drift;
    END IF;

    RAISE NOTICE 'apps.srv_poi_info destination_id remap verified: updated=% rows, old_occ_before=%, new_occ_before=%, new_occ_after=%',
        v_updated, v_pre_old_occ, v_pre_new_occ, v_post_new_occ;
END;
$$;

DROP FUNCTION IF EXISTS pg_temp.try_jsonb(text);

COMMIT;
