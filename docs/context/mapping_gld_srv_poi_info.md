Sau mỗi thay đổi nghiệp vụ của bảng trong file này, cùng task cập nhật file này trước review.

# Mapping GLD Service POI

## 1. Table: `gld_srv_poi_info`

Lakehouse.schema: `lh_vv_gold.dbo`.

### 1.1. Xử lý

- `SPEC.inputs`: `entity` = `slv_poi_entity_non_enrich`, `destination` = `slv_enr_poi_destination`, `multi_lang` = `slv_enr_poi_info_multi_lang`, `rating` = `slv_3p_poi_rating`, `review` = `slv_3p_poi_review`, `media` = `slv_poi_media_info`, `price` = `slv_3p_poi_price`, `overrides` = `slv_poi_change_field_override`. `required_inputs` = (`entity`,). `entity`, `destination`, `multi_lang` gọi `live_only=False`. `rating`, `review`, `media`, `price`, `overrides`: notebook không truyền `live_only` (chỉ dòng `deleted_at IS NULL`). `write_mode = MERGE`.
- `source_name` lấy từ `ent.source_name`. `DEST_COLS` không có `source_name`. Entity đã đổi bronze `sgm` thành `google` trước khi lọc, nên gold thấy các dòng đó là `google`.
- So khớp nguồn bằng `lower(trim(source_name))`. Dòng không phải `google` được giữ. Dòng `google` chỉ khi `poi_id` có trong cả `slv_enr_poi_destination` và `slv_enr_poi_info_multi_lang`.
- Sau lọc, LEFT JOIN `des` theo `poi_id`.
- D-SRV-22. `is_partner` = `coalesce(lower(trim(source_name)) = 'partner', false)`. Sau `_destination`, dòng destination còn lại gắn `_has_dest = true`. Không có dòng cùng `poi_id` khi `_has_dest` null sau LEFT JOIN. Dòng destination còn nhưng cột null vẫn `_has_dest` true, không thuộc nhánh này.
- Nhánh `is_partner` và `_has_dest` null: mỗi cột trong `DEST_COLS` trừ `poi_id` và `updated_at`, tên có trong `ENTITY_OUT_COLS` thì lấy `_e_<cột>` từ `slv_poi_entity_non_enrich` rồi cast về `des.dtypes`; tên không có thì null. Không đọc bảng khác. Không coalesce với destination.
- `ENTITY_OUT_COLS` là bản chép `OUT_COLS` của `NB_SLV_POI_ENTITY_NON_ENRICH`. `FROM_ENTITY` = tên `DEST_COLS[2:]` nằm trong `ENTITY_OUT_COLS`: `full_address`, `ward`, `city`, `lat`, `lng`. `street` không nằm trong `DEST_COLS`. Gold lấy `street` từ `slv_poi_entity_non_enrich.street` trên mọi dòng. Null trên nhánh partner chưa có destination: `destination_id`, `destination_portal_id`, `destination_name`, `district`, `country_code`, `postal_code`.
- Partner đã có dòng destination, Google, nguồn khác: `ward`, `district`, `city` lấy cột mới của `slv_enr_poi_destination`; null hoặc trim rỗng thì lấy `old_ward`, `old_district`, `old_city`. Cả hai trống thì null. Các cột destination còn lại vẫn 1-1. `operating_hours`, `holiday_exceptions`, `is_verified`, `is_recommended`, `is_bookable`, `rating_overall`, `rating_count`, `review_count`, `cover_id`, `cover_blob_url` không đổi.
- `destination_name` là chuỗi JSON của mảng `destinations.name`, kể cả phần tử null, cùng thứ tự. Extract `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV` ghi cột này. Gold copy 1-1. Partner chưa có dòng destination thì null.
- `destination_id` của silver là chuỗi JSON mảng `destinations[].strapi_document_id`, cùng thứ tự và vị trí null như `destination_name` (từ 26/11; trước đó là `destinations[].id`). Gold copy 1-1.
- `destination_portal_id` của silver là chuỗi JSON mảng `destinations[].id` (portal id), cùng thứ tự và vị trí null như `destination_id` và `destination_name`. Gold copy 1-1 và hỗ trợ override qua `slv_poi_change_field_override` (ADR-0010). Partner chưa có dòng destination thì null; dòng `LEGACY_INIT` mới chèn để NULL, còn dòng `LEGACY_INIT` đã có trên đích được bảo toàn `destination_portal_id` khi chạy lại `NB_SETUP_LEGACY_GOLD_POI` (`keep_cols=("destination_id", "destination_portal_id")`, `20261229-standardize-gold-init-environment` D-05).
- Lý do nghiệp vụ trong notebook: MISSING.
- Kiểu literal của cột entity trong notebook gold: MISSING. Notebook cast về `des.dtypes` của cột destination.
- `NB_CREATE_DDL` cell `srvpoipy` thêm `destination_id`, `country_code`, `postal_code`, `lat`, `lng` vào `slv_enr_poi_destination`. Gold lấy 1-1 các cột đó.
- Grain một dòng `poi_id`. MERGE theo `poi_id`. `poi_id` nguồn `slv_poi_entity_non_enrich` là `STRING`; DDL không ghi `NOT NULL`. Target `gld_srv_poi_info.poi_id` là `STRING NOT NULL`. `quality_gate` chặn khóa NULL.
- `des` nhiều dòng cùng `poi_id`: giữ dòng `updated_at` lớn nhất khi max duy nhất và không có `updated_at` null. Có `updated_at` null hoặc nhiều dòng cùng max thì dừng, không chọn dòng.
- `pl_name` hiện hành: `PL_VV_TRANS_SLV_TO_GLD_30M` (`plcadpy` đổi từ `PL_VV_TRANS_SLV_TO_GLD_30P`). `load_mode = RECOMPUTE`, `priority = 1`. Cạnh: `slv_poi_entity_non_enrich`, `slv_enr_poi_destination`, `slv_enr_poi_info_multi_lang`, `slv_3p_poi_rating`, `slv_3p_poi_review`, `slv_poi_media_info`, `slv_3p_poi_price` → `gld_srv_poi_info`, `nb_name = NB_GLD_SRV_POI_INFO`. Không gắn `PL_VV_TRANS_SLV_TO_ENR_15M`.
- `cover_id`, `cover_blob_url` (D-01): LEFT JOIN dòng `slv_poi_media_info` có `is_cover = true` cùng `poi_id`. `is_cover` do `with_cover` của `NB_SLV_POI_MEDIA_INFO` tính; notebook gold không tính lại. Mọi nguồn. [SỬA 13/12] 20261211-d13-label-code-contract (D-26): cover info không còn luôn trùng cover `gld_srv_poi_media_gallery`. Gallery chỉ chọn cover trong các ảnh có `blob_url` (`20261213-gld-gallery-cover-image`), còn info giữ dòng `is_cover` của silver, nên `cover_blob_url` có thể null hoặc rỗng dù `cover_id` có giá trị. Consumer (API Compact, feature) coi info "có cover" khi `cover_blob_url` khác rỗng; ngược lại lấy cover của `gld_srv_poi_media_gallery`. Không có dòng cover thì cả hai null, vẫn giữ một dòng `poi_id`. Hơn một dòng cover cho một `poi_id` thì dừng, không chọn dòng. Metric `cover_matched`. Không thuộc `required_inputs`.
- `is_active` ([SỬA 12/12] 20261212-gld-info-is-active-retention, thay hằng `true` của D-1): `build` đọc bản hiện tại của chính `gld_srv_poi_info` theo `poi_id` (kể cả dòng đã xoá mềm và dòng `LEGACY_INIT`). Đang `false` thì giữ `false`; dòng mới, `true` hoặc NULL thì `true`. Cột vẫn nằm trong `row_hash`. Metric `is_active_false_kept`; cảnh báo `is_active_no_prior_state` khi bảng đích chưa có hoặc rỗng.
  - Giới hạn (D-03): node không tự bật lại `true`, vì chưa có tín hiệu nguồn báo active. Gold cũ đổi cờ sau khi node đã sở hữu dòng thì gold mới không đổi theo; đưa về `false` bằng `actkeeppy` với pin mới. Sửa tay thành `true` được node giữ, nhưng lần APPLY sau đưa về `false`.
  - Backfill: cell `actkeeppy` của `NB_CREATE_DDL` đưa về `false` các POI cũ inactive có `load_origin` NULL; chỉ ghi `is_active`, `updated_at`. Lần chạy ép node kế tiếp cập nhật `row_hash` các dòng đó một lần.
  - Tạo lại hoặc làm rỗng bảng thì mất cờ. Khôi phục theo thứ tự: RUN `NB_SETUP_LEGACY_GOLD_POI`, APPLY `actkeeppy`, rồi mới chạy node. (Lưu ý: cell lịch sử `actkeeppy` trong `NB_CREATE_DDL` giữ ưu tiên cũ trước D-01.)
