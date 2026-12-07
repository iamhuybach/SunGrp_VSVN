# Câu hỏi phase analysis — chi tiết, ví dụ, khuyến nghị

Nguồn: `problem-analysis.md` §Câu hỏi (số câu giữ nguyên). Mỗi câu: **Bối cảnh**, **Nháp đang giữ**, **Ví dụ**, **Khuyến nghị**. Khuyến nghị là ý kiến của Main, chưa phải quyết định; chỉ câu bạn chốt mới vào `decision.md`.

Ba dữ kiện Main đọc thêm từ repo và JSON đầu vào (không phải dữ liệu runtime):

- F1. 158 giá trị `other.ggmap_amentities` là mã loại địa điểm Google Places (`car_dealer`, `car_rental`, `museum`, `school`, `atm`, `administrative_area_level_1`…). 95/158 trùng với `place_type` của 328 dòng `google` trong seed `ref_dictionary_place_type` (`NB_SETUP_INITIAL_DDL` cell `init_seed_place_type`).
- F2. Seed hiện hành: `place_type` partner là mã tiếng Anh (`'Hotel'`, `'Campground/Glamping'`), trong khi JSON ghi `enum` là `Campground/ Glamping` (có dấu cách). `amenity_raw` partner là nhãn tiếng Việt (`'Hồ bơi'`). Đây là giả định của seed, chưa phải sự thật về dữ liệu đang chạy.
- F3. Số dòng theo từng field trong `amenity_design.md` §6 cộng lại bằng 412, khớp bảng §2.

Gợi ý đọc: các câu 7, 8, 18 và 29 là bốn quyết định "xương sống". Chốt bốn câu này thì phần lớn các câu còn lại tự rõ.

---

## Điểm 1 — Ranh giới portal / Fabric / thay từ điển

### 1. Sáu bảng nháp có phải là bảng PostgreSQL của portal?
- **Bối cảnh:** `request.md` nói master tạo ở portal. Nhưng nháp mô tả cột kỹ thuật "theo chuẩn repo" (`row_hash`, `ingestion_ts`), là quy ước của Fabric.
- **Nháp:** không nói.
- **Ví dụ:** khi nhân viên vận hành thêm amenity "Rooftop Bar" trên portal, portal sinh dòng `amenity` và ba dòng `amenity_i18n`. `ingestion_ts` (thời điểm nạp vào Fabric) vô nghĩa ở portal.
- **Khuyến nghị:** sáu bảng là bảng portal. Cột nghiệp vụ và `created_at`, `updated_at`, `deleted_at` thuộc portal. `row_hash` và `ingestion_ts` chỉ được thêm khi dữ liệu vào Fabric. Bốn bảng policy tùy câu 20.

### 2. Database PostgreSQL chứa master có phải database partner đang được CDC thành `slv_pn_*`?
- **Bối cảnh:** tiền tố `slv_pn_` dành cho bảng partner extract bằng CDC và giữ đúng tên bảng nguồn. Master nạp bằng Copy Data Activity, không qua CDC.
- **Ví dụ:** nếu cùng database thì có thể bạn muốn đưa `amenity` vào Event Hub như các bảng partner khác, và khi đó `request.md` không còn đúng.
- **Khuyến nghị:** đây là sự thật hạ tầng, bạn trả lời. Dù cùng hay khác database, Main khuyến nghị **không** dùng tiền tố `slv_pn_` cho master và giữ Copy Data Activity như `request.md`. Lý do: bảng nhỏ, đổi ít, không cần CDC.

### 3. Copy Data Activity ghi vào lớp nào, tên gì?
- **Bối cảnh:** `02_NAMING_CONVENTION.md` §1 chỉ cho phép hai tên raw ở bronze và cấm tự suy thêm. Mọi tên mới phải được bạn chốt.
- **Phương án A:** Copy ghi snapshot vào `lh_vv_bronze`. Một notebook silver kiểm tra chất lượng rồi dựng lại hai bảng từ điển.
- **Phương án B:** Copy ghi thẳng đè lên bảng silver.
- **Ví dụ (A):** `lh_vv_bronze.dbo.raw_portal_amenity` → kiểm tra (khóa trùng, nhãn rỗng) → `lh_vv_silver.dbo.ref_dictionary_amenities`. Nếu portal lỡ xóa nửa bảng, kiểm tra chặn lại và từ điển giữ bản tốt gần nhất.
- **Khuyến nghị:** A. Tên bronze cụ thể (ví dụ `raw_portal_<bảng>`) để phase proposal đề xuất rồi bạn chốt. B làm mất lớp chặn lỗi trước khi dữ liệu xấu chạy vào `PL_VV_TRANS_SLV_TO_ENR_15M`.

