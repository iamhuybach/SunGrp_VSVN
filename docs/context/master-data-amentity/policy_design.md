# Thiết kế master data policy

Tài liệu chuẩn cho master data policy. Đầu vào của task implement sau. Quyết định và lịch sử nằm ở `.ai/tasks/20261204-amenity-place-type-design-lock/decision.md`.

Nguồn seed: key `policies` của 10 file JSON và key `destination_regulations` của `other.json` trong `docs/context/master-data-amentity/amentity/` (giữ nguyên, kể cả tên file `accomodation.json`). Đây là **từ điển** chính sách khai báo trong schema, chưa gắn với POI nào. Giá trị policy theo từng POI xử lý trên Fabric ở task khác (D-15, D-26).

Policy dùng chung quy ước với `amenity_design.md` (portal sinh khóa, `updated_at` UTC, không xóa cứng, `is_active`) và chung pipeline nạp (mục 6).

## 1. Mô hình

Một bảng PostgreSQL của Web Portal, gộp mã và nhãn (D-13, D-47):

| Bảng | Giữ gì | Grain | PK |
|---|---|---|---|
| `policy` | Mã và nhãn của field policy và của giá trị enum | Một `policy_code` × một `lang` | (`policy_id`, `lang`) |

- `policy_id` là UUID ngẫu nhiên, dùng chung cho mọi `lang` của cùng giá trị; script seed sinh và ghi tường minh cho cả 3 dòng `lang` (D-73).
- `policy_hash` là băm khóa nghiệp vụ, UNIQUE (D-72).
- Policy không có bảng map và không có bảng từ điển; bảng dừng ở silver L1 trên Fabric (mục 6).
- Chủ sở hữu: team Data thiết kế, DDL và dữ liệu khởi tạo; team Portal quản lý dòng sau seed; đổi schema phải qua team Data (D-98).

Phần lớn field policy không có enum: là bool (`pet_allowed`), số (`table_hold_time_minutes`), giờ (`check_in_time`) hoặc chuỗi. Bảng không lưu kiểu, quy tắc nhập hay giá trị mặc định của field (D-15) và không lưu giá trị true/false của field boolean: mỗi field boolean là một `policy_code` (D-24).

```sql
-- Danh sách policy của F&B, tiếng Việt, theo thứ tự hiển thị
SELECT policy_group_code, group_policy_code, policy_code, enum, policy
FROM policy
WHERE business_sector_code = 'f_n_b' AND lang = 'vi' AND is_active
ORDER BY policy_group_code, group_policy_code, sort_order NULLS FIRST, policy_code;
```

## 2. Phạm vi lấy từ file

Bảng lấy **key thứ 3** (`policies`) của 10 file. `other.json` không có key `policies`; chỉ lấy key `destination_regulations`. Key `category` (key 1) chỉ cho nhãn ngành.

**Không nạp (D-15):**

- `operating_hours` và `holiday_exceptions` của `attraction`, `f_n_b`, `shopping_n_retail`, `spa_n_wellness`, `vehicle_rental`, `other` (151 field). Giờ mở cửa và ngày đặc biệt của partner đã được lấy vào `slv_poi_entity_non_enrich`.
- `f_n_b.menu` (key 4).

**Quy tắc cấp key:** chỉ giữ 3 cấp mã dưới `category_group_code`:

- `policy_group_code` = key ngay dưới `policies`.
- `group_policy_code` = key cuối chứa giá trị (field).
- `policy_code` = field (field không có enum) hoặc giá trị enum của field (mục 4).
- Các cấp ở giữa (`penalty`, `rules`, `item`, `items`) bị bỏ. Chấp nhận mất nhãn cấp giữa (D-15, D-22).
- Field nằm ngay dưới `policies` (không có nhóm) dùng chính tên field làm `policy_group_code`. `other.destination_regulations` cũng vậy.

| File | Key trong file | `policy_group_code` | `group_policy_code` |
|---|---|---|---|
| `f_n_b.json` | `policies.house_rules.smoking_policy` | `house_rules` | `smoking_policy` |
| `accomodation.json` | `policies.cancellation_policy.penalty.item.penalty_type` | `cancellation_policy` | `penalty_type` |
| `tour_n_activities.json` | `policies.cancellation_policy.rules.items.penalty_percentage` | `cancellation_policy` | `penalty_percentage` |
| `accomodation.json` | `policies.breakfast_policy` | `breakfast_policy` | `breakfast_policy` |
| `other.json` | `destination_regulations` | `destination_regulations` | `destination_regulations` |

