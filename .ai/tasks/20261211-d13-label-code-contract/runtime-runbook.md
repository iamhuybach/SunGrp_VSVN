# Hướng dẫn kiểm chứng runtime

Trạng thái: `CHỜ CHẠY`

Nguồn thiết kế: `architecture.md` Main brief, §11 (`d13constpy`/`d13py`), §12 (`d13rbpy`), §13 (thứ tự runtime), §17 (khôi phục), §18 (quan sát), §21 (rollback), §23 (R-D13-1..8, R11-D13), §24 (probe), §25 (yêu cầu runbook). Quyết định: D-01, D-08..D-16, D-18, D-24..D-29; sai lệch triển khai ở `decision.md` `## Sai lệch so với kiến trúc`. Probe: `evidence/plan.md`.

## Phạm vi và môi trường

- Môi trường: **Fabric DEV** (workspace `sgr_visitvn_dev`) và **PostgreSQL DEV**. Production chạy lại nguyên runbook này trong cửa sổ riêng do người dùng duyệt (`p_target_ws=sgr_visitvn_prd_batch`, input T3 của production). Production nằm ngoài phạm vi task này.
- Người dùng (2026-12-11, cutover D-13): "Chạy RUN 10.2 trước. Có thể migrate cột nhưng notebook phải sửa để lần sau chạy lại ra được đúng result mong muốn chứ không chỉ migrate mỗi data". Vì vậy runbook gồm cả migrate dữ liệu (`d13py`) lẫn chạy lại node và legacy bằng code mới, rồi kiểm idempotency.
- Task này nhận bước 12 (bật lại lịch và Copy Job) và bước 13 (S5, Phase B PostgreSQL cùng T3) từ runbook task `20261210-amenity-consumer-cutover` theo D-14 của task đó ("Đồng ý chuyển"). Hai bước này là bước 11 và 10 dưới đây. Task này cũng nhận bước 14 (S6 `amdictdroppy`) theo D-15 của task cutover (D-28); đó là bước 12 dưới đây.
- `services/data-serving-service` thuộc T3. Runbook chỉ tham chiếu bước deploy API của T3, không mô tả.
- Runbook không chứa credential. `psql`/`pg_dump` dùng biến môi trường (`PGHOST`, `PGDATABASE`, `PGUSER`, …) mà người chạy đã cấu hình cho PostgreSQL DEV.

Bảng bị đổi, backup và cách quay lại:

| Bảng | Thay đổi (`d13py`) | Backup | Lệnh rollback | Forward recovery |
|---|---|---|---|---|
| `lh_vv_silver.dbo.slv_poi_amenity` | `ALTER TABLE … ADD COLUMNS` `category_group_code`, `category_group` (sau `enum_label`) | `lh_vv_silver.dbo.slv_poi_amenity_bak_20261211` | `d13rbpy` (DROP + CREATE DDL cũ `SLV_AM_OLD` + INSERT từ backup), rồi ENR ép `slv_poi_amenity` bằng code cũ (RB-2) | Chạy lại `d13py`; ENR ép `p_force_nodes=slv_poi_amenity` |
| `lh_vv_gold.dbo.gld_srv_poi_info` | Backup, DROP, CREATE `INFO_NEW`, INSERT từ backup (`business_category` ← `business_category_code`) | `lh_vv_gold.dbo.gld_srv_poi_info_bak_20261211` | `d13rbpy` (DDL cũ `INFO_OLD`) | Chạy lại `d13py` (tiếp theo trạng thái); GLD_30M ép `gld_srv_poi_info` |
| `lh_vv_gold.dbo.gld_init_srv_poi_info` | Như trên | `lh_vv_gold.dbo.gld_init_srv_poi_info_bak_20261211` | `d13rbpy` | Chạy lại `d13py`; legacy `p_scope=gld_init` RUN |
| `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | `ADD COLUMNS` `business_sector_label`, `business_category_label` (sau `review_summary`) | `lh_vv_gold.dbo.gld_srv_poi_multi_lang_bak_20261211` | `d13rbpy` (DDL cũ `ML_OLD`) | Chạy lại `d13py`; GLD_30M ép `gld_srv_poi_multi_lang` |
| `lh_vv_gold.dbo.gld_init_srv_poi_multi_lang` | Như trên | `lh_vv_gold.dbo.gld_init_srv_poi_multi_lang_bak_20261211` | `d13rbpy` (DDL cũ `ML_INIT_OLD`) | Chạy lại `d13py`; legacy `gld_init` RUN |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | Backup, DROP, CREATE `AMENITY_NEW` (khoá `poi_id`, `amenity_group`, `amenity`, `lang`), INSERT theo `AMENITY_FILL` | `lh_vv_gold.dbo.gld_srv_poi_amenity_bak_20261211` | `d13rbpy` (DDL cũ `AMENITY_OLD`) | Chạy lại `d13py`; GLD_1H ép `gld_srv_poi_amenity` |
| `lh_vv_gold.dbo.gld_init_srv_poi_amenity` | Như trên | `lh_vv_gold.dbo.gld_init_srv_poi_amenity_bak_20261211` | `d13rbpy` | Chạy lại `d13py`; legacy `gld_init` RUN |
| `lh_vv_ctrl.dbo.ctrl_mng_pipeline_config` | Thêm 1 cạnh `PL_VV_TRANS_SLV_TO_GLD_30M`: `slv_ref_dictionary_amenities` → `gld_srv_poi_multi_lang`. Chép mọi cột của cạnh mẫu `slv_poi_entity_non_enrich` → `gld_srv_poi_multi_lang`, `id` = max + 1 | Không cần. Dòng mẫu và cạnh mới in trong `r01_d13.json` | `d13rbpy` đặt `is_active = 0` | Chạy lại `d13py` (cạnh `ABSENT` → INSERT) |
| `apps.srv_poi_amenity` (PG) | DROP + CREATE đúng khối trong `sql/postgres/gld_srv_serve.pg.sql` (Phase B) | `apps.srv_poi_amenity_bak_20261211` | RB-3 (transaction ngược, DDL cũ lấy từ P04) | Sửa nguyên nhân, chạy lại transaction (transaction lỗi thì `apps` không đổi) |
| `apps.srv_poi_info` (PG) | `DROP COLUMN IF EXISTS business_category_code` | Không cần. Cột này chỉ có nếu Phase B cũ của cutover đã chạy, mà bước đó đã dời sang đây | Không thêm lại (RB-3 không có bước này) | — |
| `apps.srv_poi_multi_lang` (PG) | `ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text` (cuối bảng) | Không cần (cột mới) | RB-3: `DROP COLUMN` hai cột | — |
| `lh_vv_silver.dbo.ref_dictionary_amenities`, `lh_vv_silver.dbo.ref_dictionary_place_type` | DROP (bước 12, S6 `amdictdroppy`, D-28) | `<fq>_bak_20261210` (CTAS `VERSION AS OF` + manifest `vv.bak.*`, cell tạo nếu chưa có) | RB-C (mục Rollback) | Chạy lại `amdictdroppy` (chỉ khi đã duyệt S6) |

Giữ cả 7 backup Fabric `_bak_20261211`, 2 backup từ điển `_bak_20261210` (sau S6) và 1 backup PG cho tới khi người dùng duyệt dọn dẹp sau production rollout. Dọn dẹp là một bước riêng, cần duyệt riêng.

Sai lệch triển khai làm đổi hành vi runtime (`decision.md` `## Sai lệch so với kiến trúc`). Người chạy cần biết trước:

- `d13py` (GATE-001): sau mỗi lần fill, cell kiểm count = `vv.bak.rows` và khoá distinct = count rồi mới đặt TBLPROPERTY `vv.d13.fill_verified` = `<vv.bak.src_version>:<vv.bak.rows>`. Bảng REWRITE có cột mới và có backup là `NEW` khi marker khớp manifest backup (khi đó chạy lại sau các lần chạy node ép vẫn `SKIP`, dù số dòng đổi). Không có marker: rỗng mà backup có dòng → `NEW_EMPTY` (fill lại); count và khoá khớp backup → `NEW_UNMARKED` (plan `MARK`); còn lại → `DRIFT` (dừng trước khi ghi). Hậu kiểm cuối đòi marker ở mọi bảng REWRITE có backup.
- `d13py`: `load_origin` là tuỳ chọn ở `gld_srv_*` (`OPTIONAL = ("load_origin",)`). Khi tạo lại bảng, cell chỉ giữ `load_origin` nếu backup có cột đó. `gld_init_*` và silver vẫn kiểm chặt.
- `d13py` có thêm pre-check:
  - cột của backup phải khớp danh sách cột cũ;
  - cạnh mẫu phải có `src_schema = lh_vv_silver.dbo`;
  - cạnh mới chỉ `DONE` khi payload (`src_schema`, `trg_schema`, `priority`, `load_mode`, `align_path`, `dedup_order`, `nb_name`) trùng cạnh mẫu.

  JSON `before` có thêm mục `plan` (giá trị mỗi bảng: `SKIP` / `ADD` / `BACKUP+DROP+CREATE+FILL+MARK` / `CREATE+FILL+MARK` / `FILL+MARK` / `MARK`; cạnh: `INSERT` / `SKIP`).
- `d13rbpy` có bản helper khoá/backup riêng, nên chạy được mà không cần `d13py`. Tuy vậy vẫn phải chạy `d13constpy` trước.
- Ba node gold kiểm schema đích trong `build` (trước `ensure_target`). Nếu chạy node mới trên bảng chưa migrate, node dừng chứ không tự `ALTER ADD`.
- Legacy (`NB_SETUP_LEGACY_GOLD_POI`) dừng sớm trong ba trường hợp:
  - từ điển thiếu `LABEL_DICT_COLS`, hoặc thiếu `category_group_code`/`category_group`;
  - đích còn schema cũ (gợi ý `d13py`).
- D-18: `NB_SETUP_POI_AMENITY` (`c1setupddl`) đã đổi để nhận `slv_poi_amenity` 13 cột. Notebook này có trong bộ deploy.

## Điều kiện tiên quyết

1. Cutover S4 đã được người dùng duyệt: RUN 10.2 và R10 xong (task `20261210-amenity-consumer-cutover`, `r04_legacy.json`).
2. Đã dừng lịch của `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M` và `PL_VV_TRANS_SLV_TO_GLD_1H`. Copy Job tạm dừng, gồm cả ba bảng `srv_poi_amenity`, `srv_poi_info`, `srv_poi_multi_lang` (D-08 cutover). Tên item Copy Job: `CJ_SYNC_DATA_TO_SERVING_DB` (id `99d8c90e-419a-4e35-a40b-bc0de201fa2d`, theo B-1 từ T3).
3. Ba khoá `wm_flow__` trống (`lock_exec_id IS NULL`). Xem truy vấn B4 ở mục Baseline.
4. Test repo xanh trên commit được duyệt:
   `python -m pytest -q tests/test_initial_ddl_contract.py tests/test_gld_init_legacy_poi_sandbox_contract.py tests/test_gld_srv_poi_contract.py tests/test_srv_poi_serving_contract.py tests/test_legacy_gold_poi_init_contract.py tests/test_poi_amenity_contract.py tests/test_poi_media_amenity_contract.py`, rồi `python -m pytest -q tests`.
