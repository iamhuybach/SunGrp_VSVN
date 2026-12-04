# Proposal — 20261202-portal-master-amenity-place-type

## Phạm vi

- Task gốc: `20261202-portal-master-amenity-place-type`, `status: triage`. Đây là đề xuất giải pháp, chưa được người dùng chấp nhận. `D-DRAFT` vẫn ở trạng thái "Chưa chấp nhận".
- Đề xuất chỉ chạm các dòng nêu ở `## Dòng thay đổi`. Mọi bảng, cột, cạnh ctrl, rule và hợp đồng không được nêu tên trong tài liệu này giữ nguyên như lần quyết định gần nhất.
- Ngoài phạm vi: UI Portal, sửa source, `notebooks_lgc/`, các task khác, `docs/context/3p-google/*.txt`. Tên thư mục `amentity` giữ nguyên.
- Tài liệu này không thiết kế invariant, thứ tự ghi, idempotency, retry hay recovery; các điểm đó nằm ở `## Ràng buộc cho Architect`. Danh sách cột chi tiết thuộc `model-design.md`.

## Căn cứ

Đề xuất trả lời các heading sau của `problem-analysis.md` và không lặp lại nội dung của chúng:

- `## Bài toán`: mục 2 (hướng đang nghiêng), mục 3 (policy), mục 4 (tách hay gom).
- `## Hiện trạng`:
  - `### A. Hai bảng từ điển hiện hành` (H-01 đến H-08)
  - `### B. Node đọc từ điển và hành vi khi từ điển sai` (H-09 đến H-13)
  - `### C. Hậu duệ tới serving` (H-14 đến H-17)
  - `### D. Toàn bộ nơi tham chiếu hai tên bảng` (H-18 đến H-22)
  - `### E. Ràng buộc nền tảng liên quan hướng tích hợp` (H-23 đến H-26)
  - `### F. Bản nháp amenity_design.md` (H-27 đến H-35)
  - `### G. Bản nháp policy_design.md` (H-36 đến H-40)
  - `### H. File schema JSON` (H-41 đến H-43)
- `## Khoảng trống hoặc nguyên nhân`:
  - `### Về phạm vi "thay thế" hai bảng từ điển` (K-01 đến K-05)
  - `### Về khóa, mã và tính tương thích ngược` (K-06 đến K-11)
  - `### Về hướng "PostgreSQL của Web Portal + Copy Data Activity"` (K-12 đến K-17)
  - `### Về policy` (K-18 đến K-21)
  - `### Về tách hay gom bảng` (K-22 đến K-24)
- `## Đối tượng bị ảnh hưởng` và `## Câu hỏi` (các câu được dẫn lại theo số ở `## Câu hỏi` bên dưới).

## Giải pháp đề xuất

### Kết luận

Hướng người dùng đang nghiêng đúng một phần và sai ba phần. Đề xuất chọn **phương án C** dưới đây.

| Điểm của hướng đang nghiêng | Đánh giá | Căn cứ |
|---|---|---|
| Master nằm trên PostgreSQL của Web Portal | Giữ, nhưng thu hẹp: Portal chỉ làm chủ **từ vựng partner** (giá trị mà form cho partner chọn, nhãn, trạng thái dùng) | H-43 cho thấy từ vựng form và seed đã lệch chữ. Nguyên nhân là có hai nơi giữ cùng một danh sách. Chủ của danh sách phải là nơi form đọc. |
| "Thay thế" `ref_dictionary_amenities`, `ref_dictionary_place_type` | Bác. Hai bảng giữ tên, giữ khóa, chỉ đổi nguồn của dòng `source_name = partner` | K-01, K-02, K-03: dòng `google`, `category_group`, năm cột ước tính, `service_flags` và danh sách key ghim không có nguồn trên Portal. H-18, H-19: tên và khóa bị 8 notebook và 6 file test ghim. |
| Tích hợp bằng Copy Data Activity | Bác làm lựa chọn mặc định. Dùng đường CDC đang chạy; Copy Data Activity chỉ là phương án lùi | H-23, H-24, H-25, K-13. Lý do chi tiết ở mục "Thách thức 4". |
| Bản nháp là mô hình master | Bác. Bản nháp là bảng silver suy từ file, không phải bảng nghiệp vụ của Portal | K-12, H-31: kiểu `STRING`, ID băm từ tên file, cột kỹ thuật "theo chuẩn repo". |

