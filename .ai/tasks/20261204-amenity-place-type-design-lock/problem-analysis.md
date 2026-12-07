# Problem analysis — 20261204-amenity-place-type-design-lock

## Phạm vi

Task gốc: `20261204-amenity-place-type-design-lock`, loại `analysis`, dừng ở tài liệu theo D-02 (`decision.md` §Quyết định hiện hành). Không implement notebook, DDL, pipeline, SQL, schema portal hay UI. Không đọc và không dùng lại artifact của `20261202-portal-master-amenity-place-type`.

Câu hỏi được phân tích: để khóa thiết kế master data amenity và place type với người dùng theo năm điểm của `request.md` §Scope, hai bản nháp `docs/context/master-data-amentity/amenity_design.md` và `policy_design.md` đã nói gì, còn im lặng hoặc tự mâu thuẫn ở đâu, và luồng nào trong repo đang đọc, ghi `ref_dictionary_amenities` và `ref_dictionary_place_type`.

Tài liệu này chỉ nêu hiện trạng, khoảng trống và câu hỏi. Không đề xuất giải pháp, không thiết kế model.

## Bài toán

Theo `request.md` §User outcome và §Scope:

- Mục tiêu nghiệp vụ: thêm hoặc sửa amenity và place type mà không phải sửa tay `ref_dictionary_amenities` và `ref_dictionary_place_type` trong Fabric.
- Hướng đã nêu: master data được thiết kế và tạo ở PostgreSQL của Web Portal, chuyển sang Fabric bằng Copy Data Activity, dữ liệu tích hợp được xử lý để thay hai bảng từ điển. Hai bảng này có thể đổi để hợp model mới; mọi luồng dùng chúng phải được mô tả.
- Năm điểm cần đưa cho người dùng: (1) ranh giới portal / Fabric / bảng thay từ điển; (2) lớp mapping giữa giá trị raw của nguồn hiện tại và master; (3) các chỗ bản nháp tách bảng; (4) phạm vi policy, gồm `data_type`, `item_type`, `operating_hours`, `holiday_exceptions`; (5) tác động lên luồng đọc hai bảng từ điển.
- Ràng buộc (`request.md` §Constraints): chỉ lệch khỏi bản nháp khi bản nháp tự mâu thuẫn, im lặng, hoặc không đủ cho task implement; mỗi chỗ lệch là một câu hỏi cho người dùng; không suy đoán đặc tính dữ liệu runtime.

## Hiện trạng

### H1. Hai bảng từ điển hiện hành