5. Commit được duyệt để deploy: `0e4a7c6` (main; 9 notebook D-13) và `f4ee481` (main; D-20/D-22: `NB_CREATE_DDL`, `NB_SETUP_GLD_INIT_DDL`, `NB_SETUP_INITIAL_DDL`). Người dùng push rồi Git sync.
6. Trong cửa sổ chạy, không ai chạy tay notebook ENR/GLD/legacy ngoài các bước dưới đây.
7. Phase B (bước 10) chỉ chạy khi đã có B-1..B-3 và P04 từ T3 (`20261213-serving-api-copy-job`). Theo D-30 (2026-12-14), B-1, B-2, P04 đã đủ; người dùng duyệt vượt DỪNG S3 để chạy trước 10.0–10.5 (`R11-D13`), giữ B-3 (SHA + ADO build number) ghi nhận ở bước 10.6 ngay sau khi `R11-D13` PASS.

## Baseline trước khi chạy

**Bước 1: probe P01–P03 (chỉ đọc, chạy trước deploy).** Dán nguyên `evidence/probes/p01_p03_d13_baseline.py` vào một cell PySpark trên Fabric DEV, trong notebook bất kỳ có gắn `lh_vv_silver`. Lưu toàn bộ output vào `evidence/results/p01_p03_d13_baseline.txt`. Output chỉ có số đếm, mã danh mục và schema; mẫu tối đa 20 dòng (P01) và 50 dòng (P02).

- P01: `{"p01_conflict_n": n}`. **Phải bằng 0.**
- P02: các `lang` có trong `slv_enr_poi_info_multi_lang` / i18n mà từ điển không có; `entity_live_n`, `sector_null_n`, `sector_other_n`, `sector_no_en_label_n`, `category_fallback_n`, `category_no_en_cat_label_n`. Chỉ để tham khảo, dùng đối chiếu số `en_fallback` / `label_missing` ở S2.
- P03: với mỗi bảng trong 7 bảng: `exists`, `version`, `n`, `live_n`, `bak_exists` (kỳ vọng `false`), `cols`. Ba dòng `wm_flow__` có `lock_exec_id` NULL. Các cạnh vào `gld_srv_poi_multi_lang`: cạnh mẫu `slv_poi_entity_non_enrich` có đúng 1 dòng và chưa có cạnh `slv_ref_dictionary_amenities`.

Truy vấn tham chiếu (Spark SQL, chỉ đọc):

```sql
-- B1. P01 (giống probe).
SELECT count(*) AS p01_conflict_n FROM (
  SELECT business_sector_code, enum_group_code, enum_code, lang
  FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities
  WHERE deleted_at IS NULL AND NOT is_category
  GROUP BY business_sector_code, enum_group_code, enum_code, lang
  HAVING count(DISTINCT concat_ws('\u001f', category_group_code, category_group)) > 1);

-- B2. Số dòng 7 bảng (tổng, live).
SELECT 'slv_poi_amenity' t, count(*) n, count_if(deleted_at IS NULL) live FROM lh_vv_silver.dbo.slv_poi_amenity
UNION ALL SELECT 'gld_srv_poi_info', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_info
UNION ALL SELECT 'gld_init_srv_poi_info', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_init_srv_poi_info
UNION ALL SELECT 'gld_srv_poi_multi_lang', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang
UNION ALL SELECT 'gld_init_srv_poi_multi_lang', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_init_srv_poi_multi_lang
UNION ALL SELECT 'gld_srv_poi_amenity', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_amenity
UNION ALL SELECT 'gld_init_srv_poi_amenity', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_init_srv_poi_amenity;

-- B3. Cạnh vào gld_srv_poi_multi_lang (cạnh mẫu đúng 1 dòng, cạnh từ điển chưa có).
SELECT id, pl_name, src_schema, src_tbl, trg_tbl, is_active, load_mode
FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE trg_tbl = 'gld_srv_poi_multi_lang' ORDER BY pl_name, src_tbl;

-- B4. Khoá luồng.
SELECT watermark_id, status, lock_exec_id, lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H');
```

**DỪNG S1 (evidence).** Chỉ đi tiếp khi `p01_conflict_n = 0`. Nếu khác 0, Main dừng và hỏi người dùng quy tắc xung đột `category_group` trước mọi deploy (D-12/A-5). Không deploy, không chạy `d13py`.

**P04 (PostgreSQL DEV, chỉ đọc).** Chạy trước DỪNG S3, lưu vào `evidence/results/p04_pg_baseline.txt`:

```bash
pg_dump -s -t apps.srv_poi_amenity -t apps.srv_poi_info -t apps.srv_poi_multi_lang
```

```sql
SELECT 'srv_poi_info' t, count(*) n, count(*) FILTER (WHERE deleted_at IS NULL) live FROM apps.srv_poi_info
UNION ALL SELECT 'srv_poi_multi_lang', count(*), count(*) FILTER (WHERE deleted_at IS NULL) FROM apps.srv_poi_multi_lang
UNION ALL SELECT 'srv_poi_amenity', count(*), count(*) FILTER (WHERE deleted_at IS NULL) FROM apps.srv_poi_amenity;

-- View/rule phụ thuộc
SELECT DISTINCT dn.nspname AS dep_schema, dc.relname AS dep_object, sc.relname AS on_table
FROM pg_depend d
JOIN pg_rewrite r ON d.objid = r.oid
JOIN pg_class dc ON r.ev_class = dc.oid
JOIN pg_namespace dn ON dn.oid = dc.relnamespace
JOIN pg_class sc ON d.refobjid = sc.oid
JOIN pg_namespace sn ON sn.oid = sc.relnamespace
WHERE sn.nspname = 'apps' AND sc.relname IN ('srv_poi_amenity','srv_poi_info','srv_poi_multi_lang') AND dc.oid <> sc.oid;
-- Index, FK, trigger
SELECT schemaname, tablename, indexname, indexdef FROM pg_indexes
WHERE schemaname = 'apps' AND tablename IN ('srv_poi_amenity','srv_poi_info','srv_poi_multi_lang');
SELECT conname, conrelid::regclass, confrelid::regclass, contype FROM pg_constraint
WHERE conrelid IN ('apps.srv_poi_amenity'::regclass,'apps.srv_poi_info'::regclass,'apps.srv_poi_multi_lang'::regclass)
   OR confrelid IN ('apps.srv_poi_amenity'::regclass,'apps.srv_poi_info'::regclass,'apps.srv_poi_multi_lang'::regclass);
SELECT tgname, tgrelid::regclass FROM pg_trigger WHERE NOT tgisinternal
  AND tgrelid IN ('apps.srv_poi_amenity'::regclass,'apps.srv_poi_info'::regclass,'apps.srv_poi_multi_lang'::regclass);
```

P04 đạt khi baseline đã được ghi và danh sách đối tượng phụ thuộc khớp danh sách B-2 của T3.

## Các bước thực hiện

**Bước 0. Điều kiện tiên quyết.** Kiểm lại từng mục ở trên, rồi chạy B4: cả ba khoá phải trống.

**Bước 1. Probe P01–P03** (mục Baseline) → **DỪNG S1**.

**Bước 2. Deploy** commit đã duyệt trong một lần Git sync lên workspace `sgr_visitvn_dev`: `NB_SLV_POI_AMENITY`, `NB_GLD_SRV_POI_AMENITY`, `NB_GLD_SRV_POI_INFO`, `NB_GLD_SRV_POI_MULTI_LANG`, `NB_SETUP_INITIAL_DDL`, `NB_SETUP_GLD_INIT_DDL`, `NB_SETUP_LEGACY_GOLD_POI`, `NB_SETUP_POI_AMENITY`, `NB_CREATE_DDL`. Lịch đang dừng nên không có gì chạy.

**Bước 3. Migration `d13py`.** Mở `NB_CREATE_DDL` và chỉ chạy cell `d13constpy` rồi cell `d13py`. Hai cell này không có tham số: mọi giá trị lấy từ `d13constpy` (`BAK = "_bak_20261211"`, `FLOWS = ("PL_VV_TRANS_SLV_TO_ENR_15M", "PL_VV_TRANS_SLV_TO_GLD_30M", "PL_VV_TRANS_SLV_TO_GLD_1H")`, `LEASE_MINUTES = 90`, `EDGE = ("PL_VV_TRANS_SLV_TO_GLD_30M", "slv_ref_dictionary_amenities", "gld_srv_poi_multi_lang")`, `EDGE_TEMPLATE_SRC = "slv_poi_entity_non_enrich"`). Cell lấy ba khoá theo thứ tự `FLOWS` với `lock_exec_id` = `d13-<uuid>` và nhả trong `finally`.

- Lưu toàn bộ output (`{"d13": "before", …}` có `plan`, `cg_conflict_n`, `init_absent`; và `{"d13": "after", …}`) vào `evidence/results/r01_d13.json`.
- `Dừng trước khi ghi: …` nghĩa là cell chưa ghi gì. Sửa nguyên nhân theo thông báo rồi chạy lại. Các nguyên nhân có thể: `DRIFT`, backup thiếu manifest hoặc sai cột, `cg_conflict_n > 0`, từ điển thiếu cột, cạnh mẫu khác 1 dòng hoặc sai `src_schema`.
- Kỳ vọng `before.plan` trên DEV đã qua cutover:
  - `slv_poi_amenity`, `gld_srv_poi_multi_lang`, `gld_init_srv_poi_multi_lang` = `ADD`;
  - 4 bảng info/amenity = `BACKUP+DROP+CREATE+FILL+MARK`;
  - `edge` = `INSERT`.
- Kỳ vọng `after`:
  - 7 bảng `NEW` (hoặc vắng khi `init_absent = true`);
  - cạnh `DONE`;
  - `marks` của 4 bảng REWRITE = `<vv.bak.src_version>:<vv.bak.rows>` của backup tương ứng;
  - mỗi backup có đủ manifest `vv.bak.src_fq`, `vv.bak.src_version`, `vv.bak.schema_hash`, `vv.bak.rows`, `vv.bak.attempt`.
- Chạy ngay **R-D13-1** và **R-D13-2** (mục Kiểm tra kết quả), trước bất kỳ lần chạy node nào.
- **Chạy lại** `d13py` một lần nữa: `plan` của mọi mục là `SKIP` và cell không ghi gì. Lưu output vào `r01_d13.json` (mục `rerun`).