### Các phương án đã xét

| Phương án | Nội dung | Chi phí khi thêm một giá trị master | Kết luận |
|---|---|---|---|
| A. Đúng hướng đang nghiêng | Bảng master trên Portal theo bản nháp (tách theo khái niệm), Copy Data Activity, thay hẳn hai bảng `ref_dictionary_*` | Portal thêm dòng. Nhưng giá trị mới không có `category_group`, cột ước tính, `service_flags`; dòng `google` mất nguồn; gate của N6 và N7 dừng node (H-10, H-11) | Loại. Không trả lời được K-01, K-02, K-03, K-14. |
| B. Giữ seed trong repo, chỉ sửa cách ghi | Không có bảng Portal. Seed sinh từ 11 file JSON, đổi từ insert-only sang ghi đè | Sửa seed ở tối đa ba notebook (H-05), commit, DROP ba bảng, chạy lại init (H-04), và sửa riêng file form | Loại. Vẫn hai nơi giữ một danh sách; không đáp ứng yêu cầu quản trị trên Portal. |
| **C. Tách quyền sở hữu** | Portal làm chủ từ vựng partner trong một mô hình gom. Dữ liệu vào Fabric qua CDC hiện có thành `slv_pn_*`. Hai bảng `ref_dictionary_*` giữ vai trò từ điển ánh xạ; chỉ dòng `partner` đổi nguồn. Thuộc tính phân loại và dòng `google` vẫn do data platform giữ | Portal thêm một dòng giá trị và các dòng nhãn. Không DDL, không commit seed, không DROP bảng. Thuộc tính phân loại bổ sung sau mà không chặn pipeline (điều kiện ở câu hỏi 9) | **Chọn.** |

### Thách thức 1 — tách hay gom: gom ở Portal, tách ở silver

Câu hỏi "tách hay gom" đang đặt sai tầng. Có hai tầng với grain khác nhau, nên có hai câu trả lời.

**Tầng master trên Portal: gom.** Amenity, giá trị phân loại (`main_category`, `main_cuisine`, `business_category`...) và giá trị enum của policy là cùng một thứ: *một giá trị trong danh sách hữu hạn của một field thuộc một ngành*.

| Tiêu chí | Amenity | Giá trị phân loại | Enum của policy | Hệ quả |
|---|---|---|---|---|
| Grain | Một giá trị của một field của một ngành | Như bên | Như bên | Cùng grain |
| Khóa nghiệp vụ | (ngành, field, chuỗi payload lưu) | Như bên | Như bên | Cùng khóa |
| Thuộc tính | Mã, chuỗi gốc, nhãn theo ngôn ngữ, trạng thái dùng | Như bên | Như bên, thêm thứ tự hiển thị | Không có thuộc tính riêng ở phía Portal |
| Vòng đời | Portal thêm, sửa nhãn, ngừng dùng khi form đổi | Như bên | Như bên | Cùng vòng đời |
| Thêm một giá trị | Một dòng | Một dòng | Một dòng | Không DDL |
| Thêm một field hoặc một loại mới | Một dòng ở bảng tập giá trị | Như bên | Như bên | Không DDL, không thêm bảng CDC, không thêm bảng silver |

Bản nháp tự chứng minh điều này: nó đã đưa các field phân loại vào bảng tên `amenity` (H-29) và phải dựng thêm bốn bảng `policy_*` cho cùng một cấu trúc (H-36). Tách theo khái niệm nghĩa là mỗi loại mới cần DDL trên Portal, một bảng CDC mới, một nhóm dòng `ctrl_cfg_schema_registry` mới và một bảng `slv_pn_*` mới.

