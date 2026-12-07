# Thiết kế bảng policy

Nguồn: 11 file JSON schema trong `amentity 2/amentity/`. Đây là **từ điển** chính sách khai báo trong schema, chưa gắn với POI nào. Cách đặt mã giống tài liệu `amenity_design.md`.

## 1. Mô hình

Policy khác amenity ở chỗ phần lớn field không có enum: là bool (`pet_allowed`), số (`table_hold_time_minutes`), giờ (`check_in_time`) hoặc chuỗi. Vì vậy tách hai cấp: **field** và **giá trị enum của field**. Mỗi cấp có một bảng mã và một bảng nhãn đa ngôn ngữ.

| Bảng | Giữ gì | Grain | PK |
|---|---|---|---|
| `policy_field` | Mã field và quy tắc nhập | Một field policy | `policy_field_id` |
| `policy_field_i18n` | Nhãn ngành, nhóm, field | Một field × một `lang` | (`policy_field_id`, `lang`) |
| `policy_enum` | Mã giá trị enum | Một giá trị enum của một field | `policy_enum_id` |
| `policy_enum_i18n` | Nhãn giá trị enum | Một giá trị × một `lang` | (`policy_enum_id`, `lang`) |

Quan hệ:

```text
policy_field 1 ── n policy_field_i18n
policy_field 1 ── n policy_enum 1 ── n policy_enum_i18n   (chỉ field có has_enum = true)
```

Số dòng: `policy_field` **108**, `policy_field_i18n` **324**, `policy_enum` **81**, `policy_enum_i18n` **243**.

```sql
-- Danh sách field policy của F&B kèm giá trị enum, tiếng Việt
SELECT f.policy_group_code, f.policy_field_code, f.data_type, fi.policy_field,
       e.policy_code, e.enum, ei.policy
FROM policy_field f
JOIN policy_field_i18n fi ON fi.policy_field_id = f.policy_field_id AND fi.lang = 'vi'
LEFT JOIN policy_enum e ON e.policy_field_id = f.policy_field_id
LEFT JOIN policy_enum_i18n ei ON ei.policy_enum_id = e.policy_enum_id AND ei.lang = 'vi'
WHERE f.business_sector = 'f_n_b'
ORDER BY f.policy_group_code, f.policy_field_code, e.sort_order;
```

## 2. Phạm vi lấy từ file

Bảng lấy **key thứ 3** (`policies`) của 10 file. `other.json` không có key `policies`; chỉ lấy key `destination_regulations`. Key `category` (key 1) chỉ cho nhãn ngành.

**Bỏ khỏi bảng:**

- `operating_hours` và `holiday_exceptions` của `attraction`, `f_n_b`, `shopping_n_retail`, `spa_n_wellness`, `vehicle_rental`, `other` (151 field). Giờ mở cửa và ngày đặc biệt của partner đã được lấy vào `slv_poi_entity_non_enrich`.
- `f_n_b.menu` (key 4).

**Quy tắc cấp key:** chỉ giữ 2 cấp dưới `category_group_code`:

- `policy_group_code` = key ngay dưới `policies`.
- `policy_field_code` = key cuối chứa giá trị.
- Các cấp ở giữa (`penalty`, `rules`, `item`, `items`) bị bỏ. Field nằm trong mảng object được đánh dấu `is_repeated = true`.
- Field nằm ngay dưới `policies` (không có nhóm) dùng chính tên field làm `policy_group_code`. `other.destination_regulations` cũng vậy.

| File | Key trong file | `policy_group_code` | `policy_field_code` |
|---|---|---|---|
| `f_n_b` | `policies.house_rules.smoking_policy` | `house_rules` | `smoking_policy` |
| `accomodation` | `policies.cancellation_policy.penalty.item.penalty_type` | `cancellation_policy` | `penalty_type` |
| `tour_n_activities` | `policies.cancellation_policy.rules.items.penalty_percentage` | `cancellation_policy` | `penalty_percentage` |
| `accomodation` | `policies.breakfast_policy` | `breakfast_policy` | `breakfast_policy` |
| `other` | `destination_regulations` | `destination_regulations` | `destination_regulations` |

Đã kiểm tra: (`business_sector`, `category_group_code`, `policy_group_code`, `policy_field_code`) không trùng trên 108 field.

| File (`business_sector`) | `category_group_code` | Số field | Số field có enum | Số giá trị enum |
|---|---|---|---|---|
| `accomodation` | `policies` | 17 | 2 | 8 |
| `attraction` | `policies` | 9 | 1 | 4 |
| `event` | `policies` | 11 | 1 | 5 |
| `f_n_b` | `policies` | 13 | 3 | 10 |
| `other` | `destination_regulations` | 1 | 0 | 0 |
| `shopping_n_retail` | `policies` | 9 | 3 | 15 |
| `spa_n_wellness` | `policies` | 10 | 4 | 15 |
| `tour_n_activities` | `policies` | 10 | 2 | 5 |
| `transport_on_demand` | `policies` | 9 | 2 | 5 |
| `transport_route_base` | `policies` | 9 | 0 | 0 |
| `vehicle_rental` | `policies` | 10 | 3 | 14 |
| **Tổng** | | **108** | **21** | **81** |

## 3. Bảng `policy_field`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `policy_field_id` | STRING (UUID) | Không | Định danh field | `uuid_format(md5(concat_ws('\|', business_sector, category_group_code, policy_group_code, policy_field_code)))` |
| 2 | `business_sector` | STRING | Không | Ngành | Tên file, bỏ `.json` |
| 3 | `category_group_code` | STRING | Không | Mã nhóm lớn | Tên key 3 (`policies`); `other`: `destination_regulations` |
| 4 | `policy_group_code` | STRING | Không | Mã nhóm chính sách | Key ngay dưới `policies`; field không có nhóm thì bằng `policy_field_code` |
| 5 | `policy_field_code` | STRING | Không | Mã field | Key cuối chứa giá trị |
| 6 | `data_type` | STRING | Không | Kiểu giá trị: `bool`, `int`, `string`, `datetime`, `array` | `type` (`boolean` ghi thành `bool`) |
| 7 | `item_type` | STRING | Có | Kiểu phần tử khi `data_type = array` | `item_type` |
| 8 | `is_required` | BOOLEAN | Không | Bắt buộc nhập | `required` = `required` |
| 9 | `is_repeated` | BOOLEAN | Không | Field nằm trong mảng object, một POI có thể có nhiều bộ giá trị (ví dụ các bậc phạt hủy) | Có `item` / `items` trên đường dẫn |
| 10 | `has_enum` | BOOLEAN | Không | Field có danh sách giá trị trong `policy_enum`. Field bool luôn `false` | Có `enum` và không phải bool |
| 11 | `default_value` | STRING | Có | Giá trị mặc định, lưu dạng chuỗi (bool ghi `true` / `false`) | `default_value`; `tour_n_activities` dùng `default` |
| 12 | `format` | STRING | Có | Định dạng hiển thị | `format` |
| 13 | `validate_regex` | STRING | Có | Regex kiểm tra giá trị | `validate.regex` |
| 14–18 | `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` | | | Cột kỹ thuật theo chuẩn repo | |

