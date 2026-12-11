Sau mỗi thay đổi nghiệp vụ của bảng trong file này, cùng task cập nhật file này trước review.

# 0. Hiện trạng `lh_vv_silver.dbo.slv_poi_amenity`

Mô tả lấy từ code sau task 20261210-amenity-consumer-cutover (cutover bước 5-8 của `docs/context/master-data-amentity/amenity_design.md` §11). Không thêm rule. Chỗ code không ghi: `MISSING`.

Nguồn: `notebooks/NB_SLV_POI_AMENITY.ipynb` (markdown đầu, `d1amenmatch`, `d1amenbuild`), `notebooks/NB_SETUP_POI_AMENITY.ipynb` (DDL và cạnh), `notebooks/NB_SETUP_INITIAL_DDL.ipynb` (`init_tables`, `init_seed_ctrl`), `notebooks/NB_CREATE_DDL.ipynb` (`amcutpy`), `tests/test_poi_amenity_contract.py`.

- Bảng vật lý: `lh_vv_silver.dbo.slv_poi_amenity`. Notebook: `NB_SLV_POI_AMENITY`. `SPEC.trg_tbl = slv_poi_amenity`. `write_mode = MERGE`.
- Grain / khóa MERGE: (`poi_id`, `enum_group_code`, `enum_code`, `lang`). Mỗi giá trị khớp có một dòng cho mỗi `lang` của dòng từ điển đó.
- `SPEC.inputs`: `amenity` = `slv_3p_poi_amenity`, `entity` = `slv_poi_entity_non_enrich`, `dict` = `slv_ref_dictionary_amenities`, `svc` = `slv_pn_business_services`, `i18n` = `slv_pn_business_service_i18ns`. `required_inputs` là cả năm. Từ điển: chỉ dòng live (lib) có `is_category = false`. Không đọc từ điển cũ, không còn tập khớp ghim cứng trong notebook (D-43).
- `poi_id` google lấy từ `slv_3p_poi_amenity.poi_id` (`HASH_MD5_UUID(source_name, source_id)`). POI bắt nguồn từ bronze `sgm` dùng cùng `poi_id` và từ điển `source_name = google`. `poi_id` partner là `uuid_md5(business_service_id, 'partner')` (D-2).
- Bốn nhánh khớp, mọi nhánh cùng `business_sector_code` của từ điển = `business_sector` của POI trong `slv_poi_entity_non_enrich` (D-69):
  1. Google `gg_bool`: khoá lá của mỗi object trong `source_flags_json` có giá trị chuỗi `true`, khớp `enum_map_value` (`map_type = gg_bool`). Khoá lá là duy nhất (F-01).
  2. Google `gg_type`: từng phần tử `types_json` của POI google trong entity, đúng chữ, khớp `enum_map_value` (`map_type = gg_type`).
  3. Partner: `amentities.facilities.specialty_tags` của i18n `locale = 'vi'`; giá trị NULL thì lấy cùng path trên `slv_pn_business_services` (D-11). Nhãn đã trim khớp `enum_map_value` của dòng `source_name = partner`, `map_type = enum`, `enum_group_code = specialty_tags` (D-64, AD-7). Ngành partner = ngành của entity (= `slv_pn_business_services.business_sector`, D-12).
  4. Ngành NULL không khớp, chỉ đếm `partner_sector_null` (không còn dừng).
- Giá trị không khớp không tạo dòng (D-48). Metric `unmatched_by_source_sector` (top 50 theo `nguồn|ngành`) và warn `unmatched_values`.
- Gộp về khoá bằng `min()` của `business_sector`, `amenity_group`, `enum_label`. Một khoá có hơn một bộ giá trị khác nhau thì dừng (`value_cols_conflict`), không ghi. `aggregate_conflicts` (pure, `d1amenmatch`) mô tả cùng luật cho test.
- `block_checks`: `null_value_cols` = `business_sector`, `amenity_group` hoặc `enum_label` NULL.
- Cột nghiệp vụ `OUT_COLS`: `poi_id`, `business_sector`, `enum_group_code`, `enum_code`, `lang`, `amenity_group`, `enum_label`. `business_sector` là mã ngành.
- DDL: `poi_id`, `enum_group_code`, `enum_code`, `lang` là `STRING NOT NULL`; `business_sector`, `amenity_group`, `enum_label` là `STRING` nullable (chỉ cột khóa NOT NULL). Cột kỹ thuật nullable: `row_hash STRING`, `created_at TIMESTAMP`, `updated_at TIMESTAMP`, `deleted_at TIMESTAMP`.
- DataFrame rỗng khi không khớp là trạng thái hợp lệ để RECOMPUTE soft-delete.
- Pipeline `PL_VV_TRANS_SLV_TO_ENR_15M`, `load_mode = RECOMPUTE`, `priority = 1`. Cạnh active (`src_schema` và `trg_schema` `lh_vv_silver.dbo`): `slv_3p_poi_amenity`, `slv_poi_entity_non_enrich`, `slv_ref_dictionary_amenities` (cạnh 131), `slv_pn_business_services`, `slv_pn_business_service_i18ns`. Cạnh `ref_dictionary_amenities` (63) tắt; seed mới không có dòng này. `slv_poi_amenity` không còn là đầu vào của `gld_enr_poi_info` (cạnh 78 tắt).
- `NB_SETUP_POI_AMENITY` UPSERT các cạnh trên, RETIRE `slv_poi_entity` và `ref_dictionary_amenities` → `slv_poi_amenity`. `nb_name` trên cạnh: `NULL` khi cột tồn tại.
- Môi trường đã migrate: bảng khoá cũ được sao lưu `_bak_20261210` và tạo lại bởi `NB_CREATE_DDL` cell `amcutpy`; `wm_e__slv_poi_amenity__*` bị xoá theo tiền tố chính xác.

