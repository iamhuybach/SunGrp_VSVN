# Mapping gold cũ sang năm bảng gold mới

Đích: `<p_target_ws>.lh_vv_gold.dbo`. Đây là mapping của lần init `NB_SETUP_LEGACY_GOLD_POI`. Nguồn cũ theo `p_scope` (D-12, 20261210-amenity-consumer-cutover): `gld` với đích `sgr_visitvn_prd_batch` đọc `sgr_visitvn_prd_batch.lh_vv_gold.dbo`; `gld` với đích khác đọc `sgr_visitvn_prd_batch` rồi gold cũ của đích, POI cũ có ở prd thắng và cùng `poi_id` mới thì prd thắng; `gld_init` đọc gold cũ của đích. Dòng `LEGACY_INIT` không còn trong nguồn bị xoá mềm; dòng map lệch nguồn được ghi lại, dòng map mất nguồn bị xoá cứng. Pipeline định kỳ vẫn đọc silver, không đọc bảng này.

Mỗi cột của năm bảng gold mới có một dòng. Cột ghi `Không nạp` là cột gold cũ không có giá trị tương ứng, nên dòng init để NULL. Lần chạy sau cập nhật dòng `load_origin = LEGACY_INIT` và không sửa dòng do pipeline ghi. Pipeline MERGE nhận dòng `LEGACY_INIT` của POI đã có silver, rồi giá trị của pipeline thay giá trị init.

`poi_id` mới không copy từ `poi_master.poi_id`. Bảng `gld_poi_legacy_id_map` tính nó từ `poi_master.source_id` và `poi_master.ingestion_source`:

| `ingestion_source` cũ | `source_name` mới | Công thức |
|---|---|---|
| `google` | `google` | `regexp_replace(md5(concat('google', source_id)), 8-4-4-4-12)` |
| `partner_portal` | `partner` | `regexp_replace(md5(concat(source_id, 'partner')), 8-4-4-4-12)` |

Thứ tự cột info, multi-lang và review theo `DESCRIBE` trên DEV ngày 2026-11-20. Amenity và media theo `AMENITY_COLS` và `MEDIA_COLS` trong `NB_CREATE_DDL`. Hai bảng đó không có `DESCRIBE` trong task này và có `load_origin` do cell `legacyidpy` thêm (`OWNER_TABLES`).

## 1. `gld_srv_poi_info` (41 cột)

`poi_id` mới có nhiều `poi_id` cũ `lang = vi` thì `vi_key` chọn một dòng: `created_at` mới hơn trước, `created_at` null xếp sau, cùng `created_at` thì `poi_id` cũ lớn hơn theo thứ tự chữ. Các `poi_id` cũ `lang = vi` còn lại vẫn có dòng trong `gld_poi_legacy_id_map` nhưng không ghi vào năm bảng. Cột info lấy từ dòng `poi_master` mà `vi_key` chọn, kể cả khi các lang khác lệch. `poi_id` mới không có dòng `lang = vi` thì lấy các dòng lang khác; dòng giống hệt gộp làm một, còn lệch thì notebook dừng trước MERGE vì khoá trùng. `old_address`, `price_level`, `price_min`, `price_max` lấy dòng `ai_enriched_poi` của dòng `vi_key`.

