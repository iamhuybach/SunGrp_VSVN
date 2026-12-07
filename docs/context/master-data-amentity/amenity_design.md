# Thiết kế bảng `amenity` và `amenity_i18n`

Nguồn: 11 file JSON schema trong `amentity 2/amentity/`. Đây là **từ điển** tiện ích khai báo trong schema, chưa gắn với POI nào.

## 1. Mô hình

| Bảng | Giữ gì | Grain | PK |
|---|---|---|---|
| `amenity` | Chỉ mã, không phụ thuộc ngôn ngữ | Một giá trị enum | `amenity_id` |
| `amenity_i18n` | Toàn bộ nhãn đa ngôn ngữ | Một `amenity_id` × một `lang` | (`amenity_id`, `lang`) |

Quan hệ: `amenity` 1 → n `amenity_i18n` qua `amenity_id`. Mỗi `amenity_id` có đủ 3 dòng `vi`, `en`, `ko`.

```sql
SELECT a.business_sector, a.amenity_group_code, a.amenity_code, a.enum,
       i.amenity_group, i.amenity
FROM amenity a
JOIN amenity_i18n i ON i.amenity_id = a.amenity_id AND i.lang = 'vi'
WHERE a.business_sector = 'f_n_b';
```

## 2. Phạm vi lấy từ file

Bảng lấy **key thứ 2** của mỗi file. Key `category` (key 1) chỉ cho nhãn ngành. Key policy (key 3) thuộc bảng `policy`.

**Quy tắc cấp key:** bảng chỉ có 3 cấp mã: `business_sector` → `category_group_code` → `amenity_group_code`. Cấp trung gian nằm giữa key 2 và field bị bỏ, chỉ giữ key bên trong:

| File | Key trong file | `amenity_group_code` |
|---|---|---|
| `attraction` | `facilities.classification.main_category` | `main_category` |
| `attraction` | `facilities.classification.specialty_tags` | `specialty_tags` |

**Bỏ khỏi bảng:**

- `attraction.facilities.visitor_logistics` (`recommended_duration_minutes`, `supported_languages`: 7 giá trị) và `attraction.facilities.highlights` (`name`, `description`).
- Field không có enum (số hoặc chuỗi tự do): `event.organizer_profile.contact_support.support_hotline`, `event.organizer_profile.contact_support.community_group_url`, `other.business_sector`, `transport_on_demand.operator_profile.fleet_size`.
- Quy tắc chung: field không có `enum` không vào bảng. Schema sau này thêm field như vậy cũng bỏ qua.

| File (`business_sector`) | Key 2 (`category_group_code`) | Số dòng `amenity` |
|---|---|---|
| `accomodation` | `facilities` | 40 |
| `attraction` | `facilities` | 35 |
| `event` | `organizer_profile` | 14 |
| `f_n_b` | `facilities` | 41 |
| `other` | `ggmap_amentities` | 158 |
| `shopping_n_retail` | `store_profile` | 36 |
| `spa_n_wellness` | `center_profile` | 26 |
| `tour_n_activities` | `logistics` | 18 |
| `transport_on_demand` | `operator_profile` | 10 |
| `transport_route_base` | `fleet_profile` | 21 |
| `vehicle_rental` | `logistics` | 13 |
| **Tổng** | | **412** (`amenity_i18n`: × 3 = **1236**) |

`other.json` không có key bao ngoài. Sau khi bỏ `business_sector`, chỉ còn `ggmap_amentities` là `category_group_code`. Key này không có cấp con nên `amenity_group_code` trùng với `category_group_code`.

## 3. Bảng `amenity`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `amenity_id` | STRING (UUID) | Không | Định danh giá trị | `uuid_format(md5(concat_ws('\|', business_sector, category_group_code, amenity_group_code, amenity_code)))` |
| 2 | `business_sector` | STRING | Không | Ngành | Tên file, bỏ `.json` |
| 3 | `category_group_code` | STRING | Không | Mã nhóm lớn | Tên key 2 |
| 4 | `amenity_group_code` | STRING | Không | Mã field chứa giá trị | Tên key cấp cuối, sau khi bỏ cấp trung gian |
| 5 | `amenity_code` | STRING | Không | Mã giá trị dạng snake_case (mục 5) | snake_case(`enum`) |
| 6 | `enum` | STRING | Không | Giá trị enum gốc, giữ nguyên chữ hoa, khoảng trắng, ký tự đặc biệt. Đây là giá trị payload lưu | Tên key trong `<field>.enum` |
| 7–11 | `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` | | | Cột kỹ thuật theo chuẩn repo | |

