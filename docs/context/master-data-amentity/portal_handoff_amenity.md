# Handoff Portal: master data amenity

2026-12-09 · bachnh

## Bối cảnh và phạm vi

Team Portal xây chức năng quản lý hai bảng master data `amenity` và `amenity_map_source` trên Web Portal. Bảng và dữ liệu khởi tạo đã có sẵn trên PostgreSQL portal, schema `poi_mgmt`. Mọi thay đổi người dùng Portal lưu vào hai bảng này sẽ tự đi tới Fabric và API POI, không cần team Data sửa tay.

| Việc | Team Data | Team Portal |
| --- | --- | --- |
| Thiết kế cột, khóa, ràng buộc (DDL) | Sở hữu. Mọi thay đổi schema phải qua team Data | Đề xuất khi cần |
| Dữ liệu khởi tạo (1,008 dòng `amenity`, 812 dòng `amenity_map_source`) | Đã nạp một lần | Không nạp lại |
| Thêm, sửa, ngừng dùng dòng sau khởi tạo | Không ghi | Sở hữu: màn hình FE và API BE |
| Đọc dữ liệu sang Fabric (30 phút một lần) | Sở hữu pipeline | Tuân thủ hợp đồng ghi dữ liệu bên dưới |

Bảng `policy` cùng schema nhưng nằm ngoài tài liệu này.

## Mô hình dữ liệu

Hai bảng: `amenity` giữ danh mục giá trị có nhãn 3 ngôn ngữ, `amenity_map_source` nối giá trị thô từ nguồn vào danh mục đó. Một giá trị được phân cấp ngành → nhóm lớn → nhóm giá trị → giá trị.

![Mô hình hai bảng · 4 cấp mã, 1 lớp map](portal_handoff_amenity_model.png)

Place type (loại hình POI, mỗi POI một giá trị) và amenity (tiện ích, mỗi POI nhiều giá trị) nằm chung bảng `amenity`; nhóm giá trị quyết định loại. Hai bảng không có khóa ngoại; liên kết là cặp (`enum_group_code`, `enum_code`).

## Bảng `poi_mgmt.amenity`

Mỗi dòng là một giá trị ở một ngôn ngữ. Một giá trị luôn có đúng 3 dòng `vi`, `en`, `ko`, dùng chung một `amenity_id`. Place type và amenity nằm chung bảng này.

| Cột | Kiểu | Bắt buộc | Ý nghĩa | Ai ghi |
| --- | --- | --- | --- | --- |
| `amenity_id` | `text` (UUID) | Có | Định danh giá trị, chung cho 3 dòng ngôn ngữ. Khóa chính cùng `lang` | BE sinh một UUID cho cả 3 dòng |
| `lang` | `text` | Có | `vi`, `en` hoặc `ko`. Khóa chính cùng `amenity_id` | BE |
| `business_sector_code` | `text` | Có | Mã ngành, ví dụ `accommodation`, `f_n_b` | Người dùng chọn |
| `business_sector` | `text` | Có | Nhãn ngành theo `lang` | Lấy theo ngành đã chọn |
| `category_group_code` | `text` | Có | Mã nhóm lớn, ví dụ `facilities` | Người dùng chọn |
| `category_group` | `text` | Có | Nhãn nhóm lớn theo `lang` | Lấy theo nhóm đã chọn |
| `enum_group_code` | `text` | Có | Mã nhóm giá trị, ví dụ `main_cuisine`, `general_amenities` | Người dùng chọn |
| `amenity_group` | `text` | Có | Nhãn nhóm giá trị theo `lang` | Lấy theo nhóm đã chọn |
| `enum_code` | `text` | Có | Mã giá trị, theo quy tắc mục Quy tắc mã | BE sinh từ tên `en`, người dùng xác nhận |
| `enum_label` | `text` | Có | Nhãn hiển thị của giá trị theo `lang` | Người dùng nhập |
| `amenity_hash` | `text` | Có | Băm khóa nghiệp vụ, duy nhất toàn bảng | BE tính (mục Quy tắc mã) |
| `is_active` | `boolean` | Có, mặc định `true` | `false` = ngừng dùng | Người dùng bật/tắt |
| `created_at` | `timestamptz` | Có, mặc định `now()` | Thời điểm tạo, UTC | Database. BE không ghi |
| `updated_at` | `timestamptz` | Có, mặc định `now()` | Thời điểm sửa gần nhất, UTC | Database: mặc định khi INSERT, trigger gán `now()` khi UPDATE. BE không ghi |

