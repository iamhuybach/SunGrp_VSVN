# 02 — Quy ước đặt tên và convention theo Data Model mới

> Cập nhật: 08/10/2026. Áp dụng cho mọi bảng, notebook, pipeline, cột, dòng ctrl và code mới.
> Tên mới chưa có trong hệ thống: gắn nhãn `[PROPOSED]` cho tới khi được chốt.
> Kèm: `01_DATA_MODEL.md` (model), `CTRL_TABLES_CONTEXT.md` (bảng ctrl).

## 1. Lakehouse, schema, tiền tố bảng

| Vị trí | Tiền tố | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `lh_vv_bronze.dbo` | tên đã chốt theo nguồn | Raw do Eventstream append, không sửa. Hai tên đang dùng: partner và crawler 3P. Không suy ra thêm quy tắc đặt tên raw, trừ `brz_pm_` (D-56) | `partner_raw_data`, `brz_3rd_crawler_poi_stream` |
| | `brz_pm_<bảng portal>` | Bronze portal master (Web Portal PostgreSQL), Copy Data Activity append, giữ mọi lần đọc (D-56, D-90) | `brz_pm_amenity` |
| `lh_vv_ctrl.dbo` | `ctrl_mng_` | Cấu hình + trạng thái điều khiển pipeline | `ctrl_mng_pipeline_config`, `ctrl_mng_watermark` |
| | `ctrl_cfg_` | Cấu hình chi tiết (mapping cột) | `ctrl_cfg_schema_registry` |
| | `ctrl_log_` | Log chạy | `ctrl_log_run`, `ctrl_log_table_run` |
| | `ctrl_cdc_` | State / reject của extract | `ctrl_cdc_state`, `ctrl_cdc_reject` |
| `lh_vv_silver.dbo` | `slv_pn_<bảng Postgres>` | Silver L1 extract nguồn partner (CDC) — tên giữ đúng tên bảng nguồn | `slv_pn_business_services` |
| | `slv_3p_poi_<khối>` | Silver L1 extract nguồn 3rd-party (snapshot) — tên theo khối payload | `slv_3p_poi_address` |
| | `slv_pm_<bảng portal>` | Silver L1 portal master (`pm` = portal master, D-90): bản sao 1:1 của `brz_pm_<bảng>`, giữ mọi phiên bản, ghi đè bằng Copy | `slv_pm_amenity` |
| | `slv_poi_<chủ đề>` | Silver L2 tích hợp (node của luồng tính lại) | `slv_poi_localization` |
| | `ref_<chủ đề>` | Bảng tham chiếu = rule dạng dữ liệu, sửa tay | `ref_lang_policy` |
| `lh_vv_gold.dbo` | `gld_srv_<chủ đề>_<grain>` | Gold phục vụ (serving) | `gld_srv_poi_multi_lang` |
| | `gld_init_<tên bảng gốc bỏ tiền tố gld_>` | `[RETIRED 2026-12-29]` Sandbox cũ đã ngừng dùng (`20261229-standardize-gold-init-environment`, D-02). Không tạo mới; dùng `NB_SETUP_LEGACY_GOLD_POI` với `p_mode = PLAN` trên đúng môi trường `dev`/`stg`/`prd` | `gld_init_srv_poi_info` (lịch sử) |
| | (không tiền tố) | Bảng cũ — **giữ nguyên, không đổi tên** | `poi_master`, `destination_ward_mapping` |

Quy tắc:
- Tiền tố theo **nguồn** ở L1 (`pn`, `3p`, `pm`), theo **chủ đề** ở L2 / gold.
- Tên bảng `snake_case`, chữ thường, chỉ `[a-z0-9_]`, bắt đầu bằng chữ (kiểm tra bằng `IDENT_RE = [A-Za-z][A-Za-z0-9_]*`). Không bắt đầu bằng `_` (dành cho cột nội bộ).
- Không tạo schema mới khi tiền tố đã đủ phân biệt (OD-G11). Bảng luôn viết đầy đủ `lakehouse.schema.table` trong code (notebook default lakehouse = `lh_vv_bronze`).
- Bảng `poi_*` cũ ở silver (chuỗi NB_00 cũ) và `lh_vv_bronze.partner.*` giữ nguyên tới cutover.

## 2. Notebook