**Bước 4. Kiểm các installer (chỉ PLAN, không ghi).**

- `NB_SETUP_GLD_INIT_DDL`, tham số `p_apply = "false"`, `p_target_ws = "sgr_visitvn_dev"`. Kỳ vọng `plan` có đủ 6 bảng `EXISTS_OK`, `blocked` rỗng, `source_drift` rỗng với `gld_init_srv_poi_info`, `gld_init_srv_poi_multi_lang`, `gld_init_srv_poi_amenity`.
- `NB_SETUP_INITIAL_DDL`, tham số `p_apply = "false"`. Kỳ vọng không có lệch schema ở 4 bảng đổi DDL (`slv_poi_amenity`, `gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_amenity`), không có dòng seed mới cho cạnh từ điển → multi_lang (cạnh đã có) và số dòng sẽ thêm = 0.

Lưu cả hai output vào `evidence/results/r02_installers.json`. Đây là R-D13-8.

**Bước 4b. Sửa lệch schema installer (D-20, D-22).** Chỉ sửa code, không ghi bảng Fabric: `init_tables` thêm `load_origin` cuối 5 spec `gld_srv_*` (D-20); `poi_id` của `slv_enr_poi_info_multi_lang`, `slv_enr_poi_destination` và `poi_id`/`lang` của `gld_srv_poi_multi_lang` để nullable cho khớp Fabric (D-22; Delta không cho `SET NOT NULL`, xem `evidence/results/p08_d20_notnull_scratch.json`); `NB_SETUP_GLD_INIT_DDL` `source_drift` bỏ qua lệch chỉ do nguồn nullable. Không cần dừng FL_00.

1. Deploy commit chứa D-20/D-22 (`NB_SETUP_INITIAL_DDL`, `NB_SETUP_GLD_INIT_DDL`, `NB_CREATE_DDL`).
2. Chạy lại bước 4 (hai installer, `p_apply = "false"`): kỳ vọng `NB_SETUP_INITIAL_DDL` không còn `ConfigError` (không `schema_issues`), `NB_SETUP_GLD_INIT_DDL` 6× `EXISTS_OK`, `source_drift` rỗng. Lưu vào `r02_installers.json` (mục `after_d20`). Đây là R-D13-8.
3. (Tuỳ chọn) chạy lại `d13constpy` + `d13py`: toàn `SKIP` (ML_OLD/ML_NEW đổi nullability không ảnh hưởng, `d13py` so theo tên cột).

**Bước 5. Silver.** Chạy tay notebook `NB_00_ORCHES_SLV_TO_ENR`. Tham số pipeline JSON cố định `p_force_nodes = ""`, nên phải chạy notebook trực tiếp với:
`p_pl_name = "PL_VV_TRANS_SLV_TO_ENR_15M"`, `p_mode = "RUN"`, `p_force_nodes = "slv_poi_amenity"`; các tham số khác để mặc định (`p_max_parallel = "2"`, `p_node_timeout_min = "15"`, `p_dag_timeout_min = "25"`, `p_lock_timeout_min = "35"`, `p_history_limit = "1000"`, `p_non_data_ops = ""`). Có thể chạy `p_mode = "PLAN"` trước để xem. Chạy tới khi SUCCESS.

- Nếu `slv_poi_amenity` dừng với `value_cols_conflict`, silver không commit. Xử lý theo bảng khôi phục (§17).

**Bước 6. Gold** (sau bước 5; chạy silver trước để gold amenity chỉ băm lại một lần). Notebook `NB_00_ORCHES_SLV_TO_GLD`. Mặc định `p_pl_name` trong notebook là tên cũ, nên **phải điền rõ** `p_pl_name`:

- 6a. `p_pl_name = "PL_VV_TRANS_SLV_TO_GLD_30M"`, `p_mode = "RUN"`, `p_force_nodes = "gld_srv_poi_info,gld_srv_poi_multi_lang"`; mặc định `p_max_parallel = "3"`, `p_node_timeout_min = "20"`, `p_dag_timeout_min = "45"`, `p_lock_timeout_min = "90"`. Lần đọc đầu tạo dòng `wm_e__gld_srv_poi_multi_lang__slv_ref_dictionary_amenities` (`NEW_EDGE`).
- 6b. `p_pl_name = "PL_VV_TRANS_SLV_TO_GLD_1H"`, `p_mode = "RUN"`, `p_force_nodes = "gld_srv_poi_amenity"`; các tham số khác giữ mặc định.

Lưu dòng `ctrl_log_table_run` của 5, 6a, 6b (truy vấn L1) cùng các warn `multi_lang_*_label_missing`, `multi_lang_label_en_fallback` trong `qg_json` vào `evidence/results/r03_nodes.json`.