## 4. Bảng `policy_field_i18n`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `policy_field_id` | STRING (UUID) | Không | FK tới `policy_field` | |
| 2 | `lang` | STRING | Không | Ngôn ngữ | Key `vi` / `en` / `ko` |
| 3 | `business_category` | STRING | Không | Tên ngành | `category.<lang>` |
| 4 | `category_group` | STRING | Có | Tên nhóm lớn. NULL ở `attraction` (file thiếu nhãn) | `policies.field_title.<lang>` |
| 5 | `policy_group` | STRING | Không | Tên nhóm chính sách | `<policy_group_code>.field_title.<lang>` |
| 6 | `policy_field` | STRING | Có | Tên field. NULL ở 4 field file thiếu nhãn (mục 10) | `<field>.field_title.<lang>` |
| 7–11 | Cột kỹ thuật | | | | |

## 5. Bảng `policy_enum`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `policy_enum_id` | STRING (UUID) | Không | Định danh giá trị | `uuid_format(md5(concat_ws('\|', business_sector, category_group_code, policy_group_code, policy_field_code, policy_code)))` |
| 2 | `policy_field_id` | STRING (UUID) | Không | FK tới `policy_field` | |
| 3 | `policy_code` | STRING | Không | Mã giá trị dạng snake_case (mục 7) | snake_case(`enum`) |
| 4 | `enum` | STRING | Không | Giá trị enum gốc. Đây là giá trị payload lưu | Tên key trong `<field>.enum`, hoặc phần tử nếu `enum` là mảng |
| 5 | `sort_order` | INT | Không | Thứ tự trong file, dùng để hiển thị | Vị trí trong `enum`, bắt đầu từ 1 |
| 6–10 | Cột kỹ thuật | | | | |

## 6. Bảng `policy_enum_i18n`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `policy_enum_id` | STRING (UUID) | Không | FK tới `policy_enum` | |
| 2 | `lang` | STRING | Không | Ngôn ngữ | Key `vi` / `en` / `ko` |
| 3 | `policy` | STRING | Không | Tên hiển thị của giá trị | `<field>.enum.<enum>.<lang>`; `enum` dạng mảng không có nhãn thì lấy chính `enum` cho cả 3 ngôn ngữ |
| 4–8 | Cột kỹ thuật | | | | |

## 7. Quy tắc `policy_code`

Giống `amenity_code`: thay `&` bằng ` n `, mọi chuỗi ký tự không phải chữ hoặc số thay bằng `_`, bỏ `_` ở hai đầu, chuyển chữ thường. Không có hai giá trị nào trong cùng field ra cùng mã.

| `enum` | `policy_code` |
|---|---|
| `Non-Refundable` | `non_refundable` |
| `PERCENTAGE` | `percentage` |
| `FIXED_AMOUNT` | `fixed_amount` |
| `FIRST_NIGHT` | `first_night` |
| `Outside Food & Drink` | `outside_food_n_drink` |
| `Banners/Flags` | `banners_flags` |
| `Non-Smoking` | `non_smoking` |
| `In-store Pickup Only` | `in_store_pickup_only` |

## 8. Sample bảng mã

### `policy_field`: toàn bộ 108 field

Đủ các cột mã của mọi file. Cột `validate_regex` chỉ ghi có / không để bảng gọn; regex đầy đủ ở ví dụ mục 9.

