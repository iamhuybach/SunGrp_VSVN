# Hướng dẫn kiểm chứng runtime

Trạng thái: S6–S9 đạt (OBS-S6, OBS-V6, OBS-S7, OBS-S8, OBS-S9). Lịch ENR đã bật lại. Gate runtime pass (người dùng duyệt 2026-12-09).

## Phạm vi và môi trường

Portal PostgreSQL DEV, schema `poi_mgmt`, database của Web Portal. Role là chủ ba bảng `amenity`, `amenity_map_source`, `policy` (team Data). Không dùng database partner. Không ghi host, user, password vào file kết quả.

Không deploy trong phase implement. Không chạy `pmedgepy` trước khi S6 và V6 đạt, và chỉ khi lịch `PL_VV_TRANS_SLV_TO_ENR_15M` đã tạm dừng (D-104).

Hợp đồng Portal BE (`docs/context/master-data-amentity/portal_handoff_amenity.md`): một giá trị mới dùng một UUID, ghi cùng `amenity_id` hoặc `policy_id` trên mọi dòng `lang`, cùng transaction với dòng map. Không DELETE; ngừng dùng bằng `is_active = false`. Không ghi `created_at`. `updated_at`: mặc định `now()` khi INSERT, trigger `BEFORE UPDATE` gán `now()` khi UPDATE (D-102, OBS-R02); BE không ghi cột này. Hash explicit theo CHECK `md5(c1 || '|' || … || '|' || lang)::uuid::text`. Đổi schema chỉ qua team Data và file DDL.

## Điều kiện tiên quyết

- Ba bảng đã có trong `poi_mgmt` và đang trống (0 dòng).
- File `sql/portal/init/portal_master_seed.pg.sql` trong repo.
- Client SQL, cùng cách đã chạy file DDL. Chạy cả file một lần trong một session. File không có lệnh psql.

## Baseline trước khi chạy

```sql
SELECT 'amenity' AS t, count(*) AS n FROM poi_mgmt.amenity
UNION ALL SELECT 'amenity_map_source', count(*) FROM poi_mgmt.amenity_map_source
UNION ALL SELECT 'policy', count(*) FROM poi_mgmt.policy;
```

Kỳ vọng: ba dòng, `n` đều là 0.

## Các bước thực hiện

1. Không chạy lại `sql/portal/init/portal_master_ddl.pg.sql`. DDL đã commit. Chạy lại sẽ raise ở preflight và rollback.

2. Bằng role chủ bảng trên portal DEV, chạy cả file `sql/portal/init/portal_master_seed.pg.sql` một lần trong một session. Dùng Execute Script của client SQL, cùng cách đã chạy DDL.

Nếu dùng psql:

```text
psql -v ON_ERROR_STOP=1 -f sql/portal/init/portal_master_seed.pg.sql
```

Không đặt `search_path` bên ngoài. File tự `SET LOCAL search_path TO poi_mgmt`, khóa `EXCLUSIVE`, rồi INSERT và kiểm tra trong cùng transaction. `updated_at` là `now()` theo `TimeZone = UTC`.

3. Nếu script kết thúc không có `RAISE EXCEPTION` và có `COMMIT`, các kiểm tra trong file đã đạt: 1,008 / 812 / 504, một id cho ba `lang`, `formula_parity`, `python_parity`.

## Kiểm tra kết quả

Chạy lại câu đếm ở mục Baseline.

Kỳ vọng: `amenity` 1008, `amenity_map_source` 812, `policy` 504.