Khóa nghiệp vụ duy nhất: (`business_sector`, `category_group_code`, `amenity_group_code`, `amenity_code`). Đã kiểm tra trên 416 dòng: không trùng.

## 4. Bảng `amenity_i18n`

| # | Cột | Kiểu | NULL | Mô tả | Lấy từ key trong file |
|---|---|---|---|---|---|
| 1 | `amenity_id` | STRING (UUID) | Không | FK tới `amenity` | |
| 2 | `lang` | STRING | Không | Ngôn ngữ | Key `vi` / `en` / `ko` |
| 3 | `business_category` | STRING | Không | Tên ngành | `category.<lang>` |
| 4 | `category_group` | STRING | Không | Tên nhóm lớn | `<key 2>.field_title.<lang>` |
| 5 | `amenity_group` | STRING | Không | Tên field | `<field>.field_title.<lang>` |
| 6 | `amenity` | STRING | Không | Tên hiển thị của giá trị | `<field>.enum.<enum>.<lang>` |
| 7–11 | `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` | | | Cột kỹ thuật | |

`business_category`, `category_group` và `amenity_group` lặp lại trên mọi giá trị cùng ngành / cùng nhóm / cùng field. Giữ như vậy để một lần join là đủ nhãn.

## 5. Quy tắc `amenity_code`

1. Thay `&` bằng ` n ` (theo cách đặt tên có sẵn: `f_n_b`, `spa_n_wellness`, `music_n_entertainment`).
2. Mọi chuỗi ký tự không phải chữ hoặc số thay bằng một `_`.
3. Bỏ `_` ở đầu và cuối, chuyển chữ thường.

Không có hai giá trị nào trong cùng field ra cùng mã. Giá trị đã là snake_case (`event.core_competency`, `other.ggmap_amentities`) giữ nguyên.

| `enum` | `amenity_code` |
|---|---|
| `Swimming Pool` | `swimming_pool` |
| `24/7 Security` | `24_7_security` |
| `Bakery & Dessert` | `bakery_n_dessert` |
| `Bar & Pub/ Nightlife` | `bar_n_pub_nightlife` |
| `Private Dining Room (VIP)` | `private_dining_room_vip` |
| `Outdoor/Al Fresco Seating` | `outdoor_al_fresco_seating` |
| `Campground/ Glamping` | `campground_glamping` |
| `Zoo-Aquarium` | `zoo_aquarium` |
| `music_n_entertainment` | `music_n_entertainment` |
| `car_rental` | `car_rental` |

## 6. Sample bảng `amenity` theo từng cột

### `amenity_id`

Mỗi file một ví dụ.

| File | `amenity_id` | Của giá trị |
|---|---|---|
| `accomodation` | `fa3deddb-658e-c89a-33ed-a8460477941b` | `main_category` = `Hotel` |
| `attraction` | `142c9d7b-2f53-769e-443a-32dcfe4e3c77` | `main_category` = `Theme Park` |
| `event` | `187b3296-2f7a-3f61-2025-0dd325ed4172` | `core_competency` = `music_n_entertainment` |
| `f_n_b` | `68f96665-400a-a051-720b-33a79cc1f23f` | `main_cuisine` = `Vietnamese` |
| `other` | `146a9745-827b-b6e3-8d4b-852a330f98db` | `ggmap_amentities` = `car_dealer` |
| `shopping_n_retail` | `5c9df532-91b9-bfb3-e2b5-86de15206ec2` | `main_category` = `Local Specialty` |
| `spa_n_wellness` | `84d03e1d-0dc8-4cba-abea-b99c5e07640f` | `business_category` = `Day Spa` |
| `tour_n_activities` | `a8f2669a-b286-db63-4469-b3f45f92f5d3` | `guide_languages` = `Vietnamese` |
| `transport_on_demand` | `6f588579-d741-b320-36f5-f826e46eb1f7` | `business_model` = `Traditional Taxi` |
| `transport_route_base` | `b5e31827-b9cc-965c-d0f6-8899b8f5cf01` | `vehicle_types` = `Sleeper Bus` |
| `vehicle_rental` | `8e341e8a-0ce9-12fe-bf81-33d147ac5561` | `business_type` = `Motorbike Rental` |

### `business_sector`, `category_group_code`, `amenity_group_code`