### 4. Nạp toàn bộ hay tăng dần? Xóa thể hiện thế nào?
- **Bối cảnh:** quy mô rất nhỏ: 412 amenity, 1.236 nhãn, cộng mapping cỡ vài trăm dòng.
- **Ví dụ:** portal gỡ "Valet Parking". Với nạp toàn bộ, lần nạp sau không còn dòng đó (hoặc dòng có `deleted_at`), silver dựng lại từ điển và tự bỏ nó. Với nạp tăng dần theo `updated_at`, phải bảo đảm xóa mềm luôn cập nhật `updated_at`, nếu không thì bỏ sót.
- **Khuyến nghị:** nạp **toàn bộ mỗi lần** (overwrite snapshot), portal dùng **xóa mềm** (`deleted_at`). Lịch chạy (ví dụ mỗi ngày một lần, cộng chạy tay khi cần) để proposal đề xuất.

### 5. Ai sinh `amenity_id`, `policy_field_id`, `policy_enum_id`?
- **Bối cảnh:** nháp tính ID = md5 trên khóa nghiệp vụ có chứa `amenity_code`. `amenity_code` lại suy từ `enum`.
- **Ví dụ:** sửa `enum` từ `Swimming Pool` thành `Outdoor Swimming Pool`. Nếu ID được tính lại mỗi lần thì ID đổi, và mọi chỗ trỏ tới ID cũ bị gãy.
- **Khuyến nghị:** **portal sinh ID một lần khi tạo dòng** (dùng công thức md5 của nháp để lần nạp đầu tái lập được), sau đó **không tính lại**. Fabric chỉ nhận ID, không tự sinh.

### 6. Lần nạp đầu lấy từ đâu?
- **Nháp:** 11 file JSON.
- **Khuyến nghị:** lần đầu nạp từ 11 file JSON bằng script một lần (thuộc task implement). Sau đó **portal là chủ duy nhất**, JSON chỉ còn là tài liệu lịch sử, không nạp lại.

### 7. Bảng nào thay hai bảng từ điển?
- **Bối cảnh:** 4 notebook, 2 cạnh ctrl và 7 file test đang ghim tên và cột của hai bảng.
- **Phương án A:** giữ tên `ref_dictionary_amenities` và `ref_dictionary_place_type`, giữ nguyên cột, chỉ đổi nguồn: dựng lại từ master và mapping.
- **Phương án B:** tạo bảng mới và gỡ hai bảng cũ.
- **Ví dụ (A):** `NB_SLV_POI_AMENITY` vẫn đọc `ref_dictionary_amenities` như cũ. Chỉ notebook dựng từ điển là mới.
- **Khuyến nghị:** **A**. Ít consumer phải sửa nhất, hợp đồng API giữ nguyên (xem câu 31), hai notebook legacy không phải đụng (câu 34).

## Điểm 2 — Lớp mapping raw → master

### 8. Mapping nằm ở portal hay Fabric?
- **Ví dụ:** Google ra thêm loại `acai_shop`. Mapping ở portal: nhân viên gắn `acai_shop` → "Cafe" trên giao diện là xong. Mapping là seed trong Fabric: phải sửa notebook rồi deploy, tức vẫn sửa tay.
- **Khuyến nghị:** mapping **ở portal**, nạp cùng Copy Data Activity. Nếu không, mục tiêu nghiệp vụ chỉ đạt một nửa.

### 9. Tên và grain của bảng mapping?
- **Nháp:** không có tên nào để giữ.
- **Ví dụ đề xuất:**
  - `amenity_source_map`: một dòng cho mỗi (`source_name`, `business_sector`, `amenity_raw`) → `amenity_id`.
    - `('google','accommodation','parkingOptions.valetParking') → id của "Valet Parking"`.
    - `('partner','accommodation','Hồ bơi') → id của "Swimming Pool"`.
  - `place_type_source_map`: một dòng cho mỗi (`source_name`, `place_type_raw`) → `amenity_id` của giá trị place type.
    - `('google','resort_hotel') → id của accommodation.main_category "Resort"`.
