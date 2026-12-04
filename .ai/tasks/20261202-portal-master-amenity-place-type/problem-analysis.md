# Problem analysis — 20261202-portal-master-amenity-place-type

## Phạm vi

- Task gốc: `20261202-portal-master-amenity-place-type` ("Portal-owned amenity and place-type master data"), `status: triage`, `complexity: high`, `risk_level: high`, hệ thống trong phạm vi: `web-portal-postgresql`, `lh_vv_bronze`, `lh_vv_silver`, `lh_vv_gold`, `serving-postgresql` (`task-state.yaml`, khối `task`, `classification`, `scope.systems`).
- Câu hỏi được phân tích: hiện trạng của `ref_dictionary_amenities` và `ref_dictionary_place_type` là gì, bản nháp tại `docs/context/master-data-amentity/` phủ được và không phủ được phần nào của hiện trạng đó, và hướng người dùng đang nghiêng (bảng master trên PostgreSQL của Web Portal, tích hợp bằng Copy Data Activity, thay hai bảng `ref_dictionary_*`) còn thiếu dữ kiện nào để đánh giá.
- Trạng thái quyết định: `D-DRAFT` trong `decision.md` §"Quyết định hiện hành" ghi "Chưa chấp nhận"; bản nháp chỉ là đầu vào tranh luận, gồm bốn chủ đề: tách hay gom bảng, phạm vi policy, tên `amenity_raw`, Copy Data Activity. Tài liệu này không coi bất kỳ nội dung nào của bản nháp là đã chốt.
- `requirements-analysis.md` không tồn tại trong thư mục task tại thời điểm viết.
- Tài liệu này chỉ phân tích bài toán. Không đề xuất giải pháp, không thiết kế bảng. Việc "thách thức góc nhìn" được thực hiện bằng khoảng trống có dẫn chứng và câu hỏi.

## Bài toán

Theo lời người dùng (author input):

1. Người dùng yêu cầu vấn đề được giải quyết ở mức chuyên gia và yêu cầu thách thức hoàn toàn góc nhìn của mình.
2. Hướng người dùng đang nghiêng, và yêu cầu bị thách thức toàn bộ: bảng master được thiết kế và tạo trên PostgreSQL của Web Portal; tích hợp lên Fabric bằng Copy Data Activity; dữ liệu tích hợp được xử lý và thay thế `ref_dictionary_amenities`, `ref_dictionary_place_type`.
3. Người dùng đánh giá phần policy trong `policy_design.md` lẫn nhiều thứ không phải master data, gồm `data_type`, `item_type`, và các khóa như `operating_hours`, `holiday_exceptions`.
4. Người dùng phân vân giữa tách nhiều bảng và gom bảng.

## Hiện trạng

### A. Hai bảng từ điển hiện hành