| # | Cột mới | Bảng cũ | Trường cũ | Cách lấy |
|---|---|---|---|---|
| 1 | `poi_id` | `poi_master` | `source_id`, `ingestion_source` | `poi_id` trên map |
| 2 | `poi_name` | `poi_master` | `poi_name` | Dòng `lang = vi`. Không có `vi` thì NULL |
| 3 | `source_name` | `poi_master` | `ingestion_source` | `google` giữ nguyên. `partner_portal` thành `partner` |
| 4 | `business_sector` | `poi_master` | `business_sector` | Cùng tên. Dòng `vi_key` |
| 5 | `business_category` | `poi_master` | `business_category` | Cùng tên. Dòng `vi_key` |
| 6 | `subcategory_tags` | `poi_master` | `subcategory_tags` | Giữ chuỗi. Dòng `vi_key` |
| 7 | `destination_id` | `poi_master` | `destination_ids` | Dòng `vi_key`. NULL, `[]` hoặc mảng chuỗi thì `to_json(from_json(.., array<string>))`; shape khác thì ghi nguyên chuỗi `destination_ids`. Không dừng. Dòng `LEGACY_INIT` đã có giữ `destination_id` cũ. Giá trị LEGACY_INIT nằm ngoài id portal; 1/24 giá trị trùng strapi_document_id (P-LEGDEST-1, 26/11). |
| 8 | `destination_name` | `poi_master` | `destination_names` | Nguyên chuỗi JSON, dòng `lang = vi` |
| 9 | `full_address` | `poi_detail` | `poi_address_json` | `$.full_address` |
| 10 | `old_address` | `ai_enriched_poi` | `address_line_2` | Dòng `ai_enriched_poi` của dòng legacy `lang = vi` mà `vi_key` chọn; không có thì NULL |
| 11 | `street` | `poi_detail` | `poi_address_json` | `$.address_line1` |
| 12 | `ward` | `poi_detail` | `poi_address_json` | `$.ward` |
| 13 | `district` | `poi_master` | `district` | Dòng `lang = vi`. Không có `vi` thì NULL |
| 14 | `city` | `poi_detail` | `poi_address_json` | `$.city` |
| 15 | `country_code` | `poi_detail` | `poi_address_json` | `$.country_code` |
| 16 | `postal_code` | `poi_detail` | `poi_address_json` | `$.postal_code` |
| 17 | `lat` | `poi_detail` | `poi_address_json` | `$.lat` |
| 18 | `lng` | `poi_detail` | `poi_address_json` | `$.lng` |
| 19 | `phone` | `poi_detail` | `poi_contact_json` | `$.phone` |
| 20 | `email` | `poi_detail` | `poi_contact_json` | `$.email` |
| 21 | `website_url` | `poi_detail` | `poi_contact_json` | `$.website_url` |
| 22 | `operating_status` | `poi_master` | `operating_status` | Cùng tên. Dòng `vi_key` |
| 23 | `is_verified` | `poi_master` | `is_verified` | Cùng tên. Dòng `vi_key` |
| 24 | `is_recommended` | `poi_master` | `is_recommended` | Cờ cũ của dòng `vi_key`. Cờ cũ NULL hoặc POI không có dòng `vi` thì `true` khi `source_name = partner`, còn lại `false`. Mỗi RUN ghi lại theo nguồn cho dòng `LEGACY_INIT` (20261211-legacy-gold-init-reconcile D-06 U6) |
| 25 | `is_bookable` | `poi_master` | `is_bookable` | Cùng tên. Dòng `vi_key` |
| 26 | `is_active` | `poi_master` | `is_active` | `false` khi bất kỳ dòng cũ nào (mọi lang) của POI có `is_active = false`; NULL coi là active. Dòng cũ thua `vi_key` hoặc thua ưu tiên nguồn không tính. Mỗi RUN ghi lại theo nguồn cho dòng `LEGACY_INIT`, nên sửa tay trên đích không bền khi nguồn cũ chưa đổi. Dòng do node ghi không đổi: node vẫn ghi `true`, chờ task D-13 (20261211-legacy-gold-init-reconcile D-04) |
| 27 | `operating_hours` | `poi_detail` | `poi_content_json` | `$.hours_weekday_text` |
| 28 | `holiday_exceptions` | `poi_detail` | `poi_opening_hours_json` | `$.holiday_exceptions` |
| 29 | `rating_overall` | `poi_master` | `rating_overall` | Dòng `vi_key`. Chỉ `google`. Cast `decimal(3,1)` sang `decimal(4,2)`. Partner để NULL |
| 30 | `rating_count` | `poi_rating` | `total_reviews` | Dòng `poi_rating` của `poi_id` cũ mà `vi_key` chọn. Chỉ `google`; partner NULL. Ngoài khoảng int thì dừng |
| 31 | `review_count` | `poi_review` | `review_id` | Số dòng `poi_review` của các `poi_id` cũ cùng `poi_id` mới, trừ `poi_id` cũ thua `vi_key`. Chỉ `google`; partner NULL |
| 32 | `price_level` | `ai_enriched_poi` | `price_level` | Dòng `lang = vi` mà `vi_key` chọn; không có thì NULL; int giữ INT |
| 33 | `price_min` | `ai_enriched_poi` | `price_min` | Dòng `lang = vi` mà `vi_key` chọn; không có thì NULL; int sang DECIMAL(18,2) |
| 34 | `price_max` | `ai_enriched_poi` | `price_max` | Dòng `lang = vi` mà `vi_key` chọn; không có thì NULL; int sang DECIMAL(18,2) |
| 35 | `cover_id` | `poi_detail` | `poi_media_json` | `$.cover.media_id` |
| 36 | `cover_blob_url` | `poi_detail` | `poi_media_json` | `$.cover.blob_url` |
| 37 | `row_hash` |  |  | Hash các cột nghiệp vụ lúc ghi. Không copy hash cũ |
| 38 | `created_at` |  |  | Thời điểm init. Không copy `poi_master.created_at` |
| 39 | `updated_at` |  |  | Thời điểm init. Không copy `poi_master.updated_at` |
| 40 | `deleted_at` |  |  | NULL |
| 41 | `load_origin` |  |  | Hằng `LEGACY_INIT` trên dòng init chèn |