Ràng buộc trong database:

- Khóa chính (`amenity_id`, `lang`).
- `amenity_hash` duy nhất. Hệ quả: (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`) không được trùng.
- CHECK `amenity_hash_formula_ck`: `amenity_hash` phải đúng công thức, sai thì database từ chối.
- Index trên `updated_at`.

Ví dụ một giá trị:

| `lang` | `business_sector_code` | `business_sector` | `category_group` | `enum_group_code` | `amenity_group` | `enum_code` | `enum_label` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `vi` | `accommodation` | Lưu trú | Tiện ích Cơ sở | `general_amenities` | Tiện nghi chung | `accommodation-swimming_pool` | Hồ bơi |
| `en` | `accommodation` | Accomodation | Facilities | `general_amenities` | General Amenities | `accommodation-swimming_pool` | Swimming Pool |
| `ko` | `accommodation` | 숙박 | 부대시설 | `general_amenities` | 일반 편의 시설 | `accommodation-swimming_pool` | 수영장 |

Cùng `amenity_id`, cùng `category_group_code = facilities` cho cả 3 dòng.

## Bảng `poi_mgmt.amenity_map_source`

Mỗi dòng nối một giá trị thô của nguồn dữ liệu (partner hoặc Google) với một giá trị trong `amenity`. Không có dòng map thì giá trị thô đó bị bỏ qua khi Fabric xử lý POI.

| Cột | Kiểu | Bắt buộc | Ý nghĩa | Ai ghi |
| --- | --- | --- | --- | --- |
| `enum_map_id` | `text` (UUID) | Có, mặc định UUID ngẫu nhiên | Khóa chính | Database (BE không cần ghi) |
| `source` | `text` | Có | `partner` hoặc `google` | Người dùng chọn |
| `map_type` | `text` | Có | `enum`, `gg_type` hoặc `gg_bool` (bảng dưới) | Người dùng chọn |
| `enum_map_value` | `text` | Có | Giá trị thô, lưu nguyên văn, phân biệt hoa thường | Người dùng nhập |
| `enum_group_code` | `text` | Có | Nhóm của giá trị đích trong `amenity` | Chọn từ `amenity` |
| `enum_code` | `text` | Có | Mã giá trị đích trong `amenity` | Chọn từ `amenity` |
| `is_active` | `boolean` | Có, mặc định `true` | `false` = ngừng dùng dòng map | Người dùng bật/tắt |
| `created_at` | `timestamptz` | Có, mặc định `now()` | UTC | Database. BE không ghi |
| `updated_at` | `timestamptz` | Có, mặc định `now()` | UTC | Database: mặc định khi INSERT, trigger gán `now()` khi UPDATE. BE không ghi |

Ràng buộc trong database:

- Khóa chính `enum_map_id`.
- Duy nhất (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`).
- CHECK `amenity_map_source_type_ck`: chỉ cho phép `partner` + `enum`, `google` + `gg_type`, `google` + `gg_bool`.
- Không có khóa ngoại tới `amenity` (vì `amenity` có 3 dòng mỗi giá trị). BE phải tự kiểm tra cặp (`enum_group_code`, `enum_code`) có trong `amenity`.

| `source` | `map_type` | `enum_map_value` chứa gì | Khớp khi | Ví dụ → `enum_code` |
| --- | --- | --- | --- | --- |
| `partner` | `enum` | Giá trị enum partner gửi, nguyên văn | Payload partner bằng đúng giá trị này | `Hotel` → `accommodation-hotel` |
| `google` | `gg_type` | Một Google place type | Type của POI bằng giá trị này | `vietnamese_restaurant` → `f_n_b-vietnamese` |
| `google` | `gg_bool` | Tên một cờ Google (key lá, bỏ đường dẫn) | Cờ đó của POI là `true` | `freeParkingLot` → `accommodation-parking` |

Nhiều giá trị thô được trỏ vào cùng một giá trị. Ví dụ `freeParkingLot` và `paidParkingLot` cùng trỏ `accommodation-parking`. Một giá trị thô cũng được map vào nhiều ngành: `freeParkingLot` có dòng tới `accommodation-parking` và dòng tới `attraction-parking`; Fabric chọn dòng theo ngành của POI.

## Quy tắc mã và hash

`enum_code` = `business_sector_code` + `-` + snake(tên giá trị tiếng Anh). Cách tính snake:

1. Thay `&` bằng ` n `.
2. Thay mọi chuỗi ký tự không phải chữ hoặc số bằng một `_`.
3. Bỏ `_` ở đầu và cuối, chuyển chữ thường.

| Tên giá trị | Ngành | `enum_code` |
| --- | --- | --- |
| Swimming Pool | `accommodation` | `accommodation-swimming_pool` |
| 24/7 Security | `accommodation` | `accommodation-24_7_security` |
| Bakery & Dessert | `f_n_b` | `f_n_b-bakery_n_dessert` |
| Private Dining Room (VIP) | `spa_n_wellness` | `spa_n_wellness-private_dining_room_vip` |

`enum_code` không duy nhất một mình. `f_n_b-buffet` có ở cả `specialty_tags` (amenity) và `main_cuisine` (place type). Vì vậy mọi chỗ tham chiếu một giá trị phải dùng cặp (`enum_group_code`, `enum_code`).

`amenity_hash` là MD5 của chuỗi UTF-8 nối bằng `|`, viết dạng UUID chữ thường 8-4-4-4-12:

```sql
md5(business_sector_code || '|' || category_group_code || '|' || enum_group_code || '|' || enum_code || '|' || lang)::uuid::text
```

Ví dụ: chuỗi `accommodation|facilities|general_amenities|accommodation-swimming_pool|vi` cho hash `2ebc90f2-1eb5-588e-0548-23399aab87aa`. Giá trị này khớp với dữ liệu đã nạp, BE dùng làm test.

Có hai cách tính đúng: gọi biểu thức trên ngay trong câu INSERT/UPDATE, hoặc tính MD5 trong BE rồi chèn dấu `-` theo dạng UUID. Hash chỉ phụ thuộc các cột mã và `lang`, không phụ thuộc nhãn. Sửa nhãn thì hash không đổi.

## Hợp đồng ghi dữ liệu

Fabric đọc hai bảng 30 phút một lần, chỉ lấy các dòng có `updated_at` mới. Vi phạm một quy tắc dưới đây làm dữ liệu không tới được Fabric và API, mà không có lỗi nào báo ra.

1. **Không cần ghi `updated_at`.** Database tự gán: mặc định `now()` khi INSERT, trigger `BEFORE UPDATE` gán `now()` ở mọi UPDATE (file `sql/portal/patch_pm_updated_at_trigger.pg.sql`). Giá trị BE gửi vào cột này bị ghi đè. Không tắt trigger và không sửa dữ liệu bằng đường đi vòng trigger; dòng đổi mà `updated_at` không đổi sẽ không tới Fabric.
2. **Không DELETE.** Ngừng dùng bằng `is_active = false`. Dòng bị xóa cứng sẽ làm pipeline Fabric dừng với lỗi kiểm tra đầy đủ.
3. **Không sửa các cột mã** (`business_sector_code`, `category_group_code`, `enum_group_code`, `enum_code`, `lang`, `amenity_id`) trên dòng đã có. Đổi mã = ngừng dùng giá trị cũ và tạo giá trị mới cùng dòng map mới. Chỉ sửa nhãn và `is_active`.
4. **Giá trị mới = 3 dòng `amenity` (`vi`, `en`, `ko`) cùng một `amenity_id` + các dòng map, trong một transaction.** Thiếu một ngôn ngữ thì dòng map không khớp ở ngôn ngữ đó.
5. **Tính `amenity_hash` đúng công thức.** Database từ chối nếu sai.
6. **Không ghi `created_at`** và không cần ghi `enum_map_id`.
7. **Mỗi dòng map phải trỏ tới một cặp (`enum_group_code`, `enum_code`) đang có trong `amenity`.** Dòng map trỏ sai bị Fabric bỏ qua và chỉ đếm vào log.
8. **Ghi thời gian theo UTC** (`timestamptz`, dùng `now()` của database).

Thời gian từ lúc lưu trên Portal tới lúc API POI thấy thay đổi: tối đa khoảng 2 giờ (30 phút nạp + 15 phút xử lý silver + 60 phút gold, cộng bước chuyển sang API). UI không nên hứa hiển thị ngay.

## Chức năng cần xây

Portal cần 6 thao tác. Mỗi thao tác ghi đúng các dòng nêu ở cột cuối, trong một transaction.