Cùng một field key có thể nằm ở nhiều `policy_group_code` của một ngành (ví dụ `status` dưới 3 nhóm của `accommodation`), nên `policy_group_code` nằm trong khóa nghiệp vụ (D-72). Đã kiểm tra: (`business_sector_code`, `category_group_code`, `policy_group_code`, `group_policy_code`) không trùng trên 108 field.

| `business_sector_code` | `category_group_code` | Số field | Field không có enum | Field có enum | Giá trị enum | Giá trị (`policy_code`) |
|---|---|---:|---:|---:|---:|---:|
| `accommodation` | `policies` | 17 | 15 | 2 | 8 | 23 |
| `attraction` | `policies` | 9 | 8 | 1 | 4 | 12 |
| `event` | `policies` | 11 | 10 | 1 | 5 | 15 |
| `f_n_b` | `policies` | 13 | 10 | 3 | 10 | 20 |
| `other` | `destination_regulations` | 1 | 1 | 0 | 0 | 1 |
| `shopping_n_retail` | `policies` | 9 | 6 | 3 | 15 | 21 |
| `spa_n_wellness` | `policies` | 10 | 6 | 4 | 15 | 21 |
| `tour_n_activities` | `policies` | 10 | 8 | 2 | 5 | 13 |
| `transport_on_demand` | `policies` | 9 | 7 | 2 | 5 | 12 |
| `transport_route_base` | `policies` | 9 | 9 | 0 | 0 | 9 |
| `vehicle_rental` | `policies` | 10 | 7 | 3 | 14 | 21 |
| **Tổng** | | **108** | **87** | **21** | **81** | **168** |

Bảng `policy` lần đầu: 168 giá trị × 3 `lang` = **504** dòng.

## 3. Bảng `policy`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `policy_id` | `text` (UUID) | Không | Định danh giá trị, PK cùng `lang`; dùng chung cho 3 `lang` (D-47, D-73) | |
| 2 | `lang` | `text` | Không | Ngôn ngữ, PK cùng `policy_id` | Key `vi` / `en` / `ko` |
| 3 | `business_sector_code` | `text` | Không | Mã ngành, viết `accommodation` (D-18, D-57) | Tên file, bỏ `.json` |
| 4 | `business_sector` | `text` | Không | Nhãn ngành (D-57) | `category.<lang>` |
| 5 | `category_group_code` | `text` | Không | Mã nhóm lớn | `policies`; `other`: `destination_regulations` |
| 6 | `category_group` | `text` | Có | Nhãn nhóm lớn; NULL ở `attraction` (file thiếu nhãn) | `policies.field_title.<lang>` |
| 7 | `policy_group_code` | `text` | Không | Mã nhóm chính sách (D-72) | Key ngay dưới `policies`; field không có nhóm thì bằng tên field |
| 8 | `policy_group` | `text` | Không | Nhãn nhóm chính sách (D-72) | `<policy_group_code>.field_title.<lang>` |
| 9 | `group_policy_code` | `text` | Không | Mã field (D-31); bằng `policy_code` khi field không có enum (D-55) | Key cuối chứa giá trị |
| 10 | `group_policy` | `text` | Có | Nhãn field; NULL khi file thiếu `field_title` (mục 7) | `<field>.field_title.<lang>` |
| 11 | `policy_code` | `text` | Không | Mã giá trị (mục 4) | Field key, hoặc snake(enum) |
| 12 | `policy` | `text` | Có | Nhãn hiển thị: nhãn của giá trị enum; với field không có enum là `field_title.<lang>` của field (D-24). Enum dạng mảng không có nhãn dịch dùng chính giá trị gốc cho cả 3 ngôn ngữ | `<field>.enum.<enum>.<lang>` hoặc `<field>.field_title.<lang>` |
| 13 | `enum` | `text` | Có | Giá trị enum gốc, giữ nguyên chữ; đây là giá trị payload lưu. NULL với field không có enum (D-55) | Tên key trong `<field>.enum`, hoặc phần tử nếu `enum` là mảng |
| 14 | `sort_order` | `integer` | Có | Thứ tự trong file, bắt đầu từ 1, dùng để hiển thị. NULL với field không có enum (D-55) | Vị trí trong `enum` |
| 15 | `policy_hash` | `text` | Không | Băm khóa nghiệp vụ, UNIQUE (D-72) | `uuid_format(md5(concat_ws('\|', business_sector_code, category_group_code, policy_group_code, group_policy_code, policy_code, lang)))` |
| 16 | `is_active` | `boolean` | Không, mặc định `true` | Tín hiệu ngừng dùng duy nhất | Portal |
| 17 | `created_at` | `timestamptz` | Không | UTC | Portal |
| 18 | `updated_at` | `timestamptz` | Không | Gán khi update thành công, UTC; cột watermark (D-63) | Portal |