## 2. `gld_srv_poi_multi_lang` (17 cột)

`lang` là `poi_master.lang` của đúng `poi_id` cũ. Nội dung lấy từ `poi_enrichment_display` cùng `poi_id` cũ. `poi_id` cũ `lang = vi` thua `vi_key` không ghi. Dòng giống hệt cùng (`poi_id`, `lang`) gộp làm một; còn lệch thì notebook dừng trước MERGE vì khoá trùng.

| # | Cột mới | Bảng cũ | Trường cũ | Cách lấy |
|---|---|---|---|---|
| 1 | `poi_id` | `poi_master` | `source_id`, `ingestion_source` | `poi_id` trên map |
| 2 | `lang` | `poi_master` | `lang` | Qua map |
| 3 | `poi_name` | `poi_master` | `poi_name` | Dòng legacy cùng lang |
| 4 | `source_name` | `poi_master` | `ingestion_source` | Qua map. Không lấy `poi_enrichment_display.ingestion_source` |
| 5 | `time_to_spend` | `poi_enrichment_display` | `time_to_spend` | Cùng tên |
| 6 | `best_time` | `poi_enrichment_display` | `best_time` | Cùng tên |
| 7 | `cost` | `poi_enrichment_display` | `cost` | Cùng tên, kiểu string |
| 8 | `description` | `poi_enrichment_display` | `description` | Cùng tên |
| 9 | `experience` | `poi_enrichment_display` | `experiences` | Đổi tên cột |
| 10 | `story` | `ai_enriched_poi` | `story` | Khớp `poi_id` cũ và `lang`; không tạo dòng mới |
| 11 | `local_tips` | `ai_enriched_poi` | `local_tips_or_neighborhood` | Khớp `poi_id` cũ và `lang`; không tạo dòng mới |
| 12 | `review_summary` | `ai_enriched_poi` | `ref_review_summary` | Khớp `poi_id` cũ và `lang` trên khóa của `poi_enrichment_display` và map; không thêm khóa. Chuỗi rỗng coi như NULL |
| 13 | `row_hash` |  |  | Hash lúc ghi |
| 14 | `created_at` |  |  | Thời điểm init |
| 15 | `updated_at` |  |  | Thời điểm init |
| 16 | `deleted_at` |  |  | NULL |
| 17 | `load_origin` |  |  | Hằng `LEGACY_INIT` trên dòng init chèn |

## 3. `gld_srv_poi_review` (15 cột)

Giữ `review_id` của `poi_review`. Không tính lại bằng sha2. Chỉ chèn khóa chưa có, và chỉ cập nhật dòng `load_origin = LEGACY_INIT`. Một dòng mỗi `review_id`: `rating_count` lớn hơn trước, bằng nhau thì `rating_overall` lớn hơn, null xếp sau. Review của `poi_id` cũ thua `vi_key` không ghi.