- **Khuyến nghị:** hai bảng như trên. Tên cuối cùng do proposal đề xuất rồi bạn chốt.

### 10. Điều kiện khớp google (`FLAG_MATCH` / `TYPE_MATCH` / `JSON_MATCH`) chuyển thành dữ liệu?
- **Bối cảnh:** `NB_SLV_POI_AMENITY` cell `d1amenmatch` ghim cứng danh sách. Ví dụ `("accommodation","general_amenities","parkingOptions.freeStreetParking")` kiểu cờ, `("accommodation","general_amenities","swimming_pool")` kiểu `types[]`. Từ điển lệch một dòng so với danh sách ghim thì node dừng.
- **Ví dụ:** thêm amenity google "EV charging" trên portal. Nếu vẫn ghim, node `slv_poi_amenity` dừng cho tới khi có người sửa notebook.
- **Khuyến nghị:** **chuyển thành dữ liệu**: thêm cột `match_kind` (`FLAG` | `TYPE` | `JSON`) trong `amenity_source_map`. Notebook đọc điều kiện từ bảng và bỏ danh sách ghim (việc của task implement).

### 11. `ggmap_amentities` (158 dòng) là master hay danh sách raw google?
- **Dữ kiện F1:** đây là mã loại địa điểm Google Places, không phải tiện ích. 95/158 trùng `place_type` google của từ điển place type.
- **Ví dụ:** `museum`, `school` là loại địa điểm, không phải tiện ích của địa điểm.
- **Khuyến nghị:** **đưa ra khỏi bảng master `amenity`** và coi là giá trị raw google, thuộc `place_type_source_map`. Câu 33 khi đó không còn ý nghĩa.

### 12. Có nguồn nào khác ngoài `google` (gồm `sgm`) và `partner`?
- **Khuyến nghị:** chỉ hai nguồn này. Cột `source_name` để mở, thêm nguồn sau không phải đổi schema.

### 13. Giá trị partner khớp master theo cột nào?
- **Dữ kiện F2:** seed hiện giả định place type partner là mã tiếng Anh (`Hotel`) và amenity partner là nhãn tiếng Việt (`Hồ bơi`). Nháp ghi `enum` là "giá trị payload lưu". `Campground/Glamping` ở seed khác `Campground/ Glamping` ở JSON.
- **Ví dụ:** nếu payload partner lưu `Hồ bơi` thì khớp theo `enum` (`Swimming Pool`) sẽ trượt hết.
- **Khuyến nghị:** nếu bạn biết chắc form partner lưu gì (mã `enum` hay nhãn `vi`) thì trả lời, Main ghi lại. Nếu không chắc, Main viết probe liệt kê giá trị phân biệt của `amentities.facilities.specialty_tags` và `main_category` ở `slv_pn_business_service_i18ns` (`locale='vi'`). Thiết kế mapping ở câu 9 dùng được cho cả hai trường hợp, vì `amenity_raw` giữ đúng giá trị payload.

## Điểm 3 — Các chỗ tách bảng

### 14. Giữ tách `amenity` / `amenity_i18n`?
- **Ví dụ:** từ điển cần `amenity_en`, `amenity_vi` dạng cột. Notebook silver chỉ cần xoay `lang` thành cột. Nhãn `ko` vẫn được giữ ở master, chưa ra API.
- **Khuyến nghị:** **giữ tách** như nháp.

### 15. Giữ lặp nhãn ngành / nhóm / field trên mọi dòng `amenity_i18n`?
- **Ví dụ:** đổi nhãn `vi` của ngành `f_n_b` từ "Ẩm thực" thành "Ăn uống" phải sửa 41 × 1 dòng `vi`, thay vì 1 dòng nếu tách bảng.
- **Khuyến nghị:** **giữ như nháp**. Khối lượng nhỏ, portal sửa hàng loạt được, và quy tắc của task là giữ cách tách của nháp khi nháp không tự mâu thuẫn. Bạn muốn tách thì nói.