Khác biệt thật giữa place type và amenity là `category_group`, năm cột ước tính và `service_flags`. Đó là rule của data platform (K-02, K-03), không phải thuộc tính trên Portal, nên không phải lý do tách bảng Portal.

Mô hình đề xuất trên Portal gồm ba bảng. Tên là tên làm việc; `model-design.md` chốt tên và cột.

| Bảng (tên làm việc) | Grain | Khóa chính | Khóa nghiệp vụ duy nhất |
|---|---|---|---|
| `master_value_set` | Một field có danh sách giá trị hữu hạn của một ngành | ID do Portal cấp, không đổi | (`business_sector`, mã field). Mã field phải phân biệt được hai field trùng tên ở cấp trung gian khác nhau (H-31) |
| `master_value` | Một giá trị của một tập | ID do Portal cấp, không đổi | (tập, chuỗi payload lưu). Thêm ràng buộc duy nhất (tập, mã giá trị) |
| `master_value_i18n` | Một giá trị × một ngôn ngữ | (ID giá trị, `lang`) | Như khóa chính |

Bốn quyết định về khóa và vòng đời, khác bản nháp:

1. **ID do Portal cấp**, không băm từ tên file, tên key và chữ enum (H-31, K-09). Lý do thêm: `CTRL_TABLES_CONTEXT.md` §5 cấm `HASH_*` ở đường CDC, nên ID băm không dựng được ở bước extract.
2. **Chuỗi payload lưu là khóa nghiệp vụ và không được sửa.** N6 và N7 khớp partner theo đúng chữ (H-09, H-12). Payload cũ vẫn mang chuỗi cũ, nên đổi chữ phải là "thêm giá trị mới, ngừng dùng giá trị cũ", không phải UPDATE.
3. **Mã giá trị được lưu và không được sửa**, không tính lại từ nhãn mỗi lần nạp. Cột `amenity` là `amenity_code` của API (H-15). Hiện mã ổn định chỉ vì seed insert-only (H-04); khi nhãn `en` sửa được trên Portal, rule U-1 tính từ `amenity_en` sẽ đổi giá trị trả ra cho client.
4. **Nhãn ở grain (giá trị, `lang`)**, không lặp nhãn ngành, nhãn nhóm, nhãn field trên từng dòng giá trị như `amenity_i18n` nháp (đổi một tiêu đề field phải sửa mọi dòng của field đó). Thêm ngôn ngữ là thêm dòng. Nhãn của tập là việc của form Portal; task này không nạp chúng vào Fabric vì không consumer nào đọc (API chỉ trả mã `amenity_group`, H-15).

**Tầng silver: giữ tách hai bảng `ref_dictionary_*`.** Hai bảng có khóa khác nhau, tập thuộc tính khác nhau và node đọc khác nhau (N6, N7). Gom chúng không giảm chi phí thêm giá trị mà đổi hợp đồng của mọi nơi ở H-18, H-19.

### Thách thức 2 — phạm vi policy: bỏ cả bốn bảng `policy_*`

Tiêu chí đề xuất để một khái niệm là master data cần quản trị trên Portal: (a) là danh sách giá trị hữu hạn, (b) có nhãn hiển thị, (c) có ít nhất một hệ ngoài form cần tra.

| Nội dung trong `policy_design.md` | Phân loại | Xử lý |
|---|---|---|
| `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex` | Định nghĩa form, không phải master data (K-18) | Bỏ. Ở lại schema form của Portal. |
| 87 field không có enum | Không có giá trị nào để tra | Bỏ. |
| `operating_hours`, `holiday_exceptions`, `f_n_b.menu` | Dữ liệu của từng POI, không phải danh mục. Đã đi qua N6 dưới dạng chuỗi JSON (H-39) | Bỏ khỏi tài liệu master. Không đổi cách N6 đọc. |
| 81 giá trị enum của 21 field | Đạt (a) và (b). Chưa đạt (c): không node nào đọc (K-19) | Không dựng bảng riêng và không dựng consumer trong task này. Khi có consumer, chúng vào `master_value_set` / `master_value` dưới dạng dòng, không cần DDL. |

