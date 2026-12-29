# Thiết kế master data amenity và business_category (place type)

Tài liệu chuẩn cho master data amenity và business_category (place type). Đầu vào của hệ thống master data giữa Web Portal và Fabric.

> **[CẬP NHẬT 2026-12-28 · `20261228-refactor-amenity-business-category` (D-01..D-06)]**
> - **Tách bảng trên Web Portal (`poi_mgmt`)**: `business_category` đã tách khỏi `poi_mgmt.amenity` sang bộ 3 bảng chuẩn hóa JSONB do **team Portal sở hữu DDL & seed**: `poi_mgmt.business_sector` (11 ngành), `poi_mgmt.business_category` (142 loại hình, chỉ có `group_code`, **không có `group_code_label` và không có `category_group_code`/`category_group`**), `poi_mgmt.amenity_group` (17 nhóm amenity, đã xóa 7 `group_code` của `business_category`).
> - **`poi_mgmt.amenity`** giữ nguyên DDL 14 cột cũ nhưng **chỉ còn quản lý `amenity`** (203 giá trị × 3 `lang` = **609 dòng**, gồm 194 amenity gốc giữ nguyên `amenity_id` + 9 amenity Partner mới từ kiểm tra live DEV).
> - **`poi_mgmt.amenity_map_source`** giữ nguyên cấu trúc và **dùng chung** để map cả `amenity` lẫn `business_category` qua cặp `(enum_group_code, enum_code)` (tổng **934 dòng** = 448 map category + 486 map amenity, gồm 122 map `partner/enum` bổ sung).
> - **Fabric ingest & Silver dictionary**:
>   - `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` nạp đúng 5 bảng Portal cần dùng trên Fabric (`amenity`, `amenity_map_source`, `policy`, `business_sector`, `business_category`), ép `id::text AS id`, `labels::text AS labels` (không nạp `amenity_group` lên Fabric vì mọi node Silver/Gold đều không đọc).
>   - `NB_SLV_REF_DICTIONARY_AMENITIES` đọc 4 đầu vào bắt buộc (`slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_business_sector`, `slv_pm_business_category`), ghi `l1_max_loaded_at` cho cả 4 bảng (khớp cổng `Get_Flow_Gate_ENR` của `PL_VV_TRANS_SLV_TO_ENR_15M`), lọc bỏ các dòng category lịch sử còn tồn tại trong L1 `slv_pm_amenity`, và gán `NULL` (`CAST(NULL AS STRING)`) cho 3 cột `category_group_code`, `category_group`, `amenity_group` ở các dòng `is_category = true` (**không xử lý `group_code_label` cho `business_category`**).
>   - `NB_SLV_POI_ENTITY_NON_ENRICH` bỏ phụ thuộc `category_group_code` khi đọc place type của Partner: `place_type_value(text, enum_group_code)` duyệt các section top-level không thuộc policy (`policies`, `destination_regulations`, `terms_and_conditions`) theo thứ tự tăng dần.
> - **Triển khai chuẩn (non-prod / chưa go-live)**:
>   - Portal DEV / DB đang chạy: backup `pg_dump` rồi chạy tay bằng `psql` (`pgadmin`) file `sql/portal/patch_reconcile_amenity_business_category.pg.sql` (idempotent, gắn đủ 3 trigger `updated_at` cho 3 bảng mới).
>   - Fabric DEV: chạy `dist/fabric/notebooks/NB_APPLY_CATALOG.ipynb` tạo 4 bảng `brz_pm_business_{sector,category}` / `slv_pm_business_{sector,category}` → chạy `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (5 bảng) → `DROP` và tạo lại sạch `slv_ref_dictionary_amenities` (3 cột nhóm `nullable: true` từ DDL) + thêm 2 cạnh `slv_pm_business_sector`, `slv_pm_business_category` vào `ctrl_mng_pipeline_config` + xóa watermark cũ → deploy đồng thời `NB_SLV_REF_DICTIONARY_AMENITIES`, `NB_SLV_POI_ENTITY_NON_ENRICH` và cổng `PL_VV_TRANS_SLV_TO_ENR_15M`. Chi tiết nằm trong `.ai/tasks/20261228-refactor-amenity-business-category/runtime-runbook.md`.

Mục tiêu nghiệp vụ: thêm hoặc sửa amenity, place type và cấu hình map trên Web Portal mà không phải sửa tay bảng từ điển trên Fabric, không sửa notebook, không DROP bảng.

Dữ liệu seed (nạp một lần, D-23):

- 11 file JSON schema trong `docs/context/master-data-amentity/amentity/` (giữ nguyên, kể cả tên file `accomodation.json` và thư mục `amentity`).
- `docs/context/master-data-amentity/amentity/business_category_gg.json`: business category mới và bảng đối chiếu google type → `enum_code` (`sectors`, `business_category`, `gg_type_map`; D-59 đến D-62, D-76).

Policy dùng chung luồng nạp nhưng thiết kế riêng ở `policy_design.md`.

## 1. Mô hình

Ranh giới hệ thống và chủ sở hữu từng tầng:

| Tầng | Bảng | Grain | Chủ sở hữu | Ai ghi |
|---|---|---|---|---|
| Portal PostgreSQL | `amenity` | một giá trị × một `lang` (gồm cả place type) | Team Data: thiết kế, DDL, seed (D-98); team Portal quản lý dòng sau seed | Portal FE/BE; script seed D-23 một lần |
| Portal PostgreSQL | `amenity_map_source` | một giá trị raw của một `source` và `map_type`, map vào một (`enum_group_code`, `enum_code`) | Team Data: thiết kế, DDL, seed (D-98); team Portal quản lý dòng sau seed | Portal FE/BE (người dùng nhập cả map google); script seed D-23 |
| Portal PostgreSQL | `policy` | một `policy_code` × một `lang` (`policy_design.md`) | Team Data: thiết kế, DDL, seed (D-98); team Portal quản lý dòng sau seed | Portal FE/BE; script seed D-23 |
| Bronze | `lh_vv_bronze.dbo.brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` | một dòng portal đọc trong một lần nạp; chỉ append | Data platform | `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, Copy Data Activity |
| Silver L1 | `lh_vv_silver.dbo.slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` | đúng các dòng của bronze, giữ mọi phiên bản | Data platform | cùng pipeline, Copy Data Activity, ghi đè toàn bộ từ bronze |
| Silver | `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | một dòng map active × một `lang`, place type và amenity chung bảng, phân biệt bằng `is_category` | Data platform | một node `NB_SLV_REF_DICTIONARY_AMENITIES` trong `PL_VV_TRANS_SLV_TO_ENR_15M` |
| Consumer | `slv_poi_entity_non_enrich`, `slv_poi_amenity` → gold → `apps` | xem mục 9 | Data platform | node hiện có |

`pm` = portal master (D-90). Bảng portal là PostgreSQL của Web Portal, khác database partner; không dùng tiền tố `slv_pn_` (D-05).

Quy tắc chung:

- Portal sinh mọi khóa và hash. Fabric chỉ đọc và mang theo `amenity_id`, `enum_map_id`, `policy_id`, `amenity_hash`, `policy_hash`; không sinh, không sửa (D-08, D-83).
- Portal luôn cập nhật `updated_at` (UTC) và không xóa cứng; ngừng dùng là `is_active = false` (D-27, D-45, D-46).
- Phép join `amenity` với `amenity_map_source`, chọn phiên bản mới nhất và lọc `is_active` chỉ có ở node từ điển `NB_SLV_REF_DICTIONARY_AMENITIES`; tập D-35 cũng chỉ được viết ở node này (D-38, D-66, D-96).
- DDL ba bảng portal ở `sql/portal/init/portal_master_ddl.pg.sql`, seed ở `sql/portal/init/portal_master_seed.pg.sql`, do team Data sở hữu; đổi schema phải qua team Data (D-98). Schema `poi_mgmt`. Init môi trường mới chạy DDL rồi seed, mỗi file một lần.

```sql
-- Portal: các dòng map google gg_bool của ngành accommodation, nhãn tiếng Việt
SELECT m.source, m.map_type, m.enum_map_value, a.enum_group_code, a.enum_code, a.enum_label
FROM amenity_map_source m
JOIN amenity a
  ON a.enum_group_code = m.enum_group_code
 AND a.enum_code = m.enum_code
 AND a.lang = 'vi'
WHERE m.source = 'google' AND m.map_type = 'gg_bool'
  AND a.business_sector_code = 'accommodation'
  AND m.is_active AND a.is_active;