| Mẫu | Vai trò | Ví dụ |
|---|---|---|
| `NB_LIB_<VIỆC>` | Thư viện `%run`: chỉ hằng số / class / hàm, không đọc ghi khi được `%run` | `NB_LIB_EXTRACT_RAWDATA`, `NB_LIB_TRANSFORM_SLV_GLD` |
| `NB_EXTRACT_<NGUỒN>_CDC_BRZ_TO_SLV` | Extract 1 nguồn raw → silver L1 (**1 notebook / nguồn**) | `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV`, `NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV`, `NB_EXTRACT_POIMGMT_CDC_BRZ_TO_SLV` `[PROPOSED]` |
| `NB_00_ORCHES_<TỪ>_TO_<ĐẾN>` | Điều phối dùng chung, chọn luồng bằng tham số `p_pl_name` | `NB_00_ORCHES_SLV_TO_GLD`, `NB_00_ORCHES_SLV_TO_ENR` |
| `NB_<UPPER(trg_tbl)>` | Notebook node: 1 notebook = 1 bảng đích. Tên suy ra từ `trg_tbl` (hoặc cột tuỳ chọn `nb_name` ở `pipeline_config`) | `NB_SLV_POI_AMENITY`, `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_ENR_POI_INFO`, `NB_ENR_POI_REVIEW` |
| `NB_SETUP_<LUỒNG>` | Chạy tay 1 lần: thêm cột ctrl, tạo + seed ref, cạnh, watermark. Mặc định chỉ in (`p_apply = false`) | — |
| `NB_SETUP_INITIAL_DDL` | Dựng 1 lần môi trường trống: DDL đầy đủ + seed cấu hình, chỉ thêm. Mặc định chỉ in (`p_apply = false`). Xem §2.1 | — |
| `NB_CREATE_DDL` | Patch DDL / seed cho môi trường đã có bảng. Mỗi yêu cầu mới = 1 cell ở cuối. Xem §2.1 | — |
| `CHECK_<CHỦ ĐỀ>_<DDMM>.py` | Script **chỉ đọc**, dán vào 1 cell, gửi lại output | `CHECK_PIN_EXTRACT_0510.py` |
| `DIAG_<CHỦ ĐỀ>_<DDMM>.py` | Chẩn đoán chỉ đọc (truy nguyên nhân) | `DIAG_GOLD_GAPS_0510.py` |
| `VERIFY_<CHỦ ĐỀ>_<DDMM>.py` / `PREVIEW_…` | Đối chiếu cấu hình ↔ payload thật, chỉ đọc | `VERIFY_3P_CONFIG_0410.py` |
| `APPLY_…_<DDMM>.sql`, `RERUN_…_<DDMM>.sql` | Script có ghi — chạy có chủ đích, theo runbook | `RERUN_ALL_0410.sql` |
| `<CHỦ ĐỀ>_REDESIGN.md`, `<…>_DESIGN.md`, `REVIEW_…_<DDMM>.md`, `PATCH_…_<DDMM>.md` | Tài liệu thiết kế / review / bản vá | `GOLD_POI_FLOW_DESIGN.md` |

Notebook cũ (không đổi tên): `NB_00_POI_PIPELINE_ORCHESTRATOR`, `NB_10…NB_60` (3P cũ), `1. parsing_bronze_partner`, `2.1 transform_partner_to_gold_poi_master`, `2.2 nb_cms_transform`, `3.1 …`, `4. …`, `5. nb_prepare_product_for_ingestion`, `6. …`.

### 2.1 Hai notebook DDL: dựng môi trường trống và patch (Chuyển đổi sang Declarative `catalog/`)

> **Kiến trúc mới (từ 14/12/2026):** Nguồn sự thật DDL & cấu hình `ctrl_*` chuyển sang file khai báo theo từng bảng/luồng trong `catalog/` (`catalog/tables/`, `catalog/registry/`, `catalog/pipelines/`). Lệnh `python -X utf8 -m tools.vsvn build-fabric` biên dịch ra `dist/fabric/notebooks/NB_APPLY_CATALOG.ipynb` (reconciler idempotent dùng cho cả môi trường trống lẫn môi trường đang chạy) và `NB_MIGRATE_RUNNER.ipynb` (chạy các migration bất biến 1-file/1-thay-đổi trong `lakehouse/migrations/`). Không mở thêm cell patch mới vào `NB_CREATE_DDL.ipynb`; bảng dưới đây chỉ còn giá trị tham chiếu trong giai đoạn chuyển tiếp.