Liệt kê đủ các field của mỗi file.

| `business_sector` | `category_group_code` | `amenity_group_code` | Số giá trị |
|---|---|---|---|
| `accomodation` | `facilities` | `main_category` | 6 |
| `accomodation` | `facilities` | `general_amenities` | 17 |
| `accomodation` | `facilities` | `safety_and_hygiene` | 12 |
| `accomodation` | `facilities` | `accessibility` | 5 |
| `attraction` | `facilities` | `main_category` | 13 |
| `attraction` | `facilities` | `specialty_tags` | 12 |
| `attraction` | `facilities` | `facilities_and_services` | 10 |
| `event` | `organizer_profile` | `core_competency` | 5 |
| `event` | `organizer_profile` | `specialty_topics` | 9 |
| `f_n_b` | `facilities` | `main_cuisine` | 16 |
| `f_n_b` | `facilities` | `specialty_tags` | 14 |
| `f_n_b` | `facilities` | `space_and_services` | 11 |
| `other` | `ggmap_amentities` | `ggmap_amentities` | 158 |
| `shopping_n_retail` | `store_profile` | `main_category` | 13 |
| `shopping_n_retail` | `store_profile` | `specialty_tags` | 11 |
| `shopping_n_retail` | `store_profile` | `facilities_and_services` | 12 |
| `spa_n_wellness` | `center_profile` | `business_category` | 10 |
| `spa_n_wellness` | `center_profile` | `facilities_and_ambience` | 10 |
| `spa_n_wellness` | `center_profile` | `hygiene_standards` | 6 |
| `tour_n_activities` | `logistics` | `guide_languages` | 8 |
| `tour_n_activities` | `logistics` | `pickup_logistics` | 4 |
| `tour_n_activities` | `logistics` | `fleet_amenities` | 6 |
| `transport_on_demand` | `operator_profile` | `business_model` | 4 |
| `transport_on_demand` | `operator_profile` | `driver_and_safety_standards` | 6 |
| `transport_route_base` | `fleet_profile` | `vehicle_types` | 6 |
| `transport_route_base` | `fleet_profile` | `on_board_amenities` | 9 |
| `transport_route_base` | `fleet_profile` | `safety_standards` | 6 |
| `vehicle_rental` | `logistics` | `business_type` | 5 |
| `vehicle_rental` | `logistics` | `delivery_logistics` | 3 |
| `vehicle_rental` | `logistics` | `safety_and_support` | 5 |

### `amenity_code` và `enum`

Hai giá trị đầu của mỗi file.

| File | `amenity_group_code` | `amenity_code` | `enum` |
|---|---|---|---|
| `accomodation` | `main_category` | `hotel` | `Hotel` |
| `accomodation` | `main_category` | `resort` | `Resort` |
| `attraction` | `main_category` | `theme_park` | `Theme Park` |
| `attraction` | `main_category` | `water_park` | `Water Park` |
| `event` | `core_competency` | `music_n_entertainment` | `music_n_entertainment` |
| `event` | `core_competency` | `sports` | `sports` |
| `f_n_b` | `main_cuisine` | `vietnamese` | `Vietnamese` |
| `f_n_b` | `main_cuisine` | `chinese` | `Chinese` |
| `other` | `ggmap_amentities` | `car_dealer` | `car_dealer` |
| `other` | `ggmap_amentities` | `car_rental` | `car_rental` |
| `shopping_n_retail` | `main_category` | `local_specialty` | `Local Specialty` |
| `shopping_n_retail` | `main_category` | `souvenirs_n_handicrafts` | `Souvenirs & Handicrafts` |
| `spa_n_wellness` | `business_category` | `day_spa` | `Day Spa` |
| `spa_n_wellness` | `business_category` | `therapeutic_massage` | `Therapeutic Massage` |
| `tour_n_activities` | `guide_languages` | `vietnamese` | `Vietnamese` |
| `tour_n_activities` | `guide_languages` | `english` | `English` |
| `transport_on_demand` | `business_model` | `traditional_taxi` | `Traditional Taxi` |
| `transport_on_demand` | `business_model` | `chauffeur_n_charter_company` | `Chauffeur & Charter Company` |
| `transport_route_base` | `vehicle_types` | `sleeper_bus` | `Sleeper Bus` |
| `transport_route_base` | `vehicle_types` | `limousine_van` | `Limousine Van` |
| `vehicle_rental` | `business_type` | `motorbike_rental` | `Motorbike Rental` |
| `vehicle_rental` | `business_type` | `self_drive_car_rental` | `Self-drive Car Rental` |