> **D-24 (2026-12-11):** bước 7 (7.1 RUN, 7.2 PLAN/RUN, 7.3 chạy lại) và phần legacy của bước 8 chuyển sang task mới đối chiếu và sửa `NB_SETUP_LEGACY_GOLD_POI` (handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`). Task này **không** chạy bước 7; nội dung dưới đây giữ để tham chiếu. PLAN 7.1 đã chạy (`r04_legacy_d13.json` mục `7.1_plan`), RUN 7.1 chưa chạy.

**Bước 7. Legacy** (sau bước 6, vì scope `gld` đọc mã info do node ghi). Notebook `NB_SETUP_LEGACY_GOLD_POI`, cell `lgpparams`. Mỗi luồng chạy PLAN, Main xem summary, rồi RUN với `p_pin_json` = nguyên object `pins` của summary PLAN ngay trước đó.

- 7.1 `p_mode = "PLAN"`, `p_scope = "gld_init"`, `p_target_ws = "sgr_visitvn_dev"`, `p_pin_json = ""` → Main xem → `p_mode = "RUN"`, cùng `p_scope`/`p_target_ws`, `p_pin_json = <object pins của PLAN 7.1>`. Luồng này không lấy khoá ctrl.
- 7.2 `p_mode = "PLAN"`, `p_scope = "gld"`, `p_target_ws = "sgr_visitvn_dev"`, `p_pin_json = ""` → Main xem → `p_mode = "RUN"`, `p_pin_json = <object pins của PLAN 7.2>`. Luồng này giữ khoá `PL_VV_TRANS_SLV_TO_GLD_30M`; nguồn là `sgr_visitvn_prd_batch` rồi `sgr_visitvn_dev`.
- 7.3 Chạy lại RUN 7.2 với cùng pin. Mọi stage phải `NOT_COMMITTED`.

Main kiểm ở PLAN và RUN:
- `info.category_code.sector_normalized_n`;
- `multi_lang.label` (`sector_missing_n`, `category_missing_n`, `en_fallback_n`, `category_from_legacy_n`, `legacy_label_multi_n`);
- `amenity.label_drop_n`; mọi `dup_key_n` = 0.

RUN đầu tiên sau migration cập nhật mọi dòng `LEGACY_INIT` một lần, vì `row_hash` được giữ từ backup nên lần này băm lại. Lưu mọi summary vào `evidence/results/r04_legacy_d13.json`.

> **Cập nhật 2026-12-13:** 7.3 đã đạt, nên điều kiện chờ task legacy đã hết. Vẫn cấm chạy GLD_30M trước khi deploy node đã sửa.
>
> **D-25 (2026-12-12), CHẶN:** không chạy node ghi `gld_*` (bước 5, 6, kể cả chạy lại có ép của R-D13-7 mục 2) và không backfill cho tới khi task `20261211-legacy-gold-init-reconcile` báo xong 7.3. Sau 7.3 vẫn không chạy GLD_30M trước khi deploy `NB_GLD_SRV_POI_INFO` đã sửa: bản hiện tại ghi `is_active = true` đè lên dòng `LEGACY_INIT` vừa thành `false`. R-D13-3..6 chỉ đọc, chạy được bất cứ lúc nào.

**Bước 8. Kiểm tra.** Chạy R-D13-3..7 (mục Kiểm tra kết quả) và chạy lại có ép (mục Idempotency). Theo D-24, task này chỉ kiểm phần do node ghi:
- R-D13-3, R-D13-6: như mục Kiểm tra kết quả (R-D13-3 đã lọc `LEGACY_INIT`).
- R-D13-4 (a), (b): thêm `AND coalesce(m.load_origin, '') <> 'LEGACY_INIT'` vào `WHERE`. Bỏ (c) (dòng `LEGACY_INIT`, thuộc task mới).
- R-D13-5: chỉ `gld_srv_poi_amenity`; `cg_null_n` đếm thêm điều kiện `coalesce(load_origin, '') <> 'LEGACY_INIT'` (dòng legacy còn `category_group` NULL tới khi task mới RUN 7.2). Phần `gld_init_srv_poi_amenity` thuộc task mới.
- R-D13-7: mục 1, 2 của Idempotency; mục 3 (legacy) thuộc task mới.

Lưu vào `r03_nodes.json` (mục `r_d13_3_6`, `r_d13_7`).

**DỪNG S2 (người dùng)**, chỉ sau khi task mới báo xong phần legacy (RUN 7.1, 7.2, 7.3 và R-D13-7 legacy; D-24):
- duyệt kết quả Fabric (R-D13-1..8, gồm phần legacy do task mới báo);
- quyết định thời điểm bước 11 (D-16/A-10): mặc định giữ lịch pipeline và Copy Job dừng tới khi Phase B đạt; phương án khác là bật lịch pipeline ngay sau S2 và chỉ giữ Copy Job dừng. Ghi câu trả lời vào mục Kết quả.

**Bước 9. DỪNG S3 (evidence từ T3 `20261213-serving-api-copy-job`, handoff `d13-phase-b-inputs.md`).** Đã kiểm đủ điều kiện sang Phase B (10.0–10.5) theo D-30 (2026-12-14):
- **B-1 (cấu hình Copy Job — ĐẠT, `b1_copy_job.json`):**
  - Item Fabric DEV: `CJ_SYNC_DATA_TO_SERVING_DB` (id `99d8c90e-419a-4e35-a40b-bc0de201fa2d`). Nguồn: `SELECT *, CURRENT_TIMESTAMP AS ingestion_ts FROM dbo.gld_srv_poi_<t>` trên SQL analytics endpoint của `lh_vv_gold`.
  - Mapping mode: **tường minh theo tên cột** (`TabularTranslator`, danh sách cố định, không theo vị trí) → **đạt D-15**. Các cột chỉ có ở gold (`old_address`, `price_level`, `price_min`, `price_max`, `load_origin` ở info; `story`, `local_tips`, `review_summary`, `load_origin` ở multi_lang; `load_origin` ở amenity) không nằm trong mapping; info không có `business_category_code`.
  - Copy mode: `jobMode = CDC`, `readMethod = SnapshotPlusIncremental`, watermark `created_at`, `updated_at`, `nullWatermarkBehavior = Skip` (gold không có dòng NULL watermark). Write mode: `Upsert` trên cả ba bảng; hỗ trợ reset incremental state từng bảng để chạy full snapshot reload (D-07 T3).
  - Lịch trên UI đang tắt (không chạy từ 2026-12-10); riêng JSON `.schedules` vẫn ghi `enabled: true`, cần kiểm lại UI tắt ngay trước bước 10.4.
- **B-2 (đối tượng phụ thuộc PG DEV — ĐẠT, `p04_pg_baseline.txt`):**
  - Không có view/rule, FK (vào/ra), trigger, RLS/policy, column grant, default ACL, publication, function, sequence hay comment phụ thuộc trên cả ba bảng `apps.srv_poi_amenity`, `apps.srv_poi_info`, `apps.srv_poi_multi_lang`.
  - Chỉ có PK và NOT NULL đi cùng `DROP TABLE` / `CREATE TABLE`; owner cả ba bảng là `pgadmin`, `relacl` là `NULL` (không có GRANT tường minh → bước 10.2 bắt buộc chạy `ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin;` để giữ quyền truy cập cho Copy Job và API).
- **B-3 (bản build API T3 — ĐẠT, hoàn tất bước 10.6 ngày 2026-12-14):**
  - `SunGrp_VSVN_API` nhánh `develop` commit `539c8af` (`696d52c..539c8af`), ADO **`BUILD #20261214.1` SUCCEEDED**, image `data/data-serving-service:20261214.1` đã deploy DEV.
  - Handoff `.ai/tasks/20261213-serving-api-copy-job/handoffs/d13-phase-b-inputs.md` chuyển trạng thái **COMPLETE**. Probe P-2 & P-5 trên DB DEV đều PASS (`poi_with_cover_n=55017`, `first_pick_null_order_n=0`, không có cover rỗng, nhãn đa ngôn ngữ và amenities D-13 đạt 100%).
- **P04:** `evidence/results/p04_pg_baseline.txt` (sao chép từ `.ai/tasks/20261213-serving-api-copy-job/evidence/results/p04_b2_pg.txt`, superset của P04, đo 2026-12-14 09:43 +07 trên PostgreSQL 18.6 DEV).

**Bước 10. Phase B (PostgreSQL DEV, lịch Copy Job và lịch pipeline Fabric vẫn dừng).** Các bước SQL chạy trên PostgreSQL DEV bằng DBeaver (tắt auto-commit khi chạy khối `BEGIN … COMMIT`, hoặc chạy bằng `psql -v ON_ERROR_STOP=1`).

10.0 Pre-query idempotency (đã sửa theo phát hiện B-2: bảng cũ vốn đã có cột `amenity`, nên kiểm bằng cặp cột mới `lang` + `amenity_label` và không còn `amenity_raw`). Nếu `phase_b_ddl_done = true` thì 10.1–10.2 đã xong: bỏ qua, sang 10.3. Nếu `false`: cả ba `bak_*` đều `NULL` thì chạy 10.1 → 10.2; nếu `bak_*` đã tồn tại từ lần thử trước thì chỉ so lại số dòng rồi chạy 10.2.

```sql
SELECT count(*) FILTER (WHERE column_name IN ('lang', 'amenity_label')) = 2
   AND count(*) FILTER (WHERE column_name = 'amenity_raw') = 0 AS phase_b_ddl_done
FROM information_schema.columns
WHERE table_schema = 'apps' AND table_name = 'srv_poi_amenity';

SELECT to_regclass('apps.srv_poi_amenity_bak_20261211') AS bak_amenity,
       to_regclass('apps.srv_poi_info_bak_20261211') AS bak_info,
       to_regclass('apps.srv_poi_multi_lang_bak_20261211') AS bak_multi_lang;
```

10.1 Backup ba bảng và so số dòng (GATE-003: backup info giữ nhãn `business_category` cũ cho rollback). Nếu backup đã có từ lần thử trước, không tạo lại: chỉ so số dòng.

```sql
CREATE TABLE apps.srv_poi_amenity_bak_20261211 AS TABLE apps.srv_poi_amenity;
CREATE TABLE apps.srv_poi_info_bak_20261211 AS TABLE apps.srv_poi_info;
CREATE TABLE apps.srv_poi_multi_lang_bak_20261211 AS TABLE apps.srv_poi_multi_lang;
SELECT 'amenity' t, (SELECT count(*) FROM apps.srv_poi_amenity) src_n, (SELECT count(*) FROM apps.srv_poi_amenity_bak_20261211) bak_n
UNION ALL SELECT 'info', (SELECT count(*) FROM apps.srv_poi_info), (SELECT count(*) FROM apps.srv_poi_info_bak_20261211)
UNION ALL SELECT 'multi_lang', (SELECT count(*) FROM apps.srv_poi_multi_lang), (SELECT count(*) FROM apps.srv_poi_multi_lang_bak_20261211);
```

10.2 Một transaction, theo ghi chú header của `sql/postgres/gld_srv_serve.pg.sql` và kết quả B-2 (`p04_pg_baseline.txt`). Chạy nguyên khối từ `BEGIN;` đến `COMMIT;` trong một phiên duy nhất:

```sql
BEGIN;
-- B-2: không có đối tượng phụ thuộc nào (view/rule/FK/trigger/policy) cần gỡ
DROP TABLE apps.srv_poi_amenity;
CREATE TABLE apps.srv_poi_amenity (
    poi_id text NOT NULL,
    business_sector text,
    category_group text,
    amenity_group text NOT NULL,
    amenity text NOT NULL,
    lang text NOT NULL,
    category_group_label text,
    amenity_group_label text,
    amenity_label text,
    row_hash text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    ingestion_ts timestamp without time zone,
    PRIMARY KEY (poi_id, amenity_group, amenity, lang)
);
ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin;  -- B-2: giữ owner pgadmin (no-op nếu phiên chạy là pgadmin)
ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code;
ALTER TABLE apps.srv_poi_multi_lang ADD COLUMN business_sector_label text, ADD COLUMN business_category_label text;
-- B-2: không có đối tượng phụ thuộc hay GRANT nào cần tạo lại (relacl vốn NULL)
COMMIT;
```

Kiểm tra ngay sau `COMMIT` (kỳ vọng: `owner = pgadmin`, `acl_null = t`, PK là `PRIMARY KEY (poi_id, amenity_group, amenity, lang)`):

```sql
SELECT pg_get_userbyid(relowner) AS owner, relacl IS NULL AS acl_null
FROM pg_class WHERE oid = 'apps.srv_poi_amenity'::regclass;
SELECT pg_get_constraintdef(oid) AS pk_def
FROM pg_constraint WHERE conrelid = 'apps.srv_poi_amenity'::regclass AND contype = 'p';
```

Lỗi ở bất kỳ lệnh nào trong khối `BEGIN … COMMIT` thì transaction rollback và `apps` không đổi. Sửa rồi chạy lại từ 10.0. Hai cột nhãn nằm cuối `apps.srv_poi_multi_lang` (sau `ingestion_ts`), nên Copy Job bắt buộc map theo tên cột.

10.3 Cập nhật cấu hình Copy Job `CJ_SYNC_DATA_TO_SERVING_DB` trên Fabric DEV (theo B-1; **chưa bật lịch**):
- **Kiểm trước metadata SQL analytics endpoint của `lh_vv_gold`:** xác nhận endpoint đã đồng bộ schema mới của `dbo.gld_srv_poi_info`, `dbo.gld_srv_poi_multi_lang`, `dbo.gld_srv_poi_amenity` (nếu còn cột cũ thì bấm Refresh/Sync metadata trên SQL analytics endpoint trước).
- **`srv_poi_info`:** giữ nguyên mapping (không có `business_category_code`; không map `old_address`, `price_level`, `price_min`, `price_max`, `load_origin`); upsert key giữ `poi_id`.
- **`srv_poi_multi_lang`:** thêm 2 cột vào mapping tường minh theo tên cột (`business_sector_label` → `business_sector_label`, `business_category_label` → `business_category_label`; tổng 16 cột; không map `story`, `local_tips`, `review_summary`, `load_origin`); upsert key giữ `poi_id, lang`.
- **`srv_poi_amenity`:** thay toàn bộ danh sách mapping cũ (13 cột) bằng 14 cột mới map 1-1 theo tên: `poi_id`, `business_sector`, `category_group`, `amenity_group`, `amenity`, `lang`, `category_group_label`, `amenity_group_label`, `amenity_label`, `row_hash`, `created_at`, `updated_at`, `deleted_at`, `ingestion_ts` (bỏ `load_origin`, `amenity_raw`, `amenity_en`, `amenity_vi`, `service_flags`); đổi upsert key từ `poi_id, amenity_raw, business_sector, amenity_group` sang `poi_id, amenity_group, amenity, lang`.
- **Reset incremental state (watermark) cho cả 3 bảng** (`srv_poi_amenity`, `srv_poi_multi_lang`, `srv_poi_info`) sau khi lưu cấu hình, để chu kỳ đầu chạy full snapshot reload (ghi lại cả các dòng có `updated_at` cũ hơn watermark và thay toàn bộ nhãn `business_category` cũ ở `apps.srv_poi_info` — GATE-003).

10.4 Kiểm lại trên UI rằng **lịch của `CJ_SYNC_DATA_TO_SERVING_DB` vẫn đang TẮT** (do JSON `.schedules` từng ghi `enabled: true`), sau đó bấm **Run** chạy tay **đúng một chu kỳ** (không bật lại lịch Copy Job hay lịch pipeline Fabric ở bước này). Từ 10.2 tới 10.6, API DEV cũ không đọc được `apps.srv_poi_amenity` mới: coi là cửa sổ bảo trì API.

10.5 Chạy **R11-D13** (mục Kiểm tra kết quả, gồm đối chiếu đếm dòng, PK, cột, đếm nhãn và md5 hai phía PostgreSQL DEV vs Fabric Gold) và lưu vào `evidence/results/r05_phase_b.txt`.
- Lưu ý từ B-2: `Upsert` không xoá dòng; nếu `apps.srv_poi_info` hoặc `apps.srv_poi_multi_lang` có khoá cũ không còn tồn tại trong gold thì PG `n` > gold `n` và md5 sẽ lệch (không phải lỗi Copy Job) — dừng hỏi người dùng quyết định (xoá khoá mồ côi hay chấp nhận).
- Không đạt: không deploy API; kiểm mapping/full reload bảng lệch, chạy lại R11-D13; vẫn lệch thì xem xét RB-3.
- **Điểm dừng phiên (D-30):** ngay sau khi `R11-D13` PASS, **dừng tại đây** để người dùng quay lại phiên T3 thực hiện bước 10.6 (deploy API + ghi B-3), rồi mới quay lại D-13 thực hiện bước 11.

10.6 Chỉ khi R11-D13 đạt: T3 deploy API (copy sang `D:\git\SunGrp_VSVN_API` + push `develop`) và ghi nhận B-3 (commit SHA + ADO build number).

> Gỡ chặn D-25 khi task `20261212-gld-info-is-active-retention` gửi kết quả đạt (mục "Thông điệp gửi lại task D-13" trong runbook của task đó). **Đã đạt 2026-12-13** (`decision.md` lịch sử). Chặn D-26/D-27 cũng đã gỡ: cover đạt 2026-12-13.
>
> **D-25, CHẶN bước 11:** chỉ bật lịch pipeline (kể cả phương án bật sớm ở S2) sau khi node giữ `is_active = false` đã deploy và backfill POI cũ inactive đã đạt kiểm tra.
>
> **D-26, D-27, CHẶN bước 10.4 và bước 11:** không chạy Copy Job và không bật lịch trước khi bản sửa cover đạt kiểm tra trên Fabric (task `20261213-gld-gallery-cover-image`: node không còn đánh dấu cover cho dòng không có `blob_url`).

**Bước 11. Bật lại lịch (bước 12 của cutover).** Bật lịch `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` và lịch Copy Job. Bước này chạy sau Phase B, trừ khi ở S2 người dùng chọn bật lịch pipeline sớm hơn; Copy Job luôn bật sau 10.6. Sau chu kỳ đầu tiên, xem L1/L2 (mục Kiểm tra log).

**Bước 12. DỪNG S4 (người dùng), rồi S6 `amdictdroppy` (bước 14 của runbook cutover, D-28).** Thiết kế cell nằm ở task cutover: `architecture.md` §5.9 và Appendix E; runbook cutover bước 14, "Gỡ khoá thủ công (GATE-002)" và RB-C. Mục này chỉ ghi phần áp dụng sau Phase B của task này.

12.1 **DỪNG S4.** Người dùng duyệt bước 11 (L1/L2 chu kỳ đầu). Main kiểm các điều kiện ở 12.2, rồi hỏi người dùng có chạy S6 không. Chỉ chạy khi người dùng trả lời "có" trong chat. Nếu không chạy: ghi "không chạy" vào mục Kết quả; hai từ điển cũ giữ nguyên, bước 12 kết thúc.

12.2 **Điều kiện tiên quyết** (Main kiểm trước khi hỏi S6; cell tự kiểm lại các mục 3–5 trước khi ghi):
1. R11-D13 đạt (`r05_phase_b.txt`), API-001 đóng; bước 11 xong, L1 của chu kỳ đầu không có `FAILED`.
2. Không ai chạy tay notebook ENR trong lúc chạy cell. Lịch ENR_15M đang bật, nên cell có thể gặp khoá của flow. Khi đó cell báo "`PL_VV_TRANS_SLV_TO_ENR_15M` đang giữ khoá" và chưa ghi gì: chờ chu kỳ xong rồi chạy lại. Nên chạy ngay sau khi một chu kỳ ENR vừa kết thúc.
3. Cạnh ENR_15M ở POST (đúng `EDGE_SWITCH` của `amcutpy`). D-13 không đổi các cạnh này.
4. Không cạnh active nào, ở mọi pipeline, có `src_tbl` hoặc `trg_tbl` là `ref_dictionary_amenities` / `ref_dictionary_place_type`.
5. **GATE-005** (cutover D-10, GATE-101): mỗi consumer `slv_poi_entity_non_enrich`, `slv_poi_amenity` có ít nhất một lần `SUCCESS` bắt đầu sau version sớm nhất còn trong `DESCRIBE HISTORY` của bảng (bảng được tạo lại ở `amcutpy`). **Mọi** lần `SUCCESS` đó phải có `src_versions_json` chứa `slv_ref_dictionary_amenities` và không chứa tên cũ (regex `(?<!slv_)ref_dictionary_`). `d13py` chỉ `ADD COLUMNS` trên `slv_poi_amenity`, không tạo lại, nên mốc vẫn là lúc cutover. Chạy L5 trước để biết kết quả.

12.3 **Chạy.** Mở `NB_CREATE_DDL` và chỉ chạy cell `amdictdroppy`. Cell không có tham số và không cần cell nào chạy trước. Cell làm như sau:
- lấy khoá `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` với `lock_exec_id` = `amdictdrop-<hex>`, khi khoá trống hoặc lease 90 phút đã quá hạn;
- kiểm hết điều kiện trước khi ghi;
- với bảng còn tồn tại mà chưa có backup: CTAS `VERSION AS OF` rồi ghi manifest;
- kiểm manifest, rồi `DROP TABLE`, rồi hậu kiểm;
- nhả khoá trong `finally` và trả lại `status` cũ của dòng khoá.

12.4 **Kỳ vọng và evidence.** Lưu cả hai JSON vào `evidence/results/r06_amdictdrop.json` của task này:
- `{"amdictdrop": "before", …}`: `runs.<consumer>.success_n` > 0, `bad_exec_ids` rỗng; hai bảng `exists: true` với `n`.
- `{"amdictdrop": "after", …}`: hai bảng `exists: false`; `bak_n` khác NULL và bằng `n` của `before` (backup chụp đúng version lúc chạy).
- Sau cell: L2 (khoá ENR đã nhả) và câu kiểm khoá `amdictdrop-` của runbook cutover ("Gỡ khoá thủ công") trả 0 dòng.

12.5 **Lỗi.**
- `Dừng trước khi ghi: …`: chưa ghi gì; sửa nguyên nhân theo thông báo rồi chạy lại.
- Lỗi sau khi đã DROP một bảng: chạy lại cell. Bảng đã mất mà backup còn thì bỏ qua; bảng còn thì đi tiếp.
- Backup thiếu manifest hoặc lệch version: xử lý như bước 4 của runbook cutover. Chỉ xoá backup dở dang khi bảng nguồn còn tồn tại, và phải được người dùng duyệt.
- Mất khoá giữa cell: gỡ khoá theo runbook cutover "Gỡ khoá thủ công (GATE-002)".

## Kiểm tra kết quả

Chạy trên Fabric DEV bằng Spark SQL, chỉ đọc. Chỉ lưu số đếm; mẫu tối đa 50 dòng và chỉ gồm mã (`poi_id`, mã ngành/loại), không có dữ liệu cá nhân. R-D13-1/2 lưu vào `r03_nodes.json` (mục `r_d13_1`, `r_d13_2`); R-D13-3..6 vào `r03_nodes.json`; R-D13-7 phần legacy vào `r04_legacy_d13.json`.

```sql
-- R-D13-1. Schema 7 bảng khớp d13constpy (INFO_NEW, AMENITY_NEW, SLV_AM_NEW, ML_NEW, ML_INIT_NEW; load_origin được vắng ở gld_srv_*).
DESCRIBE TABLE lh_vv_silver.dbo.slv_poi_amenity;          -- … enum_label, category_group_code, category_group, row_hash …
DESCRIBE TABLE lh_vv_gold.dbo.gld_srv_poi_info;           -- không có business_category_code
DESCRIBE TABLE lh_vv_gold.dbo.gld_init_srv_poi_info;
DESCRIBE TABLE lh_vv_gold.dbo.gld_srv_poi_multi_lang;     -- … review_summary, business_sector_label, business_category_label, row_hash …
DESCRIBE TABLE lh_vv_gold.dbo.gld_init_srv_poi_multi_lang;
DESCRIBE TABLE lh_vv_gold.dbo.gld_srv_poi_amenity;        -- poi_id, business_sector, category_group, amenity_group, amenity, lang, *_label …
DESCRIBE TABLE lh_vv_gold.dbo.gld_init_srv_poi_amenity;
SHOW TBLPROPERTIES lh_vv_gold.dbo.gld_srv_poi_amenity_bak_20261211;   -- lặp cho cả 7 bảng _bak_20261211: đủ 5 khoá vv.bak.*

-- R-D13-2. Chạy NGAY sau d13py, trước node. count = vv.bak.rows; khoá distinct = count.
SELECT 'gld_srv_poi_info' t, count(*) n, count(DISTINCT poi_id) k FROM lh_vv_gold.dbo.gld_srv_poi_info
UNION ALL SELECT 'gld_init_srv_poi_info', count(*), count(DISTINCT poi_id) FROM lh_vv_gold.dbo.gld_init_srv_poi_info
UNION ALL SELECT 'gld_srv_poi_amenity', count(*), count(DISTINCT poi_id, amenity_group, amenity, lang) FROM lh_vv_gold.dbo.gld_srv_poi_amenity
UNION ALL SELECT 'gld_init_srv_poi_amenity', count(*), count(DISTINCT poi_id, amenity_group, amenity, lang) FROM lh_vv_gold.dbo.gld_init_srv_poi_amenity;
-- Tập khoá live amenity sau đổi tên = backup (hai chiều, kỳ vọng 0 và 0; lặp cho gld_init_srv_poi_amenity).
SELECT count(*) AS bak_minus_live FROM (
  SELECT poi_id, enum_group_code, enum_code, lang FROM lh_vv_gold.dbo.gld_srv_poi_amenity_bak_20261211 WHERE deleted_at IS NULL
  EXCEPT SELECT poi_id, amenity_group, amenity, lang FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE deleted_at IS NULL);
SELECT count(*) AS live_minus_bak FROM (
  SELECT poi_id, amenity_group, amenity, lang FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE deleted_at IS NULL
  EXCEPT SELECT poi_id, enum_group_code, enum_code, lang FROM lh_vv_gold.dbo.gld_srv_poi_amenity_bak_20261211 WHERE deleted_at IS NULL);

-- R-D13-3. Info do node ghi: business_sector / business_category khớp entity (kỳ vọng 0).
WITH i AS (SELECT poi_id, business_sector, business_category FROM lh_vv_gold.dbo.gld_srv_poi_info
           WHERE deleted_at IS NULL AND coalesce(load_origin, '') <> 'LEGACY_INIT'),
     e AS (SELECT DISTINCT poi_id, business_sector, business_category_code
           FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL)
SELECT count(*) AS mismatch_n FROM i
WHERE NOT EXISTS (SELECT 1 FROM e WHERE e.poi_id = i.poi_id
                  AND e.business_sector <=> i.business_sector AND e.business_category_code <=> i.business_category);
-- Ngành khác NULL phải là mã trong từ điển hoặc 'other' (kỳ vọng 0; liệt kê tối đa 50 mã).
SELECT i.business_sector, count(*) n FROM lh_vv_gold.dbo.gld_srv_poi_info i
LEFT ANTI JOIN (SELECT DISTINCT business_sector_code FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL) d
  ON d.business_sector_code = i.business_sector
WHERE i.deleted_at IS NULL AND i.business_sector IS NOT NULL AND i.business_sector <> 'other'
GROUP BY 1 ORDER BY n DESC LIMIT 50;

-- R-D13-4. Multi_lang.
-- (a) nhãn NULL mà mã khác NULL: đối chiếu với counter *_label_missing (node) / sector_missing_n, category_missing_n (legacy).
SELECT i.business_sector, i.business_category,
       count_if(m.business_sector_label IS NULL) AS sector_label_null_n,
       count_if(m.business_category_label IS NULL) AS category_label_null_n
FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang m JOIN lh_vv_gold.dbo.gld_srv_poi_info i USING (poi_id)
WHERE m.deleted_at IS NULL AND i.business_sector IS NOT NULL
GROUP BY 1, 2 HAVING sector_label_null_n > 0 OR category_label_null_n > 0 ORDER BY 1, 2 LIMIT 50;
-- (b) business_sector_label = min(business_sector) của từ điển theo (mã ngành, lang), khi từ điển có nhãn cho lang đó (kỳ vọng 0).
WITH sec AS (SELECT business_sector_code, lang, min(business_sector) AS lbl
             FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL GROUP BY 1, 2)
SELECT m.lang, count(*) AS mismatch_n
FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang m
JOIN lh_vv_gold.dbo.gld_srv_poi_info i USING (poi_id)
JOIN sec ON sec.business_sector_code = i.business_sector AND sec.lang = m.lang
WHERE m.deleted_at IS NULL AND NOT (m.business_sector_label <=> sec.lbl)
GROUP BY 1 ORDER BY 1;
-- (c) D-06: dòng LEGACY_INIT có mã loại 'other': phân bố nhãn (nhãn cũ / 'other' / NULL).
SELECT CASE WHEN m.business_category_label IS NULL THEN 'null'
            WHEN m.business_category_label = 'other' THEN 'other' ELSE 'legacy_label' END AS kind, count(*) n
FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang m JOIN lh_vv_gold.dbo.gld_srv_poi_info i USING (poi_id)
WHERE m.deleted_at IS NULL AND m.load_origin = 'LEGACY_INIT' AND i.business_category = 'other'
GROUP BY 1;  -- legacy_label phải khớp category_from_legacy_n trong summary legacy

-- R-D13-5. Amenity: dup khoá = 0; category_group khác NULL trên dòng live; so live với backup.
SELECT count(*) AS dup_key_n FROM (SELECT poi_id, amenity_group, amenity, lang FROM lh_vv_gold.dbo.gld_srv_poi_amenity
  GROUP BY 1, 2, 3, 4 HAVING count(*) > 1);
SELECT count_if(deleted_at IS NULL) AS live_n, count_if(deleted_at IS NULL AND category_group IS NULL) AS cg_null_n,
       (SELECT count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_amenity_bak_20261211) AS bak_live_n
FROM lh_vv_gold.dbo.gld_srv_poi_amenity;   -- lặp cho gld_init_srv_poi_amenity; chênh live_n/bak_live_n phải giải thích được (kỳ vọng 0 khi flow dừng)

-- R-D13-6. slv_poi_amenity: hai cột category_group* khác NULL trên dòng live.
SELECT count_if(deleted_at IS NULL) AS live_n,
       count_if(deleted_at IS NULL AND category_group_code IS NULL) AS cgc_null_n,
       count_if(deleted_at IS NULL AND category_group IS NULL) AS cg_null_n
FROM lh_vv_silver.dbo.slv_poi_amenity;
```

- **R-D13-7**: xem mục Idempotency.
- **R-D13-8**: `r02_installers.json` (bước 4).

**R11-D13 (PostgreSQL DEV, sau một chu kỳ Copy Job)**, lưu vào `r05_phase_b.txt`:

```sql
SELECT 'srv_poi_info' t, count(*) n, count(*) FILTER (WHERE deleted_at IS NOT NULL) deleted_n FROM apps.srv_poi_info
UNION ALL SELECT 'srv_poi_multi_lang', count(*), count(*) FILTER (WHERE deleted_at IS NOT NULL) FROM apps.srv_poi_multi_lang
UNION ALL SELECT 'srv_poi_amenity', count(*), count(*) FILTER (WHERE deleted_at IS NOT NULL) FROM apps.srv_poi_amenity;
SELECT a.attname FROM pg_index x JOIN pg_attribute a ON a.attrelid = x.indrelid AND a.attnum = ANY (x.indkey)
WHERE x.indrelid = 'apps.srv_poi_amenity'::regclass AND x.indisprimary;   -- poi_id, amenity_group, amenity, lang
SELECT table_name, column_name FROM information_schema.columns
WHERE table_schema = 'apps' AND column_name IN ('business_category_code','business_sector_label','business_category_label');
-- kỳ vọng: không có business_category_code; srv_poi_multi_lang có hai cột nhãn
SELECT count(business_sector_label) AS sector_label_n, count(business_category_label) AS category_label_n FROM apps.srv_poi_multi_lang;
```

Đối chiếu bên gold (Fabric):

```sql
SELECT 'gld_srv_poi_info' t, count(*) n, count_if(deleted_at IS NOT NULL) deleted_n FROM lh_vv_gold.dbo.gld_srv_poi_info
UNION ALL SELECT 'gld_srv_poi_multi_lang', count(*), count_if(deleted_at IS NOT NULL) FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang
UNION ALL SELECT 'gld_srv_poi_amenity', count(*), count_if(deleted_at IS NOT NULL) FROM lh_vv_gold.dbo.gld_srv_poi_amenity;
SELECT count(business_sector_label), count(business_category_label) FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang;
```

Đối chiếu nội dung (GATE-003), md5 trên chuỗi khoá + cột mã/nhãn + `row_hash`, sắp theo byte, gồm cả dòng xoá mềm. PostgreSQL:

```sql
SELECT 'info' t, md5(string_agg(k, ',' ORDER BY k COLLATE "C")) h FROM (SELECT poi_id || '|' || coalesce(business_sector,'') || '|' || coalesce(business_category,'') || '|' || coalesce(row_hash,'') k FROM apps.srv_poi_info) x
UNION ALL SELECT 'multi_lang', md5(string_agg(k, ',' ORDER BY k COLLATE "C")) FROM (SELECT poi_id || '|' || lang || '|' || coalesce(business_sector_label,'') || '|' || coalesce(business_category_label,'') || '|' || coalesce(row_hash,'') k FROM apps.srv_poi_multi_lang) x
UNION ALL SELECT 'amenity', md5(string_agg(k, ',' ORDER BY k COLLATE "C")) FROM (SELECT poi_id || '|' || amenity_group || '|' || amenity || '|' || lang || '|' || coalesce(business_sector,'') || '|' || coalesce(category_group,'') || '|' || coalesce(category_group_label,'') || '|' || coalesce(amenity_group_label,'') || '|' || coalesce(amenity_label,'') || '|' || coalesce(row_hash,'') k FROM apps.srv_poi_amenity) x;
```

Fabric (một cell PySpark, `spark.sql`):

```sql
SELECT 'info' t, md5(concat_ws(',', sort_array(collect_list(concat_ws('|', poi_id, coalesce(business_sector,''), coalesce(business_category,''), coalesce(row_hash,'')))))) h FROM lh_vv_gold.dbo.gld_srv_poi_info
UNION ALL SELECT 'multi_lang', md5(concat_ws(',', sort_array(collect_list(concat_ws('|', poi_id, lang, coalesce(business_sector_label,''), coalesce(business_category_label,''), coalesce(row_hash,'')))))) FROM lh_vv_gold.dbo.gld_srv_poi_multi_lang
UNION ALL SELECT 'amenity', md5(concat_ws(',', sort_array(collect_list(concat_ws('|', poi_id, amenity_group, amenity, lang, coalesce(business_sector,''), coalesce(category_group,''), coalesce(category_group_label,''), coalesce(amenity_group_label,''), coalesce(amenity_label,''), coalesce(row_hash,'')))))) FROM lh_vv_gold.dbo.gld_srv_poi_amenity;
```

R11-D13 đạt khi `n` và `deleted_n` của ba bảng bằng gold, PK đúng, cột đúng, số nhãn khác NULL bằng gold, và ba giá trị md5 trùng gold (lịch pipeline phải còn dừng giữa hai lần đo). Chỉ khi cả ba cặp gold/apps trùng `n` và md5 mới deploy API (10.6); lệch thì full reload bảng lệch hoặc khôi phục `_bak_20261211` rồi đo lại (API-001, review vòng 2).

## Chạy lại để kiểm tra idempotency

R-D13-7 gồm:

1. `d13py` chạy lại (bước 3): `plan` toàn `SKIP`, không ghi.
2. Chạy lại bước 5 và bước 6 với đúng tham số đã dùng (`p_force_nodes = "slv_poi_amenity"`; `"gld_srv_poi_info,gld_srv_poi_multi_lang"`; `"gld_srv_poi_amenity"`). D-25 đã đạt (2026-12-13), nên mục này không còn bị chặn. Trước mỗi RUN chạy `p_mode = "PLAN"` với cùng tham số. Lý do: lịch ENR dừng từ 2026-12-11 trong khi Eventstream vẫn ghi bronze, nên có thể có cạnh bẩn và thêm node ứng viên.
   - Đạt khi: node bị ép mà PLAN không có cạnh vào nào bẩn thì `updated_rows = inserted_rows = deactivated_rows = 0` (L1).
   - Nếu có cạnh bẩn vào node đó: số dòng khác 0 có thể do dữ liệu. Main đối chiếu version nguồn (`đã đọc` / `đọc` trong `dirty_edges`) trước khi kết luận. Sau đó chạy ép lần hai ngay, cùng tham số, không có lần ghi nào xen giữa; lần hai phải 0/0/0.
   - Lưu vào `r03_nodes.json` mục `r_d13_7`: PLAN, exit của RUN và dòng L1 của từng lần.
3. Legacy: RUN 7.2 lần hai với cùng `p_pin_json`, mọi stage `NOT_COMMITTED` (bước 7.3). Thuộc task mới (D-24).
4. Phase B: pre-query 10.0 trả về 1. Không chạy lại transaction, vì `CREATE` sẽ lỗi và transaction rollback mà không đổi gì.
5. `d13rbpy` (chỉ khi rollback): chạy lại được, mỗi lần dựng lại từ backup.
6. `amdictdroppy` (bước 12): chạy lại khi hai từ điển đã mất và hai backup còn thì không đổi gì (`before` có `exists: false`, `bak: true`). Lưu vào `r06_amdictdrop.json`, mục `rerun`.

## Kiểm tra log và watermark

```sql
-- L1. Log các node chạy tay (trạng thái, số dòng, warn). Thay mốc bằng thời điểm bắt đầu bước 5.
SELECT exec_id, pl_name, trg_tbl, status, entity_rows, inserted_rows, updated_rows, deactivated_rows,
       get_json_object(qg_json, '$.warns') AS warns, error_message, started_at
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl IN ('slv_poi_amenity','gld_srv_poi_info','gld_srv_poi_multi_lang','gld_srv_poi_amenity')
  AND started_at >= '<thời điểm bắt đầu bước 5, UTC>'
ORDER BY started_at DESC LIMIT 50;

-- L2. Khoá luồng sau mỗi bước: lock_exec_id NULL, status SUCCESS / NO_DATA.
SELECT watermark_id, status, lock_exec_id, lock_at, updated_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id IN ('wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H');

-- L3. Cạnh mới: 1 dòng is_active = 1, payload trùng cạnh mẫu; sau 6a có dòng wm_e__ của cạnh.
SELECT id, pl_name, src_schema, src_tbl, trg_schema, trg_tbl, priority, load_mode, align_path, dedup_order, nb_name, is_active
FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_GLD_30M' AND trg_tbl = 'gld_srv_poi_multi_lang'
  AND src_tbl IN ('slv_ref_dictionary_amenities','slv_poi_entity_non_enrich');
SELECT watermark_id, status, last_src_version, last_success_at, error_message FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_e__gld_srv_poi_multi_lang__slv_ref_dictionary_amenities';

-- L4. Không còn khoá d13 / d13rb.
SELECT watermark_id, lock_exec_id, lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE substr(lock_exec_id, 1, 4) = 'd13-' OR substr(lock_exec_id, 1, 6) = 'd13rb-';

-- L5 (trước S6, bước 12.2 mục 5). Thay <mốc> bằng timestamp của version sớm nhất trong DESCRIBE HISTORY của từng consumer.
-- Kỳ vọng: success_n > 0, bad_n = 0 cho cả hai. Cell amdictdroppy tự kiểm lại; L5 chỉ để biết trước.
SELECT trg_tbl, count(*) AS success_n,
       count_if(NOT (coalesce(src_versions_json, '') LIKE '%slv_ref_dictionary_amenities%')
                OR coalesce(src_versions_json, '') RLIKE '(?<!slv_)ref_dictionary_') AS bad_n
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE status = 'SUCCESS'
  AND ((trg_tbl = 'slv_poi_entity_non_enrich' AND started_at > '<mốc entity>')
    OR (trg_tbl = 'slv_poi_amenity' AND started_at > '<mốc amenity>'))
GROUP BY 1;
```

Cần thấy trong log:
- `d13py`: JSON `before`/`after` (trạng thái, số dòng, manifest backup, dòng cạnh, `cg_conflict_n`, `init_absent`, `plan`).
- Node: warn `multi_lang_sector_label_missing` / `multi_lang_category_label_missing` / `multi_lang_label_en_fallback` (so với P02); silver không có `value_cols_conflict`.
- Legacy: các counter liệt kê ở bước 7.

## Rollback và forward recovery

Ở mọi điểm, ưu tiên forward recovery: sửa code hoặc nguyên nhân rồi chạy lại bước.

**Bảng khôi phục (§17):**

| Điểm lỗi | Trạng thái để lại | Khôi phục |
|---|---|---|
| Pre-check `d13py` lỗi (`Dừng trước khi ghi`) | Chưa ghi gì | Sửa nguyên nhân, chạy lại `d13py` |
| CTAS backup lỗi hoặc thiếu manifest | Backup `_bak_20261211` dở dang | Xem `SHOW TBLPROPERTIES <fq>_bak_20261211` và `DESCRIBE HISTORY <fq>`. **Chỉ khi** bảng nguồn còn trạng thái `OLD` (trong `before`), người dùng mới duyệt `DROP TABLE <fq>_bak_20261211`, rồi chạy lại `d13py`. Bảng nguồn đã `MISSING`/`NEW_EMPTY` thì **không** xoá backup, vì đó là bản duy nhất |
| Lỗi sau một phần ALTER/REWRITE | Trộn `NEW`/`OLD`/`NEW_EMPTY` | Chạy lại `d13py` (tiếp theo trạng thái). Không chạy node: code mới sẽ dừng trên bảng cũ |
| INSERT fill lỗi | `NEW_EMPTY` | Chạy lại `d13py`: fill từ backup |
| Mất khoá giữa cell | Cell báo lỗi, khoá nhả trong `finally` | Chờ bên giữ khoá kết thúc rồi chạy lại; hoặc gỡ khoá thủ công (bên dưới) |
| Silver dừng `value_cols_conflict` | Silver không commit; gold có cột category NULL | P01 lẽ ra đã chặn trường hợp này. Hướng tiến: người dùng quyết quy tắc. Hoặc rollback RB-1/RB-2 |
| Node gold lỗi | Bảng của node giữ nguyên như sau migration | Chạy lại có ép |
| Legacy RUN lỗi giữa stage | Các stage trước đã commit | Chạy lại RUN với cùng `p_pin_json` |
| Transaction PG lỗi | `apps` không đổi | Sửa, chạy lại từ 10.0 |
| Chu kỳ Copy Job lỗi sau Phase B, hoặc md5 R11-D13 lệch | `apps` đã ở schema mới, nạp dở hoặc còn nhãn cũ ở `business_category` | Không deploy API. Dừng Copy Job, T3 sửa mapping, full reload bảng lệch, chạy lại R11-D13; vẫn lệch thì RB-3 |

**Các mức rollback (§21).** Mọi rollback cần người dùng duyệt.

> **D-25, mất cờ khi rollback:** `d13rbpy` (RB-1, và RB-2, RB-3 gọi lại nó) dựng lại `gld_srv_poi_info` từ `_bak_20261211`, chụp khi mọi POI cũ inactive còn `is_active = true`. Cờ `false` do RUN 7.2 và backfill ghi sẽ mất, và node bản cũ cũng ghi `true`. Khi tiến lại sau rollback, theo đúng thứ tự: `d13py` → deploy `NB_GLD_SRV_POI_INFO` đã sửa → legacy RUN `gld` → backfill `actkeeppy` `APPLY` → mới chạy node. Chi tiết: `.ai/tasks/20261212-gld-info-is-active-retention/runtime-runbook.md`.
>
> Không chạy `VACUUM` trên `lh_vv_gold.dbo.gld_srv_poi_info` cho tới khi task này đóng: `ROLLBACK` của backfill đọc version ngay trước `APPLY`.

- **RB-1** (sau `d13py`, chưa chạy node nào):
  1. Trong `NB_CREATE_DDL` chạy `d13constpy`, rồi ở cell `d13rbpy` đặt `CONFIRM = "D13_ROLLBACK"` (chỉ sửa trong phiên, không commit) và chạy. Cell lấy ba khoá với tiền tố `d13rb-`; tắt cạnh (`is_active = 0`); với 7 bảng: DROP, CREATE DDL cũ (`OLD_COLS`), `INSERT` từ `<fq>_bak_20261211`, kiểm số dòng = `vv.bak.rows`. Backup được giữ. Dòng ghi sau migration bị bỏ. Lưu JSON `before`/`after` vào `evidence/results/r09_d13_rollback.json`.
  2. Deploy lại notebook bản trước: `git revert f4ee481 0e4a7c6` (theo thứ tự này; chỉ phần notebook nếu các commit sau của task cần giữ) (người dùng duyệt), rồi Git sync.
- **RB-2** (sau khi đã chạy node/legacy, trước Phase B): làm RB-1, rồi chạy ép bằng code cũ:
  - `NB_00_ORCHES_SLV_TO_ENR`: `p_pl_name = "PL_VV_TRANS_SLV_TO_ENR_15M"`, `p_force_nodes = "slv_poi_amenity"`;
  - `NB_00_ORCHES_SLV_TO_GLD`: `p_pl_name = "PL_VV_TRANS_SLV_TO_GLD_30M"`, `p_force_nodes = "gld_srv_poi_info,gld_srv_poi_multi_lang"`;
  - `NB_00_ORCHES_SLV_TO_GLD`: `p_pl_name = "PL_VV_TRANS_SLV_TO_GLD_1H"`, `p_force_nodes = "gld_srv_poi_amenity"`.

  Dòng `LEGACY_INIT` được khôi phục từ backup. `apps` không bị đụng (Copy Job dừng). Dòng `wm_e__gld_srv_poi_multi_lang__slv_ref_dictionary_amenities` không bị `d13rbpy` xoá.
- **RB-3** (sau Phase B; **cảnh báo sau bước 10.6:** nếu đã deploy bản API mới lên DEV ở 10.6 thì chạy RB-3 sẽ không tương thích với bản API mới — `amenities` lỗi 500 và xoá cột nhãn làm gãy mọi endpoint `multi_lang`; vì T3 D-09 không revert `develop`, mọi RB-3 sau 10.6 cần quyết định tường minh của người dùng tại thời điểm đó):
  1. Dừng Copy Job (`CJ_SYNC_DATA_TO_SERVING_DB`).
  2. Transaction ngược trên PostgreSQL DEV (DDL cũ lấy từ `p04_pg_baseline.txt`, B-2 không có đối tượng phụ thuộc hay GRANT):
     ```sql
     BEGIN;
     -- B-2: không có đối tượng phụ thuộc cần gỡ
     DROP TABLE apps.srv_poi_amenity;
     CREATE TABLE apps.srv_poi_amenity (
         poi_id text NOT NULL,
         business_sector text NOT NULL,
         amenity_group text NOT NULL,
         amenity_raw text NOT NULL,
         amenity text,
         amenity_en text,
         amenity_vi text,
         service_flags text,
         row_hash text,
         created_at timestamp without time zone,
         updated_at timestamp without time zone,
         deleted_at timestamp without time zone,
         ingestion_ts timestamp without time zone,
         CONSTRAINT srv_poi_amenity_pkey PRIMARY KEY (poi_id, business_sector, amenity_group, amenity_raw)
     );
     ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin;
     INSERT INTO apps.srv_poi_amenity (
         poi_id, business_sector, amenity_group, amenity_raw, amenity,
         amenity_en, amenity_vi, service_flags, row_hash,
         created_at, updated_at, deleted_at, ingestion_ts
     )
       SELECT poi_id, business_sector, amenity_group, amenity_raw, amenity,
              amenity_en, amenity_vi, service_flags, row_hash,
              created_at, updated_at, deleted_at, ingestion_ts
       FROM apps.srv_poi_amenity_bak_20261211;
     ALTER TABLE apps.srv_poi_multi_lang DROP COLUMN business_sector_label, DROP COLUMN business_category_label;
     -- khôi phục nhãn info cũ từ backup (dòng mới sau backup giữ giá trị hiện tại, Copy Job cũ ghi lại ở bước 5)
     UPDATE apps.srv_poi_info i SET business_category = b.business_category
       FROM apps.srv_poi_info_bak_20261211 b WHERE b.poi_id = i.poi_id;
     -- B-2: không có đối tượng phụ thuộc hay GRANT cần tạo lại
     COMMIT;
     ```
  3. Làm RB-2.
  4. T3 revert mapping Copy Job (và API nếu chưa quá 10.6; sau 10.6 theo quyết định người dùng).
  5. Chạy một chu kỳ Copy Job để khôi phục nhãn info.
- **RB-C** (sau S6, D-28): khôi phục hai từ điển cũ theo RB-C của runbook cutover:
  - tạo lại bảng bằng DDL ở commit `04a827c`, hoặc theo B1 `r00_baseline.txt` của task cutover;
  - `INSERT … SELECT` theo tên cột từ `<fq>_bak_20261210`;
  - so số dòng với `vv.bak.rows`.

  RB-C chỉ cần khi quay về code trước cutover (`04a827c`). RB-1..RB-3 của task này không cần RB-C, vì code sau rollback D-13 (`6b14bbc`) đọc `slv_ref_dictionary_amenities`. Muốn quay về trước cutover thì đó là kế hoạch riêng: Main lập, người dùng duyệt. Không xoá `_bak_20261210`.

### Gỡ khoá thủ công

`d13py` giữ khoá với `lock_exec_id` bắt đầu bằng `d13-`, còn `d13rbpy` dùng `d13rb-`. Mỗi cell nhả từng khoá trong `finally`. Nếu kernel chết hoặc bị huỷ, khoá tự hết hạn sau 90 phút (`LEASE_MINUTES = 90`), và lần chạy lại của cell hoặc flow sẽ lấy lại khoá quá hạn theo quy tắc `acquire_flow_lock`. Muốn gỡ sớm hơn: xác nhận trong Monitoring hub không còn session nào chạy cell, rồi:

```sql
SELECT watermark_id, lock_exec_id, lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE substr(lock_exec_id, 1, 4) = 'd13-' OR substr(lock_exec_id, 1, 6) = 'd13rb-';
UPDATE lh_vv_ctrl.dbo.ctrl_mng_watermark SET lock_exec_id = NULL, lock_at = NULL, updated_at = current_timestamp()
WHERE lock_exec_id = '<giá trị đọc ở trên>';
```

Không gỡ khoá của flow (`lock_exec_id` không mang hai tiền tố trên). Gỡ xong, chạy lại cell (idempotent) trước khi bật bất kỳ flow nào.

## Kết quả người dùng ghi nhận

| Bước | Evidence | Kết quả | Ngày / người |
|---|---|---|---|
| P01–P03, DỪNG S1 (`p01_conflict_n` = 0) | `evidence/results/p01_p03_d13_baseline.txt` | ĐẠT: conflict 0, null 0; 7 bảng schema cũ, chưa có backup; ba khoá rảnh; cạnh mẫu id 85 đúng 1, chưa có cạnh từ điển | 2026-12-11 / người dùng |
| Deploy (commit) | — | Commit `0e4a7c6` (D-13), `f4ee481` (D-20/D-22) | 2026-12-11 / người dùng |
| `d13py` + chạy lại toàn `SKIP`; R-D13-1, R-D13-2 | `evidence/results/r01_d13.json`, `r03_nodes.json` | Lần đầu ĐẠT: 7 bảng OLD → NEW, count không đổi, marker = `src_version:rows`, 7 backup đủ manifest, cạnh id 132 `DONE`. R-D13-1/2 ĐẠT (`r03_nodes.json`). Chạy lại: toàn `SKIP`, không ghi (idempotent) | 2026-12-11 / người dùng |
| Probe p08 (SPARK-001) | `evidence/results/p08_d20_notnull_scratch.json` | `pass = false`: Delta từ chối `SET NOT NULL` → D-22 đổi sang sửa spec theo bảng | 2026-12-11 / người dùng |
| Bước 4b: deploy D-20/D-22, installer PLAN lại | `r02_installers.json` (`after_d20`) | ĐẠT (R-D13-8): initial 28× `EXISTS_OK`, không `ConfigError`, seed to_insert 0; gld_init 6× `EXISTS_OK`, `source_drift` rỗng. Bản deploy = commit `f4ee481` | 2026-12-11 / người dùng |
| Installer PLAN (R-D13-8) | `evidence/results/r02_installers.json` | gld_init: 6× `EXISTS_OK`, drift chỉ nullability cũ của multi_lang. initial: `ConfigError` do lệch có từ trước (`load_origin` legacy, nullability); chờ `probes/r_d13_8_schema_issues.py` xác nhận `d13_related_n = 0` | 2026-12-11 / người dùng |
| ENR `slv_poi_amenity`; GLD_30M info + multi_lang; GLD_1H amenity; R-D13-3..6 | `evidence/results/r03_nodes.json` | Bước 5, 6 ĐẠT (updated: silver 195327, info 22261, multi_lang 66741, amenity 195327; đối chiếu khớp; L1–L4 sạch). R-D13-3..6 chạy ở bước 8 | 2026-12-11 / người dùng |
| Legacy `gld_init` / `gld` PLAN→RUN; RUN lần hai `NOT_COMMITTED` | `evidence/results/r04_legacy_d13.json` | ĐẠT (task `20261211-legacy-gold-init-reconcile`): 7.1 `gil-0ca65eae…`, 7.2 `lgp-70f89277…`, 7.3 `lgp-7b6f0613…` cả sáu bảng `NOT_COMMITTED`. Evidence nằm ở task đó | 2026-12-13 / người dùng |
| R-D13-7 (chạy lại có ép: 0 dòng cập nhật) | `r03_nodes.json` (`r_d13_7`), `r04_legacy_d13.json` | ĐẠT. Mục 2: PLAN cả ba flow 0 Dirty Edge, pin = `last_src_version`; RUN `0324f149…` (ENR), `e1aad1b3…` (30M), `8b869914…` (1H): cả 4 node 0/0/0, `trg_version` giữ 3/36/6/4; L1 entity và warns trùng lần 2026-12-11; L2 ba khoá NULL; L4 0 dòng. Mục 3 (legacy) ĐẠT ở task legacy | 2026-12-13 / người dùng |
| DỪNG S2: duyệt Fabric; thời điểm bước 11 (D-16). Phần legacy, R-D13-3..6, R-D13-7 mục 2 đã xong; D-26 đã chốt (task cover) | — | ĐẠT (D-29): người dùng duyệt; lịch pipeline và Copy Job chờ sau Phase B (D-16 gốc); 11 POI ngành rỗng và 8 dòng multi_lang không entity `accepted-risk` | 2026-12-13 / người dùng |
| DỪNG S3: B-1, B-2, B-3 (T3); P04 | `evidence/results/p04_pg_baseline.txt` | ĐẠT điều kiện vào Phase B 10.0–10.5 (D-30): B-1 (`CJ_SYNC_DATA_TO_SERVING_DB` map tường minh theo tên cột, đạt D-15, hỗ trợ reset từng bảng, lịch UI tắt); B-2 (PG 18.6 DEV không đối tượng phụ thuộc, owner `pgadmin`, `relacl` NULL); B-3 (code API T3 đã PASS toàn bộ gate tại `SunGrp_VSVN`, người dùng duyệt vượt S3 để chạy 10.0–10.5 trước và ghi nhận SHA + ADO build tại 10.6 sau khi R11-D13 PASS) | 2026-12-14 / người dùng |
| Phase B + R11-D13 (S5 cutover) | `evidence/results/r05_phase_b.txt` | **ĐẠT toàn bộ Phase B (10.0–10.6, 2026-12-14):** backup khớp P04 (`121992/55285/165664`), 10.2 `owner=pgadmin`, `acl_null=true`, PK `(poi_id, amenity_group, amenity, lang)`; 10.4 Copy Job `CJ_SYNC_DATA_TO_SERVING_DB` Succeeded cho toàn bộ bảng `srv_poi_*`; 10.5 `R11-D13` khớp tuyệt đối 100% PG vs Gold (`info` 60219/0 md5 `05b851f1…`, `multi_lang` 178042/3 label 177700/177700 md5 `3180918f…`, `amenity` 361992/0 md5 `71b2f668…`), đóng `API-001`. **10.6 ĐẠT (T3 B-3):** `SunGrp_VSVN_API` `develop` `539c8af`, ADO `BUILD #20261214.1` SUCCEEDED (`data/data-serving-service:20261214.1` deployed DEV), Probe P-2 & P-5 PASS (`poi_with_cover_n=55017`, `first_pick_null_order_n=0`). **Ghi chú trước bước 11:** xử lý hoặc tắt activity `enr.gld_enr_poi_info → apps.enr_poi_info` (lỗi `business_category_vi` từ cutover `6b14bbc`) trước khi bật lại lịch Copy Job | 2026-12-14 / người dùng |
| Bước 11: bật lịch pipeline và Copy Job | — | **ĐẠT (2026-12-14):** lịch 3 pipeline (`ENR_15M` 15p, `GLD_30M` 30p, `GLD_1H` 60p) đã bật, `l2_locks` đều `SUCCESS`/`lock_exec_id=null`, `l4` rỗng. Đã sửa `apps.enr_poi_info` + mapping 33 cột `enr.gld_enr_poi_info → apps.enr_poi_info` trên `CJ_SYNC_DATA_TO_SERVING_DB`; Copy Job Succeeded toàn bộ 6 bảng, hậu kiểm `apps.enr_poi_info`: `n=66292`, `cat_code_n=66193` (99 NULL khớp 99 POI ngành NULL), `max_upd=2026-12-14 06:40:07.144`, `max_ing=2026-12-14 08:27:15.703` | 2026-12-14 / người dùng |
| DỪNG S4: S6 `amdictdroppy` có / không (D-28) | `evidence/results/r06_amdictdrop.json` (task này) | **ĐẠT (Có — chạy S6, 2026-12-14):** GATE-005 đạt (`entity` `success_n=2, bad=0`; `amenity` `success_n=4, bad=0`); lần 1 backup `_bak_20261210` + `DROP` cả 2 từ điển cũ (`ref_dictionary_amenities` `bak_n=175`, `ref_dictionary_place_type` `bak_n=387`); chạy lại lần 2 idempotent (`exists=false, bak=true`, không ghi); khoá `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` nhả sạch (`status=SUCCESS, lock_exec_id=null`), 0 khoá `amdictdrop-`/`amcut-` | 2026-12-14 / người dùng |
| Rollback (nếu có) | `evidence/results/r09_d13_rollback.json` | | |

Khi closeout: hai dòng "Phase B + R11 (S5)" và "`amdictdroppy` (S6)" trong bảng kết quả của runbook task `20261210-amenity-consumer-cutover` trỏ sang task này (`r05_phase_b.txt`, `r06_amdictdrop.json`).