- Dòng `load_origin = LEGACY_INIT` (`NB_SETUP_LEGACY_GOLD_POI`): `is_recommended` và `is_active` lấy từ gold cũ, xem `mapping_legacy_gold_to_gld_srv.md` §1 dòng 26 và 28. Khi node ghi đè cùng `poi_id` (`load_origin` về NULL): `is_active = false` được giữ; `is_recommended` trở về quy tắc của node.
- `price_level`, `price_min`, `price_max`: LEFT JOIN 1-1 `slv_3p_poi_price` theo `poi_id`, mọi nguồn, không lọc `source_name`. Không có dòng thì null. Hơn một dòng cùng `poi_id` thì dừng, không chọn dòng. Giữ kiểu nguồn `int` và `decimal(18,2)`, có type guard. Metric `price_matched`. Không thuộc `required_inputs`.
- `old_address`, `price_level`, `price_min`, `price_max` chỉ ở gold (cùng `load_origin`). PostgreSQL và API không có các cột này, cùng `story`, `local_tips` và `review_summary` của `gld_srv_poi_multi_lang`. `source_id` lấy 1-1 từ `slv_poi_entity_non_enrich.source_id`, bắt buộc không NULL/không rỗng (`source_id_null` block_check + `QualityGateError` trước MERGE, kèm metric `source_id_filled` / `source_id_null`), miễn nhiễm với override `slv_poi_change_field_override` (bỏ qua `(entity='srv_poi_info', field_name='source_id')` trước `apply_field_overrides`, ghi cảnh báo `override_source_id_ignored`), và được đồng bộ 1-1 sang `apps.srv_poi_info.source_id` (`text`, nullable) cùng entity `SrvPoiInfo`, nhưng KHÔNG expose qua REST API (D-02). Do việc mở rộng sang PostgreSQL không thay đổi Gold `row_hash`/`updated_at`, các dòng hiện hữu cần Copy Job chạy reset watermark / full re-read ở chế độ upsert theo `poi_id` (xem ghi chú `20261230-add-source-id-srv-poi-info` trong `sql/postgres/gld_srv_serve.pg.sql`). `booking_status`, `booking_method`, `booking_url` lấy 1-1 từ `slv_poi_entity_non_enrich` (partner passthrough từ `slv_pn_business_services`, google/khác là NULL) và đồng bộ lên `apps.srv_poi_info` cho API `practical_info` (lồng trong object `booking`). `partner_id` lấy 1-1 từ `slv_poi_entity_non_enrich.partner_id` (partner passthrough từ `slv_pn_business_services.partner_id`, google/khác là NULL; block_check `partner_id_other_source` và `partner_id_toast_sentinel`, metric `partner_id_filled`), miễn nhiễm với override `slv_poi_change_field_override` (bỏ qua `(entity='srv_poi_info', field_name='partner_id')` trước `apply_field_overrides`, ghi cảnh báo `override_partner_id_ignored`), và được đồng bộ 1-1 sang `apps.srv_poi_info.partner_id` (`text`, nullable) cùng entity `SrvPoiInfo`, KHÔNG expose qua REST API (D-02); luồng Legacy INIT (`NB_SETUP_LEGACY_GOLD_POI`) nạp `partner_id` từ `poi_master.partner_id` dòng `vi_key` (chỉ partner, trim chuỗi rỗng -> NULL, chặn sentinel `__debezium_unavailable_value` trước ghi đầu tiên). Cả hai node silver và gold fail-closed (`ConfigError`) nếu `spark.sql.jsonGenerator.ignoreNullFields <> 'true'`, nên lần chạy đầu sau khi thêm cột chỉ đổi `row_hash` trên các dòng trong tập build (gồm cả dòng xoá mềm từ entity) có `partner_id` non-null (0 dòng google bị cập nhật).
- Backfill `source_id` cho các dòng hiện hữu đang NULL/rỗng (gồm `LEGACY_INIT` ngoài tập build và các dòng bị `NO_DATA` khi chưa chạy `p_force = 'true'` sau `ADD COLUMNS`): giữ tạm dừng lịch `PL_VV_TRANS_SLV_TO_GLD_30M` trong suốt cửa sổ rollout; chạy các truy vấn kiểm tra read-only P1–P9 (đặc biệt xác nhận P2 = 0 trên toàn bảng `slv_poi_entity_non_enrich` kể cả dòng soft-deleted và `SILVER_NULL_DELETED == 0` trước khi deploy `NB_SLV_POI_ENTITY_NON_ENRICH`, và kiểm tra dòng `sgm` nếu có); sau đó chạy migration `20261229_01_backfill_gld_srv_poi_info_source_id` qua `NB_MIGRATE_RUNNER` (`p_apply = 'false'` để kiểm tra phân lớp `FILLABLE_SILVER`, `FILLABLE_LEGACY_MAP`, các lớp chặn `SOURCE_MISMATCH`/`POI_ID_MISMATCH`/`SILVER_NULL_LIVE`/`ORPHAN_LIVE_BLOCKING`/`UNPROVEN_HASH`, rồi `p_apply = 'true'`; chạy lại qua `NB_MIGRATE_RUNNER` sau khi `APPLIED` trả `SKIPPED_ALREADY_APPLIED`, còn `apply_fn` với 0 ứng viên trả `NOOP` không tạo commit). Migration xử lý `source_id IS NULL OR trim(source_id) = ''`, chỉ cập nhật `(source_id, row_hash, updated_at)` theo `OUT_COLS`, giữ nguyên `is_active` (ADR-0005), `load_origin` và mọi cột nghiệp vụ khác. Giữ `PL_VV_TRANS_SLV_TO_GLD_30M` tạm dừng cho tới khi deploy xong `NB_SLV_POI_ENTITY_NON_ENRICH` và `NB_GLD_SRV_POI_INFO` mới từ `dist/fabric/notebooks/`, chạy `NB_GLD_SRV_POI_INFO` với `p_force = 'true'` (`DRY_RUN` rồi `RUN`), rồi mới bật lại lịch.
- `business_sector` và `business_category` là mã, không phải nhãn (20261211-d13-label-code-contract, thay ghi chú `business_category_code` của 20261210-amenity-consumer-cutover). Nhãn theo `lang` nằm ở `gld_srv_poi_multi_lang.business_sector_label` / `business_category_label`.
  - Dòng node: `business_sector` = entity `business_sector` (đã là mã từ điển hoặc `other`, D-07). `business_category` = entity `business_category_code` (D-92/D-97: mã place type khớp; không khớp thì bằng mã ngành). `ENT_COLS[4]` = `business_category_code` alias `business_category`; không còn cột `business_category_code` cuối `ENT_COLS`/`OUT_COLS`.
  - Dòng `LEGACY_INIT` (`NB_SETUP_LEGACY_GOLD_POI`): `business_category` = mã tính theo AD-9 option A (D-07 task cutover) rồi bỏ cột mã. `business_sector` = `lower(trim(poi_master.business_sector))` của dòng được chọn, rỗng thì NULL (A-3, D-10), cùng chuẩn hoá tra D-07 dùng, nên `info.business_sector` và `amenity.business_sector` cùng mã từ điển. PLAN báo `summary.info.category_code.sector_normalized_n`.
  - Không bảng gold info, `OUT_COLS`, đầu ra legacy hay `apps.srv_poi_info` nào có cột `business_category_code`. Bảng đích còn cột này thì node và legacy dừng: chạy `d13py` của `NB_CREATE_DDL` (sao lưu `_bak_20261211`, tạo lại bảng, `business_category` ← `business_category_code` cũ). `row_hash` cũ được giữ, nên lần chạy kế tiếp tính lại mọi dòng đúng một lần.
  - PostgreSQL: Phase B `ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code`; `apps.srv_poi_info.business_category` đổi từ nhãn sang mã ở chu kỳ Copy Job đầu tiên, nên API mới (T3) phải deploy trước khi bật Copy Job.