- H1.1. `ref_dictionary_place_type` nằm ở `lh_vv_silver.dbo`. Khóa (`source_name`, `place_type`). Cột: `business_sector`, `business_category`, `business_category_vi`, `is_active`, `updated_at`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`. Nguồn: `notebooks/NB_SETUP_INITIAL_DDL.ipynb` cell `init_tables` (`TABLE_SPECS`); `docs/context/01_DATA_MODEL.md` §6.1.
- H1.2. `ref_dictionary_amenities` nằm ở `lh_vv_silver.dbo`. Khóa (`source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`). Cột khác: `amenity_en`, `amenity_vi`, `service_flags`, `is_active`, `updated_at`. Nguồn: `NB_SETUP_INITIAL_DDL` cell `init_tables`; `01_DATA_MODEL.md` §6.1.
- H1.3. Cả hai bảng là seed ghi cứng trong notebook, `MERGE` chỉ có nhánh `WHEN NOT MATCHED THEN INSERT` (insert-only). Nguồn: `NB_SETUP_INITIAL_DDL` cell `init_seed_place_type`, `init_seed_amenity`, `init_seed_write`; `docs/context/03_OPERATOR_GUIDE.md` đoạn sau bảng grain (dòng `ref_dictionary_*`, `MERGE` seed). `01_DATA_MODEL.md` §6.1 ghi: setup chỉ chèn dòng chưa có, không ghi đè sửa tay; đổi seed place type thì xóa bảng và init lại; đổi seed amenity thì DROP `ref_dictionary_amenities` và chạy lại `NB_SETUP_POI_AMENITY`. `docs/context/mapping_gld_srv_poi_amenity.md` §1 ghi thêm: đổi seed còn phải DROP `gld_srv_poi_amenity` và `apps.srv_poi_amenity`.
- H1.4. `docs/context/02_NAMING_CONVENTION.md` §1 định nghĩa `ref_<chủ đề>` là "bảng tham chiếu = rule dạng dữ liệu, sửa tay", ở `lh_vv_silver.dbo`. Cùng mục: `slv_pn_<bảng Postgres>` là silver L1 extract nguồn partner theo CDC, giữ đúng tên bảng nguồn; `lh_vv_bronze.dbo` chỉ có hai tên raw đã chốt và "không suy ra thêm quy tắc đặt tên raw".
- H1.5. Hai bảng từ điển dùng chung cho hai nguồn, phân biệt bằng `source_name` (`google`, `partner`). Dòng `source_name = sgm` của `slv_3p_poi` được đổi thành `google` trước khi tra từ điển. Nguồn: `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` cell `b1entitybuild` (hàm `build`); `mapping_gld_srv_poi_amenity.md` §0.
- H1.6. Mỗi dòng của hai bảng từ điển hiện giữ đồng thời hai vai trò: khóa tra theo giá trị raw của nguồn (`place_type`, `amenity_raw`) và giá trị chuẩn kèm nhãn (`business_category`, `business_category_vi`, `amenity`, `amenity_en`, `amenity_vi`). Nguồn: H1.1, H1.2.

### H2. Luồng đọc và ghi hai bảng từ điển (grep `notebooks/`, `tests/`, `sql/`, `pipelines/`, `scripts/`)

`sql/`, `pipelines/`, `scripts/`: no consumer found (grep `ref_dictionary_(amenities|place_type)` không có kết quả).

Luồng đọc `ref_dictionary_place_type`:

- H2.1. `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb`, cell `b1entitybuild`, `SPEC.inputs["dict"]`, ghi `lh_vv_silver.dbo.slv_poi_entity_non_enrich`.
  - Cột dùng: `source_name`, `place_type`, `is_active`, `business_sector`, `business_category`, `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`.
  - Hàm `build`: lọc `is_active = true`; `ConfigError` khi thiếu `category_group` hoặc khi năm cột ước tính thiếu hoặc sai kiểu (`int`, `int`, `int`, `string`, `string`); `QualityGateError` khi có dòng active thiếu `category_group`.
  - Hàm `_google`: lọc `source_name = google`; khóa join là `lower(trim(place_type))` với `lower(trim(primary_type))`, rồi với từng phần tử `types_json` (lấy phần tử khớp đầu theo vị trí); `place_type` google trùng thì `QualityGateError`; không khớp thì `other` / `other` / NULL / `Other`.
  - Hàm `_partner`: lọc `source_name = partner`; khóa join là `place_type` = `primary_type` khớp đúng chữ, trong đó `primary_type` là giá trị đầu tiên của khóa `main_category` trong khối `amentities`; `category_group` suy ra qua hai bước trên toàn bộ từ điển (`place_type` → tập `business_category`, rồi dòng `google` cùng `business_category` → `category_group`); mơ hồ ở một trong hai bước thì `QualityGateError`.
  - Vỡ khi bảng đổi: đổi tên, bỏ hoặc đổi kiểu bất kỳ cột trên; bỏ `source_name`; đổi ngữ nghĩa `place_type` hoặc `category_group`; có khóa trùng.
- H2.2. Cạnh ctrl `ref_dictionary_place_type` → `slv_poi_entity_non_enrich` trên `PL_VV_TRANS_SLV_TO_ENR_15M`, `load_mode = RECOMPUTE`: `NB_SETUP_INITIAL_DDL` cell `init_seed_ctrl`; `NB_SETUP_POI_ENTITY` (ghi cạnh và cạnh `RETIRE` tới `slv_poi_entity`); `NB_CREATE_DDL` (`NODE_EDGES`); `docs/context/CTRL_TABLES_CONTEXT.md` mục `PL_VV_TRANS_SLV_TO_ENR_15M`. Vỡ khi đổi tên bảng: cạnh và `SPEC.inputs` trỏ sai.

Luồng đọc `ref_dictionary_amenities`:

- H2.3. `notebooks/NB_SLV_POI_AMENITY.ipynb`, cell `d1amenbuild`, `SPEC.inputs["dict"]`, ghi `lh_vv_silver.dbo.slv_poi_amenity`.
  - Cột dùng: `source_name`, `is_active`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`.
  - Nhánh google (hàm `build`): `ConfigError` khi `service_flags` hoặc `amenity_en` không phải `string`. Bộ (`business_sector`, `amenity_group`, `amenity_raw`) của các dòng google active phải bằng đúng tập ghim trong cell `d1amenmatch` (`FLAG_MATCH` | `TYPE_MATCH` | `JSON_MATCH`); thiếu hoặc thừa một dòng thì `QualityGateError`. Điều kiện khớp được suy từ chính chuỗi `amenity_raw` (`resolve_condition`). Join với dữ liệu theo `business_sector` cộng đường dẫn và giá trị cờ hoặc phần tử `types_json`.
  - Nhánh partner (hàm `_partner_rows`): lọc `source_name = partner`, `is_active = true`; left join theo `trim(amenity_raw)` với nhãn lấy từ `amentities.facilities.specialty_tags`; không lọc theo `business_sector`; một nhãn khớp nhiều dòng từ điển thì `QualityGateError`; không khớp vẫn ghi với `amenity_group = specialty_tags` và bốn cột nhãn NULL.
  - Vỡ khi bảng đổi: thêm, bớt hoặc sửa bất kỳ dòng google nào mà không sửa tập ghim trong notebook thì node dừng; đổi tên hoặc kiểu cột; đổi dạng chuỗi `amenity_raw`; trùng `amenity_raw` partner.