### 16. Giữ 4 bảng policy?
- **Khuyến nghị:** giữ, nếu câu 20 giữ policy.

### 17. Amenity và policy là hai nhóm bảng riêng?
- **Khuyến nghị:** giữ riêng như nháp.

### 18. Place type có bảng riêng hay là các dòng trong `amenity`?
- **Bối cảnh:** giá trị chuẩn của `ref_dictionary_place_type` (`business_category` = `Hotel`, `Resort`…) chính là `enum` của `accomodation.facilities.main_category` trong `amenity`. Nhưng từ điển place type cần thêm `category_group` và 5 cột ước tính, những cột mà `amenity` không có.
- **Ví dụ:** "Hotel" có `category_group = Lodging`, `avg_range_min = 1200`. Những giá trị này không có chỗ trong `amenity`.
- **Khuyến nghị:** giữ **giá trị** place type trong `amenity` (như nháp). **Thêm** một bảng thuộc tính `place_type_attr` (PK `amenity_id`, các cột `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`), và nêu rõ cho từng ngành `amenity_group_code` nào là place type:
  - `accommodation` / `attraction` / `shopping_n_retail`: `main_category`;
  - `f_n_b`: `main_cuisine`;
  - `spa_n_wellness`: `business_category`;
  - `vehicle_rental`: `business_type`;
  - …

  Đây là chỗ **lệch khỏi nháp** (nháp im lặng), cần bạn chốt.