- PK (`policy_id`, `lang`); UNIQUE `policy_hash`.
- Kiểu `text` cho ID và hash, `timestamptz` lưu UTC (D-75). `policy_hash` là cột do seed ghi, có CHECK đúng công thức (D-100); `updated_at` mặc định `now()` khi INSERT; trigger `BEFORE UPDATE` gán `now()` ở mọi UPDATE, nằm ở `sql/portal/patch_pm_updated_at_trigger.pg.sql`, chạy sau DDL init và trước seed (D-102). Portal BE không ghi `updated_at`. Fabric chỉ đọc giá trị đã có (D-83).
- Người dùng kiểm tra lại cột `enum` và `sort_order` khi tạo bảng (D-55).

## 4. Quy tắc `policy_code`

Hai trường hợp:

1. **Field không có enum** (bool, số, giờ, chuỗi tự do): một dòng mỗi `lang`. `policy_code` = `group_policy_code` = field key (D-24, D-55). Nhãn `policy` = `field_title.<lang>` của field. Ví dụ `f_n_b` `house_rules.pet_allowed`: `group_policy_code` = `policy_code` = `pet_allowed`. Đơn vị của field (ví dụ `free_cancellation_hours`) không chốt trong master: nhãn giữ đúng `field_title` (D-24).
2. **Field có enum thật**: `group_policy_code` = field key, nhãn `group_policy` = `field_title.<lang>` của field; mỗi giá trị enum là một `policy_code` = snake(enum), nhãn `policy` = nhãn của giá trị (D-31). Ví dụ `f_n_b` `house_rules.smoking_policy`: `group_policy_code` = `smoking_policy`, `policy_code` = `non_smoking`, `designated_areas`, `allowed`.

snake(enum) giống `amenity_design.md` mục 5 nhưng không có tiền tố ngành: thay `&` bằng ` n `, mọi chuỗi ký tự không phải chữ hoặc số thay bằng `_`, bỏ `_` ở hai đầu, chuyển chữ thường. Không có hai giá trị nào trong cùng field ra cùng mã.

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

## 5. Sample bảng `policy`

### Field theo nhóm: toàn bộ 108 field

Field có enum (in đậm) sinh một dòng mỗi giá trị enum; field còn lại sinh một dòng.