- H2.4. `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` (cell `gilconst` khai `DICT_FQ`, cell `gilmain` đọc) và `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (cell `lgpconst`, `lgpmain`). Cột dùng: `is_active`, `source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`. Inner join theo `source_name`, `lower(trim(business_sector))`, và token khớp `amenity_raw` hoặc `amenity_en` hoặc `amenity_vi`, hoặc đường dẫn khớp `amenity_raw` khi token là `true`. Đích: `gld_srv_poi_amenity` / `gld_init_srv_poi_amenity`. Chạy tay, không pipeline nào đọc hoặc ghi (`docs/context/mapping_legacy_gold_to_gld_srv.md` §4 và đoạn cuối). Vỡ khi bảng đổi: thiếu bảng thì dừng ở kiểm tra tồn tại; đổi cột thì join và `select` lỗi.
- H2.5. Cạnh ctrl `ref_dictionary_amenities` → `slv_poi_amenity` trên `PL_VV_TRANS_SLV_TO_ENR_15M`, `RECOMPUTE`: `NB_SETUP_INITIAL_DDL` cell `init_seed_ctrl`; `NB_SETUP_POI_AMENITY`; `NB_SETUP_POI_ENTITY`; `NB_CREATE_DDL` (`NODE_EDGES`, cell kiểm tra ba cạnh `STD`); `CTRL_TABLES_CONTEXT.md` cùng mục.

Luồng ghi và DDL:

- H2.6. `NB_SETUP_INITIAL_DDL`: DDL ở `init_tables`; seed ở `init_seed_place_type`, `init_seed_amenity`; ghi ở `init_seed_write` (`MERGE` insert-only theo khóa H1.1, H1.2; có bước so dòng seed lệch với dòng đang có).
- H2.7. `NB_SETUP_POI_ENTITY`: `CREATE TABLE IF NOT EXISTS` và `MERGE` seed `ref_dictionary_place_type`. `NB_SETUP_POI_AMENITY`: `CREATE TABLE IF NOT EXISTS` và `MERGE` seed `ref_dictionary_amenities`.
- H2.8. `NB_CREATE_DDL`: cell patch thêm `category_group` và backfill dòng NULL cho `ref_dictionary_place_type`; cell thêm năm cột ước tính; cell thêm `service_flags` cho `ref_dictionary_amenities`.

Test ghim hợp đồng:

- H2.9. `tests/test_poi_entity_contract.py` (DDL, seed `MERGE`, cạnh, `"dict": "ref_dictionary_place_type"`); `tests/test_poi_amenity_contract.py` (DDL, cạnh, `"dict": "ref_dictionary_amenities"`); `tests/test_initial_ddl_contract.py`; `tests/test_enr_poi_contract.py`; `tests/test_poi_media_amenity_contract.py`; `tests/test_legacy_gold_poi_init_contract.py`; `tests/test_gld_init_legacy_poi_sandbox_contract.py`. Đổi tên bảng, cột hoặc cạnh thì các test này fail.

Hậu duệ gián tiếp (không đọc từ điển, nhưng nhận cột lấy từ từ điển):

- H2.10. `slv_poi_amenity` → `gld_srv_poi_amenity` (bản 1-1, `OUT_COLS`) → `apps.srv_poi_amenity` → `GET /api/v1/pois/{poi_id}/amenities`, các trường JSON lấy từ `amenity_group`, `amenity`, `amenity_en`, `amenity_vi`, `service_flags`. Nguồn: `mapping_gld_srv_poi_amenity.md` §1.
- H2.11. `gld_enr_poi_info` đọc `slv_poi_entity_non_enrich` và `slv_poi_amenity` trong cùng `PL_VV_TRANS_SLV_TO_ENR_15M`. Nguồn: `CTRL_TABLES_CONTEXT.md` cùng mục. `slv_poi_amenity` lấy `business_sector` google từ `slv_poi_entity_non_enrich`, tức từ dòng `ref_dictionary_place_type` đã khớp (`01_DATA_MODEL.md` §6 dòng N7).

### H3. Bản nháp `amenity_design.md`

- H3.1. §1: hai bảng `amenity` (grain một giá trị enum, PK `amenity_id`) và `amenity_i18n` (grain `amenity_id` × `lang`, PK (`amenity_id`, `lang`)). Mỗi `amenity_id` có đủ `vi`, `en`, `ko`.
- H3.2. Đầu tài liệu và §2: nguồn là 11 file JSON schema; đây là từ điển khai báo trong schema, "chưa gắn với POI nào". Đường dẫn ghi `amentity 2/amentity/`; trong repo các file nằm ở `docs/context/master-data-amentity/amentity/`.
- H3.3. §3: khóa nghiệp vụ (`business_sector`, `category_group_code`, `amenity_group_code`, `amenity_code`); `amenity_id` = `uuid_format(md5(concat_ws(...)))` của bốn cột đó; có cột `enum` giữ giá trị gốc ("giá trị payload lưu"). Cột kỹ thuật `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` "theo chuẩn repo".
- H3.4. §2 ghi tổng 412 dòng `amenity`; §3 ghi "đã kiểm tra trên 416 dòng".
- H3.5. §2 và §6: bảng `amenity` chứa cả các `amenity_group_code` mang nghĩa phân loại cơ sở (`main_category` của bốn ngành, `main_cuisine`, `business_category`, `business_model`, `business_type`, `vehicle_types`, `core_competency`) lẫn nhóm tiện ích.
- H3.6. §2: file `other` cho `category_group_code` = `ggmap_amentities`, 158 dòng, `amenity_group_code` trùng `category_group_code`.
- H3.7. §4: `amenity_i18n` lặp `business_category`, `category_group`, `amenity_group` trên mọi giá trị cùng ngành / nhóm / field, "để một lần join là đủ nhãn".
- H3.8. §9: `business_sector` lấy từ tên file `accomodation` (sai chính tả) và đi vào `amenity_id`; tên khóa `ggmap_amentities` cũng sai chính tả; khóa có thể trùng nếu sau này có field cùng tên ở cấp trung gian đã bỏ.
- H3.9. Grep toàn bộ `amenity_design.md` và `policy_design.md`: không có chữ nào về PostgreSQL, Web Portal, Copy Data Activity, lakehouse đích, `ref_dictionary_amenities`, `ref_dictionary_place_type`, place type, hay mapping với giá trị raw của `google` / `partner`. Chỗ duy nhất nhắc bảng nền tảng là `policy_design.md` §2 (`slv_poi_entity_non_enrich`).
- H3.10. Bản nháp không có cột `source_name`, `amenity_raw`, `service_flags`, `is_active`, và không có nhãn dạng cột `amenity_en` / `amenity_vi` (nhãn nằm theo dòng `lang`).

### H4. Bản nháp `policy_design.md`

- H4.1. §1: bốn bảng `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`; số dòng 108 / 324 / 81 / 243. Tách hai cấp vì phần lớn field policy không có enum.
- H4.2. §3: `policy_field` có các cột mô tả quy tắc nhập: `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex`.
- H4.3. §2: bỏ `operating_hours` và `holiday_exceptions` của sáu ngành (151 field) với lý do giờ mở cửa và ngày đặc biệt của partner đã vào `slv_poi_entity_non_enrich`; bỏ `f_n_b.menu`.
- H4.4. `NB_SLV_POI_ENTITY_NON_ENRICH` cell `b1entitybuild` (hàm `_partner`) đọc `$.policies.operating_hours` và `$.policies.holiday_exceptions` từ khối `amentities` vào `opening_hours_text` và `holiday_exceptions`; `01_DATA_MODEL.md` §6 dòng N6 ghi cùng nội dung.
- H4.5. §2: bỏ các cấp giữa (`penalty`, `rules`, `item`, `items`); §11 ghi hệ quả mất nhãn cấp giữa và cần `is_repeated` cùng `policy_group` để hiểu ngữ cảnh.
- H4.6. §11: nhãn thiếu trong file nguồn (`category_group` NULL cho `attraction`; bốn field `policy_field` NULL; enum dạng mảng không có nhãn dịch); hàm validate cấp nhóm không vào bảng; đơn vị lệch ở `free_cancellation_hours` của hai ngành, "cần xác nhận với bên schema"; cùng mã khác nghĩa giữa các ngành.
- H4.7. Tham chiếu chéo lệch trong tài liệu: §4 ghi "(mục 10)" cho bốn field thiếu nhãn nhưng danh sách nằm ở §11; §8 ghi "regex đầy đủ ở ví dụ mục 9" nhưng ví dụ có regex nằm ở §10.
- H4.8. Không có luồng nào trong `notebooks/`, `sql/`, `pipelines/`, `scripts/`, `tests/` được grep ở H2 đọc dữ liệu policy qua hai bảng từ điển; hai bảng từ điển hiện hành không có cột policy (H1.1, H1.2).

### H5. Giá trị `business_sector` giữa bản nháp và code

- H5.1. Bản nháp dùng `accomodation` làm `business_sector` (H3.8; `policy_design.md` §2, §11).
- H5.2. Tập ghim `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` trong `NB_SLV_POI_AMENITY` cell `d1amenmatch` dùng `accommodation`, và join với dữ liệu theo `business_sector` (H2.3).

### H6. Trạng thái quyết định

- H6.1. `decision.md` §Quyết định hiện hành chỉ có D-01 (ngoại lệ model) và D-02 (phạm vi). Chưa có quyết định nào về năm điểm thảo luận. `task-state.yaml`: `status: triage`, `gates.architecture: pending`, `evidence_required: false`.
- H6.2. `requirements-analysis.md` không tồn tại trong thư mục task.

## Khoảng trống hoặc nguyên nhân

- G1 (từ H1.3, H1.4, H2.6–H2.8): nguyên nhân của việc phải sửa tay là hai bảng từ điển được seed cứng trong notebook với `MERGE` insert-only; sửa một dòng đã có đòi hỏi sửa tay hoặc DROP và init lại, kéo theo DROP cả bảng gold và bảng `apps` (H1.3).
- G2 (từ H3.9): bản nháp im lặng về toàn bộ ranh giới điểm 1. Luồng "PostgreSQL portal → Copy Data Activity → thay từ điển" chỉ có trong `request.md` §Scope, không có trong hai file nháp. Không file nào nêu: bảng nháp nào là bảng PostgreSQL, tên và lakehouse / lớp của bảng đích trong Fabric, cách nạp (toàn bộ hay tăng dần), bảng nào thay hai bảng từ điển.
- G3 (từ H3.3, H1.4): cột kỹ thuật `ingestion_ts`, `row_hash` "theo chuẩn repo" và công thức `uuid_format(md5(...))` là quy ước phía Fabric, trong khi `request.md` đặt bảng master ở PostgreSQL. Bản nháp không nói bảng mô tả là bảng portal, bảng Fabric, hay cả hai, và không nói hệ nào sinh `amenity_id`.
- G4 (từ H3.9, H3.10, H1.6, H2.1, H2.3): bản nháp im lặng về lớp mapping của điểm 2. Từ điển hiện hành vừa là khóa tra raw vừa là giá trị chuẩn (H1.6); bản nháp chỉ có phần giá trị chuẩn và nhãn, không có `source_name`, `amenity_raw`, `place_type`. Không có tên bảng mapping nào trong bản nháp để giữ.
- G5 (từ H3.9, H3.5, H2.1): bản nháp không có thiết kế place type. Các field phân loại (`main_category` và tương tự) nằm trong bảng `amenity`. Luồng hiện hành lại dùng `main_category` của partner làm `primary_type` để tra `ref_dictionary_place_type` (H2.1). Bản nháp không nói bảng nào thay `ref_dictionary_place_type`.
- G6 (từ H1.1, H1.2, H3.10, H2.1, H2.3, H2.10): các cột luồng hiện hành đang đọc không có chỗ trong bản nháp: `category_group` (nghĩa hiện hành, khác `category_group` nhãn của `amenity_i18n`), năm cột ước tính, `service_flags`, `is_active`, và nhãn dạng cột `amenity_en` / `amenity_vi` mà API đang trả.
- G7 (từ H2.3): điều kiện khớp amenity google không chỉ nằm trong bảng từ điển mà còn ghim cứng trong notebook; thêm một dòng google vào từ điển mà không sửa notebook thì node dừng. Mục tiêu "không sửa tay" vì vậy không đạt được chỉ bằng việc đổi nguồn của bảng từ điển; bản nháp im lặng về phần này.
- G8 (từ H5.1, H5.2, H3.8): `business_sector` trong bản nháp (`accomodation`) lệch với giá trị code đang dùng để join (`accommodation`). Bản nháp đã tự cảnh báo phải quyết trước lần nạp đầu vì giá trị này đi vào mọi ID.
- G9 (từ H3.4, H4.7, H3.2): bản nháp tự mâu thuẫn ở số dòng kiểm tra (412 và 416), ở ba tham chiếu mục, và ở đường dẫn nguồn JSON.
- G10 (từ H4.2, H4.8, H4.3, H4.4): phần policy mô tả quy tắc nhập liệu của form (`data_type`, `item_type`, `format`, `validate_regex`, `default_value`, `is_required`, `is_repeated`) và không có luồng Fabric nào hiện đọc nó qua hai bảng từ điển. Bản nháp không nêu ai dùng bốn bảng policy. `operating_hours` và `holiday_exceptions` đã bị bản nháp loại, trong khi giá trị của chúng đang đi theo dữ liệu vận hành của từng POI (H4.4).
- G11 (từ H4.5, H4.6): bản nháp tự ghi nhận các điểm chưa đủ để implement: mất nhãn cấp giữa, nhãn NULL, đơn vị `free_cancellation_hours` chưa xác nhận, hàm validate cấp nhóm không có chỗ lưu.
- G12 (từ H2.1–H2.11, H1.3): bản nháp im lặng về điểm 5: không nêu hai bảng từ điển giữ tên và schema hay bị thay, luồng nào phải sửa theo, và hành vi thay thế (thứ tự cutover, xử lý dòng đã có trong `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`).
- G13 (từ H3.6, H1.5): bản nháp có nhóm `ggmap_amentities` (158 dòng) nhưng không nêu quan hệ của nó với các dòng `source_name = google` trong hai bảng từ điển.

## Đối tượng bị ảnh hưởng

Bảng:

- `lh_vv_silver.dbo.ref_dictionary_place_type`, `lh_vv_silver.dbo.ref_dictionary_amenities` (đối tượng bị thay hoặc đổi).
- `lh_vv_silver.dbo.slv_poi_entity_non_enrich`, `lh_vv_silver.dbo.slv_poi_amenity` (đọc trực tiếp).
- `lh_vv_gold.dbo.gld_srv_poi_amenity`, `lh_vv_gold.enr.gld_enr_poi_info`, `apps.srv_poi_amenity` (hậu duệ gián tiếp).
- `gld_init_srv_poi_amenity` và bản init legacy của `gld_srv_poi_amenity` (chạy tay).
- Bảng nháp chưa có vị trí vật lý: `amenity`, `amenity_i18n`, `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`.
- Bảng ctrl: `ctrl_mng_pipeline_config` (hai cạnh từ điển trên `PL_VV_TRANS_SLV_TO_ENR_15M`).

Notebook:

- Đọc: `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`.
- Ghi / DDL: `NB_SETUP_INITIAL_DDL`, `NB_CREATE_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY`.

Cấu hình: cạnh `ref_dictionary_place_type` → `slv_poi_entity_non_enrich` và `ref_dictionary_amenities` → `slv_poi_amenity` (`RECOMPUTE`); tập ghim `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` trong `NB_SLV_POI_AMENITY`. Pipeline: `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_1H`. Chưa có pipeline Copy Data Activity nào cho master data trong `pipelines/` (grep không có kết quả cho hai bảng từ điển).

Test: `tests/test_poi_entity_contract.py`, `tests/test_poi_amenity_contract.py`, `tests/test_initial_ddl_contract.py`, `tests/test_enr_poi_contract.py`, `tests/test_poi_media_amenity_contract.py`, `tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py`.

Consumer ngoài nền tảng: API `GET /api/v1/pois/{poi_id}/amenities`; Web Portal (chủ master data theo `request.md`).

Tài liệu phải cập nhật theo khi thiết kế khóa: `01_DATA_MODEL.md` §6 và §6.1, `03_OPERATOR_GUIDE.md` (bảng grain, §2.9, §2.10), `mapping_gld_srv_poi_amenity.md`, `mapping_legacy_gold_to_gld_srv.md` §4, `CTRL_TABLES_CONTEXT.md`, `02_NAMING_CONVENTION.md` §1 (nếu có tiền tố hoặc nguồn mới).

Trong task này (D-02) không đối tượng nào ở trên bị sửa ngoài hai file nháp.

## Câu hỏi

Mỗi câu ghi: câu hỏi; phương án bản nháp đang giữ; hệ quả ngắn.

Điểm 1 — ranh giới portal / Fabric / thay từ điển

1. Sáu bảng nháp (`amenity`, `amenity_i18n`, `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`) có phải đều là bảng của PostgreSQL Web Portal không? Bản nháp: im lặng (`amenity_design.md` §1, `policy_design.md` §1); `request.md` §Scope nói master tạo ở PostgreSQL portal. Hệ quả: nếu là bảng portal thì cột `ingestion_ts`, `row_hash` và công thức `uuid_format(md5(...))` cần được xác nhận là thuộc portal hay chỉ thuộc bản sao Fabric.
2. PostgreSQL chứa master data có phải cùng database partner mà nền tảng đang extract thành `slv_pn_*` không, hay là database khác? Bản nháp: im lặng. Hệ quả: quyết định tiền tố và nguồn của bảng đích trong Fabric theo `02_NAMING_CONVENTION.md` §1.
3. Copy Data Activity ghi các bảng master vào lakehouse và lớp nào (`lh_vv_bronze`, `lh_vv_silver`), với tên bảng theo tiền tố nào? Bản nháp: im lặng. Hệ quả: `02_NAMING_CONVENTION.md` §1 chưa có quy tắc cho raw nạp bằng Copy Data Activity và ghi rõ không suy ra thêm tên raw; đây là quy ước mới cần người dùng chốt.
4. Copy Data Activity nạp toàn bộ mỗi lần hay tăng dần, và dòng bị xóa ở portal được biểu diễn thế nào (`deleted_at`)? Bản nháp: chỉ có cột `deleted_at` trong nhóm cột kỹ thuật (`amenity_design.md` §3). Hệ quả: quyết định hành vi khi amenity hoặc place type bị gỡ ở portal đối với dòng đã ghi ở `slv_poi_amenity` và hậu duệ.
5. Hệ nào sinh `amenity_id`, `policy_field_id`, `policy_enum_id`: portal hay Fabric? Bản nháp: công thức md5 trên khóa nghiệp vụ (`amenity_design.md` §3, `policy_design.md` §3, §5). Hệ quả: nếu portal sinh thì đổi nhãn `enum` làm đổi ID (`amenity_design.md` §9); nếu Fabric sinh thì portal cần khóa riêng.
6. Lần nạp đầu của master lấy từ 11 file JSON hay từ dữ liệu portal đã có? 11 file JSON còn là nguồn sau lần nạp đầu không? Bản nháp: nguồn là 11 file JSON (`amenity_design.md` đầu tài liệu). Hệ quả: xác định ai là chủ sau khi nạp; `request.md` giữ JSON là tài liệu đầu vào không sửa.
7. Bảng nào thay `ref_dictionary_amenities` và bảng nào thay `ref_dictionary_place_type`? Hai tên bảng hiện hành được giữ (đổi nguồn nạp) hay bị thay bằng bảng mới? Bản nháp: im lặng. Hệ quả: giữ tên và cột thì các luồng H2 ít đổi; đổi tên hoặc cột thì mọi đối tượng ở mục Đối tượng bị ảnh hưởng phải sửa theo.

Điểm 2 — lớp mapping raw → master

8. Lớp mapping giữa giá trị raw của nguồn (`google` gồm cả `sgm`, `partner`) và master nằm ở đâu: do portal quản lý trong PostgreSQL, hay do nền tảng giữ trong Fabric? Bản nháp: im lặng, không có bảng mapping nào. Hệ quả: nếu mapping ở lại Fabric dạng seed thì mục tiêu "không sửa tay" chỉ đạt cho phần master, chưa đạt cho phần mapping.
9. Lớp mapping tên là gì và grain ra sao cho amenity và cho place type? Bản nháp: im lặng, không có tên nháp để giữ. Hệ quả: khóa hiện hành là (`source_name`, `place_type`) và (`source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`); người dùng cần nêu khóa của mapping mới.
10. Điều kiện khớp amenity google hiện ghim trong `NB_SLV_POI_AMENITY` (`FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`) có chuyển thành dữ liệu do portal quản lý không, hay tiếp tục ghim trong notebook? Bản nháp: im lặng. Hệ quả: nếu vẫn ghim thì thêm amenity google ở portal vẫn cần sửa notebook, nếu không node dừng.
11. Nhóm `ggmap_amentities` của file `other` (158 dòng) là giá trị master hay là danh sách giá trị raw của google? Bản nháp: là dòng `amenity` với `business_sector = other` (`amenity_design.md` §2). Hệ quả: quyết định nó thuộc bảng master hay thuộc lớp mapping.
12. Ngoài `google` (gồm `sgm`) và `partner`, có nguồn nào khác phải có mapping không? Repo chỉ cho thấy hai giá trị `source_name` này trong code đọc từ điển (H1.5). Bản nháp: im lặng. Hệ quả: xác định tập `source_name` của lớp mapping.
13. Nhãn partner khớp master theo cột nào: `enum` gốc, `amenity_code`, hay nhãn `vi`? Bản nháp: `enum` là "giá trị payload lưu" (`amenity_design.md` §3). Luồng hiện hành khớp `trim(amenity_raw)` với nhãn trong `specialty_tags` và khớp `place_type` đúng chữ với `main_category`. Fact cần có trước khi chốt: giá trị thật trong `amentities.facilities.specialty_tags` và `main_category` của `slv_pn_business_service_i18ns` (`locale = 'vi'`) là `enum` gốc hay nhãn dịch. Probe: liệt kê giá trị phân biệt của hai đường dẫn đó và so với cột `enum` của bản nháp; không đoán.

Điểm 3 — các chỗ tách bảng

14. Giữ tách `amenity` và `amenity_i18n` (mã riêng, nhãn theo dòng `lang`)? Bản nháp: tách (`amenity_design.md` §1). Hệ quả: luồng hiện hành và API đọc nhãn dạng cột `amenity_en`, `amenity_vi`; giữ tách thì cần bước xoay nhãn ở phía thay từ điển; `ko` hiện không có cột đích.
15. Giữ việc lặp `business_category`, `category_group`, `amenity_group` trên mọi dòng `amenity_i18n` thay vì tách bảng nhãn ngành / nhóm / field? Bản nháp: lặp, "một lần join là đủ nhãn" (`amenity_design.md` §4). Hệ quả: sửa nhãn một ngành hoặc nhóm phải sửa nhiều dòng; tách thì thêm bảng.
16. Giữ tách bốn bảng policy (`policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`)? Bản nháp: tách (`policy_design.md` §1). Hệ quả: phụ thuộc câu 20 (policy có ở lại master hay không).
17. Giữ amenity và policy là hai nhóm bảng riêng dù dùng chung cấp `business_sector` và `category_group_code`? Bản nháp: riêng (`policy_design.md` §1, §2). Hệ quả: nhãn ngành `business_category` lặp ở cả `amenity_i18n` và `policy_field_i18n`.
18. Place type có bảng master riêng, hay là các dòng `amenity` có `amenity_group_code` mang nghĩa phân loại (`main_category` và các field tương tự ở H3.5)? Bản nháp: nằm trong `amenity` (`amenity_design.md` §2, §6); không có bảng place type. Hệ quả: `ref_dictionary_place_type` hiện tra theo `main_category` của partner; nếu gộp trong `amenity` thì phải nêu `amenity_group_code` nào là place type của từng ngành.
19. Các cột hiện hành không có trong bản nháp thuộc về đâu: `category_group` (nghĩa hiện hành), `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `service_flags`, `is_active`? Bản nháp: im lặng. Phương án cần người dùng chọn cho từng cột: vào master ở portal, ở lại Fabric ngoài master, hoặc bỏ. Hệ quả: `NB_SLV_POI_ENTITY_NON_ENRICH` dừng với `ConfigError` nếu thiếu `category_group` hoặc năm cột ước tính; `service_flags` đang ra API.