- `ENTITY_OUT_COLS` theo `OUT_COLS` mới của entity: bỏ `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`; thêm `business_category_code` sau `business_category`. `ENTITY_OUT_COLS` vẫn chép entity, nên vẫn có `business_category_code`. `FROM_ENTITY` không đổi (`full_address`, `ward`, `city`, `lat`, `lng`).

### 1.6 Grain và địa chỉ đã chốt — 20261116-enr-lang-destination-from-bronze

Người dùng chốt ngày 2026-11-16. §1.1 và §1.2 theo notebook sau task này.

- `slv_enr_poi_destination`: một dòng cho `poi_id`. MERGE theo `poi_id`. `version` không nằm trong khoá. Cùng khoá thì giữ `version` lớn hơn; bằng `version` thì giữ `EventProcessedUtcTime` lớn hơn.
- `gld_srv_poi_info.street` lấy từ `slv_poi_entity_non_enrich.street`.
- Có dòng destination: `ward` lấy `slv_enr_poi_destination.ward`, null hoặc trim rỗng thì `old_ward`. `district` lấy `district`, null hoặc trim rỗng thì `old_district`. `city` lấy `city`, null hoặc trim rỗng thì `old_city`.
- `gld_srv_poi_info.full_address` ghép bằng `, ` (phẩy và một dấu cách). Một field null, hoặc `house_number` hay `street` chỉ còn khoảng trắng sau trim, thì bỏ cả nhóm. Nhóm 1: `house_number` + `street` + `formatted_address`. Nhóm 2: `house_number` + `street` + `ward_with_type` + `city_with_type`. Nhóm 3: `slv_enr_poi_destination.full_address`. Ba nhóm chỉ áp khi có dòng destination. Không có dòng destination thì giữ `full_address` của `slv_poi_entity_non_enrich`.
- `gld_srv_poi_info.old_address` (D-OLD-ADDR): cùng luật bỏ nhóm. Có dòng destination: nhóm 1 `house_number` + `street` + `old_formatted_address`; nhóm 2 `house_number` + `street` + `old_ward_with_type` + `old_city_with_type`; nhóm 3 `slv_enr_poi_destination.full_address`. Không có dòng destination thì null, kể cả partner. Không lấy `full_address` của entity. Metric `old_address_g1`, `old_address_g2`, `old_address_g3`, `old_address_null`.

