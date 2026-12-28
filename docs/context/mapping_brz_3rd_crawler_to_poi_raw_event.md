# Mapping & Runbook: Bronze DEV (`brz_3rd_crawler_poi_stream`) -> Staging (`brz_init_*_3rd_crawler_poi_stream`) -> Bronze Target (`poi_raw_event`, DEV / STG / PRD)

Tài liệu mapping & vận hành chính thức cho luồng migration Bronze 3rd-party POI đa môi trường (`20261216-brz-3rd-payload-dev-to-prod-migration` & `20261223-brz-3rd-crawler-env-migration`, Tier 2).

- **Nguồn DEV:** `sgr_visitvn_dev.lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream`
- **Các bảng Silver DEV hỗ trợ làm giàu & lọc:**
  - `sgr_visitvn_dev.lh_vv_silver.dbo.ref_poi_exclude_type` (DDL `catalog/tables/silver/ref_poi_exclude_type.yaml`, seed `lakehouse/migrations/20261217_01_seed_ref_poi_exclude_type.py`)
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_poi_entity_non_enrich`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_destination`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_info_multi_lang`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_ref_dictionary_amenities` (`lang = 'en'`, `source_name = 'google'`)
- **File mapping destination đa môi trường:** `catalog/seeds/destination_env_mapping.csv` (3,361 dòng `dev_destination_id` duy nhất; upload lên OneLake `Files/mapping/destination_env_mapping.csv` trên `sgr_visitvn_dev.lh_vv_bronze` hoặc nạp vào bảng Delta)
- **Ma trận ràng buộc cứng 1:1:1 theo `p_target_env` (`NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM` & `NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT`):**

| `p_target_env` | Bảng Staging (`sgr_visitvn_dev.lh_vv_bronze.dbo.<tbl>`) | Workspace Đích (`lh_vv_bronze.dbo.poi_raw_event`) | Base URL `poi_media[].blob_url` | Remap `destination_extra_infos[]` |
|---|---|---|---|---|
| `dev` | `brz_init_3rd_crawler_poi_stream` | `sgr_visitvn_dev` | `https://devvisitvnstsg01.blob.core.windows.net` | Giữ nguyên ID DEV |
| `stg` | `brz_init_stg_3rd_crawler_poi_stream` | `sgr_visitvn_stg` | `https://stgvisitvnstsg01.blob.core.windows.net` | Tra theo `destinationId == dev_destination_id` -> `(stg_destination_id, stg_strapi_id)` |
| `prd` | `brz_init_prd_3rd_crawler_poi_stream` | `sgr_visitvn_prd_batch` | `https://prdvisitvnstsg01.blob.core.windows.net` | Tra theo `destinationId == dev_destination_id` -> `(prd_destination_id, prd_strapi_id)` |

---

## 1. Quy tắc lọc, Deduplicate & Hai công thức định danh (Q1–Q4)

1. **Lọc đầu vào DEV (Q1):** Do bảng Bronze không có cột `EventProcessedUtcTime`, lọc bằng:
   - `lower(trim(source_name)) = 'sgm'`
   - `to_timestamp(crawled_at) > TIMESTAMP '2026-12-10 00:00:00'` (session Spark set `UTC` tường minh).
   - Loại bỏ dòng có `source_id IS NULL` hoặc rỗng.
   - Deduplicate về **1 dòng / `source_id`** theo `to_timestamp(crawled_at) DESC, event_id DESC` (`rn = 1`).
2. **Loại trừ bản ghi đã có ở môi trường đích (Q3):** `LEFT ANTI JOIN` theo `source_id` với `<target_ws>.lh_vv_bronze.dbo.poi_raw_event` tương ứng `p_target_env` (`sgr_visitvn_dev` cho `dev`, `sgr_visitvn_stg` cho `stg`, `sgr_visitvn_prd_batch` cho `prd`) để tránh ghi đè/trùng các POI đã tồn tại ở môi trường đích.
3. **Loại trừ theo `ref_poi_exclude_type` (Q4):**
   - Khớp chính xác (không substring match, `lower(trim(...))`) theo `primaryType` **HOẶC** bất kỳ phần tử nào trong `types[]` với tập `30` loại đang `is_active = true` và `source_name = 'google'` trong `ref_poi_exclude_type` (coalesce null-safe về `false` để giữ nguyên POI có `primaryType = NULL` như 125 POI mẫu nếu `types[]` không chạm tập loại trừ):
     `accounting`, `barber_shop`, `bicycle_store`, `body_piercing_shop`, `car_dealer`, `car_repair`, `cell_phone_store`, `dentist`, `doctor`, `electronics_store`, `fitness_center`, `funeral_home`, `furniture_store`, `gym`, `hair_removal_service`, `hardware_store`, `home_improvement_store`, `insurance_agency`, `karaoke`, `lawyer`, `moving_company`, `pilates_studio`, `real_estate_agency`, `recreation_center`, `sporting_goods_store`, `sports_club`, `storage`, `tattoo_parlor`, `veterinary_care`, `yoga_studio`.
   - Không chứa `establishment` hay `point_of_interest`; `karaoke_bar` và `video_karaoke` vẫn được giữ lại.