## 7. Sample bảng `amenity_i18n` theo từng cột

### `lang`

Mọi `amenity_id` có đủ 3 dòng `vi`, `en`, `ko`. Không có nhãn nào thiếu ngôn ngữ.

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
| `accomodation` | `facilities` | Tiện ích Cơ sở | Facilities | 부대시설 |
| `attraction` | `facilities` | Thông tin & Trải nghiệm | Information & Experience | 정보 및 체험 |
| `event` | `organizer_profile` | Năng lực & Hồ sơ | Capabilities & Profile | 역량 및 프로필 |
| `f_n_b` | `facilities` | Phân loại & Tiện ích | Classification & Amenities | 분류 및 편의 시설 |
| `other` | `ggmap_amentities` | Tiện ích | Amenities | 편의 시설 |
| `shopping_n_retail` | `store_profile` | Hồ sơ Cửa hàng | Store Profile | 매장 프로필 |
| `spa_n_wellness` | `center_profile` | Tiện nghi & Vệ sinh | Amenities & Hygiene | 편의 시설 및 위생 |
| `tour_n_activities` | `logistics` | Năng lực Vận hành | Operational Capacity | 운영 역량 |
| `transport_on_demand` | `operator_profile` | Năng lực Đối tác & Tiêu chuẩn An toàn | Partner Capacity & Safety Standards | 파트너 역량 및 안전 기준 |
| `transport_route_base` | `fleet_profile` | Năng lực Đội xe & Tiêu chuẩn An toàn | Fleet Capacity & Safety Standards | 차량 역량 및 안전 기준 |
| `vehicle_rental` | `logistics` | Năng lực Vận hành & Phương thức Giao nhận | Partner Capacity & Safety Standards | 운영 역량 및 차량 인도 방식 |

### `amenity_group`

Mỗi file một field.