Nhận định của người dùng đúng, và đề xuất đi xa hơn nhận định đó: policy ra khỏi phạm vi Fabric của task này. Hai bảng cần đổi nguồn không chứa dòng policy nào (H-39).

### Thách thức 3 — tên `amenity_raw`: không dùng ở master, không đổi ở chuỗi serving

- Trên master Portal: không có cột `amenity_raw`. Vai trò tương ứng là "chuỗi payload lưu" và được đặt tên theo vai trò đó trong `model-design.md`.
- Trên `ref_dictionary_amenities`, `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`: **giữ tên `amenity_raw`** trong task này.

Lý do giữ: cột nằm trong khóa của bốn bảng trên ba hệ (H-11, H-15), trong phép khớp của init legacy (H-17) và trong các chuỗi test ghim (H-19). Đổi tên không đổi một dòng dữ liệu nào và không đổi JSON của API (cột này không xuất hiện trong response).

Khuyết điểm thật của cột không phải cái tên. Với dòng `google`, cột chứa ba loại nội dung: key cờ, key tách từ `types[]`, và biểu thức điều kiện `json_type` (H-07). Đổi tên không sửa điều đó. Nếu người dùng muốn sửa, đó là một task riêng về mô hình khớp Google (câu hỏi 13 của `problem-analysis.md`), không thuộc task này.

### Thách thức 4 — Copy Data Activity: dùng đường CDC đang có

| Tiêu chí | CDC hiện có (Debezium → Eventstream → `partner_raw_data` → `slv_pn_*`) | Copy Data Activity |
|---|---|---|
| Cơ chế trong repo | Đang chạy cho 23 bảng partner (H-24) | Chưa có activity nào (H-25) |
| Thêm một bảng | Thêm dòng `ctrl_mng_pipeline_config` và `ctrl_cfg_schema_registry` | Pipeline mới, connection mới, đường mạng và danh tính mới cho từng môi trường |
| Trạng thái, reject, chạy lại | Đã có `ctrl_cdc_state`, `ctrl_cdc_reject`, watermark | Phải thiết kế mới |
| Dòng bị xóa trên Portal | Có event xóa | Phải so toàn bộ mỗi lần |
| Độ trễ so với payload POI | Cùng một đường với `slv_pn_business_services`, nên master và payload dùng nó lệch nhau tối đa một batch | Lịch riêng, lệch tùy lịch |
| Capacity F16 dùng chung | Không thêm loại tải mới | Thêm tải Copy (H-23) |
| Điểm yếu | Cần bảng master nằm trong database được Debezium bắt và cần nạp ảnh ban đầu. Một giao dịch Portal thành nhiều event rời | Ảnh toàn bộ, đơn giản về ngữ nghĩa với bảng nhỏ |

Chọn CDC. Điều kiện duy nhất làm đổi lựa chọn: bảng master không thể nằm trong database mà connector Debezium hiện tại bắt được (câu hỏi 2). Khi đó Copy Data Activity dạng ảnh toàn bộ là phương án lùi, và các ràng buộc ở `## Ràng buộc cho Architect` vẫn áp dụng.

### Luồng dữ liệu của phương án C