| `business_sector_code` | `category_group_code` | `policy_group_code` | `group_policy_code` (field có enum in đậm) |
|---|---|---|---|
| `accommodation` | `policies` | `check_in_out` | `check_in_time`, `check_out_time`, `check_in_instruction` |
| `accommodation` | `policies` | `cancellation_policy` | `status`, **`policy`**, `description`, `before_days`, `after_days`, **`penalty_type`**, `penalty_value` |
| `accommodation` | `policies` | `child_policy` | `status`, `free_under_age` |
| `accommodation` | `policies` | `extra_bed_policy` | `status`, `price_per_night` |
| `accommodation` | `policies` | `breakfast_policy` | `breakfast_policy` |
| `accommodation` | `policies` | `pet_policy` | `pet_policy` |
| `accommodation` | `policies` | `terms_and_conditions` | `terms_and_conditions` |
| `attraction` | `policies` | `gate_and_entry_rules` | `e_ticket_accepted`, `re_entry_allowed`, `id_verification_required` |
| `attraction` | `policies` | `park_regulations` | `minimum_height_cm_for_rides`, **`prohibited_items`** |
| `attraction` | `policies` | `refund_and_change_policy` | `status`, `cancellation_allowed`, `date_change_allowed`, `refund_policy_description` |
| `event` | `policies` | `gate_and_entry_rules` | `open_time`, `re_entry_allowed`, `id_verification_required`, `re_verification_id_when_re_entry` |
| `event` | `policies` | `venue_regulations` | `age_restriction`, `dress_code`, **`prohibited_items`** |
| `event` | `policies` | `refund_and_postponement` | `status`, `refund_allowed`, `postponement_allowed`, `policy_description` |
| `f_n_b` | `policies` | `hold_time` | `table_hold_time_minutes`, `avg_dining_duration_minutes` |
| `f_n_b` | `policies` | `deposit_and_cancellation` | `status`, `deposit_amount`, **`no_show_penalty`**, `cancellation_window_hours` |
| `f_n_b` | `policies` | `child_policy` | `status`, `high_chairs_available`, `child_menu_available` |
| `f_n_b` | `policies` | `house_rules` | **`dress_code`**, `pet_allowed`, **`smoking_policy`**, `external_food_corkage_fee` |
| `other.json` | `destination_regulations` | `destination_regulations` | `destination_regulations` |
| `shopping_n_retail` | `policies` | `fulfillment_and_payment` | **`shipping_coverage`**, `standard_shipping_fee`, `free_shipping_threshold`, `vat_invoice_available`, **`supported_payments`** |
| `shopping_n_retail` | `policies` | `return_and_exchange` | `status`, `return_window_days`, **`return_condition`**, `exchange_policy` |
| `spa_n_wellness` | `policies` | `health_restrictions` | `pregnant_friendly`, `min_age`, **`contraindications`** |
| `spa_n_wellness` | `policies` | `late_arrival_and_cancellation` | `grace_period_minutes`, `free_cancellation_hours`, **`consequence`** |
| `spa_n_wellness` | `policies` | `financial_transparency` | `status`, `native_booking`, **`tipping_policy`**, **`no_show_penalty`** |
| `tour_n_activities` | `policies` | `weather_and_force_majeure` | `cancellation_criteria`, **`resolution_options`** |
| `tour_n_activities` | `policies` | `safety_and_late_policy` | `health_restrictions`, `min_age`, `late_arrival_grace_period_minutes`, **`late_arrival_consequence`** |
| `tour_n_activities` | `policies` | `cancellation_policy` | `status`, `hours_before_departure_from`, `hours_before_departure_to`, `penalty_percentage` |
| `transport_on_demand` | `policies` | `waiting_time_policy` | `free_waiting_minutes_airport`, `free_waiting_minutes_hotel`, `overtime_fee_per_hour`, **`flight_delay_policy`** |
| `transport_on_demand` | `policies` | `toll_and_parking_policy` | `tolls_included`, `airport_parking_included` |
| `transport_on_demand` | `policies` | `cancellation_policy` | `status`, `free_cancellation_hours`, **`no_show_penalty`** |
| `transport_route_base` | `policies` | `luggage_and_child_policy` | `free_luggage_weight_kg`, `excess_luggage_fee_per_kg`, `free_infant_height_cm` |
| `transport_route_base` | `policies` | `boarding_rules` | `check_in_closure_minutes`, `id_required` |
| `transport_route_base` | `policies` | `cancellation_policy` | `status`, `cancellation_allowed`, `amendment_allowed`, `hours_before_departure_for_free_change` |
| `vehicle_rental` | `policies` | `rental_requirements` | **`required_documents`**, `deposit_amount`, **`deposit_currency`**, `non_monetary_deposit` |
| `vehicle_rental` | `policies` | `overtime_and_penalty` | `overtime_penalty_per_hour`, `fuel_shortage_penalty` |
| `vehicle_rental` | `policies` | `cancellation_policy` | `status`, `free_cancellation_hours`, **`penalty_type`**, `penalty_value` |

### Field có enum: toàn bộ 21 field

| `business_sector_code` | `policy_group_code.group_policy_code` | `policy_code` (theo `sort_order`) |
|---|---|---|
| `accommodation` | `cancellation_policy.policy` | `standard_flexible`, `non_refundable`, `moderate`, `strict`, `super_strict` |
| `accommodation` | `cancellation_policy.penalty_type` | `percentage`, `fixed_amount`, `first_night` |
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

`attraction` có enum ở `park_regulations.prohibited_items`; `other` không có field enum.

### Nhãn `business_sector`

| `business_sector_code` | `vi` | `en` | `ko` |
|---|---|---|---|
| `accommodation` | Lưu trú | Accomodation | 숙박 |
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

### Nhãn `category_group`