### 1.2. Field Mapping

| Source Field | Data Type | Transform | Target Field |
|---|---|---|---|
| slv_poi_entity_non_enrich.poi_id | string | transform 1-1 | poi_id |
| slv_poi_entity_non_enrich.poi_name | string | transform 1-1 | poi_name |
| slv_poi_entity_non_enrich.source_name | string | transform 1-1 | source_name |
| slv_poi_entity_non_enrich.source_id | string | transform 1-1 từ slv_poi_entity_non_enrich.source_id; đồng bộ 1-1 sang `apps.srv_poi_info.source_id` (`text`, nullable, không expose trên REST API); QG block `source_id_null`, miễn nhiễm override (`override_source_id_ignored`); Legacy (`NB_SETUP_LEGACY_GOLD_POI`) nạp từ `mp["source_id"]` kèm guard `source_id_null_n == 0`; dòng hiện hữu đang NULL backfill qua `20261229_01_backfill_gld_srv_poi_info_source_id` | source_id |
| slv_poi_entity_non_enrich.business_sector | string | transform 1-1 (mã ngành). Legacy: lower(trim(poi_master.business_sector)), rỗng thì null | business_sector |
| slv_poi_entity_non_enrich.business_category_code | string | transform 1-1 (mã loại, không phải nhãn). Legacy: mã AD-9 option A | business_category |
| slv_poi_entity_non_enrich.types_json | string | transform 1-1 | subcategory_tags |
| slv_enr_poi_destination.destination_id | string | partner chưa có dòng destination: null; còn lại transform 1-1. Giá trị là strapi_document_id theo silver | destination_id |
| slv_enr_poi_destination.destination_portal_id | string | partner chưa có dòng destination: null; còn lại transform 1-1. Giá trị là chuỗi JSON mảng destinations[].id (portal id) theo silver | destination_portal_id |
| slv_enr_poi_destination.destination_name | string | partner chưa có dòng destination: null; còn lại chuỗi JSON mảng, cùng thứ tự, kể cả null | destination_name |
| slv_poi_entity_non_enrich.full_address khi không có dòng destination; khi có dòng destination: house_number + street + formatted_address, rồi house_number + street + ward_with_type + city_with_type, rồi slv_enr_poi_destination.full_address | string | Có dòng destination: coalesce ba nhóm, nối bằng `, `. Field null hoặc house_number/street chỉ còn khoảng trắng thì bỏ cả nhóm. Không có dòng destination: 1-1 từ entity. Không coalesce | full_address |
| house_number + street + old_formatted_address, rồi house_number + street + old_ward_with_type + old_city_with_type, rồi slv_enr_poi_destination.full_address; house_number và street từ slv_poi_entity_non_enrich | string | Chỉ gold (D-OLD-ADDR). Có dòng destination: coalesce ba nhóm, nối bằng `, `. Field null hoặc house_number/street chỉ còn khoảng trắng thì bỏ cả nhóm. Không có dòng destination: null, kể cả partner. Không lấy full_address của entity | old_address |
| slv_poi_entity_non_enrich.street | string | 1-1 trên mọi dòng. Không đọc slv_enr_poi_destination.street | street |
| slv_enr_poi_destination.ward, rồi old_ward; partner chưa có dòng destination: slv_poi_entity_non_enrich.ward | string | Có dòng destination: coalesce sau trim. Null hoặc trim rỗng thì old_ward. Partner chưa có dòng destination: 1-1 từ entity, cast des.dtypes | ward |
| slv_enr_poi_destination.district, rồi old_district | string | Có dòng destination: coalesce sau trim. Null hoặc trim rỗng thì old_district. Partner chưa có dòng destination: null | district |
| slv_enr_poi_destination.city, rồi old_city; partner chưa có dòng destination: slv_poi_entity_non_enrich.city | string | Có dòng destination: coalesce sau trim. Null hoặc trim rỗng thì old_city. Partner chưa có dòng destination: 1-1 từ entity, cast des.dtypes | city |
| slv_enr_poi_destination.country_code | string | partner chưa có dòng destination: null; còn lại transform 1-1 | country_code |
| slv_enr_poi_destination.postal_code | string | partner chưa có dòng destination: null; còn lại transform 1-1 | postal_code |
| slv_enr_poi_destination.lat; partner chưa có dòng destination: slv_poi_entity_non_enrich.lat | Double | partner chưa có dòng destination: 1-1 từ entity, cast des.dtypes; còn lại transform 1-1. Không coalesce | lat |
| slv_enr_poi_destination.lng; partner chưa có dòng destination: slv_poi_entity_non_enrich.lng | Double | partner chưa có dòng destination: 1-1 từ entity, cast des.dtypes; còn lại transform 1-1. Không coalesce | lng |
| slv_poi_entity_non_enrich.phone | string | transform 1-1 | phone |
| slv_poi_entity_non_enrich.email | string | transform 1-1 | email |
| slv_poi_entity_non_enrich.website_url | string | transform 1-1 | website_url |
| slv_poi_entity_non_enrich.operating_status | string | transform 1-1 | operating_status |
| is_verified | boolean | null | is_verified |
| is_recommended | boolean | true khi lower(trim(source_name)) = 'partner'; null hoặc nguồn khác thì false | is_recommended |
| is_bookable | boolean | null | is_bookable |
| | boolean | false khi dòng hiện có của gld_srv_poi_info đang false; còn lại true. Không đọc nguồn, không theo deleted_at | is_active |
| slv_poi_entity_non_enrich.booking_status | string | transform 1-1 (partner từ slv_pn_business_services; google/khác là null). Legacy (`NB_SETUP_LEGACY_GOLD_POI`): từ `poi_master.booking_status` dòng `vi_key` (chỉ partner, trim rỗng -> null, chặn Debezium sentinel) | booking_status |
| slv_poi_entity_non_enrich.booking_method | string | transform 1-1 (partner từ slv_pn_business_services; google/khác là null). Legacy (`NB_SETUP_LEGACY_GOLD_POI`): từ `poi_master.booking_method` dòng `vi_key` (chỉ partner, trim rỗng -> null, chặn Debezium sentinel) | booking_method |
| slv_poi_entity_non_enrich.booking_url | string | transform 1-1 (partner từ slv_pn_business_services; google/khác là null). Legacy (`NB_SETUP_LEGACY_GOLD_POI`): từ `poi_master.booking_url` dòng `vi_key` (chỉ partner, trim rỗng -> null, chặn Debezium sentinel) | booking_url |
| slv_poi_entity_non_enrich.partner_id | string | transform 1-1 (partner passthrough từ `slv_pn_business_services.partner_id`; google/khác là null; block_check `partner_id_other_source` và `partner_id_toast_sentinel`; miễn nhiễm override `override_partner_id_ignored`); đồng bộ 1-1 sang `apps.srv_poi_info.partner_id` (`text`, nullable, không expose trên REST API). Legacy (`NB_SETUP_LEGACY_GOLD_POI`): từ `poi_master.partner_id` dòng `vi_key` (chỉ partner, trim chuỗi rỗng -> null, chặn Debezium sentinel trước ghi đầu tiên) | partner_id |
| slv_poi_entity_non_enrich.opening_hours_text | string | Google theo mục 1.3; partner theo mục 1.5 | operating_hours |
| slv_poi_entity_non_enrich.holiday_exceptions | string | transform 1-1 | holiday_exceptions |
| slv_3p_poi_rating.rating_overall | decimal(4,2) | transform 1-1 | rating_overall |
| slv_3p_poi_rating.rating_count | integer | transform 1-1 | rating_count |
| slv_3p_poi_review | integer | count review theo poi_id | review_count |
| slv_3p_poi_price.price_level | integer | Chỉ gold. LEFT JOIN theo poi_id, mọi nguồn; không có dòng thì null; hơn một dòng thì dừng | price_level |
| slv_3p_poi_price.price_min | decimal(18,2) | Chỉ gold. LEFT JOIN theo poi_id, mọi nguồn; không có dòng thì null; hơn một dòng thì dừng | price_min |
| slv_3p_poi_price.price_max | decimal(18,2) | Chỉ gold. LEFT JOIN theo poi_id, mọi nguồn; không có dòng thì null; hơn một dòng thì dừng | price_max |
| slv_poi_media_info.media_id | string | LEFT JOIN dòng is_cover = true cùng poi_id; không có dòng thì null | cover_id |
| slv_poi_media_info.blob_url | string | cùng dòng cover với cover_id, transform 1-1; không có dòng thì null; có thể rỗng, không luôn trùng cover gallery | cover_blob_url |
| | timestamp | field hệ thống | created_at |
| | timestamp | field hệ thống | updated_at |