| `business_sector` | `category_group_code` | `policy_group_code` | `policy_field_code` | `data_type` | `item_type` | `is_required` | `is_repeated` | `has_enum` | `default_value` | `format` | regex |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `accomodation` | `policies` | `check_in_out` | `check_in_time` | `datetime` | NULL | true | false | false | `15:00` | `HH:mm` | có |
| `accomodation` | `policies` | `check_in_out` | `check_out_time` | `datetime` | NULL | true | false | false | `12:00` | `HH:mm` | có |
| `accomodation` | `policies` | `check_in_out` | `check_in_instruction` | `string` | NULL | false | false | false | NULL | NULL | có |
| `accomodation` | `policies` | `cancellation_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `accomodation` | `policies` | `cancellation_policy` | `policy` | `string` | NULL | false | false | true | `Standard Flexible` | NULL | — |
| `accomodation` | `policies` | `cancellation_policy` | `description` | `string` | NULL | false | false | false | NULL | NULL | có |
| `accomodation` | `policies` | `cancellation_policy` | `before_days` | `int` | NULL | true | true | false | NULL | NULL | — |
| `accomodation` | `policies` | `cancellation_policy` | `after_days` | `int` | NULL | true | true | false | NULL | NULL | — |
| `accomodation` | `policies` | `cancellation_policy` | `penalty_type` | `string` | NULL | true | true | true | NULL | NULL | — |
| `accomodation` | `policies` | `cancellation_policy` | `penalty_value` | `int` | NULL | true | true | false | NULL | NULL | — |
| `accomodation` | `policies` | `child_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `accomodation` | `policies` | `child_policy` | `free_under_age` | `int` | NULL | false | false | false | `6` | NULL | — |
| `accomodation` | `policies` | `extra_bed_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `accomodation` | `policies` | `extra_bed_policy` | `price_per_night` | `int` | NULL | false | false | false | NULL | NULL | — |
| `accomodation` | `policies` | `breakfast_policy` | `breakfast_policy` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `accomodation` | `policies` | `pet_policy` | `pet_policy` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `accomodation` | `policies` | `terms_and_conditions` | `terms_and_conditions` | `string` | NULL | true | false | false | NULL | NULL | có |
| `attraction` | `policies` | `gate_and_entry_rules` | `e_ticket_accepted` | `bool` | NULL | true | false | false | `false` | NULL | — |
| `attraction` | `policies` | `gate_and_entry_rules` | `re_entry_allowed` | `bool` | NULL | true | false | false | `false` | NULL | — |
| `attraction` | `policies` | `gate_and_entry_rules` | `id_verification_required` | `bool` | NULL | true | false | false | `false` | NULL | — |
| `attraction` | `policies` | `park_regulations` | `minimum_height_cm_for_rides` | `int` | NULL | false | false | false | NULL | NULL | có |
| `attraction` | `policies` | `park_regulations` | `prohibited_items` | `array` | `tag` | false | false | true | NULL | NULL | — |
| `attraction` | `policies` | `refund_and_change_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `attraction` | `policies` | `refund_and_change_policy` | `cancellation_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `attraction` | `policies` | `refund_and_change_policy` | `date_change_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `attraction` | `policies` | `refund_and_change_policy` | `refund_policy_description` | `string` | NULL | false | false | false | NULL | NULL | có |
| `event` | `policies` | `gate_and_entry_rules` | `open_time` | `datetime` | NULL | true | false | false | NULL | `HH:mm` | có |
| `event` | `policies` | `gate_and_entry_rules` | `re_entry_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `gate_and_entry_rules` | `id_verification_required` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `gate_and_entry_rules` | `re_verification_id_when_re_entry` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `venue_regulations` | `age_restriction` | `string` | NULL | false | false | false | NULL | NULL | — |
| `event` | `policies` | `venue_regulations` | `dress_code` | `string` | NULL | false | false | false | NULL | NULL | — |
| `event` | `policies` | `venue_regulations` | `prohibited_items` | `array` | `tag` | false | false | true | NULL | NULL | — |
| `event` | `policies` | `refund_and_postponement` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `refund_and_postponement` | `refund_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `refund_and_postponement` | `postponement_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `event` | `policies` | `refund_and_postponement` | `policy_description` | `string` | NULL | false | false | false | NULL | NULL | có |
| `f_n_b` | `policies` | `hold_time` | `table_hold_time_minutes` | `int` | NULL | true | false | false | `15` | NULL | có |
| `f_n_b` | `policies` | `hold_time` | `avg_dining_duration_minutes` | `int` | NULL | false | false | false | `90` | NULL | có |
| `f_n_b` | `policies` | `deposit_and_cancellation` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `f_n_b` | `policies` | `deposit_and_cancellation` | `deposit_amount` | `int` | NULL | false | false | false | `0` | NULL | có |
| `f_n_b` | `policies` | `deposit_and_cancellation` | `no_show_penalty` | `string` | NULL | false | false | true | NULL | NULL | — |
| `f_n_b` | `policies` | `deposit_and_cancellation` | `cancellation_window_hours` | `int` | NULL | false | false | false | `24` | NULL | có |
| `f_n_b` | `policies` | `child_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `f_n_b` | `policies` | `child_policy` | `high_chairs_available` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `f_n_b` | `policies` | `child_policy` | `child_menu_available` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `f_n_b` | `policies` | `house_rules` | `dress_code` | `string` | NULL | false | false | true | NULL | NULL | — |
| `f_n_b` | `policies` | `house_rules` | `pet_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `f_n_b` | `policies` | `house_rules` | `smoking_policy` | `string` | NULL | false | false | true | NULL | NULL | — |
| `f_n_b` | `policies` | `house_rules` | `external_food_corkage_fee` | `int` | NULL | false | false | false | NULL | NULL | có |
| `other` | `destination_regulations` | `destination_regulations` | `destination_regulations` | `array` | `string` | false | false | false | NULL | NULL | có |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | `shipping_coverage` | `string` | NULL | false | false | true | NULL | NULL | — |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | `standard_shipping_fee` | `int` | NULL | false | false | false | NULL | NULL | có |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | `free_shipping_threshold` | `int` | NULL | false | false | false | NULL | NULL | có |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | `vat_invoice_available` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | `supported_payments` | `array` | `tag` | false | false | true | NULL | NULL | — |
| `shopping_n_retail` | `policies` | `return_and_exchange` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `shopping_n_retail` | `policies` | `return_and_exchange` | `return_window_days` | `int` | NULL | true | false | false | NULL | NULL | có |
| `shopping_n_retail` | `policies` | `return_and_exchange` | `return_condition` | `string` | NULL | true | false | true | NULL | NULL | — |
| `shopping_n_retail` | `policies` | `return_and_exchange` | `exchange_policy` | `bool` | NULL | true | false | false | `false` | NULL | — |
| `spa_n_wellness` | `policies` | `health_restrictions` | `pregnant_friendly` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `spa_n_wellness` | `policies` | `health_restrictions` | `min_age` | `int` | NULL | false | false | false | `0` | NULL | có |
| `spa_n_wellness` | `policies` | `health_restrictions` | `contraindications` | `array` | `tag` | false | false | true | NULL | NULL | — |
| `spa_n_wellness` | `policies` | `late_arrival_and_cancellation` | `grace_period_minutes` | `int` | NULL | false | false | false | `15` | NULL | có |
| `spa_n_wellness` | `policies` | `late_arrival_and_cancellation` | `free_cancellation_hours` | `int` | NULL | false | false | false | NULL | NULL | có |
| `spa_n_wellness` | `policies` | `late_arrival_and_cancellation` | `consequence` | `string` | NULL | false | false | true | NULL | NULL | — |
| `spa_n_wellness` | `policies` | `financial_transparency` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `spa_n_wellness` | `policies` | `financial_transparency` | `native_booking` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `spa_n_wellness` | `policies` | `financial_transparency` | `tipping_policy` | `string` | NULL | false | false | true | NULL | NULL | — |
| `spa_n_wellness` | `policies` | `financial_transparency` | `no_show_penalty` | `string` | NULL | false | false | true | NULL | NULL | — |
| `tour_n_activities` | `policies` | `weather_and_force_majeure` | `cancellation_criteria` | `string` | NULL | true | false | false | NULL | NULL | — |
| `tour_n_activities` | `policies` | `weather_and_force_majeure` | `resolution_options` | `array` | `tag` | true | false | true | NULL | NULL | — |
| `tour_n_activities` | `policies` | `safety_and_late_policy` | `health_restrictions` | `string` | NULL | false | false | false | NULL | NULL | — |
| `tour_n_activities` | `policies` | `safety_and_late_policy` | `min_age` | `int` | NULL | false | false | false | NULL | NULL | có |
| `tour_n_activities` | `policies` | `safety_and_late_policy` | `late_arrival_grace_period_minutes` | `int` | NULL | false | false | false | NULL | NULL | có |
| `tour_n_activities` | `policies` | `safety_and_late_policy` | `late_arrival_consequence` | `string` | `string` | false | false | true | NULL | NULL | — |
| `tour_n_activities` | `policies` | `cancellation_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `tour_n_activities` | `policies` | `cancellation_policy` | `hours_before_departure_from` | `int` | NULL | true | true | false | NULL | NULL | có |
| `tour_n_activities` | `policies` | `cancellation_policy` | `hours_before_departure_to` | `int` | NULL | true | true | false | NULL | NULL | có |
| `tour_n_activities` | `policies` | `cancellation_policy` | `penalty_percentage` | `int` | NULL | true | true | false | NULL | NULL | có |
| `transport_on_demand` | `policies` | `waiting_time_policy` | `free_waiting_minutes_airport` | `int` | NULL | false | false | false | `60` | NULL | có |
| `transport_on_demand` | `policies` | `waiting_time_policy` | `free_waiting_minutes_hotel` | `int` | NULL | false | false | false | `15` | NULL | có |
| `transport_on_demand` | `policies` | `waiting_time_policy` | `overtime_fee_per_hour` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_on_demand` | `policies` | `waiting_time_policy` | `flight_delay_policy` | `string` | NULL | false | false | true | NULL | NULL | — |
| `transport_on_demand` | `policies` | `toll_and_parking_policy` | `tolls_included` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_on_demand` | `policies` | `toll_and_parking_policy` | `airport_parking_included` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_on_demand` | `policies` | `cancellation_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_on_demand` | `policies` | `cancellation_policy` | `free_cancellation_hours` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_on_demand` | `policies` | `cancellation_policy` | `no_show_penalty` | `string` | NULL | false | false | true | NULL | NULL | — |
| `transport_route_base` | `policies` | `luggage_and_child_policy` | `free_luggage_weight_kg` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_route_base` | `policies` | `luggage_and_child_policy` | `excess_luggage_fee_per_kg` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_route_base` | `policies` | `luggage_and_child_policy` | `free_infant_height_cm` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_route_base` | `policies` | `boarding_rules` | `check_in_closure_minutes` | `int` | NULL | false | false | false | NULL | NULL | có |
| `transport_route_base` | `policies` | `boarding_rules` | `id_required` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_route_base` | `policies` | `cancellation_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_route_base` | `policies` | `cancellation_policy` | `cancellation_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_route_base` | `policies` | `cancellation_policy` | `amendment_allowed` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `transport_route_base` | `policies` | `cancellation_policy` | `hours_before_departure_for_free_change` | `int` | NULL | false | false | false | NULL | NULL | có |
| `vehicle_rental` | `policies` | `rental_requirements` | `required_documents` | `array` | `tag` | false | false | true | NULL | NULL | — |
| `vehicle_rental` | `policies` | `rental_requirements` | `deposit_amount` | `int` | NULL | false | false | false | NULL | NULL | có |
| `vehicle_rental` | `policies` | `rental_requirements` | `deposit_currency` | `string` | NULL | false | false | true | `VND` | NULL | — |
| `vehicle_rental` | `policies` | `rental_requirements` | `non_monetary_deposit` | `string` | NULL | false | false | false | NULL | NULL | — |
| `vehicle_rental` | `policies` | `overtime_and_penalty` | `overtime_penalty_per_hour` | `int` | NULL | false | false | false | NULL | NULL | có |
| `vehicle_rental` | `policies` | `overtime_and_penalty` | `fuel_shortage_penalty` | `int` | NULL | false | false | false | NULL | NULL | có |
| `vehicle_rental` | `policies` | `cancellation_policy` | `status` | `bool` | NULL | false | false | false | `false` | NULL | — |
| `vehicle_rental` | `policies` | `cancellation_policy` | `free_cancellation_hours` | `int` | NULL | false | false | false | NULL | NULL | có |
| `vehicle_rental` | `policies` | `cancellation_policy` | `penalty_type` | `string` | NULL | false | false | true | NULL | NULL | — |
| `vehicle_rental` | `policies` | `cancellation_policy` | `penalty_value` | `int` | NULL | false | false | false | NULL | NULL | có |