| `business_sector_code` | `category_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accommodation` | `policies` | Vận hành | Policies | 운영 정책 |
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

### Nhãn `policy_group`

| `business_sector_code` | `policy_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accommodation` | `check_in_out` | Thời gian nhận và trả phòng | Check-in & Check-out | 체크인 및 체크아웃 |
| `accommodation` | `cancellation_policy` | Chính sách hủy phòng | Cancellation policy | 취소 정책 |
| `accommodation` | `child_policy` | Chính sách trẻ em | Children Policy | 아동 정책 |
| `accommodation` | `extra_bed_policy` | Phụ thu | Extra Bed Policy | 엑스트라 베드 정책 |
| `accommodation` | `breakfast_policy` | Phục vụ bữa sáng | Breakfast Served | 조식 제공 |
| `accommodation` | `pet_policy` | Cho phép thú cưng | Pets Allowed | 반려동물 동반 가능 |
| `accommodation` | `terms_and_conditions` | Điều khoản và điều kiện | Terms And Conditions | 이용 약관 |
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

### Nhãn `group_policy`

Mỗi file hai field. Với field không có enum, `policy` mang cùng nhãn.

| `business_sector_code` | `group_policy_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accommodation` | `check_in_time` | Thời gian nhận phòng | Check-in | 체크인 |
| `accommodation` | `check_out_time` | Thời gian trả phòng | Check-out | 체크아웃 |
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

### Nhãn `policy` của giá trị enum

Một giá trị của mỗi field có enum.

| `business_sector_code` | `group_policy_code` | `enum` | `vi` | `en` | `ko` |
|---|---|---|---|---|---|
| `accommodation` | `policy` | `Standard Flexible` | Linh hoạt | Standard Flexible | 표준 유연 |
| `accommodation` | `penalty_type` | `PERCENTAGE` | PERCENTAGE | PERCENTAGE | PERCENTAGE |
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

### Ví dụ dòng đầy đủ: `f_n_b` và `accommodation`

`policy_id` minh họa bằng `<id-n>` (UUID ngẫu nhiên do script seed sinh). Cột `business_sector`, `category_group`, `policy_group`, `policy_hash`, `is_active`, `created_at`, `updated_at` không in để bảng gọn.

| `policy_id` | `lang` | `business_sector_code` | `policy_group_code` | `group_policy_code` | `group_policy` | `policy_code` | `policy` | `enum` | `sort_order` |
|---|---|---|---|---|---|---|---|---|---|
| `<id-1>` | `vi` | `f_n_b` | `house_rules` | `smoking_policy` | Hút thuốc | `non_smoking` | Không hút thuốc | `Non-Smoking` | 1 |
| `<id-1>` | `en` | `f_n_b` | `house_rules` | `smoking_policy` | Smoking Policy | `non_smoking` | Non-Smoking | `Non-Smoking` | 1 |
| `<id-1>` | `ko` | `f_n_b` | `house_rules` | `smoking_policy` | 흡연 규정 | `non_smoking` | 금연 | `Non-Smoking` | 1 |
| `<id-2>` | `vi` | `f_n_b` | `house_rules` | `smoking_policy` | Hút thuốc | `designated_areas` | Khu vực riêng | `Designated Areas` | 2 |
| `<id-3>` | `vi` | `f_n_b` | `house_rules` | `smoking_policy` | Hút thuốc | `allowed` | Cho phép | `Allowed` | 3 |
| `<id-4>` | `vi` | `f_n_b` | `house_rules` | `pet_allowed` | Chính sách Thú cưng | `pet_allowed` | Chính sách Thú cưng | NULL | NULL |
| `<id-4>` | `en` | `f_n_b` | `house_rules` | `pet_allowed` | Pet Policy | `pet_allowed` | Pet Policy | NULL | NULL |
| `<id-5>` | `vi` | `accommodation` | `check_in_out` | `check_in_time` | Thời gian nhận phòng | `check_in_time` | Thời gian nhận phòng | NULL | NULL |
| `<id-6>` | `vi` | `accommodation` | `cancellation_policy` | `penalty_type` | NULL | `percentage` | PERCENTAGE | `PERCENTAGE` | 1 |
| `<id-7>` | `vi` | `accommodation` | `cancellation_policy` | `penalty_type` | NULL | `fixed_amount` | FIXED_AMOUNT | `FIXED_AMOUNT` | 2 |
| `<id-8>` | `vi` | `accommodation` | `cancellation_policy` | `penalty_type` | NULL | `first_night` | FIRST_NIGHT | `FIRST_NIGHT` | 3 |