4. **Hai công thức định danh (Q2):**
   - **`silver_poi_id` (chỉ dùng join các bảng Silver DEV & seed `enrichmentId`):** `uuid_format(md5(concat('google', source_id)))` (chuẩn ADR-0002).
   - **`normalized_payload.poi_id` (chuẩn JSON PROD):** Java `UUID.nameUUIDFromBytes(('GOOGLE' + source_id).encode('utf-8'))` — MD5 16-byte set nibble version 3 (`0x30`) và RFC 4122 variant (`0x80`). *(Không tương đương với `uuid.uuid3(namespace, ...)` trong Python).*

---

## 2. Mapping 8 cột cấp bảng ngoài (`brz_init_*_3rd_crawler_poi_stream` & `poi_raw_event`)

Tất cả 8 cột đều có kiểu `STRING` theo đúng thứ tự:

| # | Cột đích | Nguồn / Biểu thức transform | Ghi chú |
|---:|---|---|---|
| 1 | `event_id` | `src.event_id` | Giữ nguyên |
| 2 | `source_name` | `'google'` | Chuẩn hóa `'sgm'` -> `'google'` (Q2) |
| 3 | `source_id` | `src.source_id` | Khóa grain của bảng staging (`1 row / source_id`) |
| 4 | `crawled_at` | Thời điểm UTC khi hoàn tất xử lý trước bước ghi (`%Y-%m-%dT%H:%M:%S.%fZ`) | Ở `NB_BRZ_INIT`, `crawled_at`/`ingested_date` được loại khỏi `WHEN MATCHED AND (...)` `diff_pred` để rerun cùng input là 0-update idempotent; khi có dòng mới/đổi hoặc khi `NB_BRZ_COPY` ghi `poi_raw_event`, timestamp UTC mới được gán để watermark CDC nhận diện đúng batch |
| 5 | `ingested_date` | Ngày UTC tương ứng của lần chạy (`YYYY-MM-DD`) | Khớp ngày UTC với cột `crawled_at` vừa gán |
| 6 | `normalized_payload` | JSON 33 top-level keys serialize qua `json.dumps(..., ensure_ascii=False, allow_nan=False)` | Không dùng Spark `to_json(struct)` vì làm rụng các key có giá trị `null` |
| 7 | `raw_payload` | `src.normalized_payload` (byte-for-byte) | Theo chốt Q8: cột ngoài `raw_payload` giữ nguyên payload 62-key của DEV |
| 8 | `language_code` | `src.language_code` | Giữ nguyên (`'vi'`) |

---

## 3. Mapping 33 Top-Level Keys trong `normalized_payload`

*(Lưu ý: Key thứ 34 cũ `raw_data` chỉ tồn tại ở 8,112/56,314 dòng backfill cũ trên PROD và vắng mặt ở 48,202 dòng mới; theo chốt Q8, **không nhúng `raw_data`** bên trong `normalized_payload`).*