### `policy_field_id`

Mỗi file một ví dụ.

| File | `policy_field_id` | Của field |
|---|---|---|
| `accomodation` | `4af22ab5-77a6-316f-d72e-2814d3f1247b` | `check_in_out.check_in_time` |
| `attraction` | `bd4d3316-b2e2-de08-7955-b235f2d6b60b` | `gate_and_entry_rules.e_ticket_accepted` |
| `event` | `a93b0c22-7741-e6b6-4ef4-b80ba49d1c1f` | `gate_and_entry_rules.open_time` |
| `f_n_b` | `82211296-24ab-8daf-ab57-bc9500c71e20` | `hold_time.table_hold_time_minutes` |
| `other` | `6db33f01-711a-e700-a40c-12fff7199a22` | `destination_regulations.destination_regulations` |
| `shopping_n_retail` | `75b33a68-16f6-189e-f034-1253f286164f` | `fulfillment_and_payment.shipping_coverage` |
| `spa_n_wellness` | `a0b4cdba-522f-bc61-af90-94be20461e9e` | `health_restrictions.pregnant_friendly` |
| `tour_n_activities` | `69ef3b2d-7111-7248-b096-e11a9ae62524` | `weather_and_force_majeure.cancellation_criteria` |
| `transport_on_demand` | `55069f72-1e31-e2de-9f8c-211e3b374231` | `waiting_time_policy.free_waiting_minutes_airport` |
| `transport_route_base` | `1b3bb4fc-71e3-716a-e5a6-2b61da7efc4f` | `luggage_and_child_policy.free_luggage_weight_kg` |
| `vehicle_rental` | `b494ca77-7cfb-bced-2b32-c5e8dc3bb4d7` | `rental_requirements.required_documents` |