| # | Cột mới | Bảng cũ | Trường cũ | Cách lấy |
|---|---|---|---|---|
| 1 | `review_id` | `poi_review` | `review_id` | Giữ nguyên |
| 2 | `poi_id` | `gld_poi_legacy_id_map` | `poi_id` | Map theo `poi_review.poi_id` cũ |
| 3 | `rating_overall` | `poi_rating` | `overall` | Điểm của địa điểm, không phải điểm từng review |
| 4 | `rating_count` | `poi_rating` | `total_reviews` | Số review của địa điểm |
| 5 | `title` | `poi_review` | `title` | Giữ nguyên |
| 6 | `review_text` | `poi_review` | `review_text` | Giữ nguyên |
| 7 | `rating` | `poi_review` | `rating` | Điểm của review |
| 8 | `review_date` | `poi_review` | `review_date` | Ép string |
| 9 | `author_name` | `poi_review` | `reviewer_name` | Đổi tên |
| 10 | `source_name` | `poi_review` | `source` | Nếu `source` null thì lấy `source_name` của map |
| 11 | `row_hash` |  |  | NULL trên dòng init |
| 12 | `created_at` |  |  | Thời điểm init |
| 13 | `updated_at` |  |  | Thời điểm init |
| 14 | `deleted_at` |  |  | NULL |
| 15 | `load_origin` |  |  | Hằng `LEGACY_INIT` |

`ai_poi_review` không được ghép. `positive`, `negative`, `sentiment_score`, `awards_json`, `response_text`, `media_urls_json` không có cột mới.

## 4. `gld_srv_poi_amenity`

Nguồn là mọi chuỗi trong mảng `enum` của `poi_detail.amenities_json` (dòng `lang = vi`) và `poi_master.business_sector` cùng dòng đó. Inner join `{p_target_ws}.lh_vv_silver.dbo.slv_ref_dictionary_amenities` tại version pin, dòng `deleted_at IS NULL` và `is_category = false`, cùng `source_name` và cùng ngành (`business_sector_code`, không phân biệt hoa thường). Ba cách khớp, không phân biệt hoa thường:

- Chuỗi enum khớp `enum_map_value` khi `map_type` khác `gg_bool`.
- Chuỗi enum khớp `enum_label` của dòng `lang` `en` hoặc `vi`.
- Giá trị `true` khớp `enum_map_value` của dòng `map_type = gg_bool` bằng khoá lá của đường dẫn JSON, ví dụ `freeStreetParking` của `parkingOptions.freeStreetParking`.

Mỗi giá trị khớp mở rộng ra mọi `lang` đang có trong từ điển. Khoá là (`poi_id`, `amenity_group`, `amenity`, `lang`). Một khoá có nhiều bộ giá trị thì không ghi khoá đó (`label_drop_n`). Giá trị chỉ có ở dòng en/ko không được đọc. Chỉ cập nhật dòng `LEGACY_INIT`.

| Cột mới | Bảng cũ | Trường cũ | Cách lấy |
|---|---|---|---|
| `poi_id` | `gld_poi_legacy_id_map` | `poi_id` | Map của dòng `vi_key` |
| `business_sector` | `slv_ref_dictionary_amenities` | `business_sector_code` | Dòng từ điển khớp |
| `category_group` | `slv_ref_dictionary_amenities` | `category_group_code` | Dòng từ điển khớp |
| `amenity_group` | `slv_ref_dictionary_amenities` | `enum_group_code` | Dòng từ điển khớp |
| `amenity` | `slv_ref_dictionary_amenities` | `enum_code` | Dòng từ điển khớp |
| `lang` | `slv_ref_dictionary_amenities` | `lang` | Mọi `lang` của giá trị khớp |
| `category_group_label` | `slv_ref_dictionary_amenities` | `category_group` | Theo `lang` |
| `amenity_group_label` | `slv_ref_dictionary_amenities` | `amenity_group` | Theo `lang` |
| `amenity_label` | `slv_ref_dictionary_amenities` | `enum_label` | Theo `lang` |

Cột kỹ thuật: `row_hash` tính trên cột nghiệp vụ, `created_at` và `updated_at` là thời điểm chạy, `deleted_at` NULL, `load_origin = LEGACY_INIT`. Enum không có trong từ điển thì không ghi.

## 5. `gld_srv_poi_media_gallery` (16 cột)