Dán output đã làm sạch vào `.ai/tasks/20261208-amenity-policy-master-ingest/evidence/results/r01_seed.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret. Có thể thêm một dòng `COMMIT` hoặc câu thông báo psql, không dán connection string.

## Chạy lại để kiểm tra idempotency

Chạy lại đúng lệnh seed ở bước 2.

Kỳ vọng: `RAISE EXCEPTION 'pm_seed: bảng đã có dữ liệu'`, rollback, không thêm dòng. Câu đếm vẫn 1008 / 812 / 504.

DDL không chạy lại. Nếu chạy lại, preflight raise và không đổi bảng.

## Kiểm tra log và watermark

Seed không ghi bảng `ctrl_*`. Không có trigger `pm_set_updated_at`. `updated_at` của mọi dòng seed là `now()` của transaction. Watermark Fabric chưa áp dụng ở bước này.

## Rollback và forward recovery

Repo không có lệnh DROP. Trước khi Fabric đọc, việc xóa seed trên DEV là quyết định của người dùng và chạy tay ngoài file repo. Sau khi Fabric đã đọc, chỉ đi tiếp: `is_active = false`, dòng mới, hoặc file ALTER do team Data review. Không DELETE cho role Portal BE.

Rollback cạnh từ điển, khi đã chạy `pmedgepy`: dưới khoá `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M`, lease 90 phút, cùng cách giữ và nhả khoá của cell `gldprdddlpy`. Chỉ tắt hai cạnh vào từ điển. Không DROP.

```sql
UPDATE lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
SET is_active = 0
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_ENR_15M'
  AND trg_tbl = 'slv_ref_dictionary_amenities'
  AND src_tbl IN ('slv_pm_amenity', 'slv_pm_amenity_map_source')
  AND is_active = 1;
```

Nhả khoá trong `finally`. Cổng ENR thành inert vì `edge_on = 0`. Muốn về cổng cũ: deploy lại bản `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json` từ git trước thay đổi `PM_MASTER_CHANGED`. Pipeline master: tắt lịch, không DROP bảng.

Mẫu grant, thay placeholder lúc chạy, không commit tên role thật:

```sql
GRANT USAGE ON SCHEMA poi_mgmt TO <fabric_read_role>, <portal_be_role>;
GRANT SELECT ON poi_mgmt.amenity, poi_mgmt.amenity_map_source, poi_mgmt.policy TO <fabric_read_role>;
GRANT SELECT, INSERT, UPDATE ON poi_mgmt.amenity, poi_mgmt.amenity_map_source, poi_mgmt.policy TO <portal_be_role>;
```

Không GRANT DELETE, không GRANT TRUNCATE. P07 qua kết nối Fabric, một Lookup:

```sql
SELECT has_schema_privilege('poi_mgmt', 'USAGE') AS u,
       has_table_privilege('poi_mgmt.amenity', 'SELECT')
         AND has_table_privilege('poi_mgmt.amenity_map_source', 'SELECT')
         AND has_table_privilege('poi_mgmt.policy', 'SELECT') AS r,
       has_table_privilege('poi_mgmt.amenity', 'INSERT,UPDATE,DELETE,TRUNCATE')
         OR has_table_privilege('poi_mgmt.amenity_map_source', 'INSERT,UPDATE,DELETE,TRUNCATE')
         OR has_table_privilege('poi_mgmt.policy', 'INSERT,UPDATE,DELETE,TRUNCATE') AS w;
```

Đạt khi `u` và `r` là true, `w` là false. Grant và P07 không chặn lệnh seed của role chủ bảng. Dán P07 vào `evidence/results/r00_portal_ddl.txt` khi chạy, không dán tên role nếu đó là secret.

## P04 — Copy Append giữ schema

Môi trường: Fabric DEV, lakehouse `lh_vv_bronze`, kết nối portal PostgreSQL đã dùng cho P07. Không ghi host, user, password.

1. Notebook Spark gắn `lh_vv_bronze`. Dán `evidence/probes/p04_append_schema.py`, đặt `PHASE = "before"`, chạy. Script tạo `lh_vv_bronze.dbo.brz_pm_ddl_probe` nếu chưa có (cột `policy` theo DDL portal, cộng ba cột kỹ thuật `STRING`, mọi cột nullable, không `TBLPROPERTIES`). Không DROP. Nếu bảng đã có và schema lệch, dừng, không copy.

2. Tạo pipeline từ `evidence/probes/p04_pl_append_schema.json`, hoặc sửa activity Copy có sẵn: source là câu SQL trong file đó, sink Lakehouse `Tables` / `brz_pm_ddl_probe`, `tableActionOption` `Append`, không khai schema cột trên tab Mapping. Chạy một lần.

3. Cùng notebook, đặt `PHASE = "after"`, chạy lại. Không in nội dung dòng.

Đạt khi activity Succeeded và các dòng `SPARK_FIELDS` sau copy trùng từng dòng với lần `before` (tên, kiểu, nullable, thứ tự). Dán hai khối `SPARK_FIELDS`, dòng `ROW_COUNT`, trạng thái activity và pipeline run id vào `evidence/results/p04_append_schema.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret, không dán giá trị cột `policy`.