| `business_sector` | `amenity_group_code` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accomodation` | `accessibility` | Hỗ trợ người khuyết tật | Accessibility Support | 접근성 지원 |
| `attraction` | `facilities_and_services` | Tiện ích & Dịch vụ khách hàng | Facilities & Services | 편의 및 고객 서비스 |
| `event` | `specialty_topics` | Chủ đề chuyên môn | Specialty | 전문 분야 |
| `f_n_b` | `space_and_services` | Tiện ích không gian | Space & Services | 공간 및 서비스 |
| `other` | `ggmap_amentities` | Tiện ích | Amenities | 편의 시설 |
| `shopping_n_retail` | `facilities_and_services` | Dịch vụ & Tiện ích tại điểm | Facilities & Services | 시설 및 서비스 |
| `spa_n_wellness` | `hygiene_standards` | Tiêu chuẩn vệ sinh | Hygiene Standards | 위생 기준 |
| `tour_n_activities` | `fleet_amenities` | Tiện nghi | Fleet Amenities | 차량 편의 시설 |
| `transport_on_demand` | `driver_and_safety_standards` | Tiêu chuẩn An toàn | Safety Standards | 안전 기준 |
| `transport_route_base` | `safety_standards` | Tiêu chuẩn An toàn | Safety Standards | 안전 기준 |
| `vehicle_rental` | `safety_and_support` | Cam kết An toàn & Hỗ trợ | Safety & Support | 안전 및 지원 |

### `amenity`

Một giá trị của mỗi file.

| `business_sector` | `enum` | `vi` | `en` | `ko` |
|---|---|---|---|---|
| `accomodation` | `Hotel` | Khách sạn | Hotel | 호텔 |
| `attraction` | `Theme Park` | Công viên giải trí | Theme Park | 테마파크 |
| `event` | `music_n_entertainment` | Âm nhạc & Giải trí | Music & Entertainment | 음악 및 엔터테인먼트 |
| `f_n_b` | `Vietnamese` | Việt Nam | Vietnamese | 베트남 음식 |
| `other` | `car_dealer` | Đại lý ô tô | Car Dealer | 자동차 대리점 |
| `shopping_n_retail` | `Local Specialty` | Đặc sản địa phương | Local Specialty | 지역 특산물 |
| `spa_n_wellness` | `Day Spa` | Spa thư giãn (Day Spa) | Day Spa | 데이 스파(휴식) |
| `tour_n_activities` | `Vietnamese` | Tiếng Việt | Vietnamese | 베트남어 |
| `transport_on_demand` | `Traditional Taxi` | Taxi Truyền thống | Traditional Taxi | 전통 택시 |
| `transport_route_base` | `Sleeper Bus` | Xe khách giường nằm | Sleeper Bus | 슬리핑 버스 (침대 버스) |
| `vehicle_rental` | `Motorbike Rental` | Cho thuê xe máy | Motorbike Rental | 오토바이 대여 |

## 8. Ví dụ dòng đầy đủ

### `amenity`: một dòng mỗi file

| `amenity_id` | `business_sector` | `category_group_code` | `amenity_group_code` | `amenity_code` | `enum` |
|---|---|---|---|---|---|
| `fa3deddb…` | `accomodation` | `facilities` | `main_category` | `hotel` | `Hotel` |
| `142c9d7b…` | `attraction` | `facilities` | `main_category` | `theme_park` | `Theme Park` |
| `187b3296…` | `event` | `organizer_profile` | `core_competency` | `music_n_entertainment` | `music_n_entertainment` |
| `68f96665…` | `f_n_b` | `facilities` | `main_cuisine` | `vietnamese` | `Vietnamese` |
| `146a9745…` | `other` | `ggmap_amentities` | `ggmap_amentities` | `car_dealer` | `car_dealer` |
| `5c9df532…` | `shopping_n_retail` | `store_profile` | `main_category` | `local_specialty` | `Local Specialty` |
| `84d03e1d…` | `spa_n_wellness` | `center_profile` | `business_category` | `day_spa` | `Day Spa` |
| `a8f2669a…` | `tour_n_activities` | `logistics` | `guide_languages` | `vietnamese` | `Vietnamese` |
| `6f588579…` | `transport_on_demand` | `operator_profile` | `business_model` | `traditional_taxi` | `Traditional Taxi` |
| `b5e31827…` | `transport_route_base` | `fleet_profile` | `vehicle_types` | `sleeper_bus` | `Sleeper Bus` |
| `8e341e8a…` | `vehicle_rental` | `logistics` | `business_type` | `motorbike_rental` | `Motorbike Rental` |

### `amenity_i18n`: hai giá trị ở 3 ngôn ngữ

| `amenity_id` | `lang` | `business_category` | `category_group` | `amenity_group` | `amenity` |
|---|---|---|---|---|---|
| `68f96665…` | `vi` | Ẩm thực | Phân loại & Tiện ích | Loại hình chính | Việt Nam |
| `68f96665…` | `en` | F&B | Classification & Amenities | Main Cuisine | Vietnamese |
| `68f96665…` | `ko` | 식음료 | 분류 및 편의 시설 | 주요 요리 | 베트남 음식 |
| `4a6c31fe…` | `vi` | Lưu trú | Tiện ích Cơ sở | Tiện nghi chung | Hồ bơi |
| `4a6c31fe…` | `en` | Accomodation | Facilities | General Amenities | Swimming Pool |
| `4a6c31fe…` | `ko` | 숙박 | 부대시설 | 일반 편의 시설 | 수영장 |
| `142c9d7b…` | `vi` | Điểm tham quan | Thông tin & Trải nghiệm | Loại hình chính | Công viên giải trí |
| `142c9d7b…` | `en` | Attraction | Information & Experience | Main Category | Theme Park |
| `142c9d7b…` | `ko` | 관광지 | 정보 및 체험 | 주요 카테고리 | 테마파크 |

## 9. Lưu ý

- `amenity_id` không còn chứa cấp trung gian. Nếu sau này `classification` có thêm field trùng tên với một field ngay dưới `facilities`, khóa sẽ trùng. Hiện tại không có trường hợp này.
- `accomodation` sai chính tả (đúng: `accommodation`). Tên file đi vào `amenity_id`, nên nếu định sửa thì sửa trước lần nạp đầu; sửa sau sẽ đổi toàn bộ ID của ngành này.
- Tên key `ggmap_amentities` trong `other.json` cũng sai chính tả (đúng: `amenities`) và đi vào `category_group_code`.
- `vehicle_rental.logistics` có `field_title.en` = "Partner Capacity & Safety Standards", không khớp nhãn `vi` "Năng lực Vận hành & Phương thức Giao nhận".
- `amenity_id` không phụ thuộc thứ tự trong file. Chỉ đổi chữ hoa/thường của `enum` thì `amenity_code` và ID giữ nguyên; đổi chữ hoặc thêm bớt từ thì cả hai đổi.