| Notebook | Chứa gì | Chạy ở đâu |
|---|---|---|
| `NB_SETUP_INITIAL_DDL` | Định nghĩa đầy đủ hiện hành: `CREATE TABLE IF NOT EXISTS` mọi bảng có DDL trong repo (cột thêm sau đã gộp vào `TABLE_SPECS`) và seed cấu hình (`pipeline_config`, watermark nguồn, registry, ref). Chỉ `MERGE … WHEN NOT MATCHED THEN INSERT`, không sửa dòng đã có | Môi trường chưa có bảng. Chạy lại không nhân đôi dòng |
| `NB_CREATE_DDL` | Cell cũ giữ làm lịch sử. Mỗi yêu cầu mới thêm cell patch ở cuối, chỉ chứa thay đổi đó | Môi trường đang có bảng |

Luật cho mọi yêu cầu DDL hoặc `INSERT` cấu hình mới (agent bắt buộc):
1. Sửa cả hai notebook trong cùng task.
2. `NB_SETUP_INITIAL_DDL`: sửa định nghĩa tại chỗ (cột vào `TABLE_SPECS`, dòng vào danh sách seed). Không thêm `ALTER`, `UPDATE`, `DELETE`, `DROP`, overwrite.
3. `NB_CREATE_DDL`: thêm 1 markdown `[THÊM dd/mm] <task-id>` và 1 cell code ở cuối. Cell tự chứa, chạy lại không đổi kết quả: `ALTER TABLE … ADD COLUMNS` chỉ khi cột chưa có; dòng cấu hình bằng `MERGE` / `INSERT … WHERE NOT EXISTS` theo khoá logic; `UPDATE` phải có điều kiện giá trị đang khác. Kiểm tra sau patch chỉ xét phần patch thêm, không so toàn bộ schema. Ví dụ: cột `nb_name` (cell `enrddlpy` có `ALTER` khi chưa có cột; `NB_SETUP_INITIAL_DDL` có `nb_name` trong CREATE).
4. Không sửa, không xoá cell cũ của `NB_CREATE_DDL`; không đưa lại cell `DROP` đã bỏ. Ngoại lệ: `TABLE_CONFIGS` / `TABLE_CONFIGS_3P` là trạng thái đầy đủ của registry theo nguồn. Sửa giống hệt ở cả hai notebook, rồi chạy lại cell seed registry của nguồn đó trong `NB_CREATE_DDL`.
5. Không `DROP` bảng đã có dữ liệu ở cả hai notebook. Cột thêm vào bảng đã có phải cho phép NULL.
6. Seed lấy từ định nghĩa trong repo, không `INSERT … SELECT` từ bảng Fabric đang chạy.
7. Bảng do lib tự tạo khi chạy (`slv_pn_*`, `slv_3p_poi*` theo registry; node L2 / gold qua `ensure_target`) không có DDL ở hai notebook. Ngoại lệ: `slv_poi_amenity`, `slv_poi_entity_non_enrich` có DDL trong `NB_SETUP_INITIAL_DDL`, cột phải giống hệt cột `ensure_target` tạo (cột build + `TECH_COLUMNS`). [SỬA 19/10] `slv_poi_entity` là bảng cũ, không còn trong `TABLE_SPECS`. Đổi cột build hoặc đổi registry `slv_3p_poi` thì sửa `TABLE_SPECS` cùng task; môi trường đã có bảng thì `ensure_target` tự thêm cột, không cần cell patch.
8. Khối seed `BEGIN_PLACE_TYPE_SEED` / `BEGIN_AMENITY_SEED` giữ giống hệt giữa `NB_SETUP_POI_*` và `NB_SETUP_INITIAL_DDL`. `tests/test_initial_ddl_contract.py` kiểm tra hai notebook khớp nguồn; thêm bảng mới thì cập nhật nguồn của test.
9. `[RETIRED 2026-12-29]` Sandbox `gld_init_*` và notebook `NB_SETUP_GLD_INIT_DDL` đã được gỡ bỏ trong task `20261229-standardize-gold-init-environment` (D-02) sau khi chuẩn hóa `NB_SETUP_LEGACY_GOLD_POI` chạy 1-1 theo từng môi trường. Không tạo mới bảng `gld_init_*`.