## S4 — chạy `pmddlpy`

Môi trường: Fabric DEV. Notebook `notebooks/NB_CREATE_DDL.ipynb` đã gắn `lh_vv_bronze` và `lh_vv_silver`. Không có tham số cho cell này.

1. Mở notebook trên DEV. Chạy riêng cell có id `pmddlpy` (comment đầu ghi task `20261208-amenity-policy-master-ingest`). Không chạy các cell khác. Cell tạo 7 bảng bằng `CREATE TABLE IF NOT EXISTS` khi schema trống hoặc đã khớp, và raise khi bảng đã có nhưng lệch cột.

2. Chờ SQL analytics endpoint nhìn thấy bảng. Trên endpoint `lh_vv_bronze`:

```sql
SELECT name FROM sys.tables
WHERE name IN (N'brz_pm_amenity', N'brz_pm_amenity_map_source', N'brz_pm_policy')
ORDER BY name;
```

Trên endpoint `lh_vv_silver`:

```sql
SELECT name FROM sys.tables
WHERE name IN (
    N'slv_pm_amenity', N'slv_pm_amenity_map_source', N'slv_pm_policy',
    N'slv_ref_dictionary_amenities')
ORDER BY name;
```

Nếu thiếu tên, chờ endpoint đồng bộ rồi chạy lại câu đó. Không DROP.

3. Chạy lại đúng cell `pmddlpy` một lần nữa.