`rating_overall`, `rating_count`, `review_count`: `slv_3p_poi_rating` và `slv_3p_poi_review` LEFT JOIN qua `poi_id`, chỉ điền cho dòng `source_name` google (lower/trim). Dòng partner và dòng không khớp để NULL, vẫn giữ `poi_id`. `review_count` = `COUNT(*)` theo `poi_id`, kể cả `review_id` NULL; không coalesce 0. `slv_3p_poi_rating` có hơn một dòng cho một `poi_id` thì dừng, không chọn dòng. `rating_count`, `review_count` ngoài miền INT (`-2147483648` đến `2147483647`) thì dừng.

### 1.3. Operating Hours Transform

**Source Field:** `slv_poi_entity_non_enrich.opening_hours_text`

**Data Type:** `string`

**Target Field:** `operating_hours`

**Xử lý lại key-value với rule sau:**

Nguồn Google:

1. Nguồn `day_of_week`: 0 = Chủ Nhật, 1 = Thứ Hai, 2 = Thứ Ba, 3 = Thứ Tư, 4 = Thứ Năm, 5 = Thứ Sáu, 6 = Thứ Bảy. Số trên JSON đích: 0 thành 7, các số 1–6 giữ nguyên.

2. `label` theo đúng ngày đó. Số nguồn và số đích là cùng một ngày: 1 = Thứ Hai, 2 = Thứ Ba, 3 = Thứ Tư, 4 = Thứ Năm, 5 = Thứ Sáu, 6 = Thứ Bảy, 7 = Chủ Nhật.