## 3. Pipeline

| Mẫu | Ví dụ | Ghi chú |
|---|---|---|
| `PL_VV_TRANSFORM_<TỪ>_TO_<ĐẾN>_<HẬU TỐ>` | `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` | Pipeline extract (hậu tố `FL_00` = luồng chính) |
| Hậu tố nhịp `_<n>M` / `_<n>H` / `_<n>D` | `…_15M`, `…_30M` (đang dùng), `…_1H` `[PROPOSED]`, `…_1D` `[PROPOSED]` | **Bắt buộc với luồng tính lại**: lib đọc nhịp từ hậu tố (`CADENCE_RE = _(\d+)([MHD])$`) để chặn luồng nhanh đọc node của luồng chậm |
| `PL_VV_TRANS_SLV_TO_ENR_15M` | `PL_VV_TRANS_SLV_TO_ENR_15M` | Luồng enrich 15 phút, notebook `NB_00_ORCHES_SLV_TO_ENR`. [SỬA 26/10] đổi hậu tố P sang M để lib kiểm tra nhịp. [SỬA 27/10] file notebook là `NB_00_ORCHES_SLV_TO_ENR` |
| `PL_VV_TRANS_SLV_TO_GLD_30M` | `PL_VV_TRANS_SLV_TO_GLD_30M` | Luồng gold serving 30 phút, chạy bằng `NB_00_ORCHES_SLV_TO_GLD` với `p_pl_name` này. Repo chưa có JSON pipeline; tạo hoặc đổi tên pipeline Fabric trước khi chạy |

`pl_name` trong ctrl = đúng tên pipeline (`@pipeline().Pipeline`). 1 node chỉ thuộc 1 `pl_name` đang active.

## 4. Định danh dòng ctrl

| Đối tượng | Mẫu `watermark_id` | Ví dụ |
|---|---|---|
| Nguồn raw của extract | `wm_transform_<src_tbl>` | `wm_transform_partner_raw_data` |
| Cạnh của luồng tính lại (hộp thư) | `wm_e__<trg_tbl>__<src_tbl>` | `wm_e__slv_poi__slv_3p_poi` |
| Khoá cả luồng tính lại | `wm_flow__<pl_name>` | — |

| Id chạy | Ý nghĩa |
|---|---|
| `exec_id` | uuid sinh mỗi lần **notebook** chạy — khoá của `ctrl_log_run`; NB_00 truyền cho mọi node của lần chạy |
| `run_id` | `@pipeline().RunId`; chạy tay = `exec_id`. Không duy nhất theo notebook |
| `lock_exec_id` | `exec_id` của run đang giữ khoá |

`ctrl_mng_pipeline_config.id` = `MAX(id) + seq` khi seed (không phải khoá nghiệp vụ). Khoá logic: (`pl_name`, `src_schema`, `src_tbl`, `trg_schema`, `trg_tbl`).

## 5. Tên cột

### 5.1 Hậu tố / tiền tố có nghĩa cố định

| Mẫu | Nghĩa | Ví dụ |
|---|---|---|
| `*_at` | Thời điểm UTC, kiểu `TIMESTAMP`. Instant nghiệp vụ và audit của silver L1 cũng là `TIMESTAMP` | `started_at`, `src_created_at`, `created_at` |
| `*_rows` | Số dòng / event | `input_rows`, `deactivated_rows` |
| `*_count` | Số đối tượng (bảng, lần) | `tbl_success_count`, `reject_count` |
| `is_*` / `has_*` | Cờ boolean | `is_active`, `has_required_langs` |
| `*_order` | Thứ tự đếm **từ 1** | `column_order`, `key_order` |
| `*_json` | Chuỗi JSON (mảng đã `array_sort` + bỏ trùng nếu đưa vào hash) | `src_versions_json`, `available_langs` (JSON) |
| `*_id` | Định danh | `poi_id`, `destination_id` |
| `*_norm` | Giá trị đã chuẩn hoá để so khớp (lower, bỏ tiền tố hành chính) | `ward_norm`, `province_norm` |
| `*_source` | Giá trị lấy từ đâu (enum, xem §6) | `name_source`, `address_source` |
| `src_*` / `trg_*` | Nguồn / đích (ctrl) | `src_tbl`, `trg_schema` |
| `last_*` | Giá trị của lần gần nhất (ctrl) | `last_src_version`, `last_run_id` |