### 19. Các cột hiện hành không có trong nháp đi đâu?
| Cột | Khuyến nghị |
|---|---|
| `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | `place_type_attr` ở portal (câu 18) |
| `service_flags` (ví dụ `Parking`, `Food/service`, `Suitability`) | Cột của `amenity` ở portal (thuộc tính của giá trị chuẩn) |
| `is_active` | Suy từ `deleted_at` của master và mapping; từ điển vẫn có cột `is_active` |

## Điểm 4 — Policy

### 20. Policy có cần sang Fabric không?
- **Bối cảnh:** không luồng Fabric nào đọc policy. Đây là cấu hình form nhập của portal.
- **Khuyến nghị:** **giữ policy là bảng portal**, giữ trong `policy_design.md`, nhưng **chưa nạp sang Fabric** cho tới khi có consumer (ghi rõ "để task sau").

### 21. `data_type`, `item_type`?
- **Ví dụ:** `table_hold_time_minutes` có `data_type = int`. Form portal cần biết để hiện ô nhập số.
- **Khuyến nghị:** **giữ** (vì policy ở lại portal làm cấu hình form).

### 22. `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex`?
- **Ví dụ:** `check_in_time` có `format = HH:mm`, `validate_regex = ^([01]\d|2[0-3]):([0-5]\d)$`.
- **Khuyến nghị:** **giữ cả sáu**, cùng lý do câu 21.

### 23. `operating_hours`, `holiday_exceptions`?
- **Bối cảnh:** giá trị theo từng POI đã đi qua `slv_poi_entity_non_enrich` (`opening_hours_text`, `holiday_exceptions`).
- **Khuyến nghị:** **giữ ngoài master** như nháp. Đây là dữ liệu vận hành của từng POI; định nghĩa field nằm ở schema form của portal.

### 24. Bỏ `f_n_b.menu`?
- **Khuyến nghị:** đồng ý bỏ. Menu là nội dung theo POI, không phải từ điển.

### 25. Giá trị policy theo POI?
- **Khuyến nghị:** **ngoài phạm vi**, tài liệu ghi rõ "để task sau".

### 26. Mất hàm validate cấp nhóm và nhãn cấp giữa?
- **Ví dụ:** `before_days` chỉ còn nhãn "Trước (ngày)", mất ngữ cảnh "Phí phạt".
- **Khuyến nghị:** chấp nhận, nhưng **thêm cột `source_path`** (đường dẫn gốc trong JSON, ví dụ `policies.cancellation_policy.penalty.item.penalty_type`) vào `policy_field` để giữ ngữ cảnh. Cột này không nằm trong khóa. Đây là chỗ lệch khỏi nháp, cần bạn chốt.

### 27. Nhãn NULL?
- **Khuyến nghị:** chấp nhận NULL như nháp; portal bổ sung dần.

### 28. Đơn vị `free_cancellation_hours`?
- **Khuyến nghị:** đây là sự thật nghiệp vụ, bạn hỏi bên schema. Câu này không chặn thiết kế; nếu chưa có câu trả lời thì để mở.

## Điểm 5 — Tác động lên luồng đọc từ điển

### 29. Dựng lại từ điển hay đọc thẳng master?
- **Khuyến nghị:** **dựng lại hai bảng từ điển** từ master và mapping (khớp câu 7A). Giữ cạnh ctrl `RECOMPUTE` và `SPEC.inputs`. Chỉ thêm cạnh từ bảng nạp Copy tới hai từ điển.

### 30. Khi master đổi, dòng đã có ở `slv_poi_amenity` → gold → `apps` xử lý thế nào?
- **Bối cảnh:** trước đây phải DROP vì seed chỉ insert. Từ điển dựng lại toàn bộ thì cạnh `RECOMPUTE` sẽ tính lại `slv_poi_amenity` ở lần chạy sau.
- **Ví dụ:** đổi nhãn `vi` "Dịch vụ Valet" thành "Đỗ xe hộ". Lần chạy 15 phút kế tiếp cập nhật `slv_poi_amenity`, rồi `gld_srv_poi_amenity` và `apps.srv_poi_amenity` qua luồng thường.
- **Khuyến nghị:** mục tiêu là **không cần DROP**: đổi nhãn hay cờ thì tự lan xuống. Đổi khóa (`amenity_group`, `amenity`) tạo dòng mới và phải xóa dòng cũ. Architect phải chứng minh luồng gold và `apps` xóa được dòng cũ. Nếu không chứng minh được thì trả về `EVIDENCE_REQUIRED`.

### 31. Hợp đồng API và `amenity_code`?
- **Bối cảnh:** nháp tính `amenity_code` bằng cách thay `&` thành ` n `; U-1 hiện hành dùng NFKD và tách camelCase. Hai cách có thể cho mã khác nhau.
- **Khuyến nghị:** **giữ nguyên hợp đồng API**. Cột `amenity` của từ điển tiếp tục tính theo U-1 hiện hành từ `enum`. Đổi mã trả cho client là thay đổi phá vỡ (breaking change), thuộc task riêng.

### 32. `accomodation` hay `accommodation`?
- **Khuyến nghị:** **`accommodation`** (đúng chính tả, khớp code). Sửa ngay từ lần nạp đầu; script nạp ánh xạ tên file `accomodation.json` thành `accommodation`. JSON giữ nguyên.

### 33. `ggmap_amentities`?
- **Khuyến nghị:** nếu câu 11 chốt đưa ra khỏi master thì câu này không còn ý nghĩa. Nếu không, đổi thành `ggmap_amenities` trước lần nạp đầu.

### 34. Hai notebook legacy chạy tay?
- **Khuyến nghị:** nếu câu 7A được chốt (giữ tên và cột) thì **không phải sửa**.

### 35. Quy tắc suy `category_group` partner qua dòng google?
- **Khuyến nghị:** khi `category_group` nằm ở `place_type_attr` (câu 18), cả google và partner cùng trỏ về một giá trị master, nên lấy được trực tiếp. Quy tắc suy hai bước không còn cần. Vì từ điển vẫn có cột `category_group` trên mọi dòng, notebook hiện hành vẫn chạy được.

## Mâu thuẫn nội tại của nháp

### 36. 412 hay 416?
- **Dữ kiện F3:** tổng theo từng field = 412.
- **Khuyến nghị:** sửa §3 thành 412.

### 37. Sửa đường dẫn JSON và ba tham chiếu mục?
- **Khuyến nghị:** đồng ý. Chỉ sửa tham chiếu, không đổi thiết kế.

### 38. Khóa `amenity_id` bỏ cấp trung gian?
- **Ví dụ:** nếu sau này `facilities.classification.accessibility` xuất hiện cùng lúc với `facilities.accessibility` thì hai khóa trùng nhau.
- **Khuyến nghị:** chấp nhận rủi ro. Thêm cột `source_path` (như câu 26) để truy vết. Ràng buộc khóa duy nhất ở portal sẽ chặn ngay khi trùng, nên lỗi không trôi im lặng.