3. `is_open_all_day`:
   - 3.1. `is_open_all_day = true` nếu `opening_hours_text` có dạng:
     ```json
     [{"open_hour":0,"open_minute":0,"day_of_week":0}]
     ```
   - 3.2. Còn lại là `is_open_all_day = false`.
   - 3.3. Dạng 3.1 ra đủ bảy ngày như case 2: `is_open_all_day = true`, `is_closed = false`, không ghi `open_time`, `close_time`, `value`.

4. `open_time = open_hour` và `open_minute` (sample: nếu `"open_hour": 7` và `"open_minute": 0` -> `07:00`).

5. `close_time = close_hour` và `close_minute` (sample: nếu `"close_hour": 7` và `"close_minute": 0` -> `07:00`).

6. `"is_closed": true` nếu `day_of_week` thiếu một ngày; ngược lại là `false`.

7. `value` = `open_time` + ` - ` + `close_time` khi ngày mở. Ngày đóng: `value` = `Đóng cửa`, không ghi `open_time` và `close_time`. Đúng case 1.

8. `opening_hours_text` null thì `operating_hours` null.

9. Nhiều phần tử cùng một số `day_of_week`: xử lý đầy đủ, không gom. Mỗi phần tử nguồn thành một object đích, theo thứ tự trong mảng. `day_of_week` và `label` lặp lại. Ví dụ value:

```json
[
  {"day_of_week": 1, "label": "Thứ Hai", "value": "08:00 - 12:00", "open_time": "08:00", "close_time": "12:00", "is_open_all_day": false, "is_closed": false},
  {"day_of_week": 1, "label": "Thứ Hai", "value": "13:00 - 17:00", "open_time": "13:00", "close_time": "17:00", "is_open_all_day": false, "is_closed": false}
]
```

Ngày không có phần tử nào vẫn là một object đóng cửa, như case 1.

`close_day` không đọc. Nhánh cả ngày chỉ khi đúng một phần tử bằng `{"open_hour": 0, "open_minute": 0, "day_of_week": 0}` và mọi value là int.

Dừng, không ghi `operating_hours`, khi: `GOOGLE_INVALID_JSON`, `GOOGLE_NOT_ARRAY`, `GOOGLE_BAD_ELEMENT`, `GOOGLE_BAD_DAY`, `GOOGLE_BAD_TIME`. `source_name` sau `strip().lower()` không phải `google` hay `partner` thì dừng `SOURCE_NOT_GOOGLE_PARTNER`.

### 1.4. Operating Hours Examples

#### Case 1

**Trước:**

```json
[
  {
    "close_hour": 17,
    "close_day": 0,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 0
  },
  {
    "close_hour": 17,
    "close_day": 1,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 1
  },
  {
    "close_hour": 17,
    "close_day": 2,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 2
  },
  {
    "close_hour": 17,
    "close_day": 3,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 3
  },
  {
    "close_hour": 17,
    "close_day": 5,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 5
  },
  {
    "close_hour": 17,
    "close_day": 6,
    "open_hour": 8,
    "close_minute": 0,
    "open_minute": 0,
    "day_of_week": 6
  }
]
```