`pet_allowed` và `check_in_time` là field không có enum: `group_policy_code` = `policy_code`, `enum` và `sort_order` NULL. `penalty_type` của `accommodation` thiếu `field_title` nên `group_policy` NULL; enum dạng mảng không có nhãn dịch nên `policy` = giá trị gốc.

## 6. Luồng nạp Fabric

Policy đi cùng pipeline master với amenity (`amenity_design.md` mục 6): `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, Copy Data Activity, watermark suy từ `max(updated_at)` của L1, khoảng chồng lấn 10 phút, idle-skip guard, `p_full_reload` (D-36, D-63, D-88, D-89).

| Tầng | Bảng | Quy tắc |
|---|---|---|
| Portal | `policy` | Nguồn; chỉ đọc qua role `SELECT` |
| Bronze | `lh_vv_bronze.dbo.brz_pm_policy` | Append, thêm `_loaded_at`, `_pipeline_run_id`, `_watermark_from` (D-56, D-74) |
| Silver L1 | `lh_vv_silver.dbo.slv_pm_policy` | Ghi đè toàn bộ từ bronze, 1:1, giữ mọi phiên bản (D-38, D-39) |

Luồng dừng ở `slv_pm_policy` (D-47). Policy không có bảng map và không có bảng từ điển trên Fabric. Hiện chưa node nào đọc `slv_pm_policy`; consumer tương lai là `gld_srv_poi_policy`, thiết kế ở task khác (D-26). Task đó tự chọn phiên bản mới nhất theo (`policy_id`, `lang`) và lọc `is_active`, theo cùng quy tắc của node từ điển amenity (`amenity_design.md` mục 7).

## 7. Lưu ý

- **Nhãn thiếu trong file nguồn:**
  - `attraction.policies` không có `field_title`, nên `category_group` NULL cho mọi dòng của `attraction`.
  - 4 field không có `field_title`, nên `group_policy` NULL: `accommodation.cancellation_policy.description`, `accommodation.cancellation_policy.penalty.item.penalty_type`, `f_n_b.deposit_and_cancellation.no_show_penalty`, `vehicle_rental.rental_requirements.deposit_currency`. Với field không có enum trong số này (`description`), `policy` cũng NULL.
  - Enum dạng mảng không có nhãn dịch: `accommodation.penalty_type` (`PERCENTAGE`…) và `vehicle_rental.deposit_currency` (`VND`, `USD`…). `policy` lấy chính giá trị gốc cho cả 3 ngôn ngữ.
- **Mất nhãn cấp giữa (chấp nhận, D-15).** Bỏ cấp `penalty` ("Phí phạt") và `rules` thì field như `before_days` chỉ còn nhãn "Trước (ngày)". Ngữ cảnh lấy từ `policy_group`.
- **Mất hàm validate cấp nhóm (chấp nhận, D-15).** `accommodation__cancellation_policy_validator`, `accommodation__child_policy_validator`, `accommodation__extra_bed_policy_validator` gắn ở cấp nhóm, không vào bảng. Quy tắc nhập của field cũng không vào bảng.
- **Đơn vị lệch.** `spa_n_wellness.free_cancellation_hours` và `transport_on_demand.free_cancellation_hours`: mã ghi `hours` nhưng nhãn `vi` ghi "(Phút)". Không chốt trong master: nhãn giữ đúng `field_title` (D-24).
- **Cùng mã, khác nghĩa giữa các ngành.** Ví dụ `child_policy.status` là "Miễn phí cho trẻ em" ở `accommodation` nhưng "Cho phép mang theo trẻ em" ở `f_n_b`. Luôn lọc theo `business_sector_code`.
- **Schema không đồng nhất ở `tour_n_activities`:** dùng `items` thay cho `item` (và tên khóa kiểu, mặc định khác các file còn lại). Script seed xử lý `items` như `item` khi bỏ cấp giữa.
- Tên file `accomodation.json` sai chính tả và giữ nguyên; mã ngành luôn viết `accommodation` (D-18). ID là UUID ngẫu nhiên, không phụ thuộc tên file.
- Sau khi seed, portal là chủ dữ liệu; sửa file JSON không còn tác dụng.