### 5.2 Cột kỹ thuật theo tầng

| Tầng | Cột | Ý nghĩa |
|---|---|---|
| Silver L1 partner (CDC) | `deleted` BOOLEAN, `_source_db` STRING, `created_at` TIMESTAMP, `updated_at` TIMESTAMP | Xoá mềm theo `op = d`; `source.db`. `created_at` là lần INSERT đầu. `updated_at` là lần MERGE này, kể cả xoá mềm. Không còn `_ingested_at`. Cột nguồn `created_at` / `updated_at` đặt tên `src_created_at` / `src_updated_at`, kiểu `TIMESTAMP` |
| Silver L1 3rd-party (snapshot) | `_crawled_at`, `_first_seen_at`, `_last_seen_at`, `created_at`, `updated_at` TIMESTAMP, `_event_id` STRING | `created_at` là lúc dòng vào silver, không thay `_first_seen_at`. `updated_at` là lần MERGE này. Không còn `_ingested_at` |
| Silver L2 + gold (luồng tính lại) | `row_hash` STRING, `created_at`, `updated_at`, `deleted_at` TIMESTAMP | `row_hash = sha2(to_json(struct(cột nghiệp vụ)), 256)`; `updated_at` chỉ đổi khi hash đổi; `deleted_at` khác NULL = xoá mềm (gold kèm `is_active = false`) |
| Bronze `brz_pm_*` và silver L1 `slv_pm_*` `[PROPOSED]` | `_loaded_at` STRING (giờ trigger UTC, `yyyy-MM-ddTHH:mm:ss.ffffffZ`), `_pipeline_run_id` STRING, `_watermark_from` STRING (`lower`, NULL khi đọc toàn bộ) | Kiểu theo kết quả Copy DEV (D-74, OBS-COPY-1). `created_at` / `updated_at` là cột portal, không đổi tên `src_`, không thêm cột audit (D-38) |

Không đặt tên cột nghiệp vụ trùng cột kỹ thuật (lib chặn bằng `ConfigError`).

### 5.3 Cột nội bộ trong notebook (không ghi ra bảng)

Bắt đầu bằng `_` để không trùng cột nghiệp vụ.

| Mẫu | Ở đâu | Nghĩa |
|---|---|---|
| `_raw__<cột>` / `_raw__<cột>__<i>` | Extract | Chuỗi gốc lấy từ JSON trước khi chuyển kiểu / phần thứ i của khoá suy ra |
| `_b__<trường>` | Extract 3P | Trường cấp 1 của payload sau khi parse 1 lần |
| `_doc__<cột>` | Extract 3P | Cột của bảng raw (`_doc.<cột>` trong registry) |
| `_cn__<cột>` | Extract | Cờ: có giá trị ở raw nhưng thành NULL khi chuyển kiểu. Epoch `0` không bật cờ này |
| `_unset__<cột>` | Extract | Epoch gốc bằng `0`, được ghi NULL, không tính cast-null |
| `_unavailable__<cột>` | Extract partner | Cờ: raw là giá trị TOAST thay thế `__debezium_unavailable_value` |
| `_has_value__<cột>` | Extract partner | Cờ: batch có ít nhất 1 giá trị thật (kể cả NULL thật) cho cột TOAST |
| `_known__<cột>` | Extract partner | Struct giá trị TOAST gần nhất đã biết (bước điền) |
| `_cdc_ts_ms`, `_cdc_lsn`, `_raw_ingested_at`, `_is_delete`, `_op`, `_entity_key` | Extract (hợp đồng lib §13) | Thứ tự event và khoá state |
| `_st_key`, `_st_order` | Extract | State đã lưu |
| `_status`, `_reason`, `_reject_detail` | Extract | Phân loại VALID / IGNORED / REJECTED |
| `_parse_failed`, `_key_null`, `_is_stale`, `_applicable` | Extract | Cờ xử lý từng dòng |
| `_elem`, `_pos`, `_lang`, `_align`, `_langs` | Extract 3P | Phần tử / vị trí / ngôn ngữ / phần tử ghép theo vị trí / danh sách ngôn ngữ |
| `_v_<id>_<bảng>`, `_v_wm_<tag>`, `_v_setup_<nhãn>` | Mọi nơi | Tên temp view MERGE, duy nhất theo exec / bảng |