1. Portal ghi `master_value_set`, `master_value`, `master_value_i18n`. Form Portal đọc danh sách giá trị từ các bảng này (điều kiện tiên quyết, câu hỏi 1).
2. CDC đưa ba bảng vào `partner_raw_data`; extract hiện có tạo ba bảng `slv_pn_*` tương ứng.
3. Dòng `source_name = partner` của `ref_dictionary_place_type` và `ref_dictionary_amenities` được dựng từ ba bảng `slv_pn_*` đó, ghép với thuộc tính phân loại do data platform giữ. Dòng `source_name = google` giữ nguyên nguồn seed.
4. N6, N7, `gld_enr_poi_info`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` và API không đổi cột, không đổi khóa.

### Rủi ro phải biết trước khi chấp nhận

- **Trùng chuỗi giữa các ngành.** N7 khớp partner theo `amenity_raw` đã trim, không theo `business_sector`, và dừng khi một nhãn khớp nhiều dòng (H-12). Khóa của `ref_dictionary_place_type` là (`source_name`, `place_type`), không có ngành, và N6 dừng khi `place_type` partner trùng (H-10). Master gom 11 ngành, trong đó nhiều ngành có field cùng tên (`specialty_tags`, `main_category`). Nếu hai ngành có cùng một chuỗi, pipeline 15 phút dừng. Điểm này cần dữ kiện ở câu hỏi 6 và quyết định ở câu hỏi 7.
- **Chính tả ngành.** Master phải dùng đúng giá trị của `slv_pn_business_services.business_sector`. File nguồn dùng `accomodation`, seed và node dùng `accommodation` (K-06). Câu hỏi 5.
- **Phạm vi field.** Hiện chỉ `main_category` (N6) và `facilities.specialty_tags` (N7) được node đọc (K-04, K-05). Đề xuất không mở rộng field đọc; master có thể chứa nhiều tập hơn số tập được đưa vào `ref_dictionary_*`.
- **`other.ggmap_amentities`.** Không đưa vào dòng `partner` của từ điển cho tới khi có câu trả lời cho câu hỏi 8.
- **Nhãn `ko`.** Lưu ở master và ở `slv_pn_*`. Không đi tới `ref_dictionary_*`, gold hay API trong task này (K-11).

## Dòng thay đổi

"Dòng partner" là dòng `source_name = partner`. Mọi cột của dòng `source_name = google` ở cả hai bảng: không đổi.

| Bảng | Cột | Hành động cũ (đã land) | Hành động mới |
|---|---|---|---|
| `ref_dictionary_place_type` (dòng partner) | `source_name`, `place_type` | Viết cứng trong `SEED_ROWS`, lấy từ `mapping_place_type.md` §1.1–§1.7; ghi insert-only (H-03, H-04, H-06) | `place_type` = chuỗi payload lưu của `master_value` thuộc tập mà N6 đọc làm `primary_type`. Tập nào thuộc nhóm này: câu hỏi 10. Khóa bảng không đổi. |
| `ref_dictionary_place_type` (dòng partner) | `business_sector` | Viết cứng trong seed | Lấy từ `master_value_set.business_sector`; phải bằng đúng giá trị của `slv_pn_business_services.business_sector` (câu hỏi 5) |
| `ref_dictionary_place_type` (dòng partner) | `business_category`, `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | Viết cứng trong seed theo `mapping_place_type.md` §1.8, §1.9.1, §1.9.2 | Không đổi giá trị với dòng đã land. Vẫn do data platform giữ, khóa theo (`source_name`, `place_type`). Hành vi với giá trị Portal mới chưa có các thuộc tính này: câu hỏi 9. |
| `ref_dictionary_place_type` (dòng partner) | `is_active` | Hằng trong seed | Theo trạng thái dùng của `master_value`. Cách biểu diễn trạng thái trên Portal: câu hỏi 11. |
| `ref_dictionary_amenities` (dòng partner) | `amenity_raw` | Viết cứng trong seed, lấy từ `mapping_amenities.md` §2.1–§2.4 | = chuỗi payload lưu của `master_value` thuộc tập mà N7 đọc. Tên cột giữ nguyên. |
| `ref_dictionary_amenities` (dòng partner) | `business_sector` | Viết cứng trong seed | Lấy từ `master_value_set.business_sector` (câu hỏi 5) |
| `ref_dictionary_amenities` (dòng partner) | `amenity_group` | Viết cứng trong seed | Dòng đã land: giữ giá trị. Dòng mới: nguồn chưa xác định, câu hỏi 12. |
| `ref_dictionary_amenities` (dòng partner) | `amenity` | `amenity_code(amenity_en)` theo U-1, tính lúc seed | = mã giá trị lưu trên `master_value`, không tính lại từ nhãn. Dòng đã land giữ đúng giá trị hiện có. Rule sinh mã cho giá trị mới: câu hỏi 4. |
| `ref_dictionary_amenities` (dòng partner) | `amenity_en`, `amenity_vi` | Viết cứng trong seed | = nhãn `master_value_i18n` của `lang = 'en'` và `lang = 'vi'` |
| `ref_dictionary_amenities` (dòng partner) | `service_flags` | Viết cứng theo `mapping_amenities.md` §2.5 | Không đổi giá trị với dòng đã land. Vẫn do data platform giữ. Giá trị mới: NULL cho tới khi data platform gán (cột hiện đã nullable). |
| `ref_dictionary_amenities` (dòng partner) | `is_active` | Hằng trong seed | Theo trạng thái dùng của `master_value` (câu hỏi 11) |
| `ref_dictionary_amenities` (dòng partner) | `updated_at` | Gán lúc seed | Gán khi dòng partner được dựng lại |
| `ref_dictionary_place_type`, `ref_dictionary_amenities` (dòng google) | Mọi cột | Seed insert-only từ `NB_SETUP_INITIAL_DDL` | Không đổi |
| `slv_poi_entity_non_enrich` | Mọi cột | Như H-09, H-10 | Không đổi |
| `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` | Mọi cột, gồm `amenity_raw` trong khóa | Như H-11, H-12, H-15 | Không đổi tên, không đổi grain, không đổi khóa |
| `master_value_set`, `master_value`, `master_value_i18n` (PostgreSQL Web Portal, tên làm việc) | Toàn bảng | Không tồn tại (H-25) | Tạo mới theo grain và khóa ở `## Giải pháp đề xuất`. Cột chi tiết: `model-design.md`. |
| Ba bảng `slv_pn_*` tương ứng (`lh_vv_silver.dbo`) | Toàn bảng | Không tồn tại | Tạo mới bằng extract CDC hiện có, đúng cấu trúc nguồn |
| `amenity`, `amenity_i18n` (bản nháp) | Toàn bảng | Chưa land, chưa chấp nhận | Không dựng. Thay bằng mô hình gom ở trên. |
| `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n` (bản nháp) | Toàn bảng | Chưa land, chưa chấp nhận | Không dựng |