Đạt khi lần đầu và lần hai đều in `pm ddl 7` và không raise, endpoint bronze có 3 tên, endpoint silver có 4 tên. Dán hai dòng in và hai kết quả `name` vào `.ai/tasks/20261208-amenity-policy-master-ingest/evidence/results/s04_pmddl.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.

## S5 — P02 và P03

Đã đạt (OBS-S5). P02 và P03 nằm ở `evidence/results/`. Không chạy lại.

## S6 — nạp master

Môi trường: Fabric DEV. File `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json`. Kết nối deploy: `conn_portal_pg` (portal DEV, schema `poi_mgmt`) và `conn_lh_vv_silver_by_sqlep`. Không ghi host, user, password, GUID vào file kết quả.

Tham số pipeline:

- `p_full_reload` = true cho lần nạp đầy đủ, rồi false cho lần idle và lần cửa sổ.
- `p_tables` = `amenity,amenity_map_source,policy`.
- `workspace_id`, `lh_vv_bronze_id`, `lh_vv_silver_id`: đúng workspace và hai lakehouse đã gắn notebook `NB_CREATE_DDL`. Không để trống, không để chữ `PENDING`.
- `v_portal_schema` là biến, mặc định `poi_mgmt`. Không đưa thành tham số trigger.

0. Gắn connection sau khi đưa JSON lên Fabric. File trong repo là ARM template, connection là placeholder `[parameters('…')]`; không gắn thì Fabric báo `Failed to load the connection` (lần chạy 1, `evidence/results/s06_run1_connection.txt`). Trong editor pipeline, mở tab Settings/Source của từng activity và chọn connection thật:
   - `ForEach_Table` → `Lookup_WM`, `Lookup_L1_FP`: connection SQL endpoint `lh_vv_silver` (vai `conn_lh_vv_silver_by_sqlep`).
   - `ForEach_Table` → `Lookup_SRC_FP`, và `ForEach_Table` → `If_Load` → `Copy_BRZ` source: connection PostgreSQL portal DEV đã dùng cho P07 (vai `conn_portal_pg`, role chỉ đọc). Loại connection phải khớp source `AzurePostgreSqlSource`; nếu connection P07 là loại khác thì dừng và báo.
   - `Copy_BRZ` sink và `Copy_L1` dùng Lakehouse theo tham số `workspace_id`, `lh_vv_bronze_id`, `lh_vv_silver_id`, không cần connection.
   Save, rồi mở lại JSON của pipeline: không còn chuỗi `[parameters(`. Không ghi GUID connection vào repo hay file kết quả.
1. Deploy pipeline. Chạy một lần với `p_full_reload` = true.
2. Dừng. R4 (V2) phải đạt trên cả 3 bảng trước lần incremental. Trên portal và trên SQL endpoint `lh_vv_silver`, so `max(updated_at)` theo UTC:

```sql
SELECT 'amenity' AS t, max(updated_at) AT TIME ZONE 'UTC' AS mx FROM poi_mgmt.amenity
UNION ALL SELECT 'amenity_map_source', max(updated_at) AT TIME ZONE 'UTC' FROM poi_mgmt.amenity_map_source
UNION ALL SELECT 'policy', max(updated_at) AT TIME ZONE 'UTC' FROM poi_mgmt.policy;
```

```sql
SELECT 'amenity' AS t, MAX(updated_at) AS mx FROM dbo.slv_pm_amenity
UNION ALL SELECT 'amenity_map_source', MAX(updated_at) FROM dbo.slv_pm_amenity_map_source
UNION ALL SELECT 'policy', MAX(updated_at) FROM dbo.slv_pm_policy;
```

Đạt khi từng cặp bằng nhau tới microsecond. Nếu lệch, dừng. Không chạy incremental.

3. Chạy lại với `p_full_reload` = false, không sửa portal. Kỳ vọng cả 3 bảng vào nhánh không copy (idle, 3 skip). Pipeline Succeeded.
4. Sửa một dòng amenity trên portal DEV, không ghi `updated_at`. Trigger `amenity_set_updated_at` (D-102, OBS-R02) phải tự gán `updated_at = now()`. Câu lệnh giữ nguyên nội dung dòng và trả về `updated_at` mới:

```sql
UPDATE poi_mgmt.amenity
SET is_active = is_active
WHERE amenity_id = (SELECT amenity_id FROM poi_mgmt.amenity ORDER BY amenity_id LIMIT 1)
  AND lang = 'vi'
RETURNING amenity_id, lang, updated_at AT TIME ZONE 'UTC' AS updated_at_utc, now() AT TIME ZONE 'UTC' AS server_now_utc;
```

Đạt khi trả 1 dòng và `updated_at_utc` = `server_now_utc`. Nếu `updated_at_utc` là giờ seed cũ thì trigger không chạy: dừng.

5. Chạy lại pipeline, `p_full_reload` = false. Kỳ vọng chỉ bảng `amenity` copy; `amenity_map_source` và `policy` skip. `MAX(updated_at)` của `slv_pm_amenity` trên endpoint bằng `max(updated_at)` portal theo UTC, và bằng `updated_at_utc` của bước 4. `_watermark_from` của batch mới không rỗng.

SQL endpoint đọc Delta có độ trễ: ngay sau Copy, endpoint có thể chưa thấy batch mới (OBS-S6), và endpoint `lh_vv_bronze` có thể chậm hơn `lh_vv_silver`. Đợi vài phút rồi chạy lại câu kiểm tra, hoặc kiểm bằng Spark. Không kết luận thiếu dữ liệu khi chưa refresh. SQL endpoint hiển thị `datetime2` có thể cắt phần lẻ giây; so microsecond bằng `CONVERT(varchar(30), …, 126)`.

Dán R4 vào `.ai/tasks/20261208-amenity-policy-master-ingest/evidence/results/r4_v2.txt`. Dán lần idle và lần cửa sổ vào `evidence/results/r5_incremental.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.

## S7 — từ điển

Môi trường: Fabric DEV. Notebook `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb`, đã `%run NB_LIB_TRANSFORM_SLV_GLD`. Lakehouse silver đã gắn. `run_node` cần cạnh active vào `slv_ref_dictionary_amenities` cho cả DRY_RUN (S7-HOLD), nên bước 2 chạy sau S8 bước 1 (D-104).

1. Đặt `p_selftest` = `true`. Các tham số còn lại giữ mặc định của cell `dictparam`. Chạy notebook. Kỳ vọng thoát với `{"status":"V6_PASS","full_gate":[1,0]}` và không ghi bảng từ điển. Đã đạt (OBS-V6).
2. Sau S8 bước 0 và 1: đặt `p_selftest` = `false`, `p_mode` = `DRY_RUN`. Chạy notebook.

Đạt khi DRY_RUN không raise, `category_rows` = 1134, `amenity_rows` = 1302, tổng 2436, `quarantined_rows` ba khóa đều 0, `orphan_map_rows` = 0, `version_conflict` hai khóa đều 0, `l1_max_loaded_at` có hai khóa `amenity` và `map`. `l1_rows.amenity` = 2016 và `l1_duplicate_versions.amenity` khác 0 là bình thường (L1 giữ hai batch sau S6). Dán `qg_json.metrics` của DRY_RUN vào `evidence/results/s07_dry_run.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.

Không đạt: chạy câu rollback cạnh ở mục Rollback, giữ lịch ENR tạm dừng, dừng và báo.

## S8 — cạnh và cổng ENR

0. Nếu lịch `PL_VV_TRANS_SLV_TO_ENR_15M` đang bật: tạm dừng lịch, đợi lần chạy đang dở (nếu có) kết thúc. Ghi lại trạng thái lịch trước khi dừng.
1. Notebook `NB_CREATE_DDL`, chạy riêng cell `pmedgepy`. Không chạy cell khác. Kỳ vọng in `pmedge 2 active / 2 inactive` và không raise. Chạy lại đúng cell: cùng dòng in, không thêm dòng config. Sau bước này chạy S7 bước 2.
2. Sau khi S7 bước 2 đạt: deploy `pipelines/PL_VV_TRANS_SLV_TO_ENR_15M/PL_VV_TRANS_SLV_TO_ENR_15M.json` (cổng có `PM_MASTER_CHANGED`, token theo từng input), nếu bản trên Fabric chưa phải bản này.
3. Chạy ENR bằng tay 2 lần. Lần đầu `gate_reason` = `PM_MASTER_CHANGED` và node từ điển RUN thành công. Lần sau = `NO_DATA`.
4. Sau hai lần, bật lại lịch `PL_VV_TRANS_SLV_TO_ENR_15M` như trạng thái ghi ở bước 0. Không bật lịch trước đó.

Dán dòng in và số cạnh active/inactive vào `evidence/results/s08_edges.txt`. Dán hai `gate_reason`, `amenity_at`, `map_at`, `seen_amenity`, `seen_map` vào `evidence/results/s08_gate.txt`. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.

## S9 — đối chiếu bước 4

Dừng để người dùng duyệt. Chưa bật hai cạnh sang consumer. Trên endpoint `lh_vv_silver`, chạy hai câu và ghi vào `evidence/results/r04_step4_compare.md`.

(a) Dòng `is_category = true` với từ điển place type cũ:

```sql
SELECT 'new_category' AS side, COUNT(*) AS n
FROM dbo.slv_ref_dictionary_amenities
WHERE is_category = 1 AND deleted_at IS NULL
UNION ALL
SELECT 'old_place_type', COUNT(*)
FROM dbo.ref_dictionary_place_type;
```

(b) Dòng `is_category = false` với từ điển amenity cũ:

```sql
SELECT 'new_amenity' AS side, COUNT(*) AS n
FROM dbo.slv_ref_dictionary_amenities
WHERE is_category = 0 AND deleted_at IS NULL
UNION ALL
SELECT 'old_amenity', COUNT(*)
FROM dbo.ref_dictionary_amenities;
```

File này để người dùng duyệt, không có mốc số bắt buộc trong repo. Tối đa 50 dòng. Không dữ liệu cá nhân, không secret.

## Kết quả người dùng ghi nhận

- Seed: `.ai/tasks/20261208-amenity-policy-master-ingest/evidence/results/r01_seed.txt`
- DDL đã ghi tại `evidence/results/r00_portal_ddl.txt` (OBS-R00). Không tạo file mới cho DDL.
- P04 đã ghi tại `evidence/results/p04_append_schema.txt` (OBS-P04).
- S4 đã ghi tại `evidence/results/s04_pmddl.txt` (OBS-S4).
- P02 đã ghi tại `evidence/results/p02_enr_gate.txt` (OBS-P02).
- P03 đã ghi tại `evidence/results/p03_lookup_endpoint.txt` (OBS-S5).
- S6 R4: `evidence/results/r4_v2.txt`. R5: `evidence/results/r5_incremental.txt` (OBS-S6).
- S7: `evidence/results/v06_selftest.txt`, `evidence/results/s07_dry_run.txt` (OBS-V6, OBS-S7).
- S8: `evidence/results/s08_edges.txt`, `evidence/results/s08_gate.txt` (OBS-S8). Bước 4: người dùng xác nhận đã bật lại lịch.
- S9: `evidence/results/r04_step4_compare.md`, người dùng duyệt 2026-12-09 (OBS-S9).
