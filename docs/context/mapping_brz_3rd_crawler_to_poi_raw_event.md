# Mapping & Runbook: Bronze DEV (`brz_3rd_crawler_poi_stream`) -> Staging (`brz_init_3rd_crawler_poi_stream`) -> Bronze PROD (`poi_raw_event`)

Tài liệu mapping chính thức cho task `20261216-brz-3rd-payload-dev-to-prod-migration` (Tier 2).

- **Nguồn DEV:** `sgr_visitvn_dev.lh_vv_bronze.dbo.brz_3rd_crawler_poi_stream`
- **Các bảng Silver DEV hỗ trợ làm giàu & lọc:**
  - `sgr_visitvn_dev.lh_vv_silver.dbo.ref_poi_exclude_type` (mới, DDL `catalog/tables/silver/ref_poi_exclude_type.yaml`, seed `lakehouse/migrations/20261217_01_seed_ref_poi_exclude_type.py`)
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_poi_entity_non_enrich`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_destination`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_enr_poi_info_multi_lang`
  - `sgr_visitvn_dev.lh_vv_silver.dbo.slv_ref_dictionary_amenities` (`lang = 'en'`, `source_name = 'google'`)
- **Bảng Staging DEV:** `sgr_visitvn_dev.lh_vv_bronze.dbo.brz_init_3rd_crawler_poi_stream` (notebook `NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM`)
- **Bảng Đích PROD:** `sgr_visitvn_prd_batch.lh_vv_bronze.dbo.poi_raw_event` (notebook copy `NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT`)

---

## 1. Quy tắc lọc, Deduplicate & Hai công thức định danh (Q1–Q4)

1. **Lọc đầu vào DEV (Q1):** Do bảng Bronze không có cột `EventProcessedUtcTime`, lọc bằng:
   - `lower(trim(source_name)) = 'sgm'`
   - `to_timestamp(crawled_at) > TIMESTAMP '2026-12-10 00:00:00'` (session Spark set `UTC` tường minh).
   - Loại bỏ dòng có `source_id IS NULL` hoặc rỗng.
   - Deduplicate về **1 dòng / `source_id`** theo `to_timestamp(crawled_at) DESC, event_id DESC` (`rn = 1`).
2. **Loại trừ bản ghi đã có ở PROD (Q3):** `LEFT ANTI JOIN` theo `source_id` với `sgr_visitvn_prd_batch.lh_vv_bronze.dbo.poi_raw_event` (tránh ghi đè/trùng các POI đã crawl trên PROD).
3. **Loại trừ theo `ref_poi_exclude_type` (Q4):**
   - Khớp chính xác (không substring match, `lower(trim(...))`) theo `primaryType` **HOẶC** bất kỳ phần tử nào trong `types[]` với tập `30` loại đang `is_active = true` và `source_name = 'google'` trong `ref_poi_exclude_type` (coalesce null-safe về `false` để giữ nguyên POI có `primaryType = NULL` như 125 POI mẫu nếu `types[]` không chạm tập loại trừ):
     `accounting`, `barber_shop`, `bicycle_store`, `body_piercing_shop`, `car_dealer`, `car_repair`, `cell_phone_store`, `dentist`, `doctor`, `electronics_store`, `fitness_center`, `funeral_home`, `furniture_store`, `gym`, `hair_removal_service`, `hardware_store`, `home_improvement_store`, `insurance_agency`, `karaoke`, `lawyer`, `moving_company`, `pilates_studio`, `real_estate_agency`, `recreation_center`, `sporting_goods_store`, `sports_club`, `storage`, `tattoo_parlor`, `veterinary_care`, `yoga_studio`.
   - Không chứa `establishment` hay `point_of_interest`; `karaoke_bar` và `video_karaoke` vẫn được giữ lại.
4. **Hai công thức định danh (Q2):**
   - **`silver_poi_id` (chỉ dùng join các bảng Silver DEV & seed `enrichmentId`):** `uuid_format(md5(concat('google', source_id)))` (chuẩn ADR-0002).
   - **`normalized_payload.poi_id` (chuẩn JSON PROD):** Java `UUID.nameUUIDFromBytes(('GOOGLE' + source_id).encode('utf-8'))` — MD5 16-byte set nibble version 3 (`0x30`) và RFC 4122 variant (`0x80`). *(Không tương đương với `uuid.uuid3(namespace, ...)` trong Python).*

---

## 2. Mapping 8 cột cấp bảng ngoài (`brz_init_3rd_crawler_poi_stream` & `poi_raw_event`)

Tất cả 8 cột đều có kiểu `STRING` theo đúng thứ tự:

| # | Cột đích | Nguồn / Biểu thức transform | Ghi chú |
|---:|---|---|---|
| 1 | `event_id` | `src.event_id` | Giữ nguyên |
| 2 | `source_name` | `'google'` | Chuẩn hóa `'sgm'` -> `'google'` (Q2) |
| 3 | `source_id` | `src.source_id` | Khóa grain của bảng staging (`1 row / source_id`) |
| 4 | `crawled_at` | Thời điểm UTC khi hoàn tất xử lý trước bước ghi (`%Y-%m-%dT%H:%M:%S.%fZ`) | Cả `NB_BRZ_INIT` và `NB_BRZ_COPY` gán lại theo thời điểm chạy của từng job để watermark CDC (`crawled_at`) nhận diện đúng batch mới |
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
| 22 | `destination_extra_infos` | Parse mảng JSON `dest.destination` giữ nguyên thứ tự: `[{"destinationId": id, "kind": kind, "level": level, "name": name, "status": status, "strapiDestinationIds": strapi_document_id}]` (bỏ `slug`). Bỏ key này nếu không có `dest.destination` |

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
- `blob_url`: giữ nguyên URL DEV từ `photos[].blob_url` (Q6)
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

1. **Q6 (`poi_media`):** `original_url` dùng bare resource path `places/...` (`photo_api_uri`) thay vì URL `places.googleapis.com`; `thumbnail_url = null`; `category = 'exterior'` trên mọi ảnh; `width_px`/`height_px` được điền số nguyên từ DEV; `blob_url` giữ nguyên host storage DEV (`devvisitvnstsg01.blob.core.windows.net`) — hệ thống tiêu thụ PROD phụ thuộc quyền truy cập và chính sách lưu giữ của blob DEV cho tới khi thực hiện rewrite host.
2. **Nhãn từ điển & ngành mới:** Nhãn `facilities` tuân theo `slv_ref_dictionary_amenities (lang = 'en')` (ví dụ `Credit Card (Visa/Master)` ở `shopping_n_retail`), nên hoa/thường và wording có thể khác một số bản ghi backfill cũ trên PROD; `business_sector = 'public_poi'` (26 POI) đi qua nhóm `facilities.amenities`.
3. **Lược bỏ dữ liệu cũ không còn dùng:** Không xuất `raw_data` trong `normalized_payload` và không xuất 38 cờ phẳng trong `poi_amenity`.
4. **Sổ cái migration (`ctrl_mng_migration_history`):** `NB_MIGRATE_RUNNER` hiện chỉ in danh sách migration nên `NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM` tự khởi tạo/seed `ref_poi_exclude_type` khi `p_ensure_ref_exclude = 'true'` và **chưa ghi dòng vào `ctrl_mng_migration_history`** (ghi nhận `"seed_history_recorded": false` trong output JSON). Khi chạy lại `20261217_01_seed_ref_poi_exclude_type` qua `MigrationRunner` về sau, bước `MERGE` sẽ no-op và sổ cái mới được ghi.

---

## 6. Runbook vận hành trên Fabric

### Giai đoạn 1 — Khởi tạo & kiểm tra trên DEV (`NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM`)
1. Chạy `python -X utf8 -m tools.vsvn build-fabric` và import `dist/fabric/notebooks/NB_BRZ_INIT_3RD_CRAWLER_POI_STREAM.ipynb` + `NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT.ipynb` vào workspace `sgr_visitvn_dev`.
2. **Bắt buộc chạy `p_mode = "DRY_RUN"` trước (mặc định) và thông qua các gate G1–G5:** Kiểm tra output JSON:
   - **G1 (Loại trừ Q4):** Rà soát `excluded_by_kind`, `excluded_by_sector`, `excluded_by_type`, xác nhận các POI `accommodation` / `f_n_b` / `attraction` bị loại đúng (`gym`, `karaoke`, `storage`) và giữ lại `karaoke_bar` / `video_karaoke`.
   - **G2 (`best_time` & `operating_status` & `secondary_hours`):** Kiểm tra `domain_err_cnt == 0` (bao gồm kiểm tra các dải tháng tiếng Anh nếu có). Nếu khác 0 -> rà soát `domain_err_samples` và bổ sung parser/mapping trước khi chạy `RUN`.
   - **G3 (`time_to_spend` / `cost` & thiếu dữ liệu):** Rà soát các bộ đếm `unparsed_time_cnt`, `unparsed_cost_cnt`, `missing_lang_counts` (`vi`, `en`, `ko`), và `media_sha1_fallback_cnt` để phát hiện sớm tỷ lệ null cao bất thường.
   - **G4/G5 (Tập 30 loại trừ & đối soát số lượng):** Xác nhận `eligible_cnt`, `stale_staging_cnt` và `ref_table_missing`.
3. **Chạy `p_mode = "RUN"`, `p_ensure_ref_exclude = "true"`:** Chỉ ghi vào 2 bảng allowlist trên `sgr_visitvn_dev`: `lh_vv_silver.dbo.ref_poi_exclude_type` (tạo + seed 30 dòng nếu chưa có) và `lh_vv_bronze.dbo.brz_init_3rd_crawler_poi_stream` (null-safe `MERGE` kèm `WHEN NOT MATCHED BY SOURCE THEN DELETE`, và xóa dòng thừa nếu `eligible_cnt = 0`). Không chạy lại init khi đang chuẩn bị copy sang PROD cho tới khi đã đối soát xong `staging_version_after`. Ghi lại `staging_version_after` để làm pin cho bước copy.

### Giai đoạn 2 — Chuẩn bị & Copy sang PROD (`NB_BRZ_COPY_INIT_3RD_TO_POI_RAW_EVENT`)
1. **Kiểm tra lịch sử ghi PROD trước cửa sổ copy (G6):** Chạy lệnh độc lập `DESCRIBE HISTORY sgr_visitvn_prd_batch.lh_vv_bronze.dbo.poi_raw_event LIMIT 20` để xem tần suất ghi và thống nhất cửa sổ tạm dừng luồng ghi Bronze trên PROD (`Eventstream` / crawler). Xác nhận tài khoản chạy có quyền ghi trên `sgr_visitvn_prd_batch.lh_vv_bronze`.
2. **Chạy `p_mode = "DRY_RUN"`, `p_allow_prod_write = "false"`, `p_pin_src_version = "<staging_version_after>"`:** Lưu lại `pin_src_version`, `trg_version_before`, `would_insert_cnt`, `pairs_sha256` để truyền vào bước `RUN`.
3. **Trong cửa sổ bảo trì đã tạm dừng luồng ghi PROD, chạy `p_mode = "RUN"`, `p_allow_prod_write = "true"`, `p_pin_src_version = "<staging_version_after>"`, `p_expected_pairs_sha256 = "<pairs_sha256>"` (`p_expected_pairs_sha256` là tham số bắt buộc ở mode `RUN`):** Trước khi ghi PROD, notebook đối chiếu `pairs_sha256` với `p_expected_pairs_sha256` (nếu đã đồng bộ từ lần chạy trước với `would_insert_cnt == 0` và `already_present_cnt > 0` sẽ thoát `NOOP_ALREADY_SYNCED`) và ghi file rollback manifest chứa đầy đủ `(source_id, event_id)` tại `abfss://sgr_visitvn_dev@onelake.dfs.fabric.microsoft.com/lh_vv_bronze.Lakehouse/Files/_manifests/brz_copy_init_3rd/<run_attempt_id>.json`. Sau đó mới thực hiện `MERGE INTO ... WHEN NOT MATCHED THEN INSERT` (insert-only) và kiểm tra `trg_version_after >= trg_version_before + 1`, commit đầu tiên sau `trg_version_before` phải là `operation == 'MERGE'` với `inserted_cnt == would_insert_cnt` (chỉ cho phép `OPTIMIZE` đồng bộ theo sau) cùng toàn vẹn 8 cột.
4. **Xử lý sự cố:** Không bao giờ chạy `RESTORE TABLE` tự động trên PROD (có thể xóa mất dữ liệu ghi đồng thời hợp lệ). Nếu cần rollback, lấy `attempt_id` và `manifest_uri` từ output/log **`RUN`** (`PRE_MERGE_MANIFEST_WRITTEN` hoặc `POST_MERGE_FAILURE_FORENSICS`) — không dùng `attempt_id` của `DRY_RUN` — để `DELETE` có kiểm soát đúng tập `(source_id, event_id)` đã chèn.