| # | Key PROD `normalized_payload` | Kiểu JSON | Nguồn & Logic transform |
|---:|---|---|---|
| 1 | `poi_id` | `string` | `java_uuid_v3('GOOGLE' + source_id)` (Q2) |
| 2 | `source` | `string` | `'GOOGLE'` (Q2) |
| 3 | `source_id` | `string` | `outer.source_id` |
| 4 | `language_code` | `string` | `outer.language_code` (`'vi'`) |
| 5 | `country_code` | `string` | `poi_address.country_code` (mặc định `'VN'`) |
| 6 | `poi_name` | `string` | `extract_text(src.displayName)` (nhận `str` hoặc `{"text": ...}`) |
| 7 | `poi_name_normalized` | `string` | `lower(poi_name)` |
| 8 | `operating_status` | `string` | `'OPERATIONAL' -> 'operational'`, `'CLOSED_TEMPORARILY' -> 'closed_temporarily'`; giá trị khác/null -> chặn `RUN` (I16) |
| 9 | `business_sector` | `string` | `entity.business_sector` (`slv_poi_entity_non_enrich` join `source_id`), fallback `'other'` (Q4) |
| 10 | `business_category` | `string \| null` | `entity.business_category`, fallback `null` (Q4) |
| 11 | `created_at` | `string` | `src.crawled_at` (thời điểm crawl gốc từ DEV) |
| 12 | `types` | `array<string>` | `src.types` |
| 13 | `subcategory_tags` | `array<string>` | Bản sao `src.types` |
| 14 | `price_level` | `int \| null` | Map `PRICE_LEVEL_FREE..VERY_EXPENSIVE` -> `0..4`, không có -> `null` |
| 15 | `poi_price` | `object \| null` | `null` nếu cả `priceLevel` và `priceRange` đều `null`; ngược lại `{currency, price_level, price_min, price_max}` (ép `int` từ `units`) |
| 16 | `poi_address` | `object` | Xem §4.1 (22 keys, từ `slv_enr_poi_destination` + DEV Bronze) |
| 17 | `poi_contact` | `object` | Xem §4.2 (7 keys) |
| 18 | `poi_rating` | `object` | Xem §4.3 (4 keys) |
| 19 | `poi_opening_hours` | `object \| null` | Xem §4.4 |
| 20 | `poi_content` | `null` | `null` (Q9: 499/499 mẫu PROD `null`; `editorialSummary` giữ tại `poi_amenity.ext_attributes.editorial_summary`) |
| 21 | `poi_media` | `array<object>` | Xem §4.5 (16 keys / phần tử) |
| 22 | `poi_review` | `array<object>` | Xem §4.6 (5 keys / phần tử, `source = 'google'`) |
| 23 | `poi_amenity` | `object` | `{"amenity_schema": <§4.7>, "ext_attributes": <§4.8>}` (không xuất 38 cờ phẳng cũ, Q7) |
| 24 | `poi_amenity_schema` | `null` | `null` (Q9: 499/499 mẫu PROD `null`) |
| 25 | `facilities` | `object` | Xem §4.7 (từ `slv_ref_dictionary_amenities lang='en'` + Option B) |
| 26 | `extra_info` | `object` | Xem §4.9 (27 keys / ngôn ngữ từ `slv_enr_poi_info_multi_lang`; `{}` nếu không có dòng info) |
| 27 | `slug` | `null` | `null` (Q8) |
| 28 | `slug_history` | `null` | `null` (Q9) |
| 29 | `partner_id` | `null` | `null` (Q9) |
| 30 | `accommodation_type` | `null` | `null` (Q9) |
| 31 | `awards` | `null` | `null` (Q9) |
| 32 | `policies` | `null` | `null` (Q9) |
| 33 | `star_rating` | `null` | `null` (Q9) |

---

## 4. Chi tiết các khối lồng nhau (Nested Blocks)

### 4.1. `poi_address` (22 keys — Q5)
Join `slv_enr_poi_destination` (`dest`) theo `silver_poi_id`:

| # | Field | Nguồn & Logic (ưu tiên `dest`, fallback `src` / `x_scraper.complete_address`) |
|---:|---|---|
| 1 | `full_address` | `src.formattedAddress` |
| 2 | `address_google` | `src.formattedAddress` |
| 3 | `house_number` | `addressComponents[types='street_number'].longText` |
| 4 | `street` | `addressComponents[types='route'].longText`, fallback phần đầu `x_scraper.complete_address.street` |
| 5 | `ward` | `coalesce(dest.ward, addressComponents['sublocality_level_1' / 'administrative_area_level_3'], x_scraper.complete_address.borough)` |
| 6 | `district` | `coalesce(dest.old_district_with_type, dest.old_district, dest.district_with_type, dest.district, addressComponents['administrative_area_level_2'])` |
| 7 | `city` | `coalesce(dest.city, addressComponents['administrative_area_level_1'], x_scraper.complete_address.city)` |
| 8 | `state_province` | Bằng `city` |
| 9 | `country_code` | `coalesce(dest.country_code, addressComponents['country'].shortText, x_scraper.complete_address.country, 'VN')` |
| 10 | `country` | `coalesce(addressComponents['country'].longText, 'Vietnam' khi country_code='VN')` |
| 11 | `postal_code` | `coalesce(dest.postal_code, addressComponents['postal_code'].longText, x_scraper.complete_address.postal_code)` |
| 12 | `lat` | `coalesce(src.location.latitude, dest.lat)` |
| 13 | `lng` | `coalesce(src.location.longitude, dest.lng)` |
| 14 | `plus_code` | `src.plusCode.globalCode` |
| 15 | `timezone` | `'Asia/Ho_Chi_Minh'` khi `utcOffsetMinutes == 420`, else `null` |
| 16 | `short_address` | `join(', ', [house_number, street])`, fallback `src.shortFormattedAddress` |
| 17 | `address_line1` | `join(', ', [house_number, street, old_ward_with_type, old_district_with_type, old_city_with_type])` (bỏ phần rỗng; fallback `old_formatted_address`, rồi `full_address`) |
| 18 | `address_line2` | `join(', ', [house_number, street, ward, city])` (bỏ phần rỗng; fallback `full_address`) |
| 19 | `address_viet_map` | `coalesce(dest.formatted_address, dest.old_formatted_address)` (Q5) |
| 20 | `vietmap_status` | `null` (Q5) |
| 21 | `vietmap_message` | `null` (Q5) |
| 22 | `destination_extra_infos` | Parse mảng JSON `dest.destination` giữ nguyên thứ tự: `[{"destinationId": ..., "kind": kind, "level": level, "name": name, "status": status, "strapiDestinationIds": ...}]` (bỏ `slug`). Bỏ key này nếu không có `dest.destination`. Với `p_target_env = 'dev'` giữ nguyên `id`/`strapi_document_id` DEV; với `'stg'` tra bằng `destinationId == dev_destination_id` -> bắt buộc đủ `(stg_destination_id, stg_strapi_id)` (thiếu -> chặn `RUN`). Với `'prd'`: tra bằng `destinationId == dev_destination_id` -> cho phép `strapiDestinationIds = null` khi `prd_strapi_id` trống; nếu `dev_destination_id` có mặt trong file nhưng `prd_destination_id` trống (không tồn tại trên PROD) -> đặt `poi_address.destination_extra_infos = null` (ghi nhận `prd_nulled_dest_poi_cnt`); vẫn chặn `RUN` nếu `dev_destination_id` không có trong file (`not_in_map`) hoặc toàn bộ file chưa có `prd_destination_id` nào. |

### 4.2. `poi_contact` (7 keys)
- `phone` <- `nationalPhoneNumber`, `phone_raw` <- `internationalPhoneNumber`, `website_url` <- `websiteUri`, `google_maps_url` <- `googleMapsUri`, `social_links = null`, `delivery_links = null`, `booking_links = null`.

### 4.3. `poi_rating` (4 keys)
- `rating_overall` <- `src.rating`, `rating_count` <- `int(src.userRatingCount)`, `rating_breakdown = null`, `sub_ratings = null` (Q9).

### 4.4. `poi_opening_hours`
- `null` khi cả `regularOpeningHours` và `currentOpeningHours` đều `null`.
- Nếu `regularSecondaryOpeningHours` hoặc `currentSecondaryOpeningHours` khác rỗng -> **chặn `RUN`** (I16); nếu rỗng -> bỏ qua key `secondary_hours`.
- `periods[]`: map giữ nguyên `day_of_week <- open.day`, `open_hour <- open.hour`, `open_minute <- open.minute`, `close_day <- close.day`, `close_hour <- close.hour`, `close_minute <- close.minute` (`null` nếu thiếu `close`).
- `is_24_7`: `true` khi có đúng 1 period với `day_of_week=0, open_hour=0, open_minute=0, close_day=null`.
- `is_temporarily_closed`: `businessStatus == 'CLOSED_TEMPORARILY'`.
- `open_now`: `coalesce(currentOpeningHours.openNow, regularOpeningHours.openNow)`.
- `weekday_text`: `coalesce(regularOpeningHours.weekdayDescriptions, currentOpeningHours.weekdayDescriptions, [])`.

