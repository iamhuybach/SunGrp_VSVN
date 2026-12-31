-- PostgreSQL DDL cho 6 bảng gold serving, schema apps. Bảng thứ sáu là bản copy serving của lh_vv_gold.dbo.gld_poi_legacy_id_map (NB_CREATE_DDL cell legacyidpy MAP_COLS: legacy_poi_id, lang, legacy_ingestion_source, source_id, source_name, poi_id, poi_id_status). lang là ngôn ngữ của legacy_poi_id. Task 20261029-pg-ddl-gld-srv-serve.
-- Nguồn cột: lh_vv_gold.dbo.gld_srv_poi_* (NB_SETUP_INITIAL_DDL cell init_tables, NB_CREATE_DDL).
-- Ngoại lệ (20261116-srv-poi-info-is-active D-3): ingestion_ts chỉ có ở PostgreSQL, trên mọi bảng apps, ngay sau deleted_at. Gold không có cột này; repo không có job ghi.
-- Khóa chính theo NodeSpec.pk của notebook NB_GLD_SRV_POI_* tương ứng. Ngoại lệ: khóa apps.srv_poi_legacy_id_map lấy từ MERGE key lgpmain, không từ NodeSpec.
-- Ánh xạ kiểu Fabric -> PostgreSQL (decision.md D-TYPE, D-BIGINT):
--   STRING       -> text
--   BOOLEAN      -> boolean
--   INT          -> integer
--   BIGINT       -> int8
--   DOUBLE       -> double precision
--   DECIMAL(p,s) -> numeric(p,s)
--   TIMESTAMP    -> timestamp without time zone
--   Kiểu khác    -> MISSING
-- NOT NULL chỉ ở cột gold NOT NULL; đó đều là cột khóa chính, trừ poi_id_status của apps.srv_poi_legacy_id_map (NOT NULL nhưng không phải khóa chính).
-- apps.srv_poi_review không có cột lang (decision.md D-LANG). Gold gld_srv_poi_review vẫn giữ lang.
-- Schema apps phải có sẵn. File không tạo schema, index, view hay quyền.
-- Chạy: psql -v ON_ERROR_STOP=1 -f <file>. Chạy lại sẽ lỗi "already exists" và rollback, không đổi gì.
-- DB đã có apps.srv_poi_info trước 20261108-gld-srv-poi-info-cover: chạy tay ALTER TABLE apps.srv_poi_info ADD COLUMN cover_id text, ADD COLUMN cover_blob_url text;
-- DB đã có bảng trước 20261112-poi-destination-name-api: chạy tay BEGIN; ALTER TABLE apps.srv_poi_info ADD COLUMN destination_name text; ALTER TABLE apps.srv_poi_review ADD COLUMN source_name text; COMMIT;
-- DB đã có bảng trước 20261116-enr-lang-destination-from-bronze: chạy tay ALTER TABLE apps.srv_poi_multi_lang RENAME COLUMN cost_vnd TO cost; (runbook B5.2).
--   ALTER TABLE apps.srv_poi_info ADD COLUMN is_active boolean;
--   ALTER TABLE apps.<srv_poi_info | srv_poi_multi_lang | srv_poi_amenity | srv_poi_media_gallery | srv_poi_review> ADD COLUMN ingestion_ts timestamp without time zone;
-- DB đã có bảng trước 20261125-legacy-init-destination-and-poi-name: chạy tay ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN poi_name text;
-- DB đã có bảng trước 20261125-practical-info-query-legacy-poi-id: chạy tay đúng khối CREATE TABLE apps.srv_poi_legacy_id_map.
-- DB đã có apps.srv_poi_legacy_id_map trước 20261201-practical-info-echo-input-id và thiếu lang: chạy tay
--   ALTER TABLE apps.srv_poi_legacy_id_map ADD COLUMN lang text, ADD COLUMN legacy_ingestion_source text, ADD COLUMN source_id text, ADD COLUMN source_name text;
--   ADD COLUMN đặt cột ở cuối bảng: thứ tự vật lý khác CREATE TABLE dưới đây. Nạp dữ liệu phải theo tên cột.
-- DB đã có bảng trước 20261211-d13-label-code-contract (thay ghi chú của 20261210-amenity-consumer-cutover; D-14 của task đó: apps migrate một lần, thẳng tới schema cuối):
--   chỉ chạy trong cửa sổ phát hành API của task poi-amenity-api-enum-fields, theo runtime-runbook.md của task 20261211-d13-label-code-contract,
--   khi Copy Job đang dừng và đã có cấu hình Copy Job (map theo tên cột, khóa amenity mới) cùng danh sách đối tượng phụ thuộc.
--   Trước transaction: CREATE TABLE apps.srv_poi_amenity_bak_20261211 AS TABLE apps.srv_poi_amenity; CREATE TABLE apps.srv_poi_info_bak_20261211 AS TABLE apps.srv_poi_info;
--   CREATE TABLE apps.srv_poi_multi_lang_bak_20261211 AS TABLE apps.srv_poi_multi_lang; so số dòng với bảng gốc (GATE-003: giữ nhãn info cũ để rollback).
--   Một transaction: BEGIN; gỡ đối tượng phụ thuộc theo danh sách; DROP TABLE apps.srv_poi_amenity; chạy đúng khối CREATE TABLE apps.srv_poi_amenity dưới đây;
--   ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;
--   ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text;
--   tạo lại đối tượng phụ thuộc; COMMIT;
--   ADD COLUMN đặt hai cột nhãn ở cuối bảng (sau ingestion_ts): thứ tự vật lý khác CREATE TABLE dưới đây. Copy Job phải map theo tên cột.
--   Sau migration, apps.srv_poi_info.business_category còn nhãn cũ tới khi Copy Job ghi lại dòng đó (DEV không có cột mã để đổi tại chỗ).
--   Chu kỳ Copy Job đầu phải ghi lại mọi dòng của ba bảng (full reload, hoặc upsert theo khoá sau khi bước chạy ép trên Fabric đã đổi row_hash và updated_at mọi dòng).
--   Chỉ deploy API mới sau khi R11-D13 đối chiếu md5 (khoá, cột mã/nhãn, row_hash) giữa gold và apps đạt cho cả ba bảng; không đạt: full reload lại bảng lệch rồi đối chiếu lại, hoặc rollback từ bảng _bak_20261211 (GATE-003).
-- DB đã có bảng trước 20261216-add-cdn-url-media-gallery:
--   Các cột PG-only do service CDN bên ngoài ghi (Fabric Copy Job KHÔNG ghi đè):
--     apps.srv_poi_info: cover_cdn_url, cover_file_id, cover_blur_hash, cover_width_px, cover_height_px, cover_mime_type.
--     apps.srv_poi_media_gallery: width_px, height_px (ngừng xử lý trên Fabric từ slv_poi_media_info -> gld_srv_poi_media_gallery), cdn_url, file_id, blur_hash, mime_type.
--   Migration tay trước khi bật Copy Job / deploy API mới (nên đặt lock_timeout ngắn; chạy từng cột IF NOT EXISTS):
--     BEGIN;
--     SET LOCAL lock_timeout = '5s';
--     ALTER TABLE apps.srv_poi_info
--       ADD COLUMN IF NOT EXISTS cover_cdn_url text,
--       ADD COLUMN IF NOT EXISTS cover_file_id text,
--       ADD COLUMN IF NOT EXISTS cover_blur_hash text,
--       ADD COLUMN IF NOT EXISTS cover_width_px integer,
--       ADD COLUMN IF NOT EXISTS cover_height_px integer,
--       ADD COLUMN IF NOT EXISTS cover_mime_type text;
--     ALTER TABLE apps.srv_poi_media_gallery
--       ADD COLUMN IF NOT EXISTS width_px integer,
--       ADD COLUMN IF NOT EXISTS height_px integer,
--       ADD COLUMN IF NOT EXISTS cdn_url text,
--       ADD COLUMN IF NOT EXISTS file_id text,
--       ADD COLUMN IF NOT EXISTS blur_hash text,
--       ADD COLUMN IF NOT EXISTS mime_type text;
--     -- Nếu file_id hoặc cover_file_id đã tồn tại kiểu bigint (như DEV/UAT), đổi kiểu không mất dữ liệu:
--     -- ALTER TABLE apps.srv_poi_media_gallery ALTER COLUMN file_id TYPE text USING file_id::text;
--     -- ALTER TABLE apps.srv_poi_info ALTER COLUMN cover_file_id TYPE text USING cover_file_id::text;
--     COMMIT;
--   Quy tắc Copy Job bắt buộc (D-05): chạy ở chế độ upsert theo khóa chính, map tường minh theo tên cột, và LOẠI TRỪ toàn bộ 12 cột PG-only trên (đặc biệt loại bỏ width_px, height_px của srv_poi_media_gallery khỏi source mapping vì bảng Delta vật lý trên Fabric vẫn còn 2 cột này). Thứ tự vật lý sau ADD COLUMN khác CREATE TABLE dưới đây.
--   Đồng bộ two-writer & chống stale CDN (STATE-001/SECRISK-001): trước khi bật Copy Job và uploader trên môi trường chạy, cài trigger BEFORE UPDATE (`trg_srv_poi_info_invalidate_cdn`, `trg_srv_poi_media_gallery_invalidate_cdn`) theo `runtime-runbook.md` để tự xóa 6 cột CDN về NULL khi `cover_blob_url`/`cover_id` hoặc `blob_url` đổi/về NULL, và uploader ghi theo điều kiện CAS (`cover_blob_url IS NOT DISTINCT FROM $expected` / `blob_url IS NOT DISTINCT FROM $expected`).
-- DB đã có bảng trước 20261224-add-destination-portal-id-api:
--   Thứ tự triển khai (Copy Job phải giữ dừng cho tới khi hoàn tất cập nhật & kiểm tra mapping ở bước 4):
--     1. Kiểm tra trigger `trg_srv_poi_info_invalidate_cdn` đã cài đặt trên `apps.srv_poi_info` (lần chạy Gold đầu sẽ đổi `row_hash`/`updated_at` trên các dòng được rebuild có `destination_portal_id` khác NULL và kích hoạt đợt upsert tương ứng).
--     2. Chạy migration tay trên PostgreSQL trước khi bật Copy Job và trước khi deploy API mới:
--          BEGIN;
--          SET LOCAL lock_timeout = '5s';
--          ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS destination_portal_id text;
--          COMMIT;
--     3. Xác nhận `slv_enr_poi_destination.destination_portal_id` đã có dữ liệu hợp lệ (P1: `COUNT(destination_portal_id) > 0`, không lệch `destination_id`), chạy `NB_APPLY_CATALOG` để thêm `destination_portal_id STRING` vào `lh_vv_gold.dbo.gld_srv_poi_info`, cập nhật `NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV`, sau đó chạy `NB_GLD_SRV_POI_INFO` (`DRY_RUN` rồi `RUN`).
--     4. Cập nhật & kiểm tra Copy Job: map tường minh theo tên cột (thêm `destination_portal_id`, vì `ADD COLUMN` đặt cột ở cuối bảng), upsert theo `poi_id`, tiếp tục loại trừ 6 cột CDN PG-only, `ingestion_ts`, và 5 cột gold-only (`old_address`, `price_level`, `price_min`, `price_max`, `load_origin`). Nếu Copy Job incremental theo `updated_at` lỡ chạy trước khi thêm mapping cột, phải full reload / reset watermark để bù.
--     5. Chạy 1 chu kỳ Copy Job, đối chiếu parity (`COUNT(destination_portal_id) > 0` và khớp giữa `gld_srv_poi_info` với `apps.srv_poi_info`, đối chiếu với `destination_portal_id_filled` ở bước 3) đạt trước khi deploy API mới (tránh silent NULL 100% hoặc false-green `0 == 0`).
--   Rollback: deploy lại image API cũ trước (API cũ bỏ qua cột thừa); KHÔNG chạy `DROP COLUMN` khi API mới đang chạy (gây HTTP 500 trên mọi endpoint đọc `srv_poi_info`); giữ nguyên cột nullable trên PG và Delta.
-- DB đã có bảng trước 20261228-add-booking-fields-poi-practical-info:
--   Thứ tự triển khai (tạm dừng Copy Job và kiểm tra không có lịch chạy đè Bronze-to-Silver / Silver-to-Gold trong cửa sổ rollout):
--     1. Xác nhận migration `20261223_01_update_destination_strapi_id` đã hoàn tất (0 dòng còn 4 `strapi_document_id` cũ trên `slv_enr_poi_destination`/`gld_srv_poi_info`, và `APPLIED` trên `ctrl_mng_migration_history` nếu chạy qua runner) trước khi chạy `NB_GLD_SRV_POI_INFO` (vì `source_id` đổi `row_hash` toàn bảng), kiểm tra không có sự kiện `brz_poi_changes_events_ver2` chứa `source_id`, và kiểm tra trigger `trg_srv_poi_info_invalidate_cdn` đã cài đặt trên `apps.srv_poi_info`.
--     2. Chạy migration tay trên PostgreSQL trước khi bật Copy Job và trước khi deploy API mới (an toàn khi API cũ đang chạy):
--          BEGIN;
--          SET LOCAL lock_timeout = '5s';
--          ALTER TABLE apps.srv_poi_info
--            ADD COLUMN IF NOT EXISTS booking_status text,
--            ADD COLUMN IF NOT EXISTS booking_method text,
--            ADD COLUMN IF NOT EXISTS booking_url text;
--          COMMIT;
--     3. Triển khai bản mới `NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV` trước khi nguồn `brz_poi_changes_events_ver2` phát sự kiện chứa `booking_*`/`source_id` (nếu đã có sự kiện bị đưa vào `ignored_non_gold_fields` trước rollout, cần chạy `full_reload = True` trên extractor để bù). Đẩy bản mới `NB_MIGRATE_RUNNER` (từ `dist/fabric/notebooks/`) và chạy `p_migration_id = '20261228_01_add_partner_booking_schema_registry'` (`p_apply = 'false'` rồi `'true'`), hậu kiểm cứng đúng 3 dòng `is_active = true` trên `lh_vv_ctrl.dbo.ctrl_cfg_schema_registry` cho `slv_pn_business_services` (`booking_url` có `is_toast = true`), sau đó chạy `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` (`dry_run = True`, rồi `full_reload = True`, `table_filter = 'slv_pn_business_services'`) và kiểm tra 0 dòng chứa sentinel `__debezium_unavailable_value` trong `slv_pn_business_services`.
--     4. Chạy `NB_APPLY_CATALOG` (`p_apply = 'false'` rồi `'true'`) để thêm cột nullable vào `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info` (gồm `source_id` chỉ ở Gold và 3 cột `booking_*`), sau đó chạy lần lượt `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_ENR_POI_INFO`, `NB_GLD_SRV_POI_INFO` (`DRY_RUN` rồi `RUN`).
--     5. Cập nhật & kiểm tra Copy Job: map tường minh theo tên cột (thêm `booking_status`, `booking_method`, `booking_url`, vì `ADD COLUMN` đặt cột ở cuối bảng), upsert theo `poi_id`, tiếp tục loại trừ 6 cột CDN PG-only, `ingestion_ts`, và 6 cột gold-only (`source_id`, `old_address`, `price_level`, `price_min`, `price_max`, `load_origin`). Nếu Copy Job incremental theo `updated_at` lỡ chạy trước khi thêm mapping cột, phải full reload / reset watermark để bù.
--     6. Chạy 1 chu kỳ Copy Job, đối chiếu parity cho CẢ 3 cột (`booking_status`, `booking_method`, `booking_url`): số dòng khác NULL/khác rỗng trên `gld_srv_poi_info` và `apps.srv_poi_info` phải `> 0` (khớp với `slv_pn_business_services` / metric `booking_*_filled`, bác bỏ false-green `0 == 0`) và khớp mức dòng trước khi deploy API mới.
--   Rollback: deploy lại image API cũ trước (API cũ bỏ qua cột thừa); KHÔNG chạy `DROP COLUMN` khi API mới đang chạy (gây HTTP 500 trên mọi endpoint đọc `srv_poi_info`); giữ nguyên cột nullable trên PG và Delta; nếu tắt 3 dòng registry bằng `is_active = false`, phải rollback API trước để tránh giá trị cũ bị đóng băng và khi bật lại cần `UPDATE ... SET is_active = true` trước khi chạy lại migration.
-- DB đã có bảng trước 20261230-add-source-id-srv-poi-info:
--   Thay thế danh sách 6 cột gold-only trong ghi chú 20261228 ở trên: `source_id` nay được đồng bộ sang `apps.srv_poi_info` (chỉ ở DB serving và entity `SrvPoiInfo`, KHÔNG expose trên REST API theo D-02); chỉ còn 5 cột gold-only (`old_address`, `price_level`, `price_min`, `price_max`, `load_origin`).
--   Thứ tự triển khai (tạm dừng lịch Copy Job, `PL_VV_TRANS_SLV_TO_GLD_30M`, và tạm giữ dừng external CDN uploader trước bước 1; GIỮ DỪNG toàn bộ lịch Copy Job cho tới khi hoàn tất bước 5 — gồm cả hậu kiểm P9 và P6 — và bảo đảm không có lượt chạy tay/lịch song song chồng lấn):
--     1. Xác nhận backfill `20261229_01_backfill_gld_srv_poi_info_source_id` đã `APPLIED` và ghi nhận baseline `gld_srv_poi_info` (P1–P3), kiểm tra trigger `trg_srv_poi_info_invalidate_cdn` cùng định nghĩa `apps.fn_srv_poi_info_invalidate_cdn()` (P5), chụp baseline P6 cho ĐỦ 6 cột CDN PG-only (`cover_cdn_url`, `cover_file_id`, `cover_blur_hash`, `cover_width_px`, `cover_height_px`, `cover_mime_type`) VÀ `ingestion_ts`, kiểm tra view phụ thuộc và transaction dài (P7), và tạo bảng sao lưu an toàn khi chạy lại: `CREATE TABLE IF NOT EXISTS apps.srv_poi_info_bak_20261230 AS TABLE apps.srv_poi_info;` (đối chiếu `COUNT(*)` khớp `apps.srv_poi_info`; lưu ý `AS TABLE` không sao chép PK/index/trigger và khi retry phải giữ nguyên ảnh chụp gốc trước migration, không ghi đè).
--     2. Chạy migration tay trên PostgreSQL trước khi cập nhật Copy Job và trước khi deploy API mới (an toàn khi API cũ đang chạy):
--          BEGIN;
--          SET LOCAL lock_timeout = '5s';
--          ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS source_id text;
--          COMMIT;
--        Kiểm tra `information_schema.columns` (`table_schema = 'apps'`, `table_name = 'srv_poi_info'`) xác nhận `source_id` tồn tại với `data_type = 'text'`, `is_nullable = 'YES'`, `column_default IS NULL`, và không có index/constraint ngoài dự kiến trên `source_id` (nếu khác thuộc tính, dừng để xử lý riêng; không bỏ qua).
--     3. Cập nhật & kiểm tra Copy Job (vẫn giữ lịch dừng): chế độ upsert theo `poi_id`, map tường minh theo tên cột (thêm `source_id`, vì `ADD COLUMN` đặt cột ở cuối bảng), tiếp tục loại trừ 6 cột CDN PG-only (`cover_cdn_url`, `cover_file_id`, `cover_blur_hash`, `cover_width_px`, `cover_height_px`, `cover_mime_type`), `ingestion_ts`, và 5 cột gold-only (`old_address`, `price_level`, `price_min`, `price_max`, `load_origin`).
--     4. Vì task này không sửa Gold nên `row_hash` và `updated_at` trên `gld_srv_poi_info` không đổi; chạy Copy Job incremental bình thường sẽ để `source_id` NULL trên các dòng cũ. Bắt buộc reset watermark / full re-read ở chế độ upsert theo `poi_id` (TUYỆT ĐỐI KHÔNG truncate, overwrite, delete+insert hay pre-copy script vì sẽ xóa 6 cột CDN PG-only và `ingestion_ts`; ưu tiên upsert theo lô / điều kiện `IS DISTINCT FROM` nếu sink hỗ trợ). Nếu lượt full re-read lỗi giữa chừng, upsert theo `poi_id` là lũy đẳng (một phần dòng có `source_id`, phần còn lại vẫn NULL): chỉ tiến watermark sau khi commit toàn bộ đích và chạy lại từ watermark đã reset tới khi P9 báo 0 sai lệch.
--     5. Chạy 1 chu kỳ Copy Job (chạy tay khi lịch vẫn đang dừng), sau đó chạy `VACUUM (ANALYZE) apps.srv_poi_info;` (kiểm tra `pg_stat_user_tables` dead tuples sau đợt rewrite toàn bảng), rồi đối chiếu parity giữa `lh_vv_gold.dbo.gld_srv_poi_info` và `apps.srv_poi_info` (P9): `COUNT(*) FILTER (WHERE NULLIF(btrim(source_id, E' \t\n\r\u00A0'), '') IS NOT NULL) > 0` (bác bỏ false-green `0 == 0`), số dòng non-blank/null khớp P1 và sai lệch mức dòng theo so sánh an toàn NULL (`IS NOT DISTINCT FROM` / `<=>`) = 0; đồng thời chạy lại P6 xác nhận cả 6 cột CDN PG-only (`cover_cdn_url`, `cover_file_id`, `cover_blur_hash`, `cover_width_px`, `cover_height_px`, `cover_mime_type`) VÀ `ingestion_ts` (cùng digest CDN) không đổi (chỉ tính các dòng không bị CDN uploader ghi mới nếu uploader không tạm dừng) rồi mới bật lại lịch Copy Job, `PL_VV_TRANS_SLV_TO_GLD_30M`, và CDN uploader.
--     6. Chỉ deploy image API mới sau khi bước 2 xác nhận cột `source_id text` (`is_nullable = 'YES'`, `column_default IS NULL`) đã tồn tại trên PostgreSQL (với `ddl-auto: none`, deploy trước migration sẽ boot xanh `/actuator/health` nhưng lỗi HTTP 500 trên mọi truy vấn đọc `srv_poi_info`).
--   Rollback: deploy lại image API cũ trước (API cũ bỏ qua cột thừa), sau đó gỡ `source_id` khỏi mapping Copy Job; KHÔNG chạy `DROP COLUMN` khi API mới đang chạy (gây HTTP 500 trên mọi endpoint đọc `srv_poi_info`); giữ nguyên cột nullable trên PostgreSQL. Lưu ý khi rollback và roll-forward: (a) KHÔNG khôi phục toàn bảng từ `apps.srv_poi_info_bak_20261230` sau khi đã có lượt ghi mới từ Copy Job hoặc CDN uploader vì sẽ ghi đè metadata CDN và `ingestion_ts` mới hơn (chỉ khôi phục chọn lọc 6 cột CDN hoặc chạy lại CDN uploader theo CAS); (b) mọi dòng được chèn/cập nhật trong lúc gỡ `source_id` khỏi mapping sẽ còn `source_id` NULL, nên khi roll-forward lại bắt buộc lặp lại bước 4 (reset watermark / full re-read) và đối chiếu P9.
-- DB đã có bảng trước 20261231-add-partner-id-poi-info:
--   `partner_id` lấy từ `slv_pn_business_services.partner_id` -> `slv_poi_entity_non_enrich.partner_id` (partner passthrough, google/khác là NULL) -> `gld_srv_poi_info.partner_id` -> đồng bộ 1-1 sang `apps.srv_poi_info.partner_id` (`text`, nullable) và entity `SrvPoiInfo`, KHÔNG expose trên REST API (D-02). Luồng Legacy INIT (`NB_SETUP_LEGACY_GOLD_POI`) nạp `partner_id` từ `poi_master.partner_id` dòng `vi_key` (chỉ partner, trim chuỗi rỗng -> NULL, chặn sentinel `__debezium_unavailable_value` trước ghi đầu tiên) cho các dòng `load_origin = 'LEGACY_INIT'`.
--   Thứ tự triển khai (tạm dừng toàn bộ lịch ghi gồm Copy Job, `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00`, `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, và tạm dừng external CDN uploader trước bước 1; GIỮ DỪNG toàn bộ tới khi hoàn tất bước 6):
--     1. Xác nhận migration `20261229_01_backfill_gld_srv_poi_info_source_id` đã `APPLIED` trên `lh_vv_ctrl.dbo.ctrl_mng_migration_history` (tránh lỗi `UNPROVEN_HASH` về sau), ghi nhận baseline P1–P8 trên Fabric (đặc biệt `partner_id` kiểu `string` trên `slv_pn_business_services` và `poi_master`, số dòng non-blank `filled > 0`, kiểm tra `brz_poi_changes_events_ver2` và `slv_poi_change_field_override` không có sự kiện `partner_id` cũ (P6), và xác nhận `spark.sql.jsonGenerator.ignoreNullFields = true` (P7) trước khi chạy node), kiểm tra trigger `trg_srv_poi_info_invalidate_cdn`, view phụ thuộc và transaction dài trên PostgreSQL (P9), chụp baseline đủ 6 cột CDN PG-only (`cover_cdn_url`, `cover_file_id`, `cover_blur_hash`, `cover_width_px`, `cover_height_px`, `cover_mime_type`) cùng `ingestion_ts`, và tạo ảnh chụp sao lưu an toàn khi chạy lại: `CREATE TABLE IF NOT EXISTS apps.srv_poi_info_bak_20261231 AS TABLE apps.srv_poi_info;` (đối chiếu `COUNT(*)` khớp `apps.srv_poi_info`; lưu ý `AS TABLE` không sao chép PK/index/trigger và khi retry phải giữ nguyên ảnh chụp gốc, không ghi đè).
--     2. Chạy migration tay trên PostgreSQL trước khi cập nhật Copy Job và trước khi deploy API mới (an toàn khi API cũ đang chạy):
--          BEGIN;
--          SET LOCAL lock_timeout = '5s';
--          ALTER TABLE apps.srv_poi_info ADD COLUMN IF NOT EXISTS partner_id text;
--          COMMIT;
--        Kiểm tra `information_schema.columns` (`table_schema = 'apps'`, `table_name = 'srv_poi_info'`, `column_name = 'partner_id'`) xác nhận `data_type = 'text'`, `is_nullable = 'YES'`, `column_default IS NULL`, và không có index/constraint ngoài dự kiến trên `partner_id`.
--     3. Chạy `NB_APPLY_CATALOG` (`p_apply = 'false'` rồi `'true'`) để thêm `partner_id STRING` (nullable) vào `lh_vv_silver.dbo.slv_poi_entity_non_enrich` và `lh_vv_gold.dbo.gld_srv_poi_info`; đồng thời triển khai bản mới `NB_EXTRACT_POI_CHANGES_BRZ_TO_SLV`, `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_GLD_SRV_POI_INFO` (từ `dist/fabric/notebooks/`) và `NB_SETUP_LEGACY_GOLD_POI` (từ `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`).
--     4. Cập nhật & kiểm tra Copy Job (vẫn giữ lịch dừng; sau bước 3 để SQL Analytics Endpoint đã có cột `partner_id` trên `gld_srv_poi_info`): chế độ upsert theo `poi_id`, map tường minh theo tên cột (thêm `partner_id`, vì `ADD COLUMN` đặt cột ở cuối bảng), tiếp tục loại trừ 6 cột CDN PG-only, `ingestion_ts`, và 5 cột gold-only (`old_address`, `price_level`, `price_min`, `price_max`, `load_origin`). TUYỆT ĐỐI KHÔNG truncate, overwrite hay delete+insert vì sẽ xóa 6 cột CDN PG-only và `ingestion_ts`.
--     5. Chạy `NB_SLV_POI_ENTITY_NON_ENRICH` với `p_force = 'true'` (`DRY_RUN` xác nhận `json_ignore_null_fields = 'true'` và Diff chỉ cập nhật dòng partner có `partner_id` non-null, 0 dòng google bị cập nhật, rồi `RUN`), sau đó chạy `NB_GLD_SRV_POI_INFO` (`DRY_RUN` xác nhận 0 dòng google bị cập nhật và `partner_id_filled > 0`, rồi `RUN`; nếu chạy lại gặp `NO_DATA` thì truyền `p_force = 'true'`). Với các dòng `load_origin = 'LEGACY_INIT'` cần nạp `partner_id` từ gold cũ `poi_master`, chạy `NB_SETUP_LEGACY_GOLD_POI` (`p_mode = 'PLAN'`, `p_prune_missing = 'false'`, kiểm tra `partner_id_filled_n > 0` và `partner_id_sentinel_n = 0`, rồi `p_mode = 'RUN'` kèm `p_pin_json` từ `PLAN`). Các notebook đều fail-closed nếu `spark.sql.jsonGenerator.ignoreNullFields <> 'true'`.
--     6. Chạy 1 chu kỳ Copy Job (nếu Copy Job incremental theo `updated_at` lỡ chạy trước khi thêm mapping cột thì bắt buộc reset watermark / full re-read ở chế độ upsert theo `poi_id`), sau đó chạy `VACUUM (ANALYZE) apps.srv_poi_info;` và kiểm tra `pg_stat_user_tables` dead tuples; rồi đối chiếu parity giữa `slv_pn_business_services` (live join), `slv_poi_entity_non_enrich`, `gld_srv_poi_info` và `apps.srv_poi_info`: `COUNT(*) FILTER (WHERE NULLIF(btrim(partner_id, E' \t\n\r\u00A0'), '') IS NOT NULL) > 0` (bác bỏ false-green `0 == 0` và chuỗi rỗng/khoảng trắng), khớp baseline P2/P3 (và `partner_id_filled_n` của `NB_SETUP_LEGACY_GOLD_POI` nếu chạy luồng INIT), sai lệch mức dòng theo `IS NOT DISTINCT FROM` = 0 (đối chiếu Silver với Gold giới hạn trong tập build — loại trừ dòng `LEGACY_INIT`/keep-owner ngoài `slv_poi_entity_non_enrich`; đối chiếu Gold với PG trên toàn bảng), và xác nhận cả 6 cột CDN PG-only cùng `ingestion_ts` không đổi (chỉ tính các dòng không bị CDN uploader ghi mới nếu uploader không tạm dừng); sau đó mới bật lại lịch Copy Job, các pipeline Fabric và CDN uploader.
--     7. Chỉ deploy image API mới sau khi bước 2 xác nhận cột `partner_id text` (`is_nullable = 'YES'`, `column_default IS NULL`) đã tồn tại trên PostgreSQL (với `ddl-auto: none`, deploy trước migration sẽ boot xanh `/actuator/health` nhưng lỗi HTTP 500 trên mọi truy vấn đọc `srv_poi_info`).
--   Rollback: deploy lại image API cũ trước (API cũ bỏ qua cột thừa), gỡ `partner_id` khỏi mapping Copy Job, rồi triển khai lại notebook node cũ nếu cần; KHÔNG chạy `DROP COLUMN` khi API mới đang chạy (gây HTTP 500); giữ nguyên cột nullable trên Delta và PostgreSQL. Lưu ý rollback: KHÔNG khôi phục toàn bảng từ `apps.srv_poi_info_bak_20261231` sau khi đã có lượt ghi mới từ Copy Job hoặc CDN uploader vì sẽ ghi đè metadata CDN và `ingestion_ts` mới hơn (chỉ khôi phục chọn lọc 6 cột CDN hoặc chạy lại CDN uploader theo CAS). Khi roll-forward lại lặp lại bước 5–6 (và reset watermark nếu có dòng chạy Copy Job trong lúc gỡ mapping).

BEGIN;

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

COMMIT;