### `policy_enum`: toàn bộ 21 field có enum

| `business_sector` | `policy_group_code.policy_field_code` | `policy_code` (theo `sort_order`) |
|---|---|---|
| `accomodation` | `cancellation_policy.policy` | `standard_flexible`, `non_refundable`, `moderate`, `strict`, `super_strict` |
| `accomodation` | `cancellation_policy.penalty_type` | `percentage`, `fixed_amount`, `first_night` |
| `attraction` | `park_regulations.prohibited_items` | `outside_food`, `pets`, `drones`, `large_luggage` |
| `event` | `venue_regulations.prohibited_items` | `outside_food_n_drink`, `professional_cameras`, `weapons`, `pets`, `banners_flags` |
| `f_n_b` | `deposit_and_cancellation.no_show_penalty` | `loss_of_deposit`, `no_penalty`, `banned_from_platform` |
| `f_n_b` | `house_rules.dress_code` | `casual`, `smart_casual`, `formal`, `beachwear` |
| `f_n_b` | `house_rules.smoking_policy` | `non_smoking`, `designated_areas`, `allowed` |
| `shopping_n_retail` | `fulfillment_and_payment.shipping_coverage` | `in_store_pickup_only`, `local_city_delivery`, `nationwide_shipping`, `international_shipping` |
| `shopping_n_retail` | `fulfillment_and_payment.supported_payments` | `cash`, `visa_mastercard`, `napas`, `momo`, `vnpay`, `apple_pay`, `paypal`, `bank_transfer` |
| `shopping_n_retail` | `return_and_exchange.return_condition` | `with_receipt_n_original_tags`, `unused_condition`, `no_returns_allowed_clearance` |
| `spa_n_wellness` | `health_restrictions.contraindications` | `heart_conditions`, `high_blood_pressure`, `recent_surgery`, `skin_allergies`, `open_wounds` |
| `spa_n_wellness` | `late_arrival_and_cancellation.consequence` | `treatment_shortened_full_charge`, `considered_no_show`, `rescheduled_to_next_slot` |
| `spa_n_wellness` | `financial_transparency.tipping_policy` | `included_in_price`, `mandatory_minimum`, `optional_customary`, `no_tipping_allowed` |
| `spa_n_wellness` | `financial_transparency.no_show_penalty` | `loss_of_deposit`, `full_charge_billed`, `no_penalty` |
| `tour_n_activities` | `weather_and_force_majeure.resolution_options` | `full_refund`, `reschedule_permitted`, `credit_note` |
| `tour_n_activities` | `safety_and_late_policy.late_arrival_consequence` | `considered_no_show_no_refund`, `shifted_to_next_time_slot_if_available` |
| `transport_on_demand` | `waiting_time_policy.flight_delay_policy` | `driver_monitors_flight_free_wait`, `charge_standard_waiting_fee` |
| `transport_on_demand` | `cancellation_policy.no_show_penalty` | `full_charge`, `50_charge`, `no_penalty` |
| `vehicle_rental` | `rental_requirements.required_documents` | `passport_original`, `passport_photo`, `id_card`, `driver_license_a1_a2`, `driver_license_b1_b2`, `international_driving_permit_idp` |
| `vehicle_rental` | `rental_requirements.deposit_currency` | `vnd`, `usd`, `eur`, `gbp`, `jpy` |
| `vehicle_rental` | `cancellation_policy.penalty_type` | `percentage`, `fixed_amount`, `first_day` |

### `policy_enum_id`, `enum`

| File | `policy_enum_id` | `policy_code` | `enum` | `sort_order` |
|---|---|---|---|---|
| `accomodation` | `34a39a0f-4f1a-3cb7-c863-bdef2df5720b` | `standard_flexible` | `Standard Flexible` | 1 |
| `attraction` | `7f164fa1-4952-c54b-0c97-f62b4b09c56d` | `outside_food` | `Outside Food` | 1 |
| `event` | `646fd601-8590-dcb5-fc10-8fde77513ff7` | `outside_food_n_drink` | `Outside Food & Drink` | 1 |
| `f_n_b` | `8d9a78e4-0b08-3031-c782-f16d667d18bd` | `loss_of_deposit` | `Loss of Deposit` | 1 |
| `shopping_n_retail` | `9c200016-1ac7-0b1b-4a53-d1223a58ce4a` | `in_store_pickup_only` | `In-store Pickup Only` | 1 |
| `spa_n_wellness` | `a02615b1-77b5-6d90-bc93-64fd0dfb034f` | `heart_conditions` | `Heart Conditions` | 1 |
| `tour_n_activities` | `01e63e0b-e7f5-a87a-db33-ac9cdf6e393b` | `full_refund` | `Full Refund` | 1 |
| `transport_on_demand` | `df43c1eb-062b-9239-04d5-066f93f47c96` | `driver_monitors_flight_free_wait` | `Driver monitors flight (Free wait)` | 1 |
| `vehicle_rental` | `eda302f4-8e60-ef5a-a14d-508a2cbf787e` | `passport_original` | `Passport (Original)` | 1 |

`attraction` có enum ở `park_regulations.prohibited_items`; `other` không có field enum.

## 9. Sample bảng nhãn

### `business_category`

| `business_sector` | `vi` | `en` | `ko` |
|---|---|---|---|
| `accomodation` | Lưu trú | Accomodation | 숙박 |
| `attraction` | Điểm tham quan | Attraction | 관광지 |
| `event` | Sự kiện | Event | 이벤트 |
| `f_n_b` | Ẩm thực | F&B | 식음료 |
| `other` | Khác | Other | 기타 |
| `shopping_n_retail` | Mua sắm | Shopping & Retail | 쇼핑 및 리테일 |
| `spa_n_wellness` | Spa & Wellness | Spa | 스파 및 웰니스 |
| `tour_n_activities` | Tour & Hoạt động | Tour & Activities | 투어 및 액티비티 |
| `transport_on_demand` | Đưa đón | Transport On-demand | 이동 수단(온디맨드) |
| `transport_route_base` | Vận tải | Transport Route-base | 운송 (노선 기반) |
| `vehicle_rental` | Thuê phương tiện | Vehicle Rental | 차량 대여 |

### `category_group`