- **H-01** `ref_dictionary_place_type`: khóa (`source_name`, `place_type`); nội dung `business_sector`, `business_category`, `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`, `is_active`; 387 dòng seed gồm 328 `google` và 59 `partner` (`docs/context/01_DATA_MODEL.md` §6.1). DDL 13 cột, chỉ `source_name` và `place_type` là `NOT NULL`, có `updated_at`, không có `row_hash`, `created_at`, `deleted_at` (`notebooks/NB_SETUP_INITIAL_DDL.ipynb` cell `init_tables`).
- **H-02** `ref_dictionary_amenities`: khóa (`source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`); nội dung `amenity_en`, `amenity_vi`, `service_flags`, `is_active`, `updated_at`; 175 dòng seed gồm 101 `google` và 74 `partner`, trong đó 17 dòng `other`/`other` (`01_DATA_MODEL.md` §6.1). DDL 10 cột, sáu cột đầu `NOT NULL` (`NB_SETUP_INITIAL_DDL.ipynb` cell `init_tables`).
- **H-03** Nguồn của seed là dữ liệu viết cứng trong notebook (`SEED_ROWS`), không đọc từ bảng nguồn nào: seed place type ở cell `init_seed_place_type`, seed amenity ở cell `init_seed_amenity`, ghi ở cell `init_seed_write` (`NB_SETUP_INITIAL_DDL.ipynb`; `docs/context/03_OPERATOR_GUIDE.md` đoạn ngay dưới bảng lineage, trước §2.9). `03_OPERATOR_GUIDE.md` ghi rõ hai bảng "không có cạnh đọc bronze".
- **H-04** Ghi seed là insert-only: `_merge_place_type` và `_merge_amenities` chỉ có nhánh `WHEN NOT MATCHED THEN INSERT`; dòng đã tồn tại mà khác seed chỉ được đếm vào `drift`, không được sửa (`NB_SETUP_INITIAL_DDL.ipynb` cell `init_seed_write`). `01_DATA_MODEL.md` §6.1 ghi "Setup chỉ chèn dòng chưa có (không ghi đè sửa tay)" và đổi seed phải xóa bảng rồi init lại; `docs/context/mapping_gld_srv_poi_amenity.md` §1 ghi đổi seed thì người dùng DROP `ref_dictionary_amenities`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` rồi chạy lại init.
- **H-05** Có hơn một nơi giữ DDL và seed của cùng bảng: `notebooks/NB_SETUP_POI_ENTITY.ipynb` (cell `a1setupseed`, `a1setupddl`, `a1setupmerge`) cho `ref_dictionary_place_type`; `notebooks/NB_SETUP_POI_AMENITY.ipynb` (cell `c1setupseed`, `c1setupddl`, `c1setupmerge`) cho `ref_dictionary_amenities`; `notebooks/NB_CREATE_DDL.ipynb` cell `nonenrpy` thêm `category_group`, cell `dictseedpy` thêm năm cột ước tính và `service_flags`.
- **H-06** Nội dung seed lấy từ hai tài liệu mapping: `docs/context/3p-google/mapping_place_type.md` §1.1–§1.7 (cặp Partner Portal Enum – Google place type – nhãn VI/EN), §1.8 (`category_group` cho place type Google và cho Partner Portal Enum), §1.9.1 và §1.9.2 (khoảng thời gian và `candidate_best_time_code`, `canonical_candidate`); `docs/context/3p-google/mapping_amenities.md` §2.1–§2.4 (Partner Portal Enum – field/giá trị Google – nhãn VI/EN) và §2.5 (`service_flags`).
- **H-07** Hai bảng chứa dòng của hai nguồn. Dòng `google` không đến từ Partner Portal: `amenity_raw` của dòng google là key cờ Google hoặc key tách từ `types[]`, và điều kiện dạng `json_type in (...)` được dựng trong seed từ câu chữ của mapping (`NB_SETUP_INITIAL_DDL.ipynb` cell `init_seed_amenity`, hằng `AMENITY_JSON_TYPE`; `01_DATA_MODEL.md` §6 dòng N7).
- **H-08** Giá trị `business_sector` trong seed và trong danh sách key ghim của node viết là `accommodation` (`NB_SETUP_INITIAL_DDL.ipynb` cell `init_seed_place_type` hằng `SEED_SECTORS`; `notebooks/NB_SLV_POI_AMENITY.ipynb` cell `d1amenmatch` hằng `FLAG_MATCH`, `TYPE_MATCH`). Chuỗi `accomodation` không xuất hiện trong năm notebook `NB_SETUP_INITIAL_DDL`, `NB_SETUP_POI_AMENITY`, `NB_SETUP_POI_ENTITY`, `NB_SLV_POI_AMENITY`, `NB_SLV_POI_ENTITY_NON_ENRICH` (grep toàn repo).

### B. Node đọc từ điển và hành vi khi từ điển sai

- **H-09** `slv_poi_entity_non_enrich` (N6) đọc `ref_dictionary_place_type` qua `SPEC.inputs["dict"]`, là `required_inputs` (`notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` cell `b1entitybuild`). Nhánh google: khớp `lower(trim(place_type))` với `primary_type`, rồi phần tử đầu tiên khớp của `types_json`, không khớp thì `other` / `other` / NULL / `Other`. Nhánh partner: `primary_type` là giá trị `main_category` đọc từ khối `amentities`, khớp đúng chữ với `place_type` của dòng `source_name = partner`; `category_group` suy qua `business_category` sang nhóm của dòng google (cùng cell, hàm `_google`, `_partner`; `01_DATA_MODEL.md` §6 dòng N6).
- **H-10** Node N6 dừng, không ghi, khi từ điển vi phạm: `place_type` google trùng; `place_type` partner trùng; D3 không xác định được `category_group`; thiếu cột `category_group`; cột ước tính thiếu hoặc sai kiểu; dòng active thiếu `category_group` (`NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` cell `b1entitybuild`, các `QualityGateError` / `ConfigError`). Node chỉ lọc `is_active = true`.
- **H-11** `slv_poi_amenity` (N7) đọc `ref_dictionary_amenities` qua `SPEC.inputs["dict"]`, là `required_inputs`; grain (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) (`NB_SLV_POI_AMENITY.ipynb` cell `d1amenbuild`). Nhánh google: danh sách key hợp lệ ghim trong notebook (`FLAG_MATCH` 27, `TYPE_MATCH` 14, `JSON_MATCH` 12 theo `01_DATA_MODEL.md` §6 dòng N7); dòng google active của từ điển lệch danh sách này (thiếu hoặc thừa) thì `QualityGateError`, không ghi (cell `d1amenbuild`, hàm `build`).
- **H-12** Nhánh partner của N7 chỉ đọc `amentities.facilities.specialty_tags` của i18n `locale = 'vi'`, fallback cùng path trên `slv_pn_business_services`; left join từ điển `source_name = partner`, `is_active = true` theo `amenity_raw` đã trim, không join theo `business_sector`; một nhãn khớp nhiều dòng từ điển thì dừng; không khớp vẫn ghi với `amenity_group = specialty_tags` và bốn cột nhãn NULL (`mapping_gld_srv_poi_amenity.md` §0; `NB_SLV_POI_AMENITY.ipynb` cell `d1amenbuild`, hàm `_partner_rows`).
- **H-13** Pipeline giữ hai node là `PL_VV_TRANS_SLV_TO_ENR_15M`, chạy mỗi 15 phút, thứ tự `slv_poi_entity_non_enrich` → `slv_poi_amenity` → `gld_enr_poi_info`; hai cạnh `ref_dictionary_place_type` → `slv_poi_entity_non_enrich` và `ref_dictionary_amenities` → `slv_poi_amenity` có `load_mode = RECOMPUTE` (`docs/context/CTRL_TABLES_CONTEXT.md` §3; `AGENTS.md` §7; `NB_SETUP_INITIAL_DDL.ipynb` cell `init_seed_ctrl`).

### C. Hậu duệ tới serving

- **H-14** `gld_enr_poi_info` đọc `slv_poi_entity_non_enrich` và `slv_poi_amenity` (`CTRL_TABLES_CONTEXT.md` §3).
- **H-15** `gld_srv_poi_amenity` là bản 1-1 của `slv_poi_amenity`, cùng grain; API `GET /api/v1/pois/{poi_id}/amenities` trả `amenity_group`, `amenity_code` (= cột `amenity`), `amenity_label_en` (= `amenity_en`), `amenity_label_vi` (= `amenity_vi`), `service_flags` từ `apps.srv_poi_amenity`, không có tham số `lang` (`mapping_gld_srv_poi_amenity.md` §1). `AGENTS.md` §7: API chỉ đọc PostgreSQL `apps.srv_poi_*`; DDL gold và `NodeSpec.pk` là hợp đồng.
- **H-16** Quy tắc U-1 hiện hành: `amenity = amenity_code(amenity_en)` — NFKD, bỏ dấu kết hợp, tách camelCase, viết thường, cụm ký tự không phải chữ/số thành `_` (`mapping_gld_srv_poi_amenity.md` §0; `01_DATA_MODEL.md` §6.1).
- **H-17** Init legacy đọc trực tiếp `ref_dictionary_amenities` (`notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` hằng `DICT_FQ` ở cell `lgpconst`, dùng ở cell `lgpmain`): inner join theo `source_name` và `business_sector`, enum khớp `amenity_raw`, `amenity_en` hoặc `amenity_vi` không phân biệt hoa thường; giá trị `true` khớp `amenity_raw` bằng đường dẫn JSON (`docs/context/mapping_legacy_gold_to_gld_srv.md` §4). `local/once/legacy-init-sgr-visitvn-dev.ipynb` có cùng hằng `DICT_FQ`.

### D. Toàn bộ nơi tham chiếu hai tên bảng (ngoài `.ai/tasks/`)

- **H-18** Notebook: `NB_SETUP_INITIAL_DDL` (cell `init_tables`, `init_seed_ctrl`, `init_seed_amenity`, `init_plan`, `init_seed_write`); `NB_CREATE_DDL` (cell `nonenrpy`, `dictseedpy`, `amenpnpy`, `mvpoipy`, `ohpasspy`); `NB_SETUP_POI_ENTITY` (cell `a1setupmd` tới `a1setupedges`); `NB_SETUP_POI_AMENITY` (cell `c1setupmd` tới `c1setupedges`); `NB_SLV_POI_ENTITY_NON_ENRICH` (cell `b1entitybuild`); `NB_SLV_POI_AMENITY` (cell `d1amenbuild`); `NB_SETUP_LEGACY_GOLD_POI` (cell `lgpconst`, `lgpmain`); `local/once/legacy-init-sgr-visitvn-dev.ipynb`.
- **H-19** Test ghim tên bảng, DDL, câu MERGE seed, và cạnh ctrl: `tests/test_poi_entity_contract.py` (9 chỗ, gồm chuỗi `MERGE INTO lh_vv_silver.dbo.ref_dictionary_place_type` và `"dict": "ref_dictionary_place_type"`); `tests/test_poi_amenity_contract.py` (5 chỗ, gồm `CREATE TABLE IF NOT EXISTS lh_vv_silver.dbo.ref_dictionary_amenities` và `"dict": "ref_dictionary_amenities"`); `tests/test_enr_poi_contract.py` (2 cạnh); `tests/test_initial_ddl_contract.py` (2 chỗ); `tests/test_legacy_gold_poi_init_contract.py` (cell `lgpconst` phải chứa tên bảng); `tests/test_poi_media_amenity_contract.py` (1 cạnh).
- **H-20** Tài liệu và sơ đồ: `01_DATA_MODEL.md` §6 (N6, N7) và §6.1; `03_OPERATOR_GUIDE.md` bảng lineage, §2.9, §2.10; `CTRL_TABLES_CONTEXT.md` §3; `mapping_gld_srv_poi_amenity.md` §0, §1; `mapping_legacy_gold_to_gld_srv.md` §4; `mapping_place_type.md` §1.9.1, §1.9.2; `mapping_amenities.md` §2.5; `docs/diagram/VSVN_SLV_GLD_DATA_MODEL.drawio` (24 chỗ, dòng 436–505).
- **H-21** Đã kiểm tra bằng grep: không file nào dưới `pipelines/` (gồm `PL_VV_TRANS_SLV_TO_ENR_15M.json`, `PL_VV_TRANS_SLV_TO_GLD_30M.json`, `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00.json`, `manifest.json`) và `sql/postgres/gld_srv_serve.pg.sql` chứa hai tên bảng. Hai từ điển không có bảng tương ứng trong DDL serving của repo.
- **H-22** Tài liệu hiện hành lệch nhau về đầu vào của `slv_poi_amenity`: `01_DATA_MODEL.md` §6 dòng N7 và `CTRL_TABLES_CONTEXT.md` §3 liệt kê ba đầu vào; `mapping_gld_srv_poi_amenity.md` §0 và `SPEC.inputs` (cell `d1amenbuild`) liệt kê năm, thêm `slv_pn_business_services` và `slv_pn_business_service_i18ns`. Ngoài ra `01_DATA_MODEL.md` §6.1 ghi đổi seed amenity thì chạy lại `NB_SETUP_POI_AMENITY`, trong khi `03_OPERATOR_GUIDE.md` ghi notebook ghi hai bảng là `NB_SETUP_INITIAL_DDL`.

### E. Ràng buộc nền tảng liên quan hướng tích hợp

- **H-23** Đường ingest hiện hành: Event Hub → Eventstream → bronze; transform bằng notebook Spark; điều phối bằng Fabric Data Pipeline; capacity F16 mỗi môi trường, dùng chung với Eventstream, Copy Job và SQL analytics endpoint; batch 10–15 phút, SLA nguồn tới serving 30–60 phút (`AGENTS.md` §7; `01_DATA_MODEL.md` §1).
- **H-24** Dữ liệu PostgreSQL của partner hiện vào Fabric qua Debezium CDC (db `partner`, `commerce`) ghi append-only vào `lh_vv_bronze.dbo.partner_raw_data`, rồi extract thành `slv_pn_*` (`01_DATA_MODEL.md` §4 và §5.1).
- **H-25** Không file nào trong danh sách được đọc mô tả một Copy Data Activity đang chạy, schema PostgreSQL của Web Portal, hay một bảng master amenity/place type đã tồn tại trên Portal. Ba pipeline JSON trong repo không tham chiếu hai từ điển (H-21).
- **H-26** `AGENTS.md` §7: quyết định nghiệp vụ dùng chung, thực thể chuẩn, rule tái sử dụng thuộc silver; thay đổi `ctrl_*` phải theo `CTRL_TABLES_CONTEXT.md`.

### F. Bản nháp `amenity_design.md` (chưa chấp nhận)

- **H-27** Mô hình nháp: `amenity` (PK `amenity_id`) và `amenity_i18n` (PK `amenity_id`, `lang`), ba ngôn ngữ `vi`, `en`, `ko`; là từ điển "chưa gắn với POI nào" (`amenity_design.md` phần mở đầu và §1).
- **H-28** Nguồn ghi trong bản nháp là thư mục `amentity 2/amentity/`; 11 file trong repo nằm ở `docs/context/master-data-amentity/amentity/` (`amenity_design.md` dòng "Nguồn"; cấu trúc thư mục repo).
- **H-29** Bản nháp lấy "key thứ 2" của mỗi file và gọi mọi enum trong đó là amenity, gồm cả các field phân loại: `main_category` (`accomodation`, `attraction`, `shopping_n_retail`), `main_cuisine` (`f_n_b`), `business_category` (`spa_n_wellness`), `business_type` (`vehicle_rental`), `business_model`, `vehicle_types`, `guide_languages`, `core_competency` (`amenity_design.md` §2 và §6 bảng `business_sector`, `category_group_code`, `amenity_group_code`). Bản nháp không có bảng place type.
- **H-30** Số dòng nháp: 412 dòng `amenity`, 1236 dòng `amenity_i18n` (`amenity_design.md` §2); cùng tài liệu §3 ghi "Đã kiểm tra trên 416 dòng". Tổng theo bảng field ở §6 là 412.
- **H-31** `amenity_id` nháp = `uuid_format(md5(concat_ws('|', business_sector, category_group_code, amenity_group_code, amenity_code)))`; `business_sector` lấy từ tên file; đổi tên file hoặc đổi chữ của `enum` thì ID đổi; cấp key trung gian bị bỏ nên có nguy cơ trùng khóa nếu schema thêm field cùng tên (`amenity_design.md` §3, §9).
- **H-32** Quy tắc `amenity_code` nháp: `&` thành ` n `, chuỗi ký tự không phải chữ/số thành `_`, bỏ `_` hai đầu, viết thường (`amenity_design.md` §5).
- **H-33** Cột nháp không có `source_name`, `is_active`, `service_flags`, `category_group` kiểu H-06, năm cột ước tính, hay điều kiện khớp Google; có cột kỹ thuật `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` "theo chuẩn repo" và kiểu `STRING (UUID)` (`amenity_design.md` §3, §4).
- **H-34** Bản nháp bỏ field không có `enum`, bỏ `attraction.facilities.visitor_logistics` và `attraction.facilities.highlights` (`amenity_design.md` §2). `other.json` đóng góp 158 dòng từ key `ggmap_amentities` (§2, §6).
- **H-35** Bản nháp tự ghi nhận lỗi nguồn: `accomodation` và `ggmap_amentities` sai chính tả và đi vào ID/mã; `vehicle_rental.logistics` có nhãn `en` không khớp nhãn `vi` (`amenity_design.md` §9).

### G. Bản nháp `policy_design.md` (chưa chấp nhận)

- **H-36** Mô hình nháp bốn bảng: `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`; 108 / 324 / 81 / 243 dòng. Bản nháp tự nêu lý do: "phần lớn field không có enum" — chỉ 21 trong 108 field có enum (`policy_design.md` §1, §2).
- **H-37** `policy_field` nháp chứa metadata của form nhập: `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex` (`policy_design.md` §3). Hàm validate cấp nhóm không vào bảng (§11).
- **H-38** Bản nháp đã loại `operating_hours` và `holiday_exceptions` (151 field) với lý do đã được lấy vào `slv_poi_entity_non_enrich`, và loại `f_n_b.menu` (`policy_design.md` §2). Trong file nguồn, hai khóa này nằm dưới `policies` của `attraction.json`, `f_n_b.json`, `shopping_n_retail.json`, `spa_n_wellness.json`, `vehicle_rental.json`; `other.json` có `operating_hours` ở tầng gốc; `f_n_b.json` có `menu` ở tầng gốc (cấu trúc key cấp 1 và cấp 2 của 11 file).
- **H-39** Phần duy nhất của `policies` mà repo hiện đọc là `$.policies.operating_hours` và `$.policies.holiday_exceptions`, giữ nguyên chuỗi JSON (`NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` cell `b1entitybuild`, hàm `_partner`; `01_DATA_MODEL.md` §6 dòng N6). Hai bảng `ref_dictionary_*` không chứa dòng policy nào (H-01, H-02).
- **H-40** Bản nháp tự ghi nhận: nhãn thiếu ở `attraction.policies` và bốn field; đơn vị lệch giữa mã và nhãn ở hai field `free_cancellation_hours`; cùng mã khác nghĩa giữa các ngành; schema `tour_n_activities` dùng tên thuộc tính khác (`boolean`, `default`, `items`) và bản nháp đã tự chuẩn hóa (`policy_design.md` §11).

### H. File schema JSON

- **H-41** Mỗi file có `category` (nhãn ngành ba ngôn ngữ) và các khối cấp 1: `facilities` (`accomodation`, `attraction`, `f_n_b`), `organizer_profile` (`event`), `store_profile`, `center_profile`, `logistics` (`tour_n_activities`, `vehicle_rental`), `operator_profile`, `fleet_profile`, cùng `policies` ở 10 file; `other.json` có `business_sector`, `ggmap_amentities`, `operating_hours`, `destination_regulations` (key cấp 1 của 11 file).
- **H-42** Field trong schema mang thuộc tính form: `type`, `required`, `multiple_lang`, `item_type`, `enum` với nhãn `vi` / `en` / `ko` (`f_n_b.json`, khối `facilities.main_cuisine` và `facilities.specialty_tags`).
- **H-43** Key enum trong file và Partner Portal Enum trong mapping hiện hành không trùng chữ ở ít nhất một field: `f_n_b.json` `facilities.main_cuisine` có 16 key, trong đó có `Western General` và `Bar & Pub/ Nightlife` (có khoảng trắng sau `/`); `mapping_place_type.md` §1.8 liệt kê `Western`, `Bar & Pub/Nightlife` (không khoảng trắng) và `Café`, mục sau không nằm trong 16 key đó. `amenity_design.md` §5 cũng ghi `Campground/ Glamping` có khoảng trắng, còn §1.8 ghi `Campground/Glamping`.

## Khoảng trống hoặc nguyên nhân

### Về phạm vi "thay thế" hai bảng từ điển

- **K-01** (H-07, H-11, H-27, H-33) Hai bảng hiện hành là từ điển *ánh xạ nguồn → hiển thị* cho hai nguồn; bản nháp là danh mục enum của Partner Portal. 328 dòng place type và 101 dòng amenity của `google`, cùng điều kiện khớp `json_type`, không có nguồn trong 11 file JSON ngoài khả năng chưa xác minh của `other.ggmap_amentities`. "Thay thế" hai bảng bằng dữ liệu Portal chưa nói phần google sẽ lấy từ đâu.
- **K-02** (H-01, H-06, H-33) Các cột `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` là rule ước tính của data platform theo `mapping_place_type.md` §1.8–§1.9, không phải thuộc tính có trong schema Portal. Bản nháp không có chỗ cho chúng; chủ sở hữu các rule này sau khi thay bảng chưa được nêu.
- **K-03** (H-02, H-06, H-15, H-33) `service_flags` đi tới API (`data[].items[].service_flags`) và hiện lấy từ `mapping_amenities.md` §2.5. Bản nháp không có cột này.
- **K-04** (H-09, H-29) Mô hình hiện hành tách place type (giá trị `main_category` → `primary_type` → `ref_dictionary_place_type`) khỏi amenity (`specialty_tags` → `ref_dictionary_amenities`). Bản nháp gộp các field phân loại vào `amenity` và không có bảng place type, trong khi yêu cầu của người dùng là thay cả `ref_dictionary_place_type`. Chưa có định nghĩa nào trong các file nói field nào của schema là "place type" cho từng ngành ngoài `main_category`.
- **K-05** (H-12, H-29, H-34) Node N7 nhánh partner chỉ đọc `facilities.specialty_tags`; bản nháp đưa vào từ điển 30 field của 11 ngành. Phần chênh (ví dụ các field `general_amenities`, `facilities_and_services`, và mọi field của các ngành không có `facilities`) hiện không có node nào đọc; bài toán chưa nói có mở rộng phạm vi đọc payload hay chỉ đổi nguồn từ điển.

### Về khóa, mã và tính tương thích ngược

- **K-06** (H-08, H-17, H-31, H-35) `business_sector` nháp lấy từ tên file `accomodation`, trong khi seed, key ghim của N7 và phép join theo `business_sector` của init legacy dùng `accommodation`. Giá trị thực của `slv_pn_business_services.business_sector` không có trong các file được đọc.
- **K-07** (H-15, H-16, H-32) Hai quy tắc sinh mã khác nhau: U-1 hiện hành không có bước `&` → ` n ` và có bước tách camelCase, bỏ dấu; quy tắc nháp thì ngược lại. Cột `amenity` là `amenity_code` trong hợp đồng API; đổi quy tắc là đổi giá trị trả ra cho client.
- **K-08** (H-11, H-15, H-27) `amenity_raw` và `amenity_group` nằm trong grain của `slv_poi_amenity`, `gld_srv_poi_amenity` và `apps.srv_poi_amenity`. Bản nháp dùng `enum`, `amenity_code`, `amenity_group_code` và ID băm; quan hệ giữa các tên này và `amenity_raw` chưa được xác định. `D-DRAFT` đã nêu tên `amenity_raw` là điểm tranh luận.
- **K-09** (H-31) ID nháp là hàm của tên file, tên key và chữ của enum. Với bảng master do Portal sở hữu, bản nháp chưa nói ID do ai cấp và có ổn định khi Portal đổi nhãn/đổi tên key hay không.
- **K-10** (H-09, H-12, H-43) Node khớp partner theo đúng chữ (`place_type = primary_type`; `amenity_raw` đã trim). Key enum trong file JSON và Partner Portal Enum trong mapping lệch chữ ở ít nhất `f_n_b.facilities.main_cuisine`. Các file không cho biết payload `amentities` thực tế lưu chuỗi nào, nên chưa biết tỉ lệ khớp hiện tại và sau khi đổi nguồn.
- **K-11** (H-15, H-27) Bản nháp có nhãn `ko`; hợp đồng API amenity hiện chỉ có `amenity_label_en`, `amenity_label_vi`, và `ref_dictionary_place_type` chỉ có `business_category`, `business_category_vi`. Nhu cầu `ko` ở serving chưa được nêu.

### Về hướng "PostgreSQL của Web Portal + Copy Data Activity"

- **K-12** (H-25, H-28, H-33) Bản nháp dùng kiểu `STRING`, hàm `uuid_format(md5(...))` và cột kỹ thuật "theo chuẩn repo" — đặc điểm của bảng silver, không phải bảng nghiệp vụ trên PostgreSQL của Portal. Bản nháp không nói bảng nào nằm ở hệ nào, và nguồn thực của nó là 11 file JSON, không phải một bảng Portal đã tồn tại.
- **K-13** (H-23, H-24, H-25) Repo hiện có một đường đưa PostgreSQL của partner vào Fabric (Debezium CDC → Eventstream → `partner_raw_data`) và không có Copy Data Activity nào. Hướng nghiêng thêm một cơ chế ingest thứ hai trên capacity F16 dùng chung; lý do không dùng đường hiện có chưa được nêu, và chưa rõ PostgreSQL của Web Portal có phải cùng database với nguồn CDC hiện tại hay không.
- **K-14** (H-04, H-10, H-11, H-13) Hiện từ điển chỉ đổi qua commit seed và không bao giờ bị cập nhật hay xóa tự động (insert-only). Hai node đọc có quality gate dừng ghi khi từ điển trùng khóa, thiếu `category_group`, hoặc lệch danh sách key ghim, và chạy mỗi 15 phút. Nếu từ điển trở thành dữ liệu Portal sửa được lúc chạy, một thay đổi trên Portal có thể làm dừng `slv_poi_entity_non_enrich`, `slv_poi_amenity` và hậu duệ; hành vi mong muốn khi đó chưa được nêu.
- **K-15** (H-04, H-13) Ngữ nghĩa đồng bộ chưa được định nghĩa: tần suất, toàn bộ hay tăng dần, xử lý dòng bị xóa/ngừng dùng ở Portal (`is_active` hiện là cột duy nhất mang ý này), và trạng thái khi lần copy lỗi giữa chừng (`task-state.yaml` đã gắn tín hiệu `partial_failure`, `idempotency`, `transaction_boundaries`).
- **K-16** (H-05, H-18, H-19) DDL và seed của hai bảng đang lặp ở `NB_SETUP_INITIAL_DDL`, `NB_SETUP_POI_ENTITY`, `NB_SETUP_POI_AMENITY`, `NB_CREATE_DDL`, và bị sáu file test ghim bằng chuỗi. Bất kỳ thay đổi nguồn nào cũng chạm toàn bộ các nơi này; bài toán chưa nói hai bảng `ref_dictionary_*` bị xóa, giữ tên, hay giữ song song.
- **K-17** (H-17) Init legacy khớp theo `amenity_raw`, `amenity_en`, `amenity_vi` và `business_sector` của từ điển hiện hành. Bài toán chưa nói init legacy có phải chạy lại sau khi thay từ điển hay không.

### Về policy

- **K-18** (H-36, H-37, H-42) Nhận xét của người dùng có căn cứ trong file: các cột `data_type`, `item_type`, `is_required`, `default_value`, `format`, `validate_regex` chép thuộc tính form của schema JSON; 87 trong 108 field không có enum nên không có giá trị danh mục nào để tra. Bản nháp không nêu tiêu chí phân biệt "master data" với "định nghĩa form".
- **K-19** (H-39) Không có consumer nào trong repo đọc từ điển policy, và hai bảng cần thay không chứa policy. Các file không cho thấy yêu cầu nào buộc policy thuộc phạm vi task này.
- **K-20** (H-38) `operating_hours` và `holiday_exceptions` đã bị bản nháp loại khỏi bảng (§2); phần người dùng thấy "lẫn" có thể là 151 field được nhắc trong văn bản chứ không phải dòng trong bảng nháp. Cần xác nhận người dùng đang nói về tài liệu hay về dữ liệu.
- **K-21** (H-40) Lỗi nguồn (nhãn thiếu, đơn vị lệch, schema `tour_n_activities` khác tên thuộc tính) đang được bản nháp tự chuẩn hóa ở phía data. Nếu Portal là chủ master, nơi sửa các lỗi này chưa được xác định.

### Về tách hay gom bảng

- **K-22** (H-27, H-29, H-36) Phân vân tách/gom chưa có tiêu chí quyết định trong các file: chưa biết ai đọc bảng master (form Portal, node silver, API), đọc theo grain nào, và thuộc tính nào khác nhau giữa các loại (amenity, place type, policy enum). Bản nháp đã chọn tách theo `i18n` và theo policy/amenity nhưng không ghi lý do so với phương án gom.
- **K-23** (H-30) Số dòng kiểm tra trong bản nháp tự mâu thuẫn (412 và 416), nên kết luận "không trùng khóa" chưa có cơ sở tái lập.
- **K-24** (H-22) Tài liệu hiện hành lệch nhau về đầu vào của `slv_poi_amenity` và về notebook seed; phân tích ảnh hưởng phải dựa trên code (`SPEC.inputs`), không dựa riêng vào `01_DATA_MODEL.md` §6 hay `CTRL_TABLES_CONTEXT.md` §3.

## Đối tượng bị ảnh hưởng

**Bảng**

- `lh_vv_silver.dbo.ref_dictionary_place_type`, `lh_vv_silver.dbo.ref_dictionary_amenities` (đối tượng bị thay).
- `lh_vv_silver.dbo.slv_poi_entity_non_enrich` (N6), `lh_vv_silver.dbo.slv_poi_amenity` (N7).
- `lh_vv_gold.enr.gld_enr_poi_info` (đọc N6, N7); `lh_vv_gold.dbo.gld_srv_poi_amenity`; PostgreSQL `apps.srv_poi_amenity`.
- Bảng đích của init legacy: `gld_srv_poi_amenity` dòng `load_origin = LEGACY_INIT`.
- Bảng nguồn partner đang mang payload: `slv_pn_business_services`, `slv_pn_business_service_i18ns` (cột `amentities`, `business_sector`).
- Bảng master trên PostgreSQL của Web Portal và bảng hạ cánh trên `lh_vv_bronze`: chưa tồn tại trong các file được đọc.

**Notebook**

- `notebooks/NB_SETUP_INITIAL_DDL.ipynb`, `notebooks/NB_CREATE_DDL.ipynb`, `notebooks/NB_SETUP_POI_ENTITY.ipynb`, `notebooks/NB_SETUP_POI_AMENITY.ipynb`, `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb`, `notebooks/NB_SLV_POI_AMENITY.ipynb`, `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb`, `local/once/legacy-init-sgr-visitvn-dev.ipynb`.

**Cấu hình và pipeline**

- `lh_vv_ctrl.dbo.ctrl_mng_pipeline_config`: cạnh `ref_dictionary_place_type` → `slv_poi_entity_non_enrich` và `ref_dictionary_amenities` → `slv_poi_amenity` trên `PL_VV_TRANS_SLV_TO_ENR_15M`; khóa `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M`.
- `pipelines/`: hiện không tham chiếu hai bảng; hướng Copy Data Activity sẽ thêm activity hoặc pipeline mới.
- `sql/postgres/gld_srv_serve.pg.sql`: hiện không có bảng từ điển.

**Test**

- `tests/test_enr_poi_contract.py`, `tests/test_legacy_gold_poi_init_contract.py`, `tests/test_initial_ddl_contract.py`, `tests/test_poi_entity_contract.py`, `tests/test_poi_amenity_contract.py`, `tests/test_poi_media_amenity_contract.py`.

**Tài liệu và sơ đồ**

- `docs/context/01_DATA_MODEL.md` §6, §6.1; `docs/context/03_OPERATOR_GUIDE.md` bảng lineage, §2.9, §2.10; `docs/context/CTRL_TABLES_CONTEXT.md` §3; `docs/context/mapping_gld_srv_poi_amenity.md`; `docs/context/mapping_legacy_gold_to_gld_srv.md` §4; `docs/context/3p-google/mapping_place_type.md`; `docs/context/3p-google/mapping_amenities.md`; `docs/diagram/VSVN_SLV_GLD_DATA_MODEL.drawio`; `docs/context/master-data-amentity/amenity_design.md`, `policy_design.md`.

**Consumer**

- API `GET /api/v1/pois/{poi_id}/amenities` của `services/data-serving-service/` (các trường `amenity_group`, `amenity_code`, `amenity_label_en`, `amenity_label_vi`, `service_flags`).
- Consumer của `gld_enr_poi_info` nhận `business_sector`, `business_category`, `category_group` và năm cột ước tính qua N6.
- Web Portal (form nhập của partner) nếu trở thành chủ master.

## Câu hỏi

**Nguồn và quyền sở hữu**

1. Trên PostgreSQL của Web Portal hiện đã có bảng master amenity / place type nào chưa, hay 11 file JSON là nguồn duy nhất và bảng sẽ được tạo mới?
2. 11 file JSON do ai sở hữu và được dùng ở đâu trong Portal (render form, validate, hay chỉ là tài liệu)?
3. Sau khi có bảng master, 11 file JSON còn tồn tại song song không, và bên nào là nguồn chuẩn khi hai bên lệch?
4. PostgreSQL của Web Portal có phải cùng database (`partner`, `commerce`) đang được CDC vào `partner_raw_data` không?
5. Ai được sửa dữ liệu master trên Portal (đội Portal, vận hành, partner), và có quy trình duyệt trước khi thay đổi có hiệu lực không?
6. ID của một dòng master do Portal cấp, hay phải suy từ tên file/tên key/chữ enum như bản nháp?
7. Khi Portal đổi nhãn hoặc đổi chữ của một enum, mã (`amenity_code`) và ID có được phép đổi không?

**Phạm vi thay thế**

8. "Thay thế" nghĩa là xóa hai bảng `ref_dictionary_*`, giữ tên bảng nhưng đổi nguồn nạp, hay thêm bảng mới và giữ bảng cũ song song?
9. Dòng `source_name = google` của hai từ điển (328 và 101 dòng seed) sau thay đổi do hệ nào sở hữu?
10. `other.ggmap_amentities` (158 enum) có phải là danh sách place type Google mà Portal muốn làm chủ không, và nó quan hệ thế nào với 328 dòng `google` của `ref_dictionary_place_type`?
11. `category_group` và năm cột ước tính (`range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate`) do Portal hay data platform sở hữu sau thay đổi?
12. `service_flags` do Portal hay data platform sở hữu sau thay đổi?
13. Danh sách key ghim `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` trong `NB_SLV_POI_AMENITY` và điều kiện `json_type` có thuộc phạm vi task này không?
14. Field nào của mỗi ngành được coi là "place type"? Chỉ `main_category`, hay cả `main_cuisine`, `business_category`, `business_type`, `business_model`, `vehicle_types`, `core_competency`?
15. Ngoài `facilities.specialty_tags`, task này có mở rộng các field amenity mà `slv_poi_amenity` đọc từ payload partner không?
16. Các ngành chưa có trong seed hiện hành (`event`, `tour_n_activities`, `transport_on_demand`, `transport_route_base`) có thuộc phạm vi không?
17. Init legacy (`NB_SETUP_LEGACY_GOLD_POI`) có phải chạy lại hoặc sửa sau khi thay từ điển không?

**Dữ liệu thực tế (cần probe, các file không cho thấy)**

18. Payload `amentities` của partner lưu chuỗi nào cho một giá trị enum: key `enum` gốc, nhãn theo ngôn ngữ, hay mã snake_case?
19. `slv_pn_business_services.business_sector` thực tế mang giá trị `accomodation` hay `accommodation`?
20. Bao nhiêu giá trị `main_category` và `specialty_tags` trong payload partner hiện không khớp dòng `partner` của hai từ điển (metric `partner_primary_matched`, `partner_labels_unmatched`)?
21. Key enum trong 11 file có trùng chữ với cột `place_type` / `amenity_raw` của dòng `partner` trong seed hiện hành không, với từng field?
22. Con số đúng của bản nháp là 412 hay 416 dòng, và phép kiểm tra trùng khóa đã chạy trên tập nào?

**Hợp đồng serving**

23. API amenity có được phép đổi giá trị `amenity_code` (do đổi quy tắc sinh mã từ U-1 sang quy tắc nháp) không?
24. Tên và grain `amenity_raw`, `amenity_group` trên `gld_srv_poi_amenity` / `apps.srv_poi_amenity` có được phép đổi không?
25. Serving có cần nhãn `ko` cho amenity và place type không, và nếu có thì qua tham số `lang` hay cột mới?
26. Bảng master có cần xuất hiện ở PostgreSQL serving (`apps.*`) để API trả danh mục, hay chỉ dùng nội bộ để tra khi transform?

**Tích hợp**

27. Vì sao chọn Copy Data Activity thay cho đường CDC → Eventstream → bronze đang dùng cho dữ liệu partner?
28. Độ trễ chấp nhận được từ lúc Portal sửa master tới lúc serving phản ánh là bao lâu?
29. Copy là toàn bộ mỗi lần hay tăng dần, và theo cột nào nếu tăng dần?
30. Dòng bị xóa hoặc ngừng dùng ở Portal được biểu diễn thế nào (xóa cứng, cờ, thời điểm), và POI đang dùng giá trị đó phải hiển thị ra sao?
31. Khi dữ liệu master từ Portal vi phạm quality gate hiện có (trùng khóa, thiếu `category_group`, lệch key ghim), hành vi mong muốn là dừng node như hiện nay, hay tiếp tục với bản master hợp lệ gần nhất?
32. Khi lần copy lỗi giữa chừng, node 15 phút được phép đọc trạng thái nào của bảng hạ cánh?
33. Copy Data Activity kết nối tới PostgreSQL của Portal bằng đường mạng và danh tính nào, ở từng môi trường dev / stg / prod?
34. Capacity F16 còn dư bao nhiêu cho một activity copy định kỳ trong khung 15 phút của `PL_VV_TRANS_SLV_TO_ENR_15M`?
35. Seed viết cứng trong notebook còn được giữ làm dữ liệu khởi tạo/dự phòng cho môi trường mới không?

**Policy**

36. Policy có thuộc phạm vi task này không, khi hai bảng cần thay không chứa policy và không node nào đọc từ điển policy?
37. Consumer nào cần từ điển policy, và cần phần nào: nhãn field, nhãn giá trị enum, hay cả quy tắc nhập?
38. Tiêu chí của người dùng để gọi một thuộc tính là "master data" là gì: có danh sách giá trị hữu hạn, có nhãn hiển thị, hay được nhiều hệ dùng chung?
39. Nhận xét "lẫn `operating_hours`, `holiday_exceptions`" nói về việc chúng xuất hiện trong văn bản `policy_design.md` §2 (đã ghi là loại bỏ), hay người dùng thấy chúng trong dữ liệu bảng nháp?
40. Các lỗi nguồn bản nháp đã nêu (nhãn thiếu, đơn vị lệch ở `free_cancellation_hours`, schema `tour_n_activities` khác tên thuộc tính, chính tả `accomodation` và `ggmap_amentities`) sẽ được sửa ở Portal trước khi nạp, hay phải được xử lý phía data?

**Tách hay gom bảng**

41. Ai đọc bảng master và theo grain nào: form Portal, node silver, API, hay báo cáo?
42. Amenity, place type và giá trị enum của policy có thuộc tính riêng nào mà loại kia không có, theo yêu cầu nghiệp vụ chứ không theo bản nháp?
43. Nhãn đa ngôn ngữ có cần thêm ngôn ngữ ngoài `vi`, `en`, `ko` trong tương lai gần không?
44. Cùng một khái niệm xuất hiện ở nhiều ngành (cùng chữ enum, khác `business_sector`) được coi là một bản ghi master hay nhiều bản ghi?
45. Cấp key trung gian bị bản nháp bỏ (ví dụ `classification` của `attraction`) có ý nghĩa nghiệp vụ cần giữ ở Portal không?