```

## 2. Phạm vi lấy từ file

Bảng `amenity` lấy **key thứ 2** của mỗi file ngành (key 1 `category` chỉ cho nhãn ngành, key 3 thuộc `policy`). Thêm khối `business_category` của `business_category_gg.json`.

**Quy tắc cấp key:** chỉ giữ 3 cấp mã: `business_sector_code` → `category_group_code` → `enum_group_code`. Cấp trung gian giữa key 2 và field bị bỏ, chỉ giữ key bên trong. Chấp nhận rủi ro trùng khóa khi bỏ cấp trung gian (D-22).

| File | Key trong file | `enum_group_code` |
|---|---|---|
| `attraction` | `facilities.classification.main_category` | `main_category` |
| `attraction` | `facilities.classification.specialty_tags` | `specialty_tags` |

**Không nạp:**

- Toàn bộ `other.json` (158 giá trị `ggmap_amentities`): ngành `other` không có amenity từ dữ liệu cũ; portal thêm khi cần (D-11, D-29, D-33, D-67). `other.json` chỉ là nguồn nhãn cho 12 business category mới (D-62).
- `attraction.facilities.visitor_logistics` (`recommended_duration_minutes`, `supported_languages`: 7 giá trị) và `attraction.facilities.highlights` (`name`, `description`) (D-67).
- Field không có enum (số hoặc chuỗi tự do): `event.organizer_profile.contact_support.support_hotline`, `event.organizer_profile.contact_support.community_group_url`, `transport_on_demand.operator_profile.fleet_size`. Schema sau này thêm field không có `enum` cũng bỏ qua.
- 7 giá trị `specialty_tags` tự do của partner `f_n_b` không có trong enum JSON (D-32).

**Business category (place type) và amenity (D-35):** giá trị có `enum_group_code` thuộc tập `main_category`, `core_competency`, `main_cuisine`, `business_category`, `business_model`, `vehicle_types`, `business_type` là business category; còn lại là amenity. `guide_languages` là amenity; `tour_n_activities` không có business category (D-61). Mỗi ngành có đúng một `enum_group_code` place type, ghi ở `business_category_gg.json` → `sectors`.

**Ngành `public_poi`** là ngành mới chỉ có business category (D-61): `category_group_code = facilities`, `enum_group_code = main_category`, nhãn nhóm dùng lại của `accommodation`.

Số giá trị khi nạp lần đầu (JSON + business category mới của `business_category_gg.json` + 18 amenity mới của D-81):

| `business_sector_code` | Key 2 (`category_group_code`) | Từ JSON | Business category mới | Amenity mới | Tổng giá trị | Business category | Amenity |
|---|---|---:|---:|---:|---:|---:|---:|
| `accommodation` | `facilities` | 40 | 8 | 11 | 59 | 14 | 45 |
| `attraction` | `facilities` | 35 | 11 | 5 | 51 | 24 | 27 |
| `event` | `organizer_profile` | 14 | 0 | 0 | 14 | 5 | 9 |
| `f_n_b` | `facilities` | 41 | 20 | 2 | 63 | 36 | 27 |
| `public_poi` | `facilities` | 0 | 18 | 0 | 18 | 18 | 0 |
| `shopping_n_retail` | `store_profile` | 36 | 3 | 0 | 39 | 16 | 23 |
| `spa_n_wellness` | `center_profile` | 26 | 3 | 0 | 29 | 13 | 16 |
| `tour_n_activities` | `logistics` | 18 | 0 | 0 | 18 | 0 | 18 |
| `transport_on_demand` | `operator_profile` | 10 | 1 | 0 | 11 | 5 | 6 |
| `transport_route_base` | `fleet_profile` | 21 | 0 | 0 | 21 | 6 | 15 |
| `vehicle_rental` | `logistics` | 13 | 0 | 0 | 13 | 5 | 8 |
| **Tổng** | | **254** | **64** | **18** | **336** | **142** | **194** |

Bảng `amenity` lần đầu: 336 giá trị × 3 `lang` (`vi`, `en`, `ko`) = **1,008** dòng. Số dòng `amenity_map_source` ở mục 4.

## 3. Bảng `amenity`

Một bảng gộp mã và nhãn, grain một giá trị × một `lang` (D-03). Place type nằm chung bảng, không có bảng place type riêng. Một `amenity_id` dùng chung cho mọi `lang` của cùng giá trị.

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `amenity_id` | `text` (UUID) | Không | Định danh giá trị, PK cùng `lang`. Script seed sinh một UUID ngẫu nhiên mỗi giá trị và ghi tường minh cho cả 3 dòng `lang` (D-73) | |
| 2 | `lang` | `text` | Không | Ngôn ngữ, PK cùng `amenity_id` | Key `vi` / `en` / `ko` |
| 3 | `business_sector_code` | `text` | Không | Mã ngành, viết `accommodation` (D-18) | Tên file, bỏ `.json`; `public_poi` từ `business_category_gg.json` |
| 4 | `business_sector` | `text` | Không | Nhãn ngành | `category.<lang>` |
| 5 | `category_group_code` | `text` | Không | Mã nhóm lớn | Tên key 2 |
| 6 | `category_group` | `text` | Không | Nhãn nhóm lớn | `<key 2>.field_title.<lang>` |
| 7 | `enum_group_code` | `text` | Không | Mã field chứa giá trị | Tên key cấp cuối, sau khi bỏ cấp trung gian |
| 8 | `amenity_group` | `text` | Không | Nhãn field (D-57 giữ tên) | `<field>.field_title.<lang>` |
| 9 | `enum_code` | `text` | Không | Mã giá trị, quy tắc mục 5 | `business_sector_code` + `-` + snake(enum) |
| 10 | `enum_label` | `text` | Không | Nhãn hiển thị của giá trị | `<field>.enum.<enum>.<lang>`; business category mới: `enum_label.<lang>` của `business_category_gg.json` |
| 11 | `amenity_hash` | `text` | Không | Băm khóa nghiệp vụ, UNIQUE | `uuid_format(md5(concat_ws('\|', business_sector_code, category_group_code, enum_group_code, enum_code, lang)))` |
| 12 | `is_active` | `boolean` | Không, mặc định `true` | Tín hiệu ngừng dùng duy nhất (D-45) | Portal |
| 13 | `created_at` | `timestamptz` | Không | Thời điểm tạo, UTC | Portal |
| 14 | `updated_at` | `timestamptz` | Không | Gán khi update thành công, UTC (D-46); cột watermark (D-63) | Portal |

- PK (`amenity_id`, `lang`). UNIQUE `amenity_hash`, tương đương UNIQUE (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`).
- Kiểu `text` cho ID và hash, `timestamptz` lưu UTC (D-75). `amenity_hash` là cột do seed ghi, có CHECK đúng công thức (D-100); `updated_at` mặc định `now()` khi INSERT; trigger `BEFORE UPDATE` gán `now()` ở mọi UPDATE, nằm ở `sql/portal/patch_pm_updated_at_trigger.pg.sql`, chạy sau DDL init và trước seed (D-102). Portal BE không ghi `updated_at`. Fabric chỉ đọc giá trị đã có (D-83).
- Một lần update chỉ đổi một dòng (`amenity_id`, `lang`) (D-46). Thêm một giá trị mới là 3 dòng `lang` cộng các dòng map.
- Không có cột giá trị enum gốc trên `amenity`: giá trị raw nằm ở `amenity_map_source.enum_map_value`. Không có cột xóa mềm; ngừng dùng chỉ qua `is_active`.
- `business_sector`, `category_group`, `amenity_group` lặp lại trên mọi giá trị cùng ngành / nhóm / field để một lần đọc là đủ nhãn. Thêm ngôn ngữ mới là thêm dòng, không thêm cột (D-10).

## 4. Bảng `amenity_map_source`

Lớp map từ giá trị raw của nguồn vào giá trị master (D-04). Fabric dùng bảng này để tra cứu; người dùng nhập cả map google trên portal.

| # | Cột | Kiểu | NULL | Mô tả |
|---|---|---|---|---|
| 1 | `enum_map_id` | `text` (UUID) | Không, mặc định UUID ngẫu nhiên | PK |
| 2 | `source` | `text` | Không | `partner` hoặc `google` (D-12). Nguồn `sgm` của bên thứ ba dùng dòng `google` |
| 3 | `map_type` | `text` | Không | `enum`, `gg_type`, `gg_bool` (D-43) |
| 4 | `enum_map_value` | `text` | Không | Giá trị raw, lưu nguyên văn (D-44) |
| 5 | `enum_group_code` | `text` | Không | Nhóm của giá trị đích (D-66) |
| 6 | `enum_code` | `text` | Không | Mã giá trị đích |
| 7 | `is_active` | `boolean` | Không, mặc định `true` | Ngừng dùng một dòng map sai |
| 8 | `created_at` | `timestamptz` | Không | UTC |
| 9 | `updated_at` | `timestamptz` | Không | UTC; cột watermark (D-63) |

- Khóa nghiệp vụ UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`) (D-66).
- Map theo cặp (`enum_group_code`, `enum_code`), không theo `enum_code` đơn lẻ. Không khai FK PostgreSQL tới `amenity` vì `amenity` có một dòng mỗi `lang`; ràng buộc "mỗi dòng map khớp đúng một giá trị mỗi `lang`" do script seed và node từ điển kiểm (mục 7, mục 12).
- `enum_map_value` không duy nhất theo (`source`, `map_type`): cùng chữ enum có ở nhiều ngành; một key google map vào amenity của nhiều ngành; một google type vừa là place type vừa là token amenity. Nhiều giá trị raw có thể trỏ một `enum_code` (D-60).

Ba `map_type`:

| `source` | `map_type` | `enum_map_value` lưu gì | Khớp khi | Ví dụ |
|---|---|---|---|---|
| `partner` | `enum` | Enum JSON nguyên văn, mọi enum của 10 file đều map (D-51) | Giá trị payload partner bằng `enum_map_value` | `Bar-Pub` → `f_n_b-bar_pub` |
| `google` | `gg_type` | Một google type (phần tử `primary_type` / `types_json`); mỗi token một dòng | Type của POI bằng `enum_map_value` | `steak_house` → `f_n_b-steakhouse` |
| `google` | `gg_bool` | Key lá của `source_flags_json`, bỏ đường dẫn | Giá trị key lá là `true` | `freeElectricVehicleParking` → `accommodation-ev_charging_station` |

Key lá đủ để định danh: 38 key lá google không trùng giữa các nhóm `accessibilityOptions`, `flags`, `parkingOptions`, `paymentOptions` (D-84). Google type có dạng `a -> b` trong dữ liệu nguồn lấy phần sau `->` (D-76).

Số dòng lần đầu:

| `source` / `map_type` | Phần | Dòng |
|---|---|---:|
| `partner` / `enum` | 254 enum JSON (D-51, D-67) | 254 |
| `google` / `gg_type` | Place type, `gg_type_map` của `business_category_gg.json` (D-59) | 300 |
| `google` / `gg_type` | Amenity: 14 token `TYPE_MATCH` + 201 token `JSON_MATCH` + `steak_house` (D-68 e, D-86) | 216 |
| `google` / `gg_bool` | 14 flag ghim có đích + 13 flag mới (D-68 a) + 10 dòng D-68 c (T07, T08, S01, S02, S03 ×2, F29, F33 ×2, A14) + 5 (D-79) | 42 |
| **Tổng** | | **812** |

## 5. Quy tắc `enum_code`

`enum_code` = `business_sector_code` + `-` + snake(enum) (D-28). snake(enum):

1. Thay `&` bằng ` n ` (theo cách đặt tên có sẵn: `f_n_b`, `spa_n_wellness`, `music_n_entertainment`).
2. Mọi chuỗi ký tự không phải chữ hoặc số thay bằng một `_`.
3. Bỏ `_` ở đầu và cuối, chuyển chữ thường.

Giá trị đã là snake_case (`event.core_competency`) giữ nguyên phần sau tiền tố. Kiểm tra trên 254 enum JSON: không có mã trùng. Giới hạn: hai field cùng ngành có cùng enum sẽ ra cùng mã.

| `enum` | `enum_group_code` | `enum_code` |
|---|---|---|
| `Hotel` | `main_category` | `accommodation-hotel` |
| `Swimming Pool` | `general_amenities` | `accommodation-swimming_pool` |
| `24/7 Security` | `safety_and_hygiene` | `accommodation-24_7_security` |
| `Campground/ Glamping` | `main_category` | `accommodation-campground_glamping` |
| `Zoo-Aquarium` | `main_category` | `attraction-zoo_aquarium` |
| `music_n_entertainment` | `core_competency` | `event-music_n_entertainment` |
| `Bakery & Dessert` | `main_cuisine` | `f_n_b-bakery_n_dessert` |
| `Bar & Pub/ Nightlife` | `main_cuisine` | `f_n_b-bar_n_pub_nightlife` |
| `Outdoor/Al Fresco Seating` | `facilities_and_ambience` | `spa_n_wellness-outdoor_al_fresco_seating` |
| `Private Dining Room (VIP)` | `facilities_and_ambience` | `spa_n_wellness-private_dining_room_vip` |

**Mã dùng ở hai nhóm.** Sau khi nạp `business_category_gg.json`, `f_n_b-buffet` và `f_n_b-fine_dining` có ở cả `specialty_tags` (amenity, từ JSON) và `main_cuisine` (business category mới). `amenity_hash` vẫn duy nhất vì có `enum_group_code`. Vì vậy map và mọi bảng hạ nguồn dùng cặp (`enum_group_code`, `enum_code`), không dùng `enum_code` đơn lẻ (D-66, D-70). Mã trong `business_category_gg.json` giữ nguyên.

Giá trị mới không có trong JSON (business category của D-59, 18 amenity của D-81, giá trị portal thêm sau này) dùng cùng quy tắc, ví dụ key google `freeStreetParking` → `accommodation-free_street_parking`.

## 6. Luồng nạp Fabric

Công cụ: Copy Data Activity trong một Data Pipeline riêng cho master data (D-36). Pipeline không có notebook, không cần Spark session.

**Pipeline** `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (D-89): concurrency 1, lịch 30 phút, có trigger tay. Tham số `p_full_reload` (bool, mặc định `false`) và `p_tables` (mặc định cả ba bảng `amenity`, `amenity_map_source`, `policy`). Fabric kết nối PostgreSQL portal qua Fabric connection (D-46).