## ctrl_cfg_schema_registry

- Dòng hiện có: không dòng nào bị sửa hoặc tắt.
- Dòng mới: một nhóm dòng cho mỗi bảng đích `slv_pn_*` của ba bảng master, với `src_schema = lh_vv_bronze.dbo`, `src_tbl = partner_raw_data`, `trg_schema = lh_vv_silver.dbo`, đường CDC.
- Chưa liệt kê được từng dòng. `src_object_schema`, `src_object`, `trg_column`, `json_path`, `data_type`, `convert_rule`, `is_key`, `key_order` phụ thuộc DDL của bảng Portal, hiện chưa tồn tại (H-25). Đề xuất không tự đặt `json_path`; xem câu hỏi 3.
- Nếu phương án lùi Copy Data Activity được dùng (câu hỏi 2): không có dòng nào trong bảng này bị ảnh hưởng.

## Ràng buộc cho Architect

1. **Chủ trạng thái.** Mỗi dòng của `ref_dictionary_*` có đúng một bên ghi, xác định theo `source_name`. Portal là chủ của chuỗi payload lưu, mã giá trị, nhãn và trạng thái dùng. Data platform là chủ của dòng `google`, `category_group`, năm cột ước tính, `service_flags`, và danh sách key ghim `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`. Architect quyết định cách tách vật lý để hai bên ghi không đè nhau.
2. **Ranh giới giao dịch.** Một thay đổi trên Portal chạm `master_value` và `master_value_i18n` tới Fabric thành các event rời ở hai bảng. Architect xác định đơn vị được coi là "một phiên bản từ điển hợp lệ" mà N6 và N7 được phép đọc.
3. **Thứ tự.** Extract `slv_pn_*` của master → dựng dòng partner của `ref_dictionary_*` → `slv_poi_entity_non_enrich` → `slv_poi_amenity` → `gld_enr_poi_info`. Bước dựng dòng partner phải thỏa luật `build_dag` ở `CTRL_TABLES_CONTEXT.md` §3: một node chỉ thuộc một pipeline active, luồng nhanh không đọc node của luồng chậm, không chu trình.
4. **Idempotency.** Chạy lại với cùng đầu vào phải cho cùng tập dòng partner. Mã giá trị và ID không được sinh lại. Event CDC lặp hoặc đến trễ không được tạo dòng trùng khóa.
5. **Lỗi một phần và retry.** Một chỉnh sửa trên Portal không được làm dừng `PL_VV_TRANS_SLV_TO_ENR_15M`. Việc kiểm tra tập master (trùng khóa, trùng chuỗi sau trim, một chuỗi khớp nhiều dòng, dòng place type active thiếu `category_group`) phải xảy ra trước khi dòng partner thay đổi. Gate trong N6 và N7 (H-10, H-11) giữ nguyên làm lớp chặn cuối. Hành vi khi kiểm tra thất bại phụ thuộc câu hỏi 14.
6. **Xóa và ngừng dùng.** Xác định cách một giá trị bị xóa hoặc ngừng dùng trên Portal trở thành `is_active` ở `ref_dictionary_*`, và kết quả với POI còn mang giá trị đó trong payload (câu hỏi 11).
7. **Nạp ban đầu.** CDC chỉ phát thay đổi. Architect xác định cách các dòng master có sẵn trước khi bật capture tới được `slv_pn_*`.
8. **Cutover và rollback.** Dòng partner từ seed giữ nguyên cho tới khi tập dòng dựng từ Portal được đối soát với 59 dòng place type và 74 dòng amenity đã land. Mọi khác biệt về `place_type`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `business_sector` phải được giải thích trước khi đổi bên ghi. Phải có đường quay lại dòng seed. Số phận của seed sau cutover: câu hỏi 15.
9. **Hợp đồng không đổi.** Khóa của hai bảng `ref_dictionary_*`; grain (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) của `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`; JSON của `GET /api/v1/pois/{poi_id}/amenities`; phép khớp của init legacy (H-17).
10. **Nơi lặp DDL và seed.** DDL và seed của hai bảng nằm ở bốn notebook (H-05) và bị sáu file test ghim bằng chuỗi (H-19). Thay đổi phải áp đồng thời ở tất cả.
11. **Luật ctrl.** Thay đổi `ctrl_mng_pipeline_config` và `ctrl_cfg_schema_registry` theo `CTRL_TABLES_CONTEXT.md` §3 và §5: một bảng đích ứng với đúng một (`src_object_schema`, `src_object`); `json_path` của CDC dạng `a.b`; `HASH_*` bị cấm ở CDC.
12. **Đầu vào của N7.** Lấy theo `SPEC.inputs` (năm đầu vào), không theo `01_DATA_MODEL.md` §6 hay `CTRL_TABLES_CONTEXT.md` §3 (H-22).
13. **Nếu dùng phương án lùi Copy Data Activity.** Các ràng buộc 1–10 vẫn áp dụng. Thêm: trạng thái bảng hạ cánh mà node 15 phút được đọc khi lần copy lỗi giữa chừng; đường mạng và danh tính tới PostgreSQL của Portal ở dev, stg, prod; tải trên capacity F16 dùng chung; notebook không lưu GUID.