### 4.5. `poi_media[]` (16 keys — Q6)
- `media_id`: 40-hex suffix regex `_([0-9a-fA-F]{40})(?:\.[A-Za-z0-9]+)?$` từ `blob_url`, fallback `sha1(photo_api_uri)`
- `photo_api_uri`: `photos[].name`
- `original_url`: bằng `photo_api_uri` (Q6)
- `thumbnail_url`: `null` (Q6)
- `blob_url`: chỉ áp dụng rewrite Base URL trong `normalized_payload.poi_media[].blob_url` (cột ngoài `raw_payload` giữ nguyên byte-for-byte từ DEV; `media_id` tính theo `raw_blob_url` gốc để bất biến giữa các môi trường). Với `dev` giữ `https://devvisitvnstsg01.blob.core.windows.net`; với `stg` đổi sang `https://stgvisitvnstsg01.blob.core.windows.net`; với `prd` đổi sang `https://prdvisitvnstsg01.blob.core.windows.net` (giữ nguyên toàn bộ path/query/fragment phía sau). URL có host lạ khác DEV/môi trường đích sẽ bị chặn ở preflight.
- `media_type`: `'photo'`
- `category`: `'exterior'` trên mọi ảnh (Q6)
- `is_blessed`: `true` chỉ với `display_order == 1`
- `display_order`: `1`-based index (`idx + 1`)
- `photographer`: `authorAttributions[0].displayName` hoặc `""`
- `width_px`: `int(widthPx)` hoặc `null`
- `height_px`: `int(heightPx)` hoặc `null`
- `file_size_bytes`: `null`
- `caption`: `null`
- `license`: `'google_maps'`
- `processing_status`: `'active'` nếu có `blob_url` else `'skipped'`

### 4.6. `poi_review[]` (5 keys)
- Map từ `reviews[]`: `author_name <- authorAttribution.displayName`, `rating <- int(rating)`, `text <- coalesce(text.text, originalText.text, '')`, `time <- publishTime`, `source <- 'google'`.

### 4.7. `facilities` & `poi_amenity.amenity_schema` (Q7 — Phương án B)
- **Root key của `poi_amenity.amenity_schema`:** `store_profile` (`shopping_n_retail`), `center_profile` (`spa_n_wellness`), `facilities` (các sector còn lại gồm `f_n_b`, `accommodation`, `attraction`, `vehicle_rental`, `public_poi`, `other`, `tour_n_activities`, `transport_route_base`, `transport_on_demand`, `event`). Nội dung bên trong bằng đúng object `facilities` ở root.
- **Khung cố định theo sector:**
  - `accommodation`: `general_amenities`, `safety_and_hygiene`, `accessibility`, `additional_amenities`
  - `attraction`: `classification` (`main_category`, `specialty_tags`), `facilities_and_services`, `additional_amenities`
  - `f_n_b`: `main_cuisine`, `specialty_tags`, `space_and_services`, `additional_amenities`
  - `shopping_n_retail`: `main_category`, `specialty_tags`, `facilities_and_services`
  - `vehicle_rental`: `business_type`, `delivery_logistics`, `safety_and_support`, `additional_amenities`
  - Các sector còn lại (`spa_n_wellness`, `other`, `public_poi`, `tour_n_activities`, `transport_*`, `event`): `amenities`.
- **Nguồn điền enum (đều được dedup + sort tăng dần để đảm bảo tính xác định I9):**
  1. Nhóm category (`main_cuisine`, `main_category`, `business_type`): `[entity.business_category]` (hoặc `[]` nếu `null`).
  2. Từ điển `slv_ref_dictionary_amenities` (`deleted_at IS NULL AND lang = 'en' AND source_name = 'google' AND is_category = false`): match `gg_bool` theo các cờ boolean `=== true` (kể cả cờ tổng hợp `serves_meals = any(servesBreakfast, servesBrunch, servesLunch, servesDinner)`) và `gg_type` theo `types[]`. Nhãn `enum_label` của từ điển luôn được ưu tiên dùng.
  3. **Fallback Phương án B:**
     - Nhóm `amenities`: bật tối đa 6 nhãn chung nếu có cờ tương ứng (`Wheelchair Accessible`, `Parking`, `Credit Card`, `Debit Card`, `E-Wallet`, `EV Charging Station`).
     - Nhóm `additional_amenities` (`f_n_b`, `accommodation`, `attraction`, `vehicle_rental`): chỉ bật `Credit Card` (`acceptsCreditCards`) và `E-Wallet` (`acceptsNfc`).
     - `shopping_n_retail`: không dùng fallback (100% theo từ điển).