| Thao tác | Người dùng làm | BE ghi |
| --- | --- | --- |
| Xem danh sách giá trị | Lọc theo ngành, nhóm, loại (place type / amenity), trạng thái; hiển thị nhãn theo ngôn ngữ đang chọn | Không ghi |
| Thêm giá trị | Chọn ngành → nhóm lớn → nhóm giá trị; nhập nhãn `vi`, `en`, `ko`; xác nhận `enum_code` gợi ý | INSERT 3 dòng `amenity` (một `amenity_id`, hash từng dòng) + dòng map nếu người dùng nhập kèm |
| Sửa nhãn giá trị | Sửa `enum_label` một hoặc nhiều ngôn ngữ | UPDATE dòng của ngôn ngữ đó |
| Sửa nhãn ngành / nhóm | Sửa `business_sector`, `category_group` hoặc `amenity_group` | UPDATE mọi dòng cùng mã đó ở ngôn ngữ đó |
| Ngừng dùng / dùng lại giá trị | Bật/tắt | UPDATE `is_active` trên cả 3 dòng ngôn ngữ |
| Quản lý map của một giá trị | Xem, thêm (chọn `source` + `map_type`, nhập giá trị thô), ngừng dùng dòng map | INSERT hoặc UPDATE `amenity_map_source` |

Kiểm tra BE trước khi lưu:

- Đủ 3 nhãn `vi`, `en`, `ko`, không rỗng.
- `enum_code` bắt đầu bằng `business_sector_code` + `-`, chỉ gồm chữ thường, số, `_`.
- Không trùng (ngành, nhóm lớn, nhóm giá trị, `enum_code`); báo lỗi rõ thay vì để database trả lỗi unique.
- Dòng map: cặp `source`/`map_type` hợp lệ; cặp (`enum_group_code`, `enum_code`) có trong `amenity`; không trùng bộ 5 cột.
- Cảnh báo (không chặn): một Google type hoặc một giá trị partner trỏ tới hơn một place type trong cùng ngành. Fabric sẽ cách ly các dòng này và POI liên quan mất place type.

Nhóm giá trị nào là place type do Fabric quy định: `main_category`, `core_competency`, `main_cuisine`, `business_category`, `business_model`, `vehicle_types`, `business_type`. Các nhóm còn lại là amenity. UI dùng danh sách này để hiển thị loại. Thêm giá trị vào nhóm có sẵn thì không cần team Data; tạo một nhóm place type mới thì phải báo team Data sửa Fabric trước.

Dòng map `partner` phải ghi đúng chữ partner gửi lên (phân biệt hoa thường, giữ dấu cách). Dòng map `google` dùng đúng tên Google type hoặc tên cờ, ví dụ `steak_house`, `freeStreetParking`.

## Dữ liệu khởi tạo và tài liệu tham chiếu

Dữ liệu khởi tạo đã nạp trên portal DEV: 336 giá trị (142 place type, 194 amenity) × 3 ngôn ngữ = 1,008 dòng `amenity`, và 812 dòng `amenity_map_source`. Mọi dòng đang `is_active = true`.

| `source` / `map_type` | Dòng |
| --- | ---: |
| `partner` / `enum` | 254 |
| `google` / `gg_type` | 516 |
| `google` / `gg_bool` | 42 |

File trong repository VSVN (team Data gửi kèm khi cần):

| File | Nội dung |
| --- | --- |
| `sql/portal/init/portal_master_ddl.pg.sql` | DDL ba bảng `amenity`, `amenity_map_source`, `policy` |
| `sql/portal/patch_pm_updated_at_trigger.pg.sql` | Trigger `BEFORE UPDATE` gán `updated_at = now()` cho ba bảng. Môi trường mới chạy sau DDL, trước seed |
| `sql/portal/init/portal_master_seed.pg.sql` | Dữ liệu khởi tạo, chạy một lần khi lên môi trường mới |
| `docs/context/master-data-amentity/portal_master_amenity.xlsx` | Toàn bộ dữ liệu hai bảng dạng Excel, bỏ cột hệ thống |
| `docs/context/master-data-amentity/amenity_design.md` | Thiết kế đầy đủ phía Data |

Câu hỏi mở:

- Team Data có thể chuyển `amenity_hash` sang cột tự tính. Khi đó BE bỏ bước tính hash; hiện tại BE phải tự tính. (`updated_at` đã chốt: database gán bằng trigger, D-102.)
- Role database mà Portal BE dùng để ghi hai bảng chưa chốt (Fabric dùng role chỉ đọc riêng).
- Ghi ai sửa (audit) không có trong schema; nếu Portal cần thì đề xuất để team Data thêm cột.