## Câu hỏi

Không có mục `USER_DECISION`: không cặp phương án nào còn ngang nhau. Mỗi câu dưới đây là một dữ kiện còn thiếu; số trong ngoặc là câu tương ứng ở `## Câu hỏi` của `problem-analysis.md`.

1. Form của Portal có đọc danh sách giá trị từ bảng master không, hay vẫn đọc 11 file JSON? Nếu form vẫn đọc file, bảng master chỉ là bản sao thứ ba và phương án C mất lý do tồn tại. (câu 2, 3)
2. Ba bảng master có thể nằm trong database mà connector Debezium hiện tại đang bắt (`partner` hoặc `commerce`) không? Câu trả lời "không" chuyển tích hợp sang phương án lùi Copy Data Activity. (câu 4, 27)
3. DDL của ba bảng master trên Portal do ai viết và khi nào có? Cần nó để liệt kê `src_object_schema`, `src_object`, `json_path` trong `ctrl_cfg_schema_registry`. (câu 1)
4. Giá trị mới sinh mã theo rule nào: U-1 hiện hành, hay rule của bản nháp (`&` thành ` n `)? Đề xuất nghiêng về U-1 vì đó là hợp đồng API đã land; đổi rule là đổi `amenity_code` trả cho client. (câu 23)
5. `slv_pn_business_services.business_sector` thực tế mang giá trị `accomodation` hay `accommodation`? (câu 19)
6. Trong 11 file, có chuỗi enum nào xuất hiện ở hai ngành trong cùng field `specialty_tags`, hoặc trong các field được coi là place type, không? (dữ kiện cho rủi ro "trùng chuỗi giữa các ngành"; câu 44)
7. Nếu câu 6 là "có": Portal phải giữ chuỗi duy nhất giữa các ngành, hay N6 và N7 được đổi rule khớp để thêm `business_sector`? Đây là đổi rule của node, đề xuất không tự quyết.
8. `other.ggmap_amentities` có phải danh sách place type Google mà Portal muốn làm chủ không, và quan hệ của nó với 328 dòng `google` là gì? (câu 10)
9. Một giá trị place type mới trên Portal chưa có `category_group` và cột ước tính thì xử lý thế nào? Đề xuất: chưa đưa vào `ref_dictionary_place_type`, để POI đi theo nhánh "không khớp" hiện có của N6. Cần người dùng xác nhận vì đây là rule. (câu 11, 31)
10. Field nào của mỗi ngành là place type: chỉ `main_category`, hay cả `main_cuisine`, `business_category`, `business_type`, `business_model`, `vehicle_types`, `core_competency`? (câu 14)
11. Portal biểu diễn giá trị ngừng dùng bằng xóa cứng, cờ, hay thời điểm? POI còn mang giá trị đó hiển thị ra sao? (câu 30)
12. `amenity_group` của giá trị amenity partner mới lấy từ đâu: mã field của tập, hay một nhóm hiển thị do data platform gán như dòng đã land? (câu 21)
13. Payload `amentities` lưu chuỗi nào cho một giá trị enum: key `enum` gốc, nhãn theo ngôn ngữ, hay mã? Khóa nghiệp vụ của `master_value` phụ thuộc câu này. (câu 18)
14. Khi tập master từ Portal vi phạm kiểm tra, hành vi mong muốn là giữ phiên bản dòng partner hợp lệ gần nhất, hay dừng node như hiện nay? (câu 31)
15. Sau cutover, seed viết cứng của dòng partner được giữ làm dữ liệu khởi tạo cho môi trường mới, hay bị xóa khỏi notebook? (câu 35)
16. Init legacy có phải chạy lại sau khi đổi nguồn dòng partner không? (câu 17)
17. Người dùng có chấp nhận tiêu chí master data ở "Thách thức 2" (danh sách hữu hạn, có nhãn, có hệ ngoài form cần tra) và việc đưa policy ra khỏi phạm vi Fabric của task này không? (câu 36, 38)
18. Ai được sửa master trên Portal, và có bước duyệt trước khi thay đổi có hiệu lực không? (câu 5)
19. Độ trễ chấp nhận được từ lúc Portal sửa master tới lúc serving phản ánh là bao lâu? (câu 28)