### 4.8. `poi_amenity.ext_attributes` (62 keys)
- Chỉ xuất các key có giá trị không `null` (bỏ qua key vắng mặt/`null`, không ghi `"null"` — I14); toàn bộ giá trị dạng `string` (`bool -> "true"/"false"`, `google_types` nối dấu `,`, `weekday_descriptions` nối dấu `|`, các biến đếm & `utc_offset_minutes` dạng thập phân).
- Đầy đủ 62 key: 24 cờ boolean cấp 1 (`allowsDogs`..`takeout`), 4 `accessibility_*`, 7 `parking_*`, 4 `payment_*`, 5 `gm_*` (`gm_directions_uri`, `gm_photos_uri`, `gm_place_uri`, `gm_reviews_uri`, `gm_write_review_uri`), và 18 trường scalar/count (`businessStatus`, `editorial_summary`, `googleMapsUri`, `google_types`, `google_types_count`, `internationalPhoneNumber`, `nationalPhoneNumber`, `open_now`, `photos_count`, `primaryType`, `primary_type_display`, `regular_open_now`, `reviews_count`, `routing_summaries_count`, `short_formatted_address`, `utc_offset_minutes`, `websiteUri`, `weekday_descriptions`).

### 4.9. `extra_info` (27 keys / ngôn ngữ — Q8 & R5)
- Nếu POI không có dòng trong `slv_enr_poi_info_multi_lang` -> `{}`.
- Ngược lại: `{"enrichment": <lang='vi'>, "enrichmentSiblings": {"en": <...>, "ko": <...>}}` (mỗi object đủ 27 key):
  - Map từ `slv_enr_poi_info_multi_lang`: `lang`, `poiName <- poi_name`, `description`, `reviewSummary <- review_summary`, `experiences <- json.loads(experience)`, `enrichedAt <- translated_at` (ISO UTC), `timeToSpendMinutes` & `timeToSpend` (parse ngày/giờ/phút vi/en/ko; không parse được -> `null`), `costVnd` (số đầu tiên sau bỏ `,`/`.`, miễn phí -> `0`, có đơn vị triệu/`k`/만 hoặc không có số -> `null`), `bestTime` (`'Year round'/'Quanh năm'/'연중'` -> `all_year`, 2 số tháng `1..12` hoặc 2 tên tháng tiếng Anh như `'November - April'` / `'March - March'` -> `month_range`, dạng khác -> chặn `RUN` theo I16).
  - Map từ input khác: `sourceId <- source_id`, `refBusinessSector <- business_sector`, `refType <- primaryType`, `shortAddress <- coalesce(address_viet_map, short_address)`, `district <- poi_address.district`, `enrichmentId <- uuid_format(md5(silver_poi_id + ':' + lang))`.
  - Giá trị mặc định cho field chưa có nguồn ở Silver (R5): `reviews = []`, `needsManualReview = false`, `modelName = null`, `confidence = null`, `costConfidence = null`, `costMethod = null`, `reasoningShort = null`, `story = null`, `uspHighlights = null`, `cancellationPolicy = null`, `localTipsOrNeighborhood = null`.

---

## 5. Các điểm khác biệt đã được phê duyệt so với mẫu PROD cũ & Rủi ro vận hành

1. **Q6 (`poi_media`) & Rewrite đa môi trường:** `original_url` dùng bare resource path `places/...` (`photo_api_uri`) thay vì URL `places.googleapis.com`; `thumbnail_url = null`; `category = 'exterior'` trên mọi ảnh; `width_px`/`height_px` được điền số nguyên từ DEV; `normalized_payload.poi_media[].blob_url` được tự động đổi Base URL theo `p_target_env` (`devvisitvnstsg01` / `stgvisitvnstsg01` / `prdvisitvnstsg01`) còn `raw_payload` giữ nguyên nguyên bản DEV. Cả bước pre-write (`NB_BRZ_INIT`) và pre-copy (`NB_BRZ_COPY`) đều chặn mọi bản ghi rò rỉ host blob sai môi trường.
2. **Nhãn từ điển & ngành mới:** Nhãn `facilities` tuân theo `slv_ref_dictionary_amenities (lang = 'en')` (ví dụ `Credit Card (Visa/Master)` ở `shopping_n_retail`), nên hoa/thường và wording có thể khác một số bản ghi backfill cũ trên PROD; `business_sector = 'public_poi'` (26 POI) đi qua nhóm `facilities.amenities`.
3. **Lược bỏ dữ liệu cũ không còn dùng:** Không xuất `raw_data` trong `normalized_payload` và không xuất 38 cờ phẳng trong `poi_amenity`.
4. **Sổ cái migration (`ctrl_mng_migration_history`):** `NB_MIGRATE_RUNNER` hiện chỉ in danh sách migration nên `NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM` tự khởi tạo/seed `ref_poi_exclude_type` khi `p_ensure_ref_exclude = 'true'` và **chưa ghi dòng vào `ctrl_mng_migration_history`** (ghi nhận `"seed_history_recorded": false` trong output JSON). Khi chạy lại `20261217_01_seed_ref_poi_exclude_type` qua `MigrationRunner` về sau, bước `MERGE` sẽ no-op và sổ cái mới được ghi.