| `business_sector` | `category_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accomodation` | `policies` | Vận hành | Policies | 운영 정책 |
| `attraction` | `policies` | NULL | NULL | NULL |
| `event` | `policies` | Chính sách Vé & Vận hành | Ticketing & Operation Policies | 티켓 및 운영 정책 |
| `f_n_b` | `policies` | Vận hành | Operations | 운영 |
| `other` | `destination_regulations` | Quy định điểm đến | Policy & Rules | 목적지 규정 및 정책 |
| `shopping_n_retail` | `policies` | Chính sách Bán lẻ | Retail Policy | 리테일 정책 |
| `spa_n_wellness` | `policies` | Chính sách & Đặt lịch | Policy & Booking | 정책 및 예약 |
| `tour_n_activities` | `policies` | An toàn & Thương mại | Safety & Commercial | 안전 및 상업 정책 |
| `transport_on_demand` | `policies` | Phụ phí & Chờ đợi | Surcharges & Waiting | 추가 요금 및 대기 정책 |
| `transport_route_base` | `policies` | Chính sách Tuyến vận tải | Route Policy | 운행 노선 정책 |
| `vehicle_rental` | `policies` | Chính sách & Điều kiện | Policy & Conditions | 정책 및 조건 |

### `policy_group`

| `business_sector` | `policy_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accomodation` | `check_in_out` | Thời gian nhận và trả phòng | Check-in & Check-out | 체크인 및 체크아웃 |
| `accomodation` | `cancellation_policy` | Chính sách hủy phòng | Cancellation policy | 취소 정책 |
| `accomodation` | `child_policy` | Chính sách trẻ em | Children Policy | 아동 정책 |
| `accomodation` | `extra_bed_policy` | Phụ thu | Extra Bed Policy | 엑스트라 베드 정책 |
| `accomodation` | `breakfast_policy` | Phục vụ bữa sáng | Breakfast Served | 조식 제공 |
| `accomodation` | `pet_policy` | Cho phép thú cưng | Pets Allowed | 반려동물 동반 가능 |
| `accomodation` | `terms_and_conditions` | Điều khoản và điều kiện | Terms And Conditions | 이용 약관 |
| `attraction` | `gate_and_entry_rules` | Quy định Soát vé & Vào cổng | Admission & Entry | 입장 및 검표 규정 |
| `attraction` | `park_regulations` | Nội quy & Hạn chế | General Regulations | 일반 규정 및 제한 |
| `attraction` | `refund_and_change_policy` | Chính sách Đổi/Huỷ vé | Cancellation & Change Policy | 교환 및 취소 정책 |
| `event` | `gate_and_entry_rules` | Quy định check-in | Check-in Policy | 체크인 규정 |
| `event` | `venue_regulations` | Nội quy an toàn | Safety Rules | 안전 수칙 |
| `event` | `refund_and_postponement` | Chính sách hoàn vé | Refund Policy | 환불 정책 |
| `f_n_b` | `hold_time` | Thời gian giữ bàn | Table Holding Time | 테이블 유지 시간 |
| `f_n_b` | `deposit_and_cancellation` | Đặt cọc & Hủy bàn | Deposit & Cancellation | 예약금 및 취소 |
| `f_n_b` | `child_policy` | Quy định trẻ em | Children policy | 아동 정책 |
| `f_n_b` | `house_rules` | Nội quy | House Rules | 이용 규정 |
| `other` | `destination_regulations` | Quy định điểm đến | Policy & Rules | 목적지 규정 및 정책 |
| `shopping_n_retail` | `fulfillment_and_payment` | Vận chuyển & Giao hàng | Shipping & Delivery | 배송 및 배달 |
| `shopping_n_retail` | `return_and_exchange` | Đổi trả & Bảo hành | Returns & Warranty | 반품 및 보증 |
| `spa_n_wellness` | `health_restrictions` | Sàng lọc Y tế | Medical Screening | 의료적 확인 사항 |
| `spa_n_wellness` | `late_arrival_and_cancellation` | Chính sách Hủy & Vắng mặt | Cancellation & No-show Policy | 취소 및 노쇼 정책 |
| `spa_n_wellness` | `financial_transparency` | Minh bạch Tài chính | Financial Transparency | 재정 투명성 |
| `tour_n_activities` | `weather_and_force_majeure` | Thời tiết xấu & Bất khả kháng | Inclement Weather | 악천후 및 불가항력 |
| `tour_n_activities` | `safety_and_late_policy` | An toàn & Chính sách muộn | Safety & Punctuality | 안전 및 지각 정책 |
| `tour_n_activities` | `cancellation_policy` | Chính sách Huỷ và Dời ngày | Cancellation & Rescheduling Policy | 취소 및 일정 변경 정책 |
| `transport_on_demand` | `waiting_time_policy` | Thời gian chờ | Wait Time | 대기 시간 |
| `transport_on_demand` | `toll_and_parking_policy` | Phí cầu đường & Bến bãi | Toll & Terminal Fees | 통행료 및 터미널 요금 |
| `transport_on_demand` | `cancellation_policy` | Hủy chuyến & Bồi thường | Trip Cancellation & Compensation | 취소 및 위약금 정책 |
| `transport_route_base` | `luggage_and_child_policy` | Hành lý & Trẻ em | Baggage & Kids | 수하물 및 아동 정책 |
| `transport_route_base` | `boarding_rules` | Quy định check in | Check-in Policy | 체크인 규정 |
| `transport_route_base` | `cancellation_policy` | Hủy vé & Đổi chuyến | Cancellation & Trip Changes | 취소 및 여정 변경 |
| `vehicle_rental` | `rental_requirements` | Yêu cầu & Thủ tục | Requirements & Procedures | 요구 사항 및 절차 |
| `vehicle_rental` | `overtime_and_penalty` | Chính sách phạt trả muộn | Late Return Policy | 지연 반납 및 위약금 정책 |
| `vehicle_rental` | `cancellation_policy` | Chính sách hủy | Cancellation Policy | 취소 정책 |

### `policy_field`

Mỗi file hai field.