Điểm 4 — policy

20. Bốn bảng policy có thuộc master data cần chuyển sang Fabric không, hay chỉ là cấu hình form của portal? Ai ở phía Fabric đọc chúng? Bản nháp: là từ điển chính sách (`policy_design.md` §1); không nêu consumer. Hệ quả: repo hiện không có luồng nào đọc dữ liệu policy qua hai bảng từ điển (H4.8); nếu không có consumer Fabric thì Copy Data Activity không cần mang phần này.
21. `data_type` và `item_type`: giữ trong master, chuyển ra dữ liệu vận hành ngoài master, hay bỏ? Bản nháp: giữ trong `policy_field` (`policy_design.md` §3). Hệ quả: đây là quy tắc nhập của form; giữ thì portal phải duy trì cùng schema form.
22. `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex`: giữ trong master, chuyển ra ngoài, hay bỏ, cho từng cột? Bản nháp: giữ cả sáu (`policy_design.md` §3). Hệ quả: `is_repeated` đang được bản nháp dùng để bù việc bỏ cấp giữa (§11); bỏ nó thì mất ngữ cảnh của field lặp.
23. `operating_hours` và `holiday_exceptions`: giữ ngoài master như bản nháp, đưa vào master, hay bỏ hẳn khỏi thiết kế? Bản nháp: bỏ khỏi bảng policy, 151 field (`policy_design.md` §2). Hệ quả: giá trị theo POI vẫn đi qua `slv_poi_entity_non_enrich` (`opening_hours_text`, `holiday_exceptions`); ngoài master thì định nghĩa field của hai khối này không có ở đâu trong thiết kế.
24. `f_n_b.menu` bị loại có đúng ý không? Bản nháp: bỏ (`policy_design.md` §2). Hệ quả: menu không có trong master lẫn policy.
25. Giá trị policy theo từng POI (ví dụ field bool, số, giờ) có trong phạm vi task này hay để task sau? Bản nháp: "chưa gắn với POI nào" (`policy_design.md` đầu tài liệu). Hệ quả: nếu ngoài phạm vi, tài liệu chuẩn phải ghi rõ phần để lại theo tiêu chí chấp nhận của `request.md`.
26. Hàm validate cấp nhóm và nhãn cấp giữa (`penalty`, `rules`) bị bỏ: chấp nhận mất, hay cần chỗ lưu? Bản nháp: bỏ, ghi ở lưu ý (`policy_design.md` §2, §11). Hệ quả: field như `before_days` chỉ còn nhãn ngắn; quy tắc kiểm tra cấp nhóm không có trong master.
27. Các nhãn NULL (`category_group` của `attraction`, bốn field thiếu `policy_field`, enum dạng mảng không có nhãn dịch): chấp nhận NULL, hay portal phải bổ sung trước khi nạp? Bản nháp: cho phép NULL (`policy_design.md` §4, §11). Hệ quả: cột nhãn nullable ở master.
28. Đơn vị của `free_cancellation_hours` ở `spa_n_wellness` và `transport_on_demand` là giờ hay phút? Bản nháp: chưa xác nhận, "cần xác nhận với bên schema" (`policy_design.md` §11). Hệ quả: mã và nhãn lệch nhau đi vào master nếu không chốt.