Nguồn là `poi_detail.poi_media_json` của mọi dòng cũ có trong map (mọi lang; trừ dòng thua `vi_key` hoặc thua ưu tiên nguồn): `cover` và từng phần tử `gallery`. Một dòng mỗi (`media_id`, `poi_id`). Một khoá có hai `blob_url` thì RUN dừng trước mọi ghi (`blob_conflict_n`). `cover_id` và `cover_blob_url` của info vẫn lấy từ dòng `vi_key`, nên NULL ở POI có cover lấy từ en/ko (`cover_from_non_vi_n`) (20261211-legacy-gold-init-reconcile D-06 U1, D-08). Bảng có `load_origin`. Init ghi `LEGACY_INIT`. Dòng đã ghi trước khi có cột được đánh dấu lại khi `row_hash` khớp payload init. Dòng pipeline (`load_origin` null và `row_hash` khác) không bị sửa. `NB_GLD_SRV_POI_MEDIA_GALLERY` dùng `run_node`, nên khi cột có trên bảng thì RECOMPUTE không xóa mềm dòng `LEGACY_INIT`.

| # | Cột mới | Bảng cũ | Trường cũ | Cách lấy |
|---|---|---|---|---|
| 1 | `media_id` | `poi_detail` | `poi_media_json` | `cover.media_id` hoặc `gallery[].media_id` |
| 2 | `poi_id` | `gld_poi_legacy_id_map` | `poi_id` | Map của dòng cũ chứa media |
| 3 | `source_name` | `gld_poi_legacy_id_map` | `source_name` | Cùng dòng map |
| 4 | `photo_api_uri` |  |  | Không nạp. JSON cũ không có |
| 5 | `display_order` |  |  | Không nạp. JSON cũ không có |
| 6 | `width_px` |  |  | Không nạp. JSON cũ không có |
| 7 | `height_px` |  |  | Không nạp. JSON cũ không có |
| 8 | `photographer` |  |  | Không nạp. JSON cũ không có |
| 9 | `blob_url` | `poi_detail` | `poi_media_json` | `cover.blob_url` hoặc `gallery[].blob_url`. Không lấy max; hai `blob_url` cho cùng khoá thì RUN dừng trước mọi ghi |
| 10 | `thumbnail_url` |  |  | Không nạp. JSON cũ không có |
| 11 | `is_cover` | `poi_detail` | `poi_media_json` | Tối đa một cover mỗi POI: `cover` của dòng vi, không có thì en, ko, rồi lang khác; cùng lang thì `poi_id` cũ lớn hơn. Media đó là `true` kể cả khi cũng nằm ở `gallery`; `cover` của dòng không được chọn là `false` |
| 12 | `is_active` |  |  | Hằng `true` |
| 13 | `row_hash` |  |  | NULL trên dòng init |
| 14 | `created_at` |  |  | Thời điểm init |
| 15 | `updated_at` |  |  | Thời điểm init |
| 16 | `deleted_at` |  |  | NULL |

`poi_detail.poi_media_json` không được tách vào các cột media ở trên.

## Cột gold cũ không có dòng trong năm bảng

`poi_master`: `slug`, `short_description`, `short_address`, `destination_ids`, `destination_names`, `nearby_pois`, `version`, `event_id`, `ref_type`, `ref_business_sector`, `partner_id`, `poi_group_id`, `is_enrichable`, `created_at`, `updated_at`.

`poi_enrichment_display`: `display_id`, `enrichment_id`, `poi_id`, `poi_name`, `display_category`, `experiences`, `enrichment_job_id`, `validation_status`, `display_generated_at`, `is_current`, `created_at`, `updated_at`, `ingestion_source`. `poi_id` và `lang` của bảng này chỉ dùng để khớp dòng, không ghi sang cột đích riêng.

Không đọc để nạp: `poi_detail`, `poi_review`, `poi_rating`, `ai_poi`, `ai_poi_rating`, `ai_poi_review`, `poi_address_enrichment_staging`.

`ai_enriched_poi`: chỉ đọc `poi_id`, `lang`, `address_line_2`, `price_level`, `price_min`, `price_max`, `story`, `local_tips_or_neighborhood`, `ref_review_summary` tại version pin. Cột khác không nạp.

## Sandbox gld_init_*

`NB_SETUP_LEGACY_GOLD_POI` với `p_scope = gld_init` áp dụng đúng mapping này (D-12 gộp `NB_SETUP_GLD_INIT_LEGACY_POI`). Đích là `<p_target_ws>.lh_vv_gold.dbo.gld_init_*`, cùng cột với bảng gốc. Từ điển là `<p_target_ws>.lh_vv_silver.dbo.slv_ref_dictionary_amenities`. Không pipeline nào đọc hoặc ghi các bảng này.