---

## 6. Runbook vận hành trên Fabric (Đa môi trường DEV / STG / PRD)

### Chuẩn bị file mapping destination & blob storage (bắt buộc cho STG và PRD; không cần cho DEV)
1. **Kiểm tra trước Azure Blob Storage đích:** Notebook chỉ rewrite chuỗi host trong `normalized_payload.poi_media[].blob_url` (không copy file ảnh). Trước khi chạy `RUN` cho STG/PRD, đảm bảo toàn bộ ảnh đã được đồng bộ sang `stgvisitvnstsg01` / `prdvisitvnstsg01` với cùng đường dẫn path.
2. Upload `catalog/seeds/destination_env_mapping.csv` lên OneLake tại:
   `sgr_visitvn_dev` -> `lh_vv_bronze` -> `Files/mapping/destination_env_mapping.csv`
   *(file đường dẫn OneLake bắt buộc có đuôi `.csv`; hoặc nạp thành bảng Delta 4-part trong `sgr_visitvn_dev.lh_vv_bronze` / `lh_vv_silver` và truyền tên bảng vào `p_dest_map_source`).*
3. **Quy tắc kiểm tra chặt file mapping khi load (`mode=FAILFAST`):** bắt buộc đúng 6 cột chuẩn (không thừa/thiếu/trùng tên cột), không có `dev_destination_id` rỗng hoặc trùng lặp, không có giá trị sentinel (`NULL`, `None`, `N/A`, `#N/A`, `NaN`, `undefined`), không có `target_destination_id` trùng lặp hoặc trùng `dev_destination_id` (và không trùng `stg_destination_id` khi chạy `prd`).
4. Khi mở chạy **PRD** về sau: chỉ cần điền đầy đủ 2 cột `prd_destination_id` và `prd_strapi_id` vào file CSV mới (tạo file mới hoặc upload thay thế ngoài lúc đang chạy `NB_BRZ_INIT` — tuyệt đối không ghi đè CSV giữa chừng khi job đang chạy). Lưu ý `dest_map_sha256` là hash chuẩn hóa của bộ ba `(dev_destination_id, target_destination_id, target_strapi_id)` theo riêng từng `p_target_env` (không phải file hash, nên sửa cột `prd_*` không làm đổi `dest_map_sha256` của `stg`). Truyền `p_expected_dest_map_sha256` lấy từ kết quả `DRY_RUN` vào bước `RUN` để khóa chặt phiên bản mapping giữa hai lần chạy. Không cần sửa hay build lại notebook.

### Giai đoạn 1 — Khởi tạo & kiểm tra bảng Staging (`NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM`)
1. Chạy `python -X utf8 -m tools.vsvn build-fabric` và import `dist/fabric/notebooks/NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM.ipynb` + `NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT.ipynb` vào workspace `sgr_visitvn_dev`. Không chạy song song nhiều phiên `NB_BRZ_INIT` cùng lúc (nhất là trên cùng bảng staging hoặc khi lần đầu khởi tạo `ref_poi_exclude_type`).
2. **Bắt buộc chạy `p_mode = "DRY_RUN"` trước** với `p_target_env = "stg"` (hoặc `"dev"` / `"prd"`, để trống `p_prod_ws` và `p_trg_tbl` để notebook tự suy diễn và khóa cứng đúng cặp workspace đích + bảng staging):
   - **G1 (Loại trừ Q4):** Rà soát `excluded_by_kind`, `excluded_by_sector`, `excluded_by_type`, xác nhận loại đúng 30 loại trong `ref_poi_exclude_type` và giữ lại `karaoke_bar` / `video_karaoke`.
   - **G2 (`best_time`, `operating_status`, `secondary_hours`, `blob_url` & Destination Mapping):** Kiểm tra `domain_err_cnt == 0` và `missing_dest_poi_cnt == 0` (`missing_dest_id_cnt == 0`). Nếu khác 0 -> rà soát `missing_dest_id_samples` (top 50 `dev_destination_id` thiếu hoặc rỗng cột `stg_*`/`prd_*` kèm số POI bị ảnh hưởng) và `domain_err_samples` để bổ sung file mapping trước khi `RUN`.
   - **G3 (`time_to_spend` / `cost` & thiếu dữ liệu):** Rà soát `unparsed_time_cnt`, `unparsed_cost_cnt`, `missing_lang_counts`, `media_sha1_fallback_cnt`.
   - **G4/G5 (Tập 30 loại trừ & đối soát số lượng):** Xác nhận `eligible_cnt`, `dest_map_sha256`, `dest_map_total_rows`, `dest_map_ready_rows`, `stale_staging_cnt` và `ref_table_missing`.