## 6. Giá trị enum

| Trường | Giá trị |
|---|---|
| `ctrl_mng_pipeline_config.load_mode` | `CDC` (NULL = CDC) · `DOC` · `DOC_ARRAY` · `RECOMPUTE` · `APPEND` (cạnh luồng tính lại) |
| `ctrl_cfg_schema_registry.convert_rule` | `NONE` · `EPOCH_S_TS` · `EPOCH_MS_TS` · `EPOCH_US_TS` · `EPOCH_AUTO_TS` (13 chữ số là mili-giây, tối đa 10 chữ số là giây) · `ISO_UTC_TS` · `DATE_DAYS` · `DECIMAL_BASE64` · `LOWER_TRIM` · khoá suy ra: `HASH_MD5_UUID` · `HASH_SHA256` · `HASH_SHA256_PIPE`. `EPOCH_*` và `ISO_UTC_TS` chỉ đi với `data_type = timestamp`. `DATE_DAYS` vẫn là `date` |
| `json_path` snapshot | `a.b` · `$` · `_doc.<cột>` · `_root.a.b` · `_langs` · `_pos` · `_align.a` · `p1,p2,...` (chỉ `HASH_*`) |
| `ctrl_log_run.status` | `RUNNING` · `SUCCESS` · `PARTIAL_FAILED` · `FAILED` · `NO_DATA` · `SKIPPED_CONCURRENT` · `ABANDONED` |
| `ctrl_log_run.run_mode` | Extract: `INCREMENTAL` · `FULL_RELOAD` · `DRY_RUN`. NB_00: `RUN` · `DRY_RUN` (`PLAN` không ghi log) |
| `ctrl_log_run.read_mode` | Extract: `VERSION` · `FULL`. NB_00: `VERSION_INBOX` |
| `ctrl_log_table_run.status` | `SUCCESS` · `FAILED` · `NO_DATA` · `SKIPPED` (NB_00 tự suy `NOT_RUN` khi node không có dòng log) |
| `ctrl_mng_watermark.status` | Nguồn: `INITIALIZED` · `RUNNING` · `SUCCESS` · `FAILED`. Cạnh: `INITIALIZED` · `SUCCESS` · `FAILED` · `SKIPPED` · `NOT_RUN`. Dòng khoá: trạng thái run cuối |
| `ctrl_mng_watermark.watermark_column` | Nguồn: tên cột thời gian raw (`EventProcessedUtcTime`, `crawled_at`). Cạnh: `commit_ts`. Dòng khoá luồng: NULL trong notebook hiện tại |
| `ctrl_cdc_reject.reject_reason` | `MISSING_ENTITY_KEY` · `MISSING_EVENT_ORDER` · `MISSING_RAW_CURSOR` · `INVALID_PAYLOAD` |
| Lý do bỏ qua (`ignored_detail`) | Partner: `TOMBSTONE` · `OP_TRUNCATE` · `OP_MESSAGE` · `UNCONFIGURED` · `OUT_OF_SCOPE`. 3P: `OUT_OF_SCOPE` |
| Lý do cạnh (`edge_status`) | Bẩn: `MISSING_TABLE` · `NEW_EDGE` · `TABLE_RECREATED` · `VERSION_BACKWARD` · `HISTORY_GAP` · `DATA_CHANGED` · `PARENT_NOT_BUILT`. Sạch: `UNCHANGED` · `MAINTENANCE_ONLY` |
| `cast_null_policy` | `FAIL` · `WARN` |
| `slv_poi_source_map.match_rule` | `SELF` (hiện tại) · `PARTNER_LINK` · `POI_MGMT` · `MANUAL` `[PROPOSED]` |
| `slv_poi.category_rule` | `EXACT` · `SECTOR` · `SOURCE_DEFAULT` · `PASS_THROUGH` |
| `slv_poi.lifecycle_state` | `ACTIVE` · `MERGED` |
| `slv_poi_address.address_source` / `coord_source` | `3P` · `PARTNER_VIETMAP` · `PARTNER_JSON` · `NONE` / `GOOGLE_ENRICH` |
| `name_source` / `description_source` | `SOURCE` · `ENRICHMENT` · `I18N` · `CONTENT` · `FALLBACK_UNACCENT` · `FALLBACK_COPY` |
| `ref_lang_policy.fallback_method` | `UNACCENT` · `COPY` |
| `slv_poi_destination.match_rule` / `relation_type` | `WARD_PROVINCE` · giá trị `match_rule` của ref (vd `ADDR_TOKEN`) / `DIRECT` · `ANCESTOR` |