# 1. Table: `gld_srv_poi_amenity`

`NB_GLD_SRV_POI_AMENITY` RECOMPUTE `lh_vv_gold.dbo.gld_srv_poi_amenity`. Bản 1-1 của `slv_poi_amenity`: `build` trả `select(*OUT_COLS)`. Grain và khóa MERGE: (`poi_id`, `enum_group_code`, `enum_code`, `lang`). `write_mode = MERGE`. `SPEC.inputs`: `amenity` = `slv_poi_amenity`. `required_inputs` = (`amenity`,). `poi_id` google của amenity vẫn không nằm trên `gld_srv_poi_info` (D-2).

| Cột gold | Nguồn | Kiểu | Ghi chú |
|---|---|---|---|
| `poi_id` | `slv_poi_amenity.poi_id` | `STRING NOT NULL` | khóa |
| `business_sector` | `slv_poi_amenity.business_sector` | `STRING` | mã ngành |
| `enum_group_code` | `slv_poi_amenity.enum_group_code` | `STRING NOT NULL` | khóa |
| `enum_code` | `slv_poi_amenity.enum_code` | `STRING NOT NULL` | khóa |
| `lang` | `slv_poi_amenity.lang` | `STRING NOT NULL` | khóa, ngôn ngữ của `enum_label` |
| `amenity_group` | `slv_poi_amenity.amenity_group` | `STRING` | |
| `enum_label` | `slv_poi_amenity.enum_label` | `STRING` | |
| `load_origin` | — | `STRING` | chỉ gold; `NULL` cho dòng node, `LEGACY_INIT` cho dòng legacy |

- `load_origin` (lib `OWNER_COL`): MERGE của node không xoá mềm dòng có `load_origin` khác NULL; lần đầu node khớp khóa thì nhận dòng (đặt NULL). Cột không có ở `apps`.
- Dòng legacy do `NB_SETUP_LEGACY_GOLD_POI` (`p_scope = gld`, stage `amenity`) ghi theo khóa mới (dòng `LEGACY_INIT` không còn trong nguồn bị xoá mềm, D-12): đọc `slv_ref_dictionary_amenities` live, `is_category = false`; ba cách khớp D-49 (mã thô `map_type <> gg_bool`, nhãn `en`/`vi`, cờ `true` theo khoá lá của path với `gg_bool`), cùng `source_name` và ngành; mở rộng ra mọi `lang` của giá trị; khóa có nhãn xung đột bị bỏ (`label_drop_n`).
- Notebook không gán `created_at` hay `updated_at`. `sql_merge_target` trong `NB_LIB_TRANSFORM_SLV_GLD` ghi `row_hash`, `created_at`, `updated_at`, `deleted_at`.
- Pipeline `PL_VV_TRANS_SLV_TO_GLD_1H`. Một cạnh `slv_poi_amenity` → `gld_srv_poi_amenity`, `load_mode = RECOMPUTE`, `priority = 1`, `nb_name = NB_GLD_SRV_POI_AMENITY`.
- PostgreSQL `apps.srv_poi_amenity` (`sql/postgres/gld_srv_serve.pg.sql`): cùng cột nghiệp vụ, khóa chính (`poi_id`, `enum_group_code`, `enum_code`, `lang`), không có `load_origin`. Bảng chỉ đổi ở Phase B, trong cửa sổ phát hành API của task T3 (`poi-amenity-api-enum-fields`); JSON API do T3 định nghĩa.