Với mỗi bảng `<t>`, chạy tuần tự:

1. `Lookup_WM`: SQL analytics endpoint của `lh_vv_silver`: `SELECT MAX(updated_at) FROM dbo.slv_pm_<t>`. `lower` = giá trị đó − 10 phút; NULL khi bảng rỗng hoặc `p_full_reload = true` (D-63). Khi đưa vào query portal (bước 2, 3), `lower` là literal `timestamptz` ghi đủ microsecond và có offset UTC tường minh, ví dụ `'2026-12-08T09:30:00.123456+00:00'::timestamptz`; không dùng literal không có offset (PostgreSQL sẽ hiểu theo `TimeZone` của session).
2. Idle-skip guard (D-88): `Lookup_SRC_FP` trên portal và `Lookup_L1_FP` trên endpoint tính (`count(*)`, `max(updated_at)`, tổng `updated_at` theo epoch microsecond) trên `updated_at >= lower`; phía L1 chỉ lấy batch có `_loaded_at` lớn nhất. Bằng nhau thì bỏ bước 3–4 của bảng này.
3. `Copy_BRZ`: query portal `SELECT <cột tường minh> FROM <t> WHERE updated_at >= '<lower>'::timestamptz` với `<lower>` là literal có offset UTC của bước 1 (không lọc khi `lower` NULL); sink `lh_vv_bronze.dbo.brz_pm_<t>`, append. Cột thêm: `_loaded_at` = thời điểm trigger pipeline, `_pipeline_run_id` = `@pipeline().RunId`, `_watermark_from` = `lower`. Mapping cột khai báo tường minh trong pipeline (D-53).
4. `Copy_L1`: nguồn là bảng Lakehouse `brz_pm_<t>` (cả bảng, không qua SQL endpoint), sink `lh_vv_silver.dbo.slv_pm_<t>`, ghi đè.

**Watermark** không lưu ở `ctrl_mng_watermark` và không thêm dòng `ctrl_*` nào. Watermark suy ra từ `max(updated_at)` của `slv_pm_<t>` (L1), theo giờ portal, không theo giờ Fabric (D-63). Lý do: pipeline không có Spark nên không ghi được bảng ctrl Delta; watermark suy ra commit cùng dữ liệu và tự lành. Nếu `Copy_L1` lỗi sau `Copy_BRZ`, L1 vẫn chỉ max cũ nên lần sau đọc lại đúng cửa sổ đó.

**Khoảng chồng lấn** 10 phút giữ cho mọi lần nạp thật; dòng đọc trùng được loại ở bước chọn phiên bản mới nhất của node từ điển (mục 7). Không full load định kỳ. Reset watermark để nạp lại toàn bộ: chạy tay với `p_full_reload = true`.

**Cột từng tầng:**

| Tầng | Cột | Quy tắc |
|---|---|---|
| `brz_pm_*` | mọi cột portal, cùng tên | Chỉ append; không update, không xóa, không dedupe |
| `brz_pm_*` | `_loaded_at` (`STRING`), `_pipeline_run_id` (`STRING`), `_watermark_from` (`STRING`, NULL khi đọc toàn bộ) | Cột kỹ thuật (D-74); task implement ghi `[PROPOSED]` vào `docs/context/02_NAMING_CONVENTION.md` §5.2. Kiểu theo OBS-COPY-1, AD-1 |
| `slv_pm_*` | đúng các cột của bronze, cùng tên và kiểu, gồm ba cột kỹ thuật và `created_at` / `updated_at` của portal | 1:1, không transform nghiệp vụ, giữ mọi phiên bản (D-38). Không đổi tên `src_`, không thêm cột audit |

Kiểu Lakehouse mà Copy Data Activity ghi ra cho `text`, `boolean`, `timestamptz`, `integer`: task implement chạy một lần copy ở DEV và ghi schema trước khi viết DDL (D-74). `slv_pm_*` không có khóa: phiên bản định danh bằng PK portal + `updated_at`; có thể có dòng trùng hệt nhau do khoảng chồng lấn.

**Ranh giới commit:**

| Ranh giới | Đơn vị nguyên tử | Lỗi giữa chừng |
|---|---|---|
| Seed portal (D-23) | Một transaction cho cả file `.sql` | Fabric không thấy gì |
| Sửa trên portal | Một dòng (D-46); giá trị mới là 3 dòng `lang` cộng các dòng map | Một lần nạp có thể thấy một phần giá trị; lần sau bổ sung đủ |
| `Copy_BRZ` | Một Delta append | Chưa commit, hoặc batch chỉ nằm ở bronze |
| `Copy_L1` | Một Delta overwrite | L1 giữ phiên bản trước; watermark và guard vẫn trỏ batch cũ |
| Node từ điển | Một MERGE cho cả bảng từ điển (dòng place type và amenity cùng commit) | Từ điển giữ trạng thái trước; edge không tiến; node chạy lại |

Không có transaction xuyên bảng; mọi ranh giới chạy lại an toàn. Bronze chạy lại chỉ thêm phiên bản trùng, không đổi kết quả sau bước chọn phiên bản. Copy activity retry 2 lần, cách 60 giây; lần chạy kế tiếp lặp lại cùng cửa sổ vì watermark chưa tiến. Dòng commit trễ hơn 10 phút so với `updated_at` không được phát hiện; nó về ở lần sửa kế tiếp của dòng đó hoặc khi chạy `p_full_reload = true` (chấp nhận theo D-63). Mất bronze hoặc L1: chạy `p_full_reload = true` để nạp lại trạng thái portal hiện tại; mất lịch sử phiên bản, từ điển không bị ảnh hưởng.

Pipeline master và `PL_VV_TRANS_SLV_TO_ENR_15M` không phối hợp với nhau. Node đọc phiên bản Delta đã ghim, nên L1 bị ghi đè trong lúc flow chạy sẽ được thấy ở lần chạy sau. Độ trễ xấu nhất portal → gold khoảng 30 + 15 + 60 phút, cộng bước chuyển gold → `apps` (D-89).

## 7. Bảng từ điển

Một bảng mới `lh_vv_silver.dbo.slv_ref_dictionary_amenities` thay cả `ref_dictionary_amenities` và `ref_dictionary_place_type` (D-40, D-96). Place type và amenity nằm chung bảng, phân biệt bằng cột `is_category`. Bảng do một node `RECOMPUTE` `NB_SLV_REF_DICTIONARY_AMENITIES` trong `PL_VV_TRANS_SLV_TO_ENR_15M` ghi:

| Bảng | Node | Grain | Khóa |
|---|---|---|---|
| `slv_ref_dictionary_amenities` | `NB_SLV_REF_DICTIONARY_AMENITIES` | một dòng map active × một `lang`; place type và amenity chung bảng | (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`) |

Khóa = khóa nghiệp vụ D-66 của `amenity_map_source` × `lang` (D-91). `is_category` = `enum_group_code` thuộc tập D-35; cột này không thuộc khóa. Tập D-35 chỉ được viết trong node từ điển; consumer lọc theo `is_category`, không lặp lại tập này (D-96). Thêm ngôn ngữ là thêm dòng, không thêm cột (D-10). Không có cột `is_active`: chỉ dòng active có mặt; dòng ngừng dùng bị xóa mềm.

**Cột:**

| Cột | Kiểu | NULL | Nguồn | Quy tắc |
|---|---|---|---|---|
| `source_name` | `STRING` | Không | `slv_pm_amenity_map_source.source` | Giữ tên cột cũ để consumer tra theo `source_name`; thuộc khóa |
| `map_type` | `STRING` | Không | map `map_type` | `enum`, `gg_type`, `gg_bool` (D-43). Dòng `is_category = true` chỉ có `enum` (partner) hoặc `gg_type` (google); thuộc khóa |
| `enum_map_value` | `STRING` | Không | map `enum_map_value`, nguyên văn | Cột raw duy nhất, không dùng tên `place_type` (D-96). Chuẩn hóa ở consumer (D-44); thuộc khóa |
| `enum_group_code` | `STRING` | Không | map (bằng giá trị qua phép join) | Thuộc khóa (D-66). Với dòng `is_category = true` là đoạn cuối của đường dẫn partner (D-80) |
| `enum_code` | `STRING` | Không | map | Thuộc khóa. Với dòng `is_category = true` là `business_category_code` của POI (D-71) |
| `lang` | `STRING` | Không | `slv_pm_amenity.lang` | Thuộc khóa (D-10, D-41) |
| `is_category` | `BOOLEAN` | Không | node tính: `true` khi `enum_group_code` thuộc tập D-35 | D-96. Không thuộc khóa; nằm trong nội dung băm `row_hash` |
| `business_sector_code` | `STRING` | Không | dòng giá trị | Lọc ngành (mục 8); `business_sector` của POI khi khớp place type (D-42); khóa cặp của quy tắc nhãn ngành D-97 |
| `business_sector` | `STRING` | Không | dòng giá trị, nhãn ngành của `lang` | Đầu vào của quy tắc nhãn ngành D-97 |
| `category_group_code` | `STRING` | Không | dòng giá trị | Có trên mọi dòng. Với dòng `is_category = true` là đoạn đầu của đường dẫn partner `<category_group_code>.[classification.]<enum_group_code>` (D-80, D-91, D-94) |
| `category_group` | `STRING` | Không | dòng giá trị, nhãn của `lang` | Có trên mọi dòng |
| `amenity_group` | `STRING` | Không | dòng giá trị, nhãn field của `lang` | Có trên mọi dòng (D-57) |
| `enum_label` | `STRING` | Không | dòng giá trị, nhãn của `lang` | Cột nhãn duy nhất (D-96). Với dòng `is_category = true` là nhãn business category |
| `enum_map_id`, `amenity_id` | `STRING` | Không | khóa L1 | Mang theo, không sinh trên Fabric (D-08) |
| `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 | nền tảng | thư viện node | Theo `02_NAMING_CONVENTION.md` §5.2; `created_at` / `updated_at` của portal không mang sang |

Không tạo các cột `place_type`, `business_category` (D-96) và `is_active` (D-45).

**Cột cũ → cột mới** (mọi cột consumer đang đọc; mọi cột mới nằm ở `slv_ref_dictionary_amenities`):

| Bảng cũ | Cột cũ | Cột mới |
|---|---|---|
| `ref_dictionary_place_type` | (cả bảng) | các dòng `is_category = true` |
| `ref_dictionary_place_type` | `source_name` | `source_name` |
| `ref_dictionary_place_type` | `place_type` | `enum_map_value`, kèm `map_type` (`gg_type` cho google, `enum` cho partner); `enum_group_code`, `enum_code`, `lang` đủ khóa |
| `ref_dictionary_place_type` | `is_active` | bỏ; dòng có mặt là active |
| `ref_dictionary_place_type` | `business_sector` (mã) | `business_sector_code` |
| `ref_dictionary_place_type` | `business_category` | `enum_label` của dòng `lang = 'en'`; mã ở `enum_code` |
| `ref_dictionary_place_type` | `business_category_vi` | `enum_label` của dòng `lang = 'vi'` (chỉ ở từ điển; cột ở entity và gold bị bỏ, D-71, D-95) |
| `ref_dictionary_place_type` | `category_group` (nghĩa cũ) | bỏ (D-30). `category_group_code` / `category_group` mới là key 2 của JSON và nhãn của nó, nghĩa khác |
| `ref_dictionary_place_type` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | bỏ (D-14) |
| `ref_dictionary_amenities` | (cả bảng) | các dòng `is_category = false` |
| `ref_dictionary_amenities` | `source_name` | `source_name` |
| `ref_dictionary_amenities` | `is_active` | bỏ; dòng có mặt là active |
| `ref_dictionary_amenities` | `business_sector` (mã) | `business_sector_code` |
| `ref_dictionary_amenities` | `amenity_group` (mã) | `enum_group_code`; tên `amenity_group` nay là nhãn (D-57) |
| `ref_dictionary_amenities` | `amenity_raw` | `map_type` + `enum_map_value`: một key lá hoặc một google type mỗi dòng, không còn đường dẫn hay chuỗi `json_type` (D-43) |
| `ref_dictionary_amenities` | `amenity` | (`enum_group_code`, `enum_code`) |
| `ref_dictionary_amenities` | `amenity_en`, `amenity_vi` | `enum_label` của dòng `lang = 'en'` / `'vi'` |
| `ref_dictionary_amenities` | `service_flags` | bỏ (D-14) |

**Các bước dựng** (node đọc `slv_pm_amenity` và `slv_pm_amenity_map_source` qua `ctx.input`):

1. Phiên bản mới nhất theo khóa portal ((`amenity_id`, `lang`); `enum_map_id`): sắp `updated_at` DESC, `_loaded_at` DESC, `_pipeline_run_id` DESC. Dòng bằng nhau về khóa và `updated_at` nhưng khác nội dung được đếm là `version_conflict` (portal vi phạm D-27); lần nạp sau thắng.
2. Cổng đầy đủ, trước mọi bộ lọc: nếu khóa portal (`enum_map_id`, (`amenity_id`, `lang`)) đã có dòng live trong từ điển mà không còn trong L1 thì node lỗi `QualityGateError` và giữ trạng thái cũ, không xóa mềm. Portal không xóa cứng, nên thiếu khóa nghĩa là L1 chưa đủ.
3. Giữ `is_active = true` ở cả hai phía (D-45).
4. Inner join theo (`enum_group_code`, `enum_code`); một dòng mỗi `lang`.
5. Tính `is_category` = `enum_group_code` thuộc tập D-35. Không tách bảng.
6. Cách ly dòng lỗi (mục 10): luật "dòng map khớp nhiều hơn một dòng giá trị" áp cho mọi dòng; hai luật "một giá trị ra nhiều hơn một place type" chỉ áp cho dòng `is_category = true`.
7. Tính metric (mục 10) trên các dòng sẽ ghi, gồm `sector_label_conflicts`.
8. Ghi bằng một MERGE theo `row_hash`; dòng không còn trong kết quả bị xóa mềm (`deleted_at`). `is_category` nằm trong nội dung băm, nên đổi tập D-35 sẽ cập nhật dòng ở lần chạy sau.

Cách ly thay vì làm lỗi node: lỗi gõ trên portal không được dừng xử lý POI của mọi ngành. Lỗi cấu trúc (bước 2) vẫn làm lỗi node.

**Edge trong `PL_VV_TRANS_SLV_TO_ENR_15M`** (dòng `RECOMPUTE` trong `ctrl_mng_pipeline_config`; không thêm bảng, cột hay loại dòng `ctrl_*` nào), đúng bốn edge:

- `slv_pm_amenity` → `slv_ref_dictionary_amenities`; `slv_pm_amenity_map_source` → `slv_ref_dictionary_amenities`.
- `slv_ref_dictionary_amenities` → `slv_poi_entity_non_enrich`; `slv_ref_dictionary_amenities` → `slv_poi_amenity`.
- Edge của hai bảng `ref_dictionary_*` cũ chuyển inactive khi cutover (mục 11).

Thứ tự kết quả: từ điển → `slv_poi_entity_non_enrich` → `slv_poi_amenity` → `gld_enr_poi_info`. Node từ điển chỉ chạy khi một phiên bản L1 đổi (edge mailbox); cùng đầu vào thì MERGE báo 0 / 0 / 0, không tạo phiên bản mới, consumer không recompute. Một MERGE ghi cùng lúc dòng place type và dòng amenity, nên consumer không bao giờ thấy một nửa đã cập nhật. Đổi lại: thay đổi chỉ ở place type vẫn đánh thức `slv_poi_amenity` (và ngược lại); lần recompute đó kết thúc 0 / 0 / 0. Từ điển là bảng silver nên gold chỉ đọc silver; từ điển cũ và mới không cùng cấp cho một consumer.

## 8. Rule tra cứu

Bốn nhánh tra cứu, đều đọc `slv_ref_dictionary_amenities` với điều kiện `is_category` (không đọc `slv_pm_*`). Chuẩn hóa chuỗi giữ ở consumer như hiện hành (D-44); nguồn `sgm` của bên thứ ba đổi thành `google` trước khi tra.

| Nhánh | Consumer | Từ điển, điều kiện | Giá trị raw | Chuẩn hóa | Lọc ngành |
|---|---|---|---|---|---|
| Place type google | `NB_SLV_POI_ENTITY_NON_ENRICH` | `slv_ref_dictionary_amenities`, `is_category = true`, `source_name = 'google'`, `map_type = 'gg_type'` | `primary_type`; không khớp thì phần tử đầu tiên của `types_json` khớp được (theo vị trí) | `lower(trim())` | Không (nhánh này xác định ngành) |
| Place type partner | `NB_SLV_POI_ENTITY_NON_ENRICH` | `slv_ref_dictionary_amenities`, `is_category = true`, `source_name = 'partner'`, `map_type = 'enum'` | Giá trị ở `<category_group_code>.<enum_group_code>` của ngành POI trong payload `amentities`; không có thì ở `<category_group_code>.classification.<enum_group_code>` (D-80, D-84, D-94) | Đúng chữ | Có: chỉ dòng của `business_sector_code` của POI |
| Amenity google | `NB_SLV_POI_AMENITY` | `slv_ref_dictionary_amenities`, `is_category = false`, `source_name = 'google'`, `map_type` = `gg_bool` hoặc `gg_type` | `gg_bool`: key lá của `source_flags_json` có giá trị `true`; `gg_type`: từng phần tử `types_json` | như hiện hành | Có (D-69) |
| Amenity partner | `NB_SLV_POI_AMENITY` | `slv_ref_dictionary_amenities`, `is_category = false`, `source_name = 'partner'`, `map_type = 'enum'` | Giá trị enum trong payload partner | `trim()` | Có (D-64) |

Quy tắc chung:

- **Đường dẫn place type partner** dựng từ cột `category_group_code` và `enum_group_code` của các dòng `is_category = true` cùng ngành POI trong `slv_ref_dictionary_amenities` (D-91, D-96), không ghim cứng theo ngành trong notebook. Đọc `<category_group_code>.<enum_group_code>` trước; không có thì đọc `<category_group_code>.classification.<enum_group_code>`. `classification` là hằng định dạng duy nhất, không có cột ở master (D-94). Ví dụ `accommodation`: `facilities.main_category`; `attraction`: `facilities.classification.main_category`; `f_n_b`: `facilities.main_cuisine`; `event`: `organizer_profile.core_competency`. Dữ liệu P-01d: chỉ `attraction` dùng cấp `classification`, không ngành nào có cả hai dạng (F-08). Giá trị là key enum JSON, đúng chữ (D-84, F-09).
- **`vehicle_types`** của `transport_route_base` là mảng: lấy phần tử đầu tiên; mảng nhiều hơn một phần tử ghi log (D-85).
- **Lọc ngành:** POI ngành NULL không khớp dòng nào ở các nhánh có lọc. Key nằm ngoài ngành của POI không được đọc (D-84). Hệ quả chấp nhận: 3 POI `event` mang tag `f_n_b` không nhận tag đó (D-64).
- **Không khớp:** giá trị raw không có dòng từ điển active không sinh dòng hạ nguồn, chỉ ghi số lượng vào log theo nguồn và ngành (D-48). Với place type, POI không khớp nhận `business_category_code` = `business_sector_code` của POI và `business_category` = nhãn ngành `business_sector` ở `lang = 'en'`, tra theo `business_sector_code`; nhãn ngôn ngữ khác tra theo `business_sector_code` + `lang` (D-92). Nhãn ngành của một cặp (`business_sector_code`, `lang`) = `min(business_sector)` trên mọi dòng live của `slv_ref_dictionary_amenities` có cặp đó, cả `is_category = true` và `false` (D-97). Kết quả có đúng một dòng mỗi cặp và được gộp trước khi join với POI, nên join không nhân dòng; cùng trạng thái từ điển luôn ra cùng nhãn, kể cả khi portal mới sửa nhãn ngành ở một phần các dòng (D-46). `min` là thứ tự chuỗi nhị phân của Spark, không theo collation ngôn ngữ. Cần cả hai giá trị `is_category` vì có ngành chỉ có một loại dòng (`tour_n_activities` không có business category, D-61; `public_poi` chỉ có business category). Ngành không có nhãn trong từ điển giữ fallback hiện tại của nhánh: nhánh google ghi ngành `other`, nên `business_category_code` = `other` và `business_category` = `other`. Ví dụ POI partner `tour_n_activities` (ngành không có business category, D-61): `business_category_code` = `tour_n_activities`, `business_category` = nhãn `en` của ngành. Hệ quả chấp nhận: POI partner ngành NULL có `business_category_code` NULL.
- **Nhãn ngôn ngữ khác của POI đã khớp:** tra theo `business_category_code` + `lang` trên dòng `is_category = true`, lấy distinct (`enum_code`, `lang`, `enum_label`); mã fallback (mã ngành) dùng nhãn ngành D-97.
- **Gộp về khóa:** `NB_SLV_POI_AMENITY` gộp về khóa (`poi_id`, `enum_group_code`, `enum_code`, `lang`) sau khi tra. Hai giá trị raw cùng map vào một giá trị (ví dụ `freeParkingLot` và `paidParkingLot` → `accommodation-parking`) cho một dòng mỗi `lang`.
- **Bỏ tập ghim:** `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` và `resolve_condition` của `NB_SLV_POI_AMENITY` bị bỏ; điều kiện khớp là `map_type` + `enum_map_value` của từ điển (D-43).
- Mỗi consumer giữ `QualityGateError` trùng khóa của mình để phòng thủ.

## 9. Bảng hạ nguồn và consumer

**Bảng amenity hạ nguồn** `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` (D-41, D-58, D-70):

- Grain: một POI × một giá trị amenity × một `lang`. Khóa (`poi_id`, `enum_group_code`, `enum_code`, `lang`). `poi_id` không đổi và không chứa ngôn ngữ (`AGENTS.md` §7).

| Cột | Kiểu (Lakehouse / PostgreSQL) | Nguồn | Ghi chú |
|---|---|---|---|
| `poi_id` | `STRING` / `text` | không đổi | khóa |
| `business_sector` | `STRING` / `text` | `business_sector_code` của từ điển | giữ tên, vẫn là mã |
| `enum_group_code` | `STRING` / `text` | từ điển | khóa; thay cột mã cũ `amenity_group` |
| `enum_code` | `STRING` / `text` | từ điển | khóa; thay cột cũ `amenity` |
| `lang` | `STRING` / `text` | từ điển | khóa |
| `amenity_group` | `STRING` / `text` | nhãn của `lang` | nay là nhãn |
| `enum_label` | `STRING` / `text` | nhãn của `lang` | thay `amenity_en`, `amenity_vi` |
| `row_hash`, `created_at`, `updated_at`, `deleted_at` | `STRING`, `TIMESTAMP` ×3 | thư viện node | không đổi |

Bỏ khỏi cột và khóa: `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags` (D-50, D-65, D-70). Cột kỹ thuật riêng hiện có của `apps.srv_poi_amenity` trong `sql/postgres/gld_srv_serve.pg.sql` giữ nguyên. Hai giá trị raw cùng map vào một giá trị cho một dòng mỗi `lang` (mục 8).

**Bảng entity và gold info:**

| Bảng / đối tượng | Bỏ | Thêm / đổi |
|---|---|---|
| `slv_poi_entity_non_enrich` | `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `business_category_vi` (D-30, D-50, D-71) | Thêm `business_category_code` = `enum_code` của dòng `is_category = true` khớp (D-71, D-95, D-96); `business_category` = `enum_label` của dòng đó ở `lang = 'en'` (D-82, D-96); `business_sector` = mã. Nhãn ngôn ngữ khác tra từ điển bằng `business_category_code` + `lang` (mục 8). Không khớp: mã ngành và nhãn ngành theo D-97 (mục 8, D-92) |
| `gld_enr_poi_info` (`NB_ENR_POI_INFO`) | `category_group`, năm cột ước lượng trên, `service_flag` (D-50); `business_category_vi` (D-71, D-95) | Thêm `business_category_code` từ entity (D-95) |
| `NB_GLD_SRV_POI_INFO` | sáu tên trên và `business_category_vi` khỏi `ENTITY_OUT_COLS` và `_require` (D-50, D-95) | Thêm `business_category_code` vào `ENT_COLS`, `ENTITY_OUT_COLS`, `OUT_COLS` (D-95). `gld_srv_poi_info` và `apps.srv_poi_info` không mất cột (bảy tên bỏ không có trong `DEST_COLS` hay `sql/postgres/gld_srv_serve.pg.sql`, D-78) và có thêm cột `business_category_code` (`STRING` / `text`, nullable) |

**Consumer phải sửa** (task implement; D-54, D-77):

| Consumer | Thay đổi |
|---|---|
| `NB_SLV_REF_DICTIONARY_AMENITIES` (mới) | Node `RECOMPUTE` ghi `slv_ref_dictionary_amenities` theo mục 7; nơi duy nhất viết tập D-35; ghi `sector_label_conflicts` và các metric mục 10 vào `qg_json` (D-96, D-97) |
| `NB_SLV_POI_ENTITY_NON_ENRICH` (`b1entitybuild`) | `SPEC.inputs["dict"]` → `slv_ref_dictionary_amenities`, một input duy nhất. Khớp place type trên dòng `is_category = true` theo `source_name` + `map_type` + `enum_map_value`; bỏ lọc `is_active`; đọc `business_sector_code`, `enum_code`, `enum_label` (`lang = 'en'`) làm `business_category`. Cùng input đó dựng quan hệ nhãn ngành D-97 (mọi dòng, gộp trước khi join). Đường dẫn partner theo `category_group_code` / `enum_group_code` (mục 8, D-94); bỏ `category_group`, năm cột ước lượng, quy tắc suy partner qua dòng google (D-20) |
| `NB_SLV_POI_AMENITY` (`d1amenmatch`, `d1amenbuild`) | Bỏ `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`, `resolve_condition`; `SPEC.inputs["dict"]` → `slv_ref_dictionary_amenities`, chỉ dòng `is_category = false`; `OUT_COLS` và `pk` theo bảng trên; dòng không có `enum_code` không ghi (D-48) |
| `NB_GLD_SRV_POI_AMENITY` | `OUT_COLS`, `pk` như `slv_poi_amenity` |
| `NB_ENR_POI_INFO` (cell `36415d3b`) | Bỏ cột output `business_category_vi`; bỏ `avg_range_min`, `canonical_candidate` khỏi `REQUIRED_COLS["entity"]`; bỏ `service_flags`, `_service_flag` và cột `service_flag`; bỏ kiểm tra `avg_range_min_unfixed`, `service_flag IS NULL`. Nếu notebook không còn đọc cột nào của `slv_poi_amenity` ngoài `poi_id` thì gỡ input đó |
| `NB_GLD_SRV_POI_INFO` (`srvinfobuild`) | Như bảng trên |
| `NB_SETUP_LEGACY_GOLD_POI` (`p_scope` `gld_init` / `gld`, D-12) | Khớp token với `enum_map_value` và `enum_label` (`lang` in `en`, `vi`) đọc từ các dòng live `is_category = false` của `slv_ref_dictionary_amenities`, không đọc L1; giữ đủ ba cách khớp hiện hành; output như `gld_srv_poi_amenity` (D-49, D-77) |
| `NB_SETUP_GLD_INIT_DDL` | DDL `gld_init_srv_poi_amenity` cùng cột với `gld_srv_poi_amenity` mới; DDL bảng init của `gld_srv_poi_info` thêm `business_category_code` (D-95) |
| `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY` | DDL `slv_pm_*`, `slv_ref_dictionary_amenities`, `slv_poi_amenity` mới; `business_category_code` ở `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`; bỏ DDL và seed của `ref_dictionary_*` |
| `sql/postgres/gld_srv_serve.pg.sql` | `apps.srv_poi_amenity` theo bảng trên, PK (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `apps.srv_poi_info` thêm `business_category_code text` (D-95) |
| `services/data-serving-service` | `SrvPoiAmenity`, `PoiAmenityGroupResponse`, `PoiControllerIntegrationTest`, `PoiServiceTest`: bỏ `amenityRaw`, `amenityEn`, `amenityVi`, `serviceFlags`; thêm `lang`, `enumGroupCode`, `enumCode`, `enumLabel`. `SrvPoiInfo` có thể ánh xạ `business_category_code`. Output API định nghĩa ở task API (D-17) |
| Test notebook và pipeline đang ghim DDL, seed, edge, `"dict"` | Viết lại theo cột mới |

Lineage: `brz_pm_*` ← portal; `slv_pm_*` ← `brz_pm_*`; `slv_ref_dictionary_amenities` ← `slv_pm_amenity`, `slv_pm_amenity_map_source`; `slv_poi_entity_non_enrich` ← đầu vào hiện có + `slv_ref_dictionary_amenities` (dòng `is_category = true` để khớp place type; mọi dòng cho nhãn ngành D-97); `slv_poi_amenity` ← `slv_3p_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_pn_business_services`, `slv_pn_business_service_i18ns`, `slv_ref_dictionary_amenities` (dòng `is_category = false`); `gld_srv_poi_amenity` ← `slv_poi_amenity`; `apps.srv_poi_amenity` ← `gld_srv_poi_amenity`; bảng init legacy ← `slv_ref_dictionary_amenities` (dòng `is_category = false`). Gold không đọc gold.

## 10. Vận hành

**Ngừng dùng (D-45).** Người dùng đặt `is_active = false` trên portal. Dòng từ điển của giá trị đó bị xóa mềm ở lần build kế tiếp; `slv_poi_amenity` → `gld_srv_poi_amenity` → `apps.srv_poi_amenity` nhận `deleted_at` ở lần `RECOMPUTE` và lần chuyển sang `apps` kế tiếp; API đã lọc `deleted_at`. Không DROP bảng. Place type ngừng dùng thì POI của type đó thành không khớp ở lần recompute kế tiếp (mục 8).

**Lỗi từng phần:**

| Trường hợp | Hành vi |
|---|---|
| Portal hoặc connection lỗi | Pipeline master lỗi; L1 và từ điển giữ trạng thái cũ; flow POI chạy tiếp |
| Bronze đã ghi, L1 chưa | Tự lành ở lần chạy sau (mục 6) |
| L1 rỗng hoặc thiếu khóa portal đã có ở từ điển | Cổng đầy đủ dừng node bằng `QualityGateError`, không xóa mềm (portal không xóa cứng, nên thiếu khóa nghĩa là L1 chưa đủ) |
| Dòng map có (`enum_group_code`, `enum_code`) không có giá trị active ở một `lang` | Bị inner join bỏ; đếm `orphan_map_rows` |
| Dòng map khớp nhiều hơn một dòng giá trị ở một `lang` (mọi `is_category`) | Cách ly; đếm |
| Một google `gg_type` ra nhiều hơn một place type trong các dòng `is_category = true` | Cách ly mọi dòng `is_category = true` của giá trị đó; đếm; POI liên quan nhận fallback D-92. Dòng `is_category = false` cùng `enum_map_value` không bị đếm hay cách ly |
| Một giá trị partner ra nhiều hơn một `enum_code` trong (ngành, `enum_group_code`) trong các dòng `is_category = true` | Như trên |
| Một ngành có hơn một nhãn `business_sector` ở một `lang` | Không cách ly; quy tắc D-97 chọn `min`; đếm `sector_label_conflicts` |
| Consumer bỏ sót lọc `is_category` | Lỗi thiết kế, không phải lỗi dữ liệu: `QualityGateError` trùng khóa của consumer hoặc bước đối chiếu ở cutover bước 4 bắt được |
| Ngừng dùng giá trị hoặc place type | Như đoạn trên; không DROP |

Rủi ro chấp nhận: ngừng dùng hàng loạt hợp lệ và thao tác nhầm trông giống nhau; không đặt ngưỡng phần trăm vì không có bằng chứng cho con số. `deactivated_rows` cho thấy hiện tượng này.

**Quan sát:**

- Pipeline master: lịch sử chạy và cảnh báo lỗi của Fabric; trên từng dòng `_loaded_at`, `_pipeline_run_id`, `_watermark_from`. Pipeline không ghi `ctrl_log_*` (không có Spark). Lần chạy bị guard bỏ qua không để lại dấu dữ liệu; độ tươi xét theo trạng thái chạy.
- Node từ điển: `ctrl_log_table_run` (`inserted_rows`, `updated_rows`, `deactivated_rows`, `qg_json`). Metric trong `qg_json`: `l1_rows`, `l1_duplicate_versions`, `version_conflict`, `orphan_map_rows`, `inactive_rows`, `quarantined_rows` theo rule, `l1_max_updated_at`, `category_rows`, `amenity_rows`, `sector_label_conflicts` = số cặp (`business_sector_code`, `lang`) có hơn một `business_sector` khác nhau trong các dòng được ghi (D-97).
- Consumer: số giá trị raw không khớp theo nguồn và ngành (D-48), số POI nhận fallback D-92, số POI ngành NULL, mảng `vehicle_types` dài hơn một (D-85), key nằm ngoài ngành của POI (D-84).

**Bảo mật:** connection Fabric tới portal dùng role chỉ đọc, chỉ `SELECT` trên ba bảng; credential nằm trong Fabric connection, không nằm trong pipeline JSON, notebook hay repository; connection gắn lại theo từng môi trường. Bảng master không chứa dữ liệu cá nhân. Query pipeline chỉ chèn timestamp do pipeline tính. Notebook dùng chữ của portal làm dữ liệu trong phép join DataFrame, không ghép thành câu SQL.

## 11. Cutover và rollback

Phần này là việc của task implement; `runtime-runbook.md` của task đó mang các bước chi tiết (`AGENTS.md` §8). Không chạy song song từ điển cũ và mới (D-52).

1. DDL portal và seed (D-23) với các kiểm tra ở mục 13.
2. Một lần copy ở DEV để ghi kiểu Lakehouse (D-74); xử lý danh sách `[VERIFY]` bên dưới.
3. DDL `brz_pm_*`, `slv_pm_*`, `slv_ref_dictionary_amenities`; triển khai pipeline master; lần chạy đầu đọc toàn bộ.
4. Dựng từ điển với hai edge sang consumer ở trạng thái inactive; đối chiếu với từ điển cũ (dòng `is_category = true` với place type mỗi POI, dòng `is_category = false` với dòng amenity mỗi POI). Dừng để người dùng duyệt.
5. Dừng lịch của flow 15M và flow gold; chờ khóa `wm_flow__*` trống.
6. Triển khai notebook consumer; chuyển edge; tạo lại các bảng đổi khóa hoặc bỏ cột (`slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`; đổi cột ở `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info`) và xóa dòng `wm_e__` của chúng. `apps.srv_poi_amenity` đổi cùng bản phát hành API (D-17): phụ thuộc cứng.
7. Chạy các flow; kiểm tra; chạy lại `NB_SETUP_LEGACY_GOLD_POI` với `p_scope = gld_init` rồi `gld` (D-19, D-12).
8. Chỉ gỡ `ref_dictionary_amenities`, `ref_dictionary_place_type` sau khi kiểm tra xong, có bước rollback và forward-recovery trong runbook (D-40).

**Rollback** trước bước 8: triển khai lại notebook cũ, bật lại edge cũ, tạo lại bảng dạng cũ, để `RECOMPUTE` dựng lại từ silver. **Forward recovery:** sửa map hoặc giá trị trên portal, hoặc sửa node, rồi chạy lại; không sửa tay bảng nào.

**`[VERIFY]` cho task implement** (không cần cho task thiết kế này):

- V1: Copy overwrite vào bảng Lakehouse là một Delta commit và giữ table id.
- V2: `timestamptz` giữ microsecond và UTC qua Copy và SQL endpoint. Hai hệ quả khác nhau: mất microsecond chỉ làm guard (bước 2 mục 6) không bao giờ bằng nhau, nên chỉ tăng dung lượng bronze; lệch UTC làm `lower` sai, có thể nằm sau `max(updated_at)` thật của portal, Copy đọc 0 dòng ở mọi lần chạy và thay đổi trên portal không tới bronze, L1 cho đến khi chạy `p_full_reload = true`. Vì vậy V2 phải pass trước lần nạp incremental đầu tiên. Tiêu chí pass: sau một lần nạp, `MAX(updated_at)` của `slv_pm_<t>` đọc qua SQL endpoint bằng `max(updated_at)` của bảng portal, cả hai so theo UTC.
- V3: Copy với nguồn là bảng Lakehouse đọc trực tiếp Delta.
- V4: Cột thêm (additional columns) trên sink Lakehouse.
- V5: Cách NB_00 xử lý node con của một node lỗi.
- V6: Hook thư viện cho cổng đầy đủ (so khóa L1 với dòng live của bảng từ điển duy nhất).
- V7: Bước chuyển gold → `apps` mang `deleted_at` và hỗ trợ khóa mới.

## 12. Sample

### Giá trị theo nhóm

Đủ các nhóm sau khi nạp lần đầu (JSON + `business_category_gg.json` + D-81). Nhóm in đậm là business category (D-35).

| `business_sector_code` | `category_group_code` | `enum_group_code` | Số giá trị |
|---|---|---|---:|
| `accommodation` | `facilities` | `accessibility` | 7 |
| `accommodation` | `facilities` | `general_amenities` | 26 |
| `accommodation` | `facilities` | **`main_category`** | 14 |
| `accommodation` | `facilities` | `safety_and_hygiene` | 12 |
| `attraction` | `facilities` | `facilities_and_services` | 15 |
| `attraction` | `facilities` | **`main_category`** | 24 |
| `attraction` | `facilities` | `specialty_tags` | 12 |
| `event` | `organizer_profile` | **`core_competency`** | 5 |
| `event` | `organizer_profile` | `specialty_topics` | 9 |
| `f_n_b` | `facilities` | **`main_cuisine`** | 36 |
| `f_n_b` | `facilities` | `space_and_services` | 13 |
| `f_n_b` | `facilities` | `specialty_tags` | 14 |
| `public_poi` | `facilities` | **`main_category`** | 18 |
| `shopping_n_retail` | `store_profile` | `facilities_and_services` | 12 |
| `shopping_n_retail` | `store_profile` | **`main_category`** | 16 |
| `shopping_n_retail` | `store_profile` | `specialty_tags` | 11 |
| `spa_n_wellness` | `center_profile` | **`business_category`** | 13 |
| `spa_n_wellness` | `center_profile` | `facilities_and_ambience` | 10 |
| `spa_n_wellness` | `center_profile` | `hygiene_standards` | 6 |
| `tour_n_activities` | `logistics` | `fleet_amenities` | 6 |
| `tour_n_activities` | `logistics` | `guide_languages` | 8 |
| `tour_n_activities` | `logistics` | `pickup_logistics` | 4 |
| `transport_on_demand` | `operator_profile` | **`business_model`** | 5 |
| `transport_on_demand` | `operator_profile` | `driver_and_safety_standards` | 6 |
| `transport_route_base` | `fleet_profile` | `on_board_amenities` | 9 |
| `transport_route_base` | `fleet_profile` | `safety_standards` | 6 |
| `transport_route_base` | `fleet_profile` | **`vehicle_types`** | 6 |
| `vehicle_rental` | `logistics` | **`business_type`** | 5 |
| `vehicle_rental` | `logistics` | `delivery_logistics` | 3 |
| `vehicle_rental` | `logistics` | `safety_and_support` | 5 |

### Nhãn `business_sector`

| `business_sector_code` | `vi` | `en` | `ko` |
|---|---|---|---|
| `accommodation` | Lưu trú | Accomodation | 숙박 |
| `attraction` | Điểm tham quan | Attraction | 관광지 |
| `event` | Sự kiện | Event | 이벤트 |
| `f_n_b` | Ẩm thực | F&B | 식음료 |
| `shopping_n_retail` | Mua sắm | Shopping & Retail | 쇼핑 및 리테일 |
| `spa_n_wellness` | Spa & Wellness | Spa | 스파 및 웰니스 |
| `tour_n_activities` | Tour & Hoạt động | Tour & Activities | 투어 및 액티비티 |
| `transport_on_demand` | Đưa đón | Transport On-demand | 이동 수단(온디맨드) |
| `transport_route_base` | Vận tải | Transport Route-base | 운송 (노선 기반) |
| `vehicle_rental` | Thuê phương tiện | Vehicle Rental | 차량 대여 |
| `public_poi` | Địa điểm công cộng | Public Places | 공공장소 |

### Nhãn `category_group`

| `business_sector_code` | `category_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accommodation` | `facilities` | Tiện ích Cơ sở | Facilities | 부대시설 |
| `attraction` | `facilities` | Thông tin & Trải nghiệm | Information & Experience | 정보 및 체험 |
| `event` | `organizer_profile` | Năng lực & Hồ sơ | Capabilities & Profile | 역량 및 프로필 |
| `f_n_b` | `facilities` | Phân loại & Tiện ích | Classification & Amenities | 분류 및 편의 시설 |
| `shopping_n_retail` | `store_profile` | Hồ sơ Cửa hàng | Store Profile | 매장 프로필 |
| `spa_n_wellness` | `center_profile` | Tiện nghi & Vệ sinh | Amenities & Hygiene | 편의 시설 및 위생 |
| `tour_n_activities` | `logistics` | Năng lực Vận hành | Operational Capacity | 운영 역량 |
| `transport_on_demand` | `operator_profile` | Năng lực Đối tác & Tiêu chuẩn An toàn | Partner Capacity & Safety Standards | 파트너 역량 및 안전 기준 |
| `transport_route_base` | `fleet_profile` | Năng lực Đội xe & Tiêu chuẩn An toàn | Fleet Capacity & Safety Standards | 차량 역량 및 안전 기준 |
| `vehicle_rental` | `logistics` | Năng lực Vận hành & Phương thức Giao nhận | Partner Capacity & Safety Standards | 운영 역량 및 차량 인도 방식 |
| `public_poi` | `facilities` | Tiện ích Cơ sở | Facilities | 부대시설 |

### Nhãn `amenity_group`

Mỗi ngành một nhóm.

| `business_sector_code` | `enum_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accommodation` | `accessibility` | Hỗ trợ người khuyết tật | Accessibility Support | 접근성 지원 |
| `attraction` | `facilities_and_services` | Tiện ích & Dịch vụ khách hàng | Facilities & Services | 편의 및 고객 서비스 |
| `event` | `specialty_topics` | Chủ đề chuyên môn | Specialty | 전문 분야 |
| `f_n_b` | `space_and_services` | Tiện ích không gian | Space & Services | 공간 및 서비스 |
| `shopping_n_retail` | `facilities_and_services` | Dịch vụ & Tiện ích tại điểm | Facilities & Services | 시설 및 서비스 |
| `spa_n_wellness` | `hygiene_standards` | Tiêu chuẩn vệ sinh | Hygiene Standards | 위생 기준 |
| `tour_n_activities` | `fleet_amenities` | Tiện nghi | Fleet Amenities | 차량 편의 시설 |
| `transport_on_demand` | `driver_and_safety_standards` | Tiêu chuẩn An toàn | Safety Standards | 안전 기준 |
| `transport_route_base` | `safety_standards` | Tiêu chuẩn An toàn | Safety Standards | 안전 기준 |
| `vehicle_rental` | `safety_and_support` | Cam kết An toàn & Hỗ trợ | Safety & Support | 안전 및 지원 |
| `public_poi` | `main_category` | Loại hình chính | Main Category | 주요 카테고리 |

### `enum_code` và `enum_label`

Một giá trị JSON của mỗi ngành, và một business category mới của `public_poi`.

| `business_sector_code` | `enum_group_code` | `enum_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|---|
| `accommodation` | `main_category` | `accommodation-hotel` | Khách sạn | Hotel | 호텔 |
| `attraction` | `main_category` | `attraction-theme_park` | Công viên giải trí | Theme Park | 테마파크 |
| `event` | `core_competency` | `event-music_n_entertainment` | Âm nhạc & Giải trí | Music & Entertainment | 음악 및 엔터테인먼트 |
| `f_n_b` | `main_cuisine` | `f_n_b-vietnamese` | Việt Nam | Vietnamese | 베트남 음식 |
| `shopping_n_retail` | `main_category` | `shopping_n_retail-local_specialty` | Đặc sản địa phương | Local Specialty | 지역 특산물 |
| `spa_n_wellness` | `business_category` | `spa_n_wellness-day_spa` | Spa thư giãn (Day Spa) | Day Spa | 데이 스파(휴식) |
| `tour_n_activities` | `guide_languages` | `tour_n_activities-vietnamese` | Tiếng Việt | Vietnamese | 베트남어 |
| `transport_on_demand` | `business_model` | `transport_on_demand-traditional_taxi` | Taxi Truyền thống | Traditional Taxi | 전통 택시 |
| `transport_route_base` | `vehicle_types` | `transport_route_base-sleeper_bus` | Xe khách giường nằm | Sleeper Bus | 슬리핑 버스 (침대 버스) |
| `vehicle_rental` | `business_type` | `vehicle_rental-motorbike_rental` | Cho thuê xe máy | Motorbike Rental | 오토바이 대여 |
| `public_poi` | `main_category` | `public_poi-airport` | Sân bay | Airport | 공항 |

### Ví dụ dòng đầy đủ của `amenity`

`amenity_id` minh họa bằng `<id-n>` (UUID ngẫu nhiên do script seed sinh, D-73). Cột `amenity_hash`, `is_active`, `created_at`, `updated_at` không in để bảng gọn.

| `amenity_id` | `lang` | `business_sector_code` | `business_sector` | `category_group_code` | `category_group` | `enum_group_code` | `amenity_group` | `enum_code` | `enum_label` |
|---|---|---|---|---|---|---|---|---|---|
| `<id-1>` | `vi` | `f_n_b` | Ẩm thực | `facilities` | Phân loại & Tiện ích | `main_cuisine` | Loại hình chính | `f_n_b-vietnamese` | Việt Nam |
| `<id-1>` | `en` | `f_n_b` | F&B | `facilities` | Classification & Amenities | `main_cuisine` | Main Cuisine | `f_n_b-vietnamese` | Vietnamese |
| `<id-1>` | `ko` | `f_n_b` | 식음료 | `facilities` | 분류 및 편의 시설 | `main_cuisine` | 주요 요리 | `f_n_b-vietnamese` | 베트남 음식 |
| `<id-2>` | `vi` | `accommodation` | Lưu trú | `facilities` | Tiện ích Cơ sở | `general_amenities` | Tiện nghi chung | `accommodation-swimming_pool` | Hồ bơi |
| `<id-2>` | `en` | `accommodation` | Accomodation | `facilities` | Facilities | `general_amenities` | General Amenities | `accommodation-swimming_pool` | Swimming Pool |
| `<id-2>` | `ko` | `accommodation` | 숙박 | `facilities` | 부대시설 | `general_amenities` | 일반 편의 시설 | `accommodation-swimming_pool` | 수영장 |
| `<id-3>` | `vi` | `f_n_b` | Ẩm thực | `facilities` | Phân loại & Tiện ích | `specialty_tags` | Đặc trưng | `f_n_b-buffet` | Tiệc Buffet |
| `<id-4>` | `vi` | `f_n_b` | Ẩm thực | `facilities` | Phân loại & Tiện ích | `main_cuisine` | Loại hình chính | `f_n_b-buffet` | Buffet |

`<id-3>` và `<id-4>` cùng `enum_code` nhưng khác `enum_group_code` (mục 5): `<id-3>` là amenity từ JSON, `<id-4>` là business category mới của `business_category_gg.json`.

### 18 amenity mới từ key google (D-68 a, D-79, D-81)

Nhãn do Main viết (`label_source = translated`). Mỗi giá trị có một dòng map `google` / `gg_bool` với `enum_map_value` là key lá gốc.

| `enum_code` | `enum_group_code` | `enum_map_value` | `vi` | `en` | `ko` |
|---|---|---|---|---|---|
| `accommodation-free_street_parking` | `general_amenities` | `freeStreetParking` | Đỗ xe miễn phí trên đường | Free street parking | 무료 노상 주차 |
| `accommodation-valet_parking` | `general_amenities` | `valetParking` | Dịch vụ đỗ xe hộ | Valet parking | 발레 파킹 |
| `accommodation-free_garage_parking` | `general_amenities` | `freeGarageParking` | Bãi đỗ xe trong nhà miễn phí | Free garage parking | 무료 실내 주차장 |
| `accommodation-paid_garage_parking` | `general_amenities` | `paidGarageParking` | Bãi đỗ xe trong nhà có phí | Paid garage parking | 유료 실내 주차장 |
| `accommodation-outdoor_seating` | `general_amenities` | `outdoorSeating` | Chỗ ngồi ngoài trời | Outdoor seating | 야외 좌석 |
| `accommodation-restroom` | `general_amenities` | `restroom` | Nhà vệ sinh | Restroom | 화장실 |
| `accommodation-good_for_children` | `general_amenities` | `goodForChildren` | Phù hợp với trẻ em | Good for children | 어린이에게 적합 |
| `accommodation-good_for_groups` | `general_amenities` | `goodForGroups` | Phù hợp cho nhóm | Good for groups | 단체에 적합 |
| `accommodation-live_music` | `general_amenities` | `liveMusic` | Nhạc sống | Live music | 라이브 음악 |
| `accommodation-wheelchair_accessible_seating` | `accessibility` | `wheelchairAccessibleSeating` | Chỗ ngồi cho xe lăn | Wheelchair-accessible seating | 휠체어 이용 가능 좌석 |
| `accommodation-wheelchair_accessible_elevator` | `accessibility` | `wheelchairAccessibleElevator` | Thang máy cho xe lăn | Wheelchair-accessible elevator | 휠체어 이용 가능 엘리베이터 |
| `f_n_b-restroom` | `space_and_services` | `restroom` | Nhà vệ sinh | Restroom | 화장실 |
| `f_n_b-good_for_children` | `space_and_services` | `goodForChildren` | Phù hợp với trẻ em | Good for children | 어린이에게 적합 |
| `attraction-wheelchair_accessible_entrance` | `facilities_and_services` | `wheelchairAccessibleEntrance` | Lối vào cho xe lăn | Wheelchair-accessible entrance | 휠체어 이용 가능 입구 |
| `attraction-wheelchair_accessible_parking` | `facilities_and_services` | `wheelchairAccessibleParking` | Chỗ đỗ xe cho xe lăn | Wheelchair-accessible parking | 휠체어 이용 가능 주차장 |
| `attraction-wheelchair_accessible_restroom` | `facilities_and_services` | `wheelchairAccessibleRestroom` | Nhà vệ sinh cho xe lăn | Wheelchair-accessible restroom | 휠체어 이용 가능 화장실 |
| `attraction-restroom` | `facilities_and_services` | `restroom` | Nhà vệ sinh | Restroom | 화장실 |
| `attraction-live_music` | `facilities_and_services` | `liveMusic` | Nhạc sống | Live music | 라이브 음악 |

Mọi giá trị này thuộc `category_group_code = facilities`. Không trùng `enum_code` nào của file JSON.

### `amenity_map_source`: một ví dụ mỗi `map_type`

`enum_map_id` minh họa bằng `<map-n>`. Cột `is_active`, `created_at`, `updated_at` không in.

| `enum_map_id` | `source` | `map_type` | `enum_map_value` | `enum_group_code` | `enum_code` | Ghi chú |
|---|---|---|---|---|---|---|
| `<map-1>` | `partner` | `enum` | `Hotel` | `main_category` | `accommodation-hotel` | Place type partner |
| `<map-2>` | `partner` | `enum` | `Bar-Pub` | `specialty_tags` | `f_n_b-bar_pub` | Amenity partner |
| `<map-3>` | `google` | `gg_type` | `resort_hotel` | `main_category` | `accommodation-resort` | Place type google, `json_exact` |
| `<map-4>` | `google` | `gg_type` | `vietnamese_restaurant` | `main_cuisine` | `f_n_b-vietnamese` | Place type google gộp vào enum có sẵn (D-60) |
| `<map-5>` | `google` | `gg_type` | `buffet_restaurant` | `main_cuisine` | `f_n_b-buffet` | Place type google, business category mới |
| `<map-6>` | `google` | `gg_type` | `steak_house` | `specialty_tags` | `f_n_b-steakhouse` | Amenity google (D-86) |
| `<map-7>` | `google` | `gg_bool` | `freeParkingLot` | `general_amenities` | `accommodation-parking` | Cùng key, ngành `accommodation` |
| `<map-8>` | `google` | `gg_bool` | `freeParkingLot` | `facilities_and_services` | `attraction-parking` | Cùng key, ngành `attraction`; lọc ngành chọn một dòng (mục 8) |
| `<map-9>` | `google` | `gg_bool` | `freeStreetParking` | `general_amenities` | `accommodation-free_street_parking` | Amenity mới (D-81) |

Bảng đối chiếu đầy đủ các dòng google amenity (seed `ref_dictionary_amenities` và ba tập ghim cũ → `map_type` → `enum_map_value` → `enum_code`) nằm ở `.ai/tasks/20261204-amenity-place-type-design-lock/model-design.md` §Google amenity crosswalk, đã áp dụng D-68, D-79, D-81, D-86, D-93. Script seed D-23 đọc bảng đó; place type google đọc `gg_type_map` của `business_category_gg.json`.

## 13. Lưu ý

**Kiểm tra bắt buộc của script seed D-23** (chạy trong cùng transaction, lỗi thì không commit):

- Không trùng `amenity_hash`, `policy_hash`, và khóa nghiệp vụ D-66 của `amenity_map_source`.
- Mỗi giá trị có đúng một `amenity_id` dùng chung cho 3 dòng `lang`; tương tự `policy_id`.
- Mỗi dòng map khớp đúng một giá trị (`enum_group_code`, `enum_code`) ở mỗi `lang`.
- Mỗi google place type (`gg_type` thuộc tập D-35) và mỗi bộ partner (ngành, `enum_group_code`, `enum_map_value`) ra đúng một `enum_code`.
- Mỗi ngành có đúng một cặp (`category_group_code`, `enum_group_code`) place type.
- Tổng số dòng: `amenity` 1,008; `amenity_map_source` 812; `policy` 504. Khi mọi dòng seed active và mọi dòng map khớp một giá trị mỗi `lang`: `slv_ref_dictionary_amenities` 2,436 dòng = (378 dòng map `is_category = true` (78 partner + 300 google) + 434 dòng map `is_category = false` (176 partner + 216 + 42)) × 3, tức 1,134 + 1,302.

**Backlog cấu hình cho Portal (D-87).** Task này không thêm dòng map cho các giá trị dưới đây. POI chỉ mang các giá trị này không khớp dòng nào trong từ điển: không sinh dòng amenity, place type nhận fallback của nhánh (D-92), có ghi log (D-48). Người dùng thêm map trên portal khi cần; không cần sửa notebook. Hai danh sách lập từ kết quả probe P-01 (`.ai/tasks/20261204-amenity-place-type-design-lock/evidence/results/raw_amenity_place_type_forms.md`).

- 18 key lá `source_flags_json` không có dòng `gg_bool` (38 key quan sát được trừ 20 key đã map): `flags`: `servesVegetarianFood`, `allowsDogs`, `menuForChildren`, `servesBrunch`, `curbsidePickup`, `servesBreakfast`, `servesWine`, `servesDessert`, `reservable`, `servesLunch`, `servesCoffee`, `servesDinner`, `servesBeer`, `takeout`; `parkingOptions`: `paidStreetParking`; `paymentOptions`: `acceptsCashOnly`, `acceptsNfc`, `acceptsDebitCards`.
- 196 google type (phần tử `primary_type` hoặc `types_json` của nguồn `google` và `sgm`) không có dòng place type trong `gg_type_map`. 8 type trong số này đã có dòng `gg_type` amenity nên vẫn sinh amenity (`barber_shop`, `electric_vehicle_charging_station`, `fitness_center`, `gym`, `karaoke`, `sports_club`, `taiwanese_restaurant`, `yoga_studio`); các type chung như `establishment`, `point_of_interest`, `food` nằm trong danh sách nhưng không nên map. Danh sách: `academic_department`, `acai_shop`, `accounting`, `adventure_sports_center`, `airport_shuttle_service`, `apartment_building`, `apartment_complex`, `art_center`, `art_studio`, `asian_grocery_store`, `association_or_organization`, `athletic_field`, `athletic_park`, `auditorium`, `auto_parts_store`, `bagel_shop`, `bank`, `banquet_hall`, `barbecue_area`, `barber_shop`, `bay`, `beach_club`, `beautician`, `bicycle_store`, `boarding_house`, `body_art_service`, `bridge`, `building_materials_store`, `bus_stop`, `business_center`, `butcher_shop`, `cajun_restaurant`, `candy_store`, `car_dealer`, `car_repair`, `car_wash`, `casino_hotel`, `catering_service`, `catholic_cathedral`, `catholic_church`, `cell_phone_store`, `cemetery`, `chicken_wings_restaurant`, `child_care_agency`, `childrens_camp`, `chocolate_factory`, `church_of_christ`, `community_garden`, `condominium_complex`, `consultant`, `convention_center`, `corporate_office`, `cottage_rental`, `country_house`, `courier_service`, `coworking_space`, `cycling_park`, `discount_supermarket`, `doctor`, `dog_park`, `educational_institution`, `electric_vehicle_charging_station`, `electronics_store`, `establishment`, `evangelical_church`, `event_venue`, `falafel_restaurant`, `farm`, `farm_household_tour`, `finance`, `fishing_charter`, `fishing_pier`, `fishing_pond`, `fitness_center`, `fondue_restaurant`, `food`, `food_delivery`, `foot_care`, `furnished_apartment_building`, `furniture_store`, `general_contractor`, `general_store`, `golf_course`, `government_office`, `gym`, `hardware_store`, `health`, `health_food_store`, `health_resort`, `heritage_museum`, `heritage_preservation`, `historical_place_museum`, `holiday_apartment_rental`, `holiday_home`, `home_improvement_store`, `hot_dog_restaurant`, `hot_dog_stand`, `hypermarket`, `indoor_lodging`, `indoor_playground`, `insurance_agency`, `internet_cafe`, `karaoke`, `karaoke_bar`, `landmark`, `laundry`, `local_history_museum`, `lodge`, `love_hotel`, `makeup_artist`, `manufacturer`, `marina`, `meal_delivery`, `medical_clinic`, `meditation_center`, `memorial_park`, `moving_company`, `national_forest`, `natural_feature`, `non_profit_organization`, `office_space_rental_agency`, `orchard`, `orchid_farm`, `pagoda`, `paintball_center`, `parking`, `parking_lot`, `pass`, `peak`, `pet_boarding_service`, `pet_care`, `pet_store`, `physiotherapist`, `pilgrim_hostel`, `pilgrimages_place`, `pizza_delivery`, `playground`, `point_of_interest`, `preschool`, `public_bath`, `public_bathroom`, `public_beach`, `puppet_theater`, `real_estate_agency`, `real_estate_agents`, `reservoir`, `rest_stop`, `rock_climbing`, `route`, `rv_park`, `salad_shop`, `scenic_spot`, `self_catering_accommodation`, `service`, `serviced_accommodation`, `serviced_apartment`, `shipping_service`, `short_term_apartment_rental_agency`, `sightseeing_tour_agency`, `skateboard_park`, `sporting_goods_store`, `sports_activity_location`, `sports_club`, `sports_coaching`, `sports_complex`, `sports_school`, `sportswear_store`, `storage`, `summer_camp_organizer`, `supplier`, `tailor`, `taiwanese_restaurant`, `telecommunications_service_provider`, `television_studio`, `tennis_court`, `theme_park`, `thermal_baths`, `tire_shop`, `tour_agency`, `train_ticket_office`, `transit_depot`, `transit_stop`, `transportation_service`, `travel_agency`, `vacation_appartment`, `vacation_rental`, `veterinary_care`, `video_karaoke`, `villa`, `village_hall`, `war_museum`, `wedding_venue`, `wellness_hotel`, `womens_clothing_store`, `yoga_studio`, `youth_hostel`.

**Để lại cho task sau:**

- Output API `/pois/{poi_id}/amenities` định nghĩa ở task API (D-17); `apps.srv_poi_amenity` đổi cùng bản phát hành API.
- Bảng `gld_srv_poi_policy` thiết kế ở task khác; nó là consumer tương lai của `slv_pm_policy` (D-26).
- Cập nhật `docs/context/02_NAMING_CONVENTION.md`: §1 mã nguồn `pm` = portal master (D-90); §5.2 ba cột kỹ thuật bronze `[PROPOSED]` (D-74).
- Script seed D-23, DDL, pipeline, notebook, test, `runtime-runbook.md` và danh sách `[VERIFY]` ở mục 11.
- Hành vi khi một ngành có hơn một cặp (`category_group_code`, `enum_group_code`) trong các dòng partner `is_category = true`: chưa chốt. Hiện mỗi ngành có một cặp (`business_category_gg.json` → `sectors`; kiểm tra seed ở trên).
- Thêm một nhóm place type mới (giá trị mới của tập D-35) phải sửa node `NB_SLV_REF_DICTIONARY_AMENITIES`; portal không đổi được tập này.

**Ghi chú dữ liệu nguồn:**

- Bỏ cấp trung gian (`classification`) khỏi khóa: nếu schema sau này thêm field trùng tên với một field ngay dưới `facilities`, khóa sẽ trùng. Hiện tại không có (D-22).
- Tên file `accomodation.json` sai chính tả và giữ nguyên; mã ngành luôn viết `accommodation` (D-18). Nhãn `en` của ngành trong file vẫn là "Accomodation"; sửa nhãn là việc của portal.
- `vehicle_rental.logistics` có `field_title.en` = "Partner Capacity & Safety Standards", không khớp nhãn `vi` "Năng lực Vận hành & Phương thức Giao nhận".
- Sau khi seed, portal là chủ dữ liệu: sửa file JSON không còn tác dụng. Đổi nhãn không đổi `amenity_id` hay `enum_code`. Đổi mã của một giá trị là ngừng dùng giá trị cũ và tạo giá trị mới cùng dòng map mới.