| `business_sector` | `policy_field_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accomodation` | `check_in_time` | Thời gian nhận phòng | Check-in | 체크인 |
| `accomodation` | `check_out_time` | Thời gian trả phòng | Check-out | 체크아웃 |
| `attraction` | `e_ticket_accepted` | Chấp nhận E-Ticket (QR Code) | E-Ticket accepted (QR Code) | 전자 티켓(QR 코드) 허용 |
| `attraction` | `re_entry_allowed` | Cho phép vào lại (Re-entry) | Re-entry Allowed | 재입장 가능 |
| `event` | `open_time` | Giờ mở cửa | Opening Time | 오픈 시간 |
| `event` | `re_entry_allowed` | Cho phép ra/vào lại (Re-entry) | Re-entry Allowed | 재입장 가능 |
| `f_n_b` | `table_hold_time_minutes` | Giữ bàn tối đa (phút) | Hold table for max (mins) | 최대 테이블 유지 시간(분) |
| `f_n_b` | `avg_dining_duration_minutes` | Thời gian dùng bữa trung bình (phút) | Average dining duration (mins) | 평균 식사 시간(분) |
| `other` | `destination_regulations` | Quy định điểm đến | Policy & Rules | 목적지 규정 및 정책 |
| `shopping_n_retail` | `shipping_coverage` | Hình thức nhận hàng | Shipping coverage | 배송 범위 |
| `shopping_n_retail` | `standard_shipping_fee` | Phí giao hàng tiêu chuẩn | Standard shipping fee | 기본 배송비 |
| `spa_n_wellness` | `pregnant_friendly` | Phục vụ bà bầu | Pregnant friendly | 임산부 이용 가능 |
| `spa_n_wellness` | `min_age` | Độ tuổi tối thiểu | Min age | 최소 이용 연령 |
| `tour_n_activities` | `cancellation_criteria` | Tiêu chí hủy | Cancellation Criteria | 취소 기준 |
| `tour_n_activities` | `resolution_options` | Phương án giải quyết | Resolution Options | 해결 방안 |
| `transport_on_demand` | `free_waiting_minutes_airport` | Miễn phí chờ tại sân bay (Phút) | Free waiting time at airport (Min) | 공항 무료 대기 시간(분) |
| `transport_on_demand` | `free_waiting_minutes_hotel` | Miễn phí chờ tại khách sạn (Phút) | Free waiting time at hotel (Min) | 호텔 무료 대기 시간(분) |
| `transport_route_base` | `free_luggage_weight_kg` | Hành lý miễn cước (kg) | Free Baggagge (kg) | 무료 수하물 한도 (kg) |
| `transport_route_base` | `excess_luggage_fee_per_kg` | Phí quá cước (VND) | Excess Baggage Fee (VND) | 수하물 초과 요금 (VND) |
| `vehicle_rental` | `required_documents` | Giấy tờ yêu cầu | Required Documents | 필요 서류 |
| `vehicle_rental` | `deposit_amount` | Tiền cọc | Deposit | 보증금(디포짓) |

### `policy`

Một giá trị của mỗi field có enum.

| `business_sector` | `policy_field_code` | `enum` | `vi` | `en` | `ko` |
|---|---|---|---|---|---|
| `accomodation` | `policy` | `Standard Flexible` | Linh hoạt | Standard Flexible | 표준 유연 |
| `accomodation` | `penalty_type` | `PERCENTAGE` | PERCENTAGE | PERCENTAGE | PERCENTAGE |
| `attraction` | `prohibited_items` | `Outside Food` | Đồ ăn bên ngoài | Outside Food | 외부 음식 |
| `event` | `prohibited_items` | `Outside Food & Drink` | Đồ ăn & Thức uống bên ngoài | Outside Food & Drink | 외부 식음료 |
| `f_n_b` | `no_show_penalty` | `Loss of Deposit` | Mất tiền cọc | Loss of Deposit | 예약금 환불 불가 |
| `f_n_b` | `dress_code` | `Casual` | Thường phục (Casual) | Casual | 캐주얼 |
| `f_n_b` | `smoking_policy` | `Non-Smoking` | Không hút thuốc | Non-Smoking | 금연 |
| `shopping_n_retail` | `shipping_coverage` | `In-store Pickup Only` | Chỉ nhận hàng tại cửa hàng | In-store Pickup Only | 매장 픽업만 가능 |
| `shopping_n_retail` | `supported_payments` | `Cash` | Tiền mặt | Cash | 현금 |
| `shopping_n_retail` | `return_condition` | `With Receipt & Original Tags` | Có hóa đơn & Nguyên tem mác | With Receipt & Original Tags | 영수증 및 원본 태그 포함 |
| `spa_n_wellness` | `contraindications` | `Heart Conditions` | Bệnh tim mạch | Heart Conditions | 심장 질환 |
| `spa_n_wellness` | `consequence` | `Treatment Shortened (Full Charge)` | Rút ngắn liệu trình (thu đủ phí) | Treatment Shortened (Full Charge) | 관리 시간 단축(정상가 청구) |
| `spa_n_wellness` | `tipping_policy` | `Included in Price` | Đã gồm trong giá | Included in Price | 가격에 포함됨 |
| `spa_n_wellness` | `no_show_penalty` | `Loss of Deposit` | Mất tiền cọc | Loss of Deposit | 예약금 환불 불가 |
| `tour_n_activities` | `resolution_options` | `Full Refund` | Hoàn tiền 100% | Full Refund | 전액 환불 |
| `tour_n_activities` | `late_arrival_consequence` | `Considered No-Show (No Refund)` | Được xem là vắng mặt (Không hoàn tiền) | Considered No-Show (No Refund) | 노쇼(No-Show) 처리 (환불 불가) |
| `transport_on_demand` | `flight_delay_policy` | `Driver monitors flight (Free wait)` | Tài xế theo dõi chuyến bay (Chờ miễn phí) | Driver monitors flight (Free wait) | 기사가 항공편 추적 (무료 대기) |
| `transport_on_demand` | `no_show_penalty` | `Full Charge` | Thu 100% phí | Full Charge | 이용 요금 100% 청구 |
| `vehicle_rental` | `required_documents` | `Passport (Original)` | Hộ chiếu (Bản gốc) | Passport (Original) | 여권 (원본) |
| `vehicle_rental` | `deposit_currency` | `VND` | VND | VND | VND |
| `vehicle_rental` | `penalty_type` | `PERCENTAGE` | Phần trăm (%) | PERCENTAGE | 비율 (%) |

## 10. Ví dụ dòng đầy đủ: `f_n_b` và `accomodation`