Điểm 5 — tác động lên luồng đọc từ điển

29. Hành vi thay thế mong muốn là gì: hai bảng từ điển được nạp lại từ master theo lịch, hay các node đọc thẳng bảng master / mapping mới và hai bảng từ điển bị gỡ? Bản nháp: im lặng. Hệ quả: phương án đầu giữ cạnh ctrl và `SPEC.inputs` hiện hành; phương án sau đổi cạnh, `SPEC.inputs`, DDL và bảy file test ở H2.9.
30. Khi master đổi, dòng đã ghi ở `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` được xử lý thế nào? Hiện hành: đổi seed phải DROP ba đối tượng rồi init lại (`mapping_gld_srv_poi_amenity.md` §1). Bản nháp: im lặng. Hệ quả: nếu vẫn cần DROP thì thay đổi ở portal không tự tới API.
31. Hợp đồng API `GET /api/v1/pois/{poi_id}/amenities` (`amenity_code`, `amenity_label_en`, `amenity_label_vi`, `service_flags`, `amenity_group`) có giữ nguyên không, và `amenity_code` trả ra là `amenity_code` của master mới hay giá trị `amenity` hiện hành? Bản nháp: im lặng; quy tắc `amenity_code` của bản nháp (`amenity_design.md` §5, thay `&` bằng ` n `) khác quy tắc U-1 hiện hành (`mapping_gld_srv_poi_amenity.md` §0: NFKD, tách camelCase). Hệ quả: mã amenity trả cho client có thể đổi; khóa (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) của `slv_poi_amenity` và `gld_srv_poi_amenity` chịu ảnh hưởng nếu `amenity_group` đổi giá trị.
32. `business_sector` dùng chính tả nào: `accomodation` như bản nháp, hay `accommodation` như code hiện hành? Bản nháp: `accomodation`, kèm cảnh báo sửa trước lần nạp đầu (`amenity_design.md` §9, `policy_design.md` §11). Hệ quả: giá trị này đi vào mọi ID của ngành và là khóa join trong `NB_SLV_POI_AMENITY`; hai phía lệch nhau thì không dòng nào của ngành này khớp. Fact cần có nếu người dùng muốn căn theo dữ liệu: giá trị `business_sector` thật trong `slv_pn_business_services` và trong `ref_dictionary_place_type`. Probe: liệt kê giá trị phân biệt của `business_sector` ở hai bảng đó.
33. Tên khóa `ggmap_amentities` (sai chính tả, đi vào `category_group_code`) giữ nguyên hay sửa trước lần nạp đầu? Bản nháp: giữ, có ghi chú (`amenity_design.md` §9). Hệ quả: sửa sau lần nạp đầu làm đổi toàn bộ ID của nhóm này.
34. Hai notebook init legacy chạy tay (`NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI`) có phải theo model mới không, hay được để lại với từ điển cũ vì chỉ chạy một lần? Bản nháp: im lặng. Hệ quả: nếu `ref_dictionary_amenities` bị gỡ hoặc đổi cột thì hai notebook này dừng ở kiểm tra tồn tại bảng hoặc lỗi join.
35. Bước suy `category_group` của partner hiện dựa vào dòng `google` cùng `business_category` trong `ref_dictionary_place_type` (H2.1). Quy tắc này còn giữ khi từ điển được thay không? Bản nháp: im lặng. Hệ quả: nếu master không mang dòng google và `category_group` nghĩa hiện hành thì `slv_poi_entity_non_enrich` không tính được cột này cho partner.