3. **Chạy `p_mode = "RUN"`, `p_target_env = "stg"` (hoặc `"prd"`), `p_ensure_ref_exclude = "true"`:** Notebook chỉ tạo/seed `ref_poi_exclude_type` và ghi bảng staging sau khi mọi gate fail-fast đều đạt. Lưu ý: nếu chạy lại `NB_BRZ_INIT` sau khi đã copy xong toàn bộ sang `poi_raw_event` đích (`eligible_cnt == 0`), chế độ `RUN` sẽ xóa các dòng stale ở bảng staging (`CLEARED_STALE_STAGING`). Các bảng staging theo môi trường trên `sgr_visitvn_dev.lh_vv_bronze.dbo`:
   - `dev` -> `brz_init_3rd_crawler_poi_stream`
   - `stg` -> `brz_init_stg_3rd_crawler_poi_stream`
   - `prd` -> `brz_init_prd_3rd_crawler_poi_stream`
   Ghi lại `staging_version_after` để pin cho Giai đoạn 2.

### Giai đoạn 2 — Chuẩn bị & Copy sang môi trường đích (`NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT`)
1. **Kiểm tra lịch sử ghi đích trước cửa sổ copy (G6):** Chạy `DESCRIBE HISTORY <target_ws>.lh_vv_bronze.dbo.poi_raw_event LIMIT 20` (`sgr_visitvn_stg` cho STG, `sgr_visitvn_prd_batch` cho PRD) và tạm dừng luồng ghi Bronze đích nếu đang chạy đồng thời.
2. **Chạy `p_mode = "DRY_RUN"`, `p_target_env = "stg"` (hoặc `"prd"`), `p_allow_prod_write = "false"`, `p_pin_src_version = "<staging_version_after>"`** (để trống `p_src_tbl` và `p_trg_ws` để notebook khóa cứng đúng cặp bảng staging -> workspace đích). Lưu lại `pin_src_version`, `trg_version_before`, `would_insert_cnt`, `pairs_sha256`.
3. **Chạy `p_mode = "RUN"`, `p_target_env = "stg"` (hoặc `"prd"`), `p_allow_prod_write = "true"`, `p_pin_src_version = "<staging_version_after>"`, `p_expected_pairs_sha256 = "<pairs_sha256>"`:** Notebook giới hạn tối đa `MAX_MANIFEST_ROWS = 100,000` bản ghi/lượt copy. Trước khi ghi, notebook kiểm tra lại schema, 33 keys, `poi_id`, host `blob_url` đúng môi trường đích, `destination_extra_infos` đầy đủ, `pairs_sha256` (kể cả khi `would_insert_cnt == 0`), ghi pre-merge manifest (fail-closed `overwrite=False`) tại `abfss://sgr_visitvn_dev@onelake.dfs.fabric.microsoft.com/lh_vv_bronze.Lakehouse/Files/_manifests/brz_copy_init_3rd/<target_env>/<run_attempt_id>.json`, thực hiện `MERGE INTO ... WHEN NOT MATCHED THEN INSERT`, đối soát `DESCRIBE HISTORY LIMIT 100` + 8 cột, và ghi biên nhận kết thúc `.receipt.json` (`APPLIED` hoặc `FAILED`).
4. **Xử lý sự cố:** Không bao giờ chạy `RESTORE TABLE` tự động trên STG/PRD. Nếu nhận `FAILED` receipt sau bước `MERGE`, trước khi rollback cần đọc lịch sử bảng đích + manifest để đếm số dòng khớp `(source_id, event_id, crawled_at = <applied_crawled_at>)` (nếu đủ `would_insert_cnt` thì ghi đã hoàn tất và lỗi chỉ nằm ở bước hậu kiểm). Khi cần rollback thực sự, lấy `attempt_id`, `manifest_uri`, `receipt_uri` và `applied_crawled_at` từ output/log **`RUN`** (`PRE_MERGE_MANIFEST_WRITTEN` hoặc `POST_MERGE_FAILURE_FORENSICS`) để `DELETE` có kiểm soát theo đúng bộ ba **`(source_id, event_id, crawled_at = <applied_crawled_at>)`** — không xóa theo `(source_id, event_id)` đơn thuần để tránh ảnh hưởng bản ghi của lượt chạy hợp lệ khác.