### `policy_field`

| `policy_field_id` | `business_sector` | `category_group_code` | `policy_group_code` | `policy_field_code` | `data_type` | `item_type` | `is_required` | `is_repeated` | `has_enum` | `default_value` | `format` | `validate_regex` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `cb5e5213…` | `f_n_b` | `policies` | `house_rules` | `smoking_policy` | `string` | NULL | false | false | true | NULL | NULL | NULL |
| `34ce1bdb…` | `f_n_b` | `policies` | `house_rules` | `pet_allowed` | `bool` | NULL | false | false | false | `false` | NULL | NULL |
| `82211296…` | `f_n_b` | `policies` | `hold_time` | `table_hold_time_minutes` | `int` | NULL | true | false | false | `15` | NULL | `^([5-9]\|[1-9][0-9]+)$` |
| `4af22ab5…` | `accomodation` | `policies` | `check_in_out` | `check_in_time` | `datetime` | NULL | true | false | false | `15:00` | `HH:mm` | `^([01]\d\|2[0-3]):([0-5]\d)$` |
| `b167118e…` | `accomodation` | `policies` | `cancellation_policy` | `penalty_type` | `string` | NULL | true | true | true | NULL | NULL | NULL |
| `9602c9dc…` | `accomodation` | `policies` | `breakfast_policy` | `breakfast_policy` | `bool` | NULL | false | false | false | `false` | NULL | NULL |

### `policy_field_i18n`

| `policy_field_id` | `lang` | `business_category` | `category_group` | `policy_group` | `policy_field` |
|---|---|---|---|---|---|
| `cb5e5213…` | `vi` | Ẩm thực | Vận hành | Nội quy | Hút thuốc |
| `cb5e5213…` | `en` | F&B | Operations | House Rules | Smoking Policy |
| `cb5e5213…` | `ko` | 식음료 | 운영 | 이용 규정 | 흡연 규정 |
| `4af22ab5…` | `vi` | Lưu trú | Vận hành | Thời gian nhận và trả phòng | Thời gian nhận phòng |
| `4af22ab5…` | `en` | Accomodation | Policies | Check-in & Check-out | Check-in |
| `4af22ab5…` | `ko` | 숙박 | 운영 정책 | 체크인 및 체크아웃 | 체크인 |
| `b167118e…` | `vi` | Lưu trú | Vận hành | Chính sách hủy phòng | NULL |
| `b167118e…` | `en` | Accomodation | Policies | Cancellation policy | NULL |
| `b167118e…` | `ko` | 숙박 | 운영 정책 | 취소 정책 | NULL |

### `policy_enum` và `policy_enum_i18n`

| `policy_enum_id` | `policy_field_id` | `policy_code` | `enum` | `sort_order` | `policy` (vi) | (en) | (ko) |
|---|---|---|---|---|---|---|---|
| `f05c3fd3…` | `cb5e5213…` | `non_smoking` | `Non-Smoking` | 1 | Không hút thuốc | Non-Smoking | 금연 |
| `4c1e43ab…` | `cb5e5213…` | `designated_areas` | `Designated Areas` | 2 | Khu vực riêng | Designated Areas | 지정된 흡연 구역 |
| `b15ded9c…` | `cb5e5213…` | `allowed` | `Allowed` | 3 | Cho phép | Allowed | 흡연 가능 |
| `ccc6d5d7…` | `b167118e…` | `percentage` | `PERCENTAGE` | 1 | PERCENTAGE | PERCENTAGE | PERCENTAGE |
| `472f3561…` | `b167118e…` | `fixed_amount` | `FIXED_AMOUNT` | 2 | FIXED_AMOUNT | FIXED_AMOUNT | FIXED_AMOUNT |
| `fdd7d9f7…` | `b167118e…` | `first_night` | `FIRST_NIGHT` | 3 | FIRST_NIGHT | FIRST_NIGHT | FIRST_NIGHT |

Field `pet_allowed`, `table_hold_time_minutes`, `check_in_time`, `breakfast_policy` có `has_enum = false`, nên không có dòng nào ở `policy_enum`.

## 11. Lưu ý

- **Nhãn thiếu trong file nguồn:**
  - `attraction.policies` không có `field_title`, nên `category_group` NULL cho 9 field của `attraction`.
  - 4 field không có `field_title`, nên `policy_field` NULL: `accomodation.cancellation_policy.description`, `accomodation.cancellation_policy.penalty.item.penalty_type`, `f_n_b.deposit_and_cancellation.no_show_penalty`, `vehicle_rental.rental_requirements.deposit_currency`.
  - Enum dạng mảng không có nhãn dịch: `accomodation.penalty_type` (`PERCENTAGE`…) và `vehicle_rental.deposit_currency` (`VND`, `USD`…). `policy` lấy chính giá trị gốc cho cả 3 ngôn ngữ.
- **Mất nhãn cấp giữa.** Bỏ cấp `penalty` ("Phí phạt") và `rules` thì field như `before_days` chỉ còn nhãn "Trước (ngày)". Cần `is_repeated` và `policy_group` để hiểu ngữ cảnh.
- **Hàm validate không vào bảng.** `accommodation__cancellation_policy_validator`, `accommodation__child_policy_validator`, `accommodation__extra_bed_policy_validator` gắn ở cấp nhóm (`penalty`, `child_policy`, `extra_bed_policy`), không ở field. Chỉ `validate.regex` của field vào `validate_regex`.
- **Đơn vị lệch.** `spa_n_wellness.free_cancellation_hours` và `transport_on_demand.free_cancellation_hours`: mã ghi `hours` nhưng nhãn `vi` ghi "(Phút)". Cần xác nhận với bên schema.
- **Cùng mã, khác nghĩa giữa các ngành.** Ví dụ `child_policy.status` là "Miễn phí cho trẻ em" ở `accomodation` nhưng "Cho phép mang theo trẻ em" ở `f_n_b`. Luôn lọc theo `business_sector`.
- **Schema không đồng nhất ở `tour_n_activities`:** dùng `boolean`, `default`, `items` thay cho `bool`, `default_value`, `item`. Bảng đã chuẩn hóa ba điểm này.
- `accomodation` sai chính tả (đúng: `accommodation`) và đi vào mọi ID của ngành này. Nếu sửa thì sửa trước lần nạp đầu.