Mâu thuẫn nội tại của bản nháp

36. Số dòng `amenity` là 412 (`amenity_design.md` §2) hay 416 (§3, câu "đã kiểm tra trên 416 dòng")? Bản nháp: cả hai con số. Hệ quả: tài liệu chuẩn chỉ được giữ một số; đếm lại từ 11 file JSON là việc kiểm tra tài liệu đầu vào, không phải dữ liệu runtime.
37. Đường dẫn nguồn JSON trong tài liệu chuẩn ghi là `docs/context/master-data-amentity/amentity/` thay cho `amentity 2/amentity/`, và ba tham chiếu mục lệch ở `policy_design.md` (§4 trỏ "mục 10", §8 trỏ "mục 9") được sửa theo vị trí thật: người dùng đồng ý chứ? Bản nháp: giữ đường dẫn và số mục cũ. Hệ quả: chỉ sửa tham chiếu, không đổi thiết kế.
38. Khóa `amenity_id` bỏ cấp trung gian (`classification`) nên có thể trùng khi schema thêm field cùng tên (`amenity_design.md` §9). Người dùng chấp nhận rủi ro này hay muốn cấp trung gian có mặt trong khóa? Bản nháp: bỏ cấp trung gian, ghi nhận rủi ro. Hệ quả: đổi khóa sau lần nạp đầu làm đổi ID.