**Sau:**

```json
[
  {
    "day_of_week": 1,
    "label": "Thứ Hai",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  },
  {
    "day_of_week": 2,
    "label": "Thứ Ba",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  },
  {
    "day_of_week": 3,
    "label": "Thứ Tư",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  },
  {
    "day_of_week": 4,
    "label": "Thứ Năm",
    "value": "Đóng cửa",
    "is_open_all_day": false,
    "is_closed": true
  },
  {
    "day_of_week": 5,
    "label": "Thứ Sáu",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  },
  {
    "day_of_week": 6,
    "label": "Thứ Bảy",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  },
  {
    "day_of_week": 7,
    "label": "Chủ Nhật",
    "value": "08:00 - 17:00",
    "open_time": "08:00",
    "close_time": "17:00",
    "is_open_all_day": false,
    "is_closed": false
  }
]
```

#### Case 2

**Trước:**

```json
[
  {
    "open_hour": 0,
    "open_minute": 0,
    "day_of_week": 0
  }
]
```

**Sau:**

```json
[
  {
    "day_of_week": 1,
    "label": "Thứ Hai",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 2,
    "label": "Thứ Ba",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 3,
    "label": "Thứ Tư",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 4,
    "label": "Thứ Năm",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 5,
    "label": "Thứ Sáu",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 6,
    "label": "Thứ Bảy",
    "is_open_all_day": true,
    "is_closed": false
  },
  {
    "day_of_week": 7,
    "label": "Chủ Nhật",
    "is_open_all_day": true,
    "is_closed": false
  }
]
```

### 1.5. Operating Hours Transform — partner

**Source Field:** `slv_poi_entity_non_enrich.opening_hours_text`

Chuỗi này là object JSON, cùng path `$.policies.operating_hours` đã ghi vào entity. Probe `partner_hours_shape` (2026-10-24): 36 giá trị không null, toàn object. 33 object có bảy key `monday`, `tuesday`, `wednesday`, `thursday`, `friday`, `saturday`, `sunday`; mỗi key có `status` boolean và `hours` là mảng `{open_time, close_time}` kiểu string. 3 object chỉ có bảy `status`, không có `hours`. Probe không trả giá trị `status`, không trả độ dài mảng, không trả dạng chuỗi giờ. Rule không đọc `status`. Probe `partner_multi_hours` (2026-11-04, task 20261104-poi-review-src-and-partner-i18n): 8 dòng có `hours` dài 2, không dòng nào dài hơn 2.

JSON đích cùng dạng mục 1.4, thứ tự Thứ Hai → Chủ Nhật. Mỗi ngày một phần tử. Ngày có hai phần tử `hours` ra hai phần tử liền nhau.

| Key nguồn | day_of_week | label |
|---|---|---|
| monday | 1 | Thứ Hai |
| tuesday | 2 | Thứ Ba |
| wednesday | 3 | Thứ Tư |
| thursday | 4 | Thứ Năm |
| friday | 5 | Thứ Sáu |
| saturday | 6 | Thứ Bảy |
| sunday | 7 | Chủ Nhật |

- `opening_hours_text` null thì `operating_hours` null.
- Đúng một phần tử `hours`: `open_time` và `close_time` lấy nguyên chuỗi nguồn, không tách giờ/phút. `value` = `open_time` + ` - ` + `close_time`. `is_closed = false`. `is_open_all_day = false`.
- Đúng hai phần tử `hours`: ra hai object cùng `day_of_week`, mỗi object theo rule một phần tử ở trên, giữ thứ tự mảng nguồn (`hours[0]` rồi `hours[1]`), không sắp theo giờ, không ghép chuỗi. Ví dụ `monday` `08:00`–`09:00` và `11:00`–`22:00` ra hai object Thứ Hai `08:00 - 09:00` rồi `11:00 - 22:00`. Một phần tử sai kiểu thì dừng `PARTNER_BAD_HOURS`.
- Không có key ngày, không có `hours`, hoặc `hours` rỗng: cùng object ngày đóng của case 1. `is_closed = true`. `is_open_all_day = false`. `value` = `Đóng cửa`. Không ghi `open_time`, `close_time`.
- Hơn hai phần tử `hours` trong một ngày: dừng `PARTNER_MULTI_HOURS`, không chọn phần tử, không ghép chuỗi.
- JSON không đọc được: `PARTNER_INVALID_JSON`. Không phải object: `PARTNER_NOT_OBJECT`. Ngày không phải object: `PARTNER_BAD_DAY`. `hours` không phải list, hoặc `open_time` / `close_time` không phải string: `PARTNER_BAD_HOURS`.

---