## 7. Tham số notebook

| Loại | Quy ước | Ví dụ |
|---|---|---|
| Extract | Tên thường, không tiền tố | `allow_full_scan`, `max_parallel`, `table_filter`, `running_timeout_minutes` |
| Luồng tính lại (NB_00, node, setup) | Tiền tố `p_`, **giá trị chuỗi** (pipeline truyền chuỗi), lib tự ép kiểu + kiểm tra miền | `p_pl_name`, `p_mode`, `p_force_nodes` |
| Bool | `"true"` / `"1"` / `"yes"` / `"y"` = True (`to_bool`) | |
| Danh sách | CSV, bỏ khoảng trắng, bỏ phần tử rỗng (`split_csv`) | `"slv_poi,slv_poi_address"` |
| Bắt buộc từ pipeline | `pl_name` / `p_pl_name` = `@pipeline().Pipeline` (hoặc tên luồng), `run_id` / `p_run_id` = `@pipeline().RunId` | |

## 8. Convention code

| Hạng mục | Quy ước |
|---|---|
| Ngôn ngữ | Comment, docstring, log, tài liệu bằng tiếng Việt chuẩn, từ ngữ đơn giản |
| Docstring | Mỗi hàm: mục đích 1 dòng → `Input :` → `Output:` → `Ví dụ :` (giá trị cụ thể) |
| Đánh dấu thay đổi | `[SỬA dd/mm]`, `[THÊM dd/mm]`, kèm phạm vi khi cần: `[SỬA 03/10 - 3P]`, `[03/10 → LIB]`, `[05/10 review #2]`, `[H1 04/10]`, `[SỬA C2 04/10]`. Ghi **vì sao**, không chỉ ghi đã làm gì |
| Nhãn tài liệu | `[PROPOSED]` tên mới chưa chốt · `[VERIFY]` cần kiểm tra trên Fabric · `[ASSUMED]` giả định chưa xác nhận · `[NEEDS-SCHEMA]` cần schema nguồn · `OD-xx` quyết định mở · `ADR-xx` quyết định kiến trúc |
| Không viết cứng | Tên bảng / cột / lang / rule / notebook đọc từ ctrl, ref, tham số. Tên 4 phần kiểu `sgr_visitvn_stg.*` cấm (không đổi theo môi trường được) |
| An toàn SQL | Tên ghép vào SQL phải qua `is_identifier` / `is_fq_name` rồi `quote_name`; giá trị truyền bằng tham số `spark.sql(..., args={...})` |
| Lib | Chỉ định nghĩa; không đọc / ghi khi `%run`; không `spark.conf.set`; không phụ thuộc nguồn cụ thể. Deploy lib **trước** notebook gọi |
| Lỗi | Cấu hình sai → `ConfigError` gom đủ lỗi, raise **trước** khi ghi. Lỗi tạm thời (xung đột Delta, HTTP 430, mất kết nối) → `with_retry` (6 lần, 2s→32s + jitter) |
| Ghi bảng ctrl | Chỉ luồng chính ghi (luồng con / node chỉ append log của mình); MERGE theo khoá logic hoặc `NOT EXISTS` trước INSERT (Delta không có PK) |
| Thời gian | Ghi UTC; hiển thị giờ VN bằng `from_utc_timestamp(..., 'Asia/Ho_Chi_Minh')` |
| Bảng mới | `optimizeWrite` + `autoCompact` bật; không `CLUSTER BY` trên Runtime 1.3 |
| Script kiểm tra | Chỉ đọc, dán cả file vào 1 cell, in đủ để gửi lại; ghi rõ kết quả kỳ vọng |
| Kiểm chứng | Code mới chưa được tin cho tới khi chạy kiểm chứng (test local hoặc chạy dev); không suy đoán dữ liệu — hỏi hoặc viết script chỉ đọc |
