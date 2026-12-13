# Hướng dẫn kiểm chứng runtime: 20261212-gld-info-is-active-retention

Trạng thái: `CHỜ CHẠY`. RUN 7.2 và 7.3 của task `20261211-legacy-gold-init-reconcile` đã đạt số liệu (Main đối chiếu `r06`, `r07`, `r09` ngày 2026-12-13); còn chờ người dùng xác nhận và deploy. **Trước review vòng 3 PASS chỉ được làm bước 1 tới 3** (không ghi bảng gold).

## Phạm vi và môi trường

Runbook này đưa node `NB_GLD_SRV_POI_INFO` bản giữ `is_active = false` lên Fabric DEV, backfill một lần các POI cũ inactive do node sở hữu, rồi chứng minh node không bật lại cờ. Người dùng chạy mọi bước và gửi kết quả cho Main. Agent không chạy Fabric.

| Mục | Giá trị |
|---|---|
| Workspace | `sgr_visitvn_dev` (mở notebook đúng workspace này) |
| Node | `NB_GLD_SRV_POI_INFO`, cell tham số `srvinfoparam` |
| Backfill | `NB_CREATE_DDL`, chỉ cell `actkeeppy` (cell cuối) |
| Bảng bị ghi | `lh_vv_gold.dbo.gld_srv_poi_info`, một dòng mỗi `poi_id` |
| Bảng chỉ đọc | `lh_vv_gold.dbo.gld_poi_legacy_id_map`; `poi_master` đã pin của `sgr_visitvn_prd_batch` và `sgr_visitvn_dev` |
| Khoá luồng | `wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M` trong `lh_vv_ctrl.dbo.ctrl_mng_watermark`, hạn 90 phút |
| Log node | `lh_vv_ctrl.dbo.ctrl_log_table_run` |

Thứ tự bắt buộc: deploy node, backfill, chạy ép node, chạy lại (0 dòng cập nhật). Rollback đứng cuối, chỉ chạy khi người dùng quyết định.

**Giới hạn đã được người dùng chấp nhận** ("Giữ false, ghi giới hạn", D-03):

- Node không bao giờ tự đổi `false` thành `true`, vì chưa có tín hiệu "nguồn mới báo active".
- Gold cũ bật lại một POI sau khi node đã sở hữu dòng đó: gold mới vẫn `false`.
- Gold cũ tắt một POI sau khi node đã sở hữu dòng đó: gold mới vẫn `true` cho tới khi chạy `APPLY` với pin mới hơn.
- Sửa tay thành `true` trên dòng node sở hữu thì các lần chạy node giữ nguyên, nhưng lần `APPLY` sau đưa về `false` nếu gold cũ vẫn inactive.
- Serving API hiện không lọc `srv_poi_info.is_active`, nên POI inactive vẫn được trả về sau task này.

**Giới hạn dữ liệu.** File trong `evidence/results/` chỉ chứa số đếm, version, tham số, `exec_id` và thời gian. Không lưu ID, tên POI hay dữ liệu cá nhân. Mọi truy vấn mẫu tối đa 50 dòng.

Số 1374 (POI node đang `true` mà nguồn cũ inactive) và 2608 (dòng `LEGACY_INIT` còn `true`) được đo **trước** RUN 7.2. Đo lại sau RUN 7.3 (`r09_checks_gld.json`): 1374 POI node vẫn `true`, 2609 dòng `LEGACY_INIT` đã `false`, tổng 3983 = số POI inactive ở nguồn. `gld_srv_poi_info` ở version 4.

## Điều kiện tiên quyết

**DỪNG P (người dùng).** Chỉ sang mục Baseline khi đủ mọi mục sau:

1. RUN 7.2 và RUN 7.3 của task legacy đã xong và người dùng xác nhận. Trong `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/results/` có `r06_run_gld.json` (7.2), `r07_rerun_gld.json` (7.3, cả sáu slot `NOT_COMMITTED`) và `r09_checks_gld.json`.
2. Lấy hai giá trị từ **cùng một** summary RUN 7.2 (`r06_run_gld.json`):
   - `PINS_JSON` = nguyên object `pins`: `{"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}`
   - `EXPECT_OLD_INACTIVE_N` = `info.old_inactive_n`: `3983`

   Không lấy từ summary PLAN, và không dùng pin của scope `gld_init`.
3. Lịch `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H` và Copy Job `<CẦN NGƯỜI DÙNG CUNG CẤP: tên Copy Job>` đang dừng. Giữ dừng **suốt** runbook và cả sau đó. Chỉ task D-13 bật lại.
4. **Không chạy node bản cũ sau RUN 7.2**, dù chạy tay hay qua `NB_00_ORCHES_SLV_TO_GLD`. Bản cũ ghi `is_active = true` lên mọi dòng nó dựng. Nếu đã lỡ chạy, xem mục Rollback và forward recovery.
5. Không ai chạy notebook khác ghi `gld_srv_poi_info` trong lúc làm runbook.
6. Không chạy `VACUUM` trên `lh_vv_gold.dbo.gld_srv_poi_info` cho tới khi task D-13 đóng, vì `ROLLBACK` cần file của version ngay trước `APPLY`. Cũng không `VACUUM` `poi_master` ở hai workspace nguồn trong lúc còn dùng pin.
7. Người dùng đã quyết định commit và chọn commit để deploy: `<CẦN NGƯỜI DÙNG CUNG CẤP: hash commit được duyệt>`. Agent không push.
8. Khoá luồng trống:

```sql
SELECT watermark_id, status, lock_exec_id, lock_at, last_run_id, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id = 'wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M';
```

Kỳ vọng: đúng một dòng, `lock_exec_id` là NULL.

Lưu `evidence/results/r01_preconditions.json`: xác nhận của người dùng, `exec_id` và `pins` của RUN 7.2, `info.old_inactive_n`, hash commit, dòng khoá.

**Dừng khi** thiếu bất kỳ mục nào. Không tự điền giá trị thay cho số của RUN 7.2.

## Baseline trước khi chạy

Các cell dưới đây chỉ đọc. Chạy trong một notebook tạm riêng gắn `lh_vv_gold`, không chạy trong notebook node hay `NB_CREATE_DDL`.

**K-HIST. Lịch sử bảng đích và phân bố cờ.**

```python
# K-HIST. Chỉ đọc.
import json
FQ = "lh_vv_gold.dbo.gld_srv_poi_info"
hist = [{"version": int(r["version"]), "ts": str(r["timestamp"]), "operation": r["operation"], "userMetadata": r["userMetadata"]}
        for r in spark.sql(f"DESCRIBE HISTORY {FQ} LIMIT 10").collect()]
flags = [r.asDict() for r in spark.sql(f"""
SELECT coalesce(load_origin, 'NODE') AS owner, is_active, deleted_at IS NOT NULL AS soft_deleted, count(*) AS n
FROM {FQ} GROUP BY 1, 2, 3 ORDER BY 1, 2, 3 LIMIT 50""").collect()]
print(json.dumps({"head_version": hist[0]["version"], "history": hist, "flags": flags}, ensure_ascii=False, indent=1))
```

**K-DUR. Thời gian các lần chạy node trước** (dùng cho R6):

```sql
SELECT exec_id, status, get_json_object(qg_json, '$.mode') AS mode, get_json_object(qg_json, '$.force') AS forced,
       entity_rows, inserted_rows, updated_rows, deactivated_rows, duration_ms, trg_version, started_at
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'gld_srv_poi_info'
ORDER BY started_at DESC LIMIT 20;
```

Lưu kết quả K-HIST và K-DUR vào `evidence/results/r02_baseline.json`.

Kỳ vọng: không có MERGE của node nằm sau commit `LEGACY_INIT:<exec_id>` của RUN 7.2. Mốc tham khảo trong repo: lần chạy ép ngày 2026-12-11 qua `NB_00` (`561ee0c0-3f99-4097-a648-f894e1f90ae8`) mất `3m25s` (`r03_nodes.json` của task D-13). Lần đó chạy qua `NB_00` trong một lượt có nhiều node, nên không so trực tiếp được với chạy tay.

**R1 trước APPLY.** Chép `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/probes/p11_post_run_checks.py` vào một cell PySpark và đổi đúng hai chỗ:

- `SCOPE = "gld"`.
- Object của khoá `"gld"` trong `PINS` = nguyên object `pins` của RUN 7.2. Nếu đã giống hệt thì không cần đổi.

Giữ `VERS["gld"]` là `{}`. Lưu JSON cuối cell vào `evidence/results/r03_p11_before.json` (không dùng tên file ghi ở đầu probe).

| Key | Kỳ vọng trước APPLY |
|---|---|
| `info.source_inactive_n` | Bằng `EXPECT_OLD_INACTIVE_N` |
| `info.r1_mismatch_n` | 0 |
| `info.node_old_inactive_n`, `info.node_old_inactive_still_true_n` | 1374 và 1374 (như `r09_checks_gld.json`) |

**Dừng khi** `r1_mismatch_n` khác 0 (RUN 7.2 chưa đúng hoặc sai pin), `source_inactive_n` lệch, hoặc lịch sử cho thấy node cũ đã chạy sau RUN 7.2. Gửi Main.

## Các bước thực hiện

### Quy tắc chung

- Sửa tham số ngay trong cell trên Fabric. Không commit các giá trị này.
- Với node: sửa `srvinfoparam` **trước**, rồi chạy cả notebook. Giá trị mặc định là `p_mode = "RUN"`, nên quên sửa là ghi thật.
- Với `NB_CREATE_DDL`: **chỉ chạy cell `actkeeppy`**, không dùng Run all.
- Sau mỗi lần chạy node, lấy `exec_id` từ dòng log `Bắt đầu node …` (exit JSON không có trường này), rồi chạy cell **K-NODE** trong notebook tạm:

```python
# K-NODE. Chỉ đọc. In log của một lần chạy node và chuỗi p_pinned_json dựng từ src_versions_json.
import json
EXEC_ID = "<CẦN NGƯỜI DÙNG CUNG CẤP: exec_id của lần chạy node>"
rows = spark.sql(f"""SELECT * FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE exec_id = '{EXEC_ID}' AND trg_tbl = 'gld_srv_poi_info'""").collect()
assert len(rows) == 1, f"cần đúng 1 dòng log, thấy {len(rows)}"
r = rows[0].asDict()
qg = json.loads(r["qg_json"] or "{}")
pins = {fq: int(x["v"]) for fq, x in json.loads(r["src_versions_json"] or "{}").items()}
print(json.dumps({k: r[k] for k in ("exec_id", "status", "entity_rows", "inserted_rows", "updated_rows", "deactivated_rows",
                                    "duration_ms", "trg_version", "started_at", "ended_at", "error_message")}
                 | {"mode": qg.get("mode"), "force": qg.get("force"), "blocks": qg.get("blocks"), "warns": qg.get("warns"),
                    "metrics": qg.get("metrics"), "pins": pins}, ensure_ascii=False, indent=1, default=str))
assert len(pins) == 7, f"cần 7 bảng đầu vào, thấy {len(pins)}"
print("p_pinned_json = " + repr(json.dumps(pins)))
```

- Sau mỗi lần chạy node và sau `APPLY`, xem Monitor hub và Spark UI của phiên đó. Ghi: OOM (có/không), `FetchFailed` (có/không), capacity throttling (có/không), spill memory và spill disk lớn nhất ở cột Spill của các stage. Thêm vào file kết quả của bước dưới khoá `spark_ui`.

**Ngưỡng hiệu năng (GATE-002), áp dụng cho mọi bước:**

| Đo | Ngưỡng |
|---|---|
| Node (`duration_ms`) | Dưới 1800000 (30 phút) |
| `APPLY` gồm hậu kiểm (`elapsed_s` ở dòng `postcheck`) | Dưới 5400 (90 phút) |
| OOM, fetch failure, capacity throttling | Không có |
| Spill | Ghi lại. Có spill thì gửi Main xem trước khi đi tiếp |

Không đạt ngưỡng thì **DỪNG**, gửi Main. Không chạy bước kế tiếp.

### Bước 1. Deploy hai notebook

Trong **một** lần Git sync lên `sgr_visitvn_dev`, đưa commit đã duyệt của `NB_GLD_SRV_POI_INFO` và `NB_CREATE_DDL`. Lịch đang dừng nên không có gì tự chạy.

Kỳ vọng khi mở trên Fabric:

- Cell `srvinfobuild` có hàm `_was_inactive` và `reads_self=True`.
- Hai cell cuối của `NB_CREATE_DDL` là `actkeepmd`, `actkeeppy`; `actkeeppy` có `ACTION = "PLAN"`, `PINS_JSON = ""`.

Ghi hash commit đã deploy vào `r01_preconditions.json`. **Dừng khi** thiếu một trong các dấu hiệu trên.

### Bước 2. Node `DRY_RUN` ép: chứng minh đúng bản mới

| Tham số `srvinfoparam` | Giá trị |
|---|---|
| `p_exec_id`, `p_run_id`, `p_pl_name`, `p_trg_fq` | `""` (giữ mặc định) |
| `p_pinned_json` | `""` |
| `p_mode` | `"DRY_RUN"` |
| `p_force` | `"true"` |
| `p_history_limit` | `"1000"` |

`DRY_RUN` không ghi bảng đích, chỉ ghi một dòng log. Chạy K-NODE, lưu `evidence/results/r04_node_dryrun_deploy.json`. Giữ lại dòng `p_pinned_json = …` mà K-NODE in ra: gọi là **P0**, dùng ở bước 6 và 7.

Kỳ vọng:

- `status` = `SUCCESS`, `trg_version` là NULL.
- `metrics` **có khoá** `is_active_false_kept`. Giá trị chưa biết và có thể là 0; điều cần là khoá có mặt.
- `warns` không có `is_active_no_prior_state`.
- Đạt ngưỡng hiệu năng.

**DỪNG, chờ Main.** Thiếu `is_active_false_kept` nghĩa là bản cũ vẫn đang deploy: không chạy `RUN`, quay lại bước 1. Có cảnh báo `is_active_no_prior_state` nghĩa là bảng đích trống hoặc bị tạo lại: xem mục recovery.

### Bước 3. Backfill `PLAN`

Trong cell `actkeeppy`:

```python
ACTION = "PLAN"
PINS_JSON = '''{"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}'''
EXPECT_OLD_INACTIVE_N = 3983   # số nguyên
ROLLBACK_VERSION = None
```

`PLAN` không bắt buộc `EXPECT_OLD_INACTIVE_N`, nhưng phải điền ở đây, nếu không G4 không được kiểm. `PLAN` không lấy khoá và không ghi.

Lưu JSON vào `evidence/results/r05_actkeep_plan.json`. Kỳ vọng:

| Key | Kỳ vọng | Kiểm |
|---|---|---|
| `ok`, `issues` | `true`, `[]` | G2 tới G6 |
| `pins` | `poi_master` của hai workspace, khớp RUN 7.2 | G1 |
| `source_dup_n`, `target_dup_n` | 0 và 0 | G3 |
| `map_fanout_n` | **0** | G3, GATE-001 |
| `old_inactive_n` | Bằng `EXPECT_OLD_INACTIVE_N` | G4 |
| `legacy_mismatch_n` | 0 | G5 |
| `inactive_absent_n` | 0 | G6 |
| `lock_owner` | `null` | |
| `head_version` | Bằng `head_version` của `r02_baseline.json` | |
| `candidate_n` | Dự kiến 1374 nếu không có dòng xoá mềm (p11 chỉ đếm dòng live). Bằng `candidate_live_n` + `candidate_soft_deleted_n` | |
| `candidate_live_n` | Bằng `info.node_old_inactive_still_true_n` của `r03_p11_before.json` khi `candidate_null_n` = 0 | |
| `node_old_inactive_n`, `candidate_null_n`, `elapsed_s` | Chưa biết, ghi nhận | |

`node_old_inactive_n` của cell gồm cả dòng đã xoá mềm, còn key cùng tên ở probe p11 chỉ đếm dòng live, nên hai số có thể khác nhau.

**DỪNG, chờ Main duyệt số ứng viên.** Main phải giải thích chênh lệch giữa `candidate_n` và số tham khảo 1374. `map_fanout_n` khác 0 hoặc `issues` khác rỗng thì không `APPLY`.

### Bước 4. Backfill `APPLY`

Chỉ chạy khi Main đã duyệt bước 3. Giữ nguyên `PINS_JSON` và `EXPECT_OLD_INACTIVE_N`, chỉ đổi `ACTION`:

```python
ACTION = "APPLY"
PINS_JSON = '''{"sgr_visitvn_prd_batch": {"poi_master": 11232, "poi_enrichment_display": 8776, "poi_detail": 9514, "poi_review": 71, "poi_rating": 63, "ai_enriched_poi": 14278}, "sgr_visitvn_dev": {"poi_master": 1598, "poi_enrichment_display": 837, "poi_detail": 799, "poi_review": 145, "poi_rating": 134, "ai_enriched_poi": 2709}, "slv_ref_dictionary_amenities": 1}'''
EXPECT_OLD_INACTIVE_N = 3983
ROLLBACK_VERSION = None
```

Cell lấy khoá luồng với chủ `actkeep-<uuid>`, kiểm lại G2 tới G6, chạy một MERGE có tag `ACTKEEP:APPLY:<uuid>`, hậu kiểm, rồi nhả khoá. MERGE chỉ đổi `is_active` và `updated_at`.

Lưu cả ba dòng JSON (`precheck`, `commit`, `postcheck`) vào `evidence/results/r06_actkeep_apply.json`. **Ghi `v_apply` vào mục Kết quả ngay**, vì `ROLLBACK` cần số này.

| Dòng | Kỳ vọng |
|---|---|
| `precheck` | `issues` = `[]`, `candidate_n` bằng `PLAN` |
| `commit` | `v_before` = `v_apply` − 1 |
| `postcheck` | `updated_n`, `flag_changed_n`, `touched_n`, `commit_updated_n` đều bằng `candidate_n` |
| `postcheck` | `other_col_changed_n`, `commit_inserted_n`, `commit_deleted_n`, `candidate_left_n` đều bằng 0 |
| `postcheck` | `elapsed_s` dưới 5400 |

Nếu `candidate_n` = 0, cell chỉ in `precheck` và dòng `done` có `updated_n` = 0, `v_apply` = `null`. Khi đó không có commit. Gửi Main trước khi đi tiếp.

**Dừng khi** cell lỗi. `Dừng trước khi ghi` nghĩa là chưa ghi gì. `hậu kiểm APPLY lệch` nghĩa là **đã commit**. Xem mục recovery, chưa chạy lại ngay.

### Bước 5. `APPLY` lần hai (R2)

Chạy lại cell với đúng tham số bước 4. Lưu `evidence/results/r07_actkeep_apply_rerun.json`.

Kỳ vọng: `precheck` có `candidate_n` = 0 và `head_version` không đổi so với ngay sau bước 4; dòng `done` có `updated_n` = 0, `v_apply` = `null`. Chạy K-HIST: không có version mới.

**Dừng khi** `updated_n` khác 0 hoặc có version mới.

Sau bước này, trả bốn tham số của `actkeeppy` về mặc định: `ACTION = "PLAN"`, `PINS_JSON = ""`, `EXPECT_OLD_INACTIVE_N = None`, `ROLLBACK_VERSION = None`.

> Nếu người dùng muốn chứng minh `ROLLBACK` trên DEV, làm ở đây, trước bước 6: chạy `ROLLBACK`, rồi lặp lại bước 4 và 5. Mặc định **không** làm, vì nó tạo lại cờ sai.

### Bước 6. Node `DRY_RUN` ép có pin (GATE-002)

| Tham số `srvinfoparam` | Giá trị |
|---|---|
| `p_exec_id`, `p_run_id`, `p_pl_name`, `p_trg_fq` | `""` |
| `p_pinned_json` | P0: dòng `p_pinned_json = …` do K-NODE in ở bước 2 |
| `p_mode` | `"DRY_RUN"` |
| `p_force` | `"true"` |
| `p_history_limit` | `"1000"` |

Dùng P0 cho cả bước 6 và 7 để hai lần đọc đúng một bộ đầu vào, kể cả khi extract vào silver còn chạy. Nếu bản pin không còn đọc được, chạy lại bước 2 để lấy P0 mới rồi làm lại bước 6.

Chạy K-NODE, lưu `evidence/results/r08_node_dryrun_pinned.json`. Kỳ vọng:

- `status` = `SUCCESS`, `pins` in ra giống hệt P0.
- `metrics.is_active_false_kept` không nhỏ hơn giá trị ở bước 2, và phần tăng không vượt `updated_n` của `APPLY`.
- `inserted_rows`, `updated_rows`, `deactivated_rows`: chưa biết, ghi nhận. `updated_rows` **không** cần bằng số dòng backfill, vì dữ liệu silver mới và dòng `LEGACY_INIT` được node nhận cũng được đếm.
- `duration_ms` dưới 1800000; so với K-DUR và bước 2.

**DỪNG, chờ Main** xem `inserted`, `updated`, `deactivated` và hiệu năng. `deactivated_rows` khác 0 thì phải giải thích trước khi `RUN`.

### Bước 7. Node `RUN` ép lần một (R3)

1. Chạy lại truy vấn khoá ở mục Điều kiện tiên quyết: `lock_exec_id` phải là NULL.
2. Chạy K-HIST và ghi `head_version` là `v_before_run`.
3. Chạy node:

| Tham số `srvinfoparam` | Giá trị |
|---|---|
| `p_exec_id`, `p_run_id`, `p_pl_name`, `p_trg_fq` | `""` |
| `p_pinned_json` | P0, giống hệt bước 6 |
| `p_mode` | `"RUN"` |
| `p_force` | `"true"` |
| `p_history_limit` | `"1000"` |

Chạy K-NODE, lưu `evidence/results/r09_node_run1.json` kèm `v_before_run` và `v_after_run` (= `trg_version`). Kỳ vọng:

- `status` = `SUCCESS`.
- `inserted_rows`, `updated_rows`, `deactivated_rows` và `metrics.is_active_false_kept` **bằng đúng** bước 6.
- `warns` không có `is_active_no_prior_state`.
- `duration_ms` dưới 1800000.

**Dừng khi** lệch số với bước 6, `FAILED`, hoặc không đạt ngưỡng hiệu năng. Nếu đạt, chạy ngay R4 ở mục Kiểm tra kết quả, rồi sang mục Chạy lại để kiểm tra idempotency.

## Kiểm tra kết quả

Các kiểm tra chỉ đọc. Thứ tự: R4 ngay sau bước 7; R5 ở mục idempotency; R1 và R6 sau R5.

| ID | Kiểm tra | Bằng chứng | Đạt khi |
|---|---|---|---|
| R1 | p11 scope `gld`, pin RUN 7.2, trước và sau | `r03`, `r12` | Sau: `info.node_old_inactive_still_true_n` = 0 và `info.r1_mismatch_n` = 0 |
| R2 | `APPLY` lần hai | `r07` | `updated_n` = 0, không có version mới |
| R3 | `RUN` ép lần một so với `DRY_RUN` ngay trước | `r08`, `r09` | Ba số đếm bằng nhau |
| R4 | Giữ cờ qua lần chạy ép | `r10` | `lost_false_n` = 0 và `gained_false_n` = 0 |
| R5 | `RUN` ép lần hai, đầu vào đã pin | `r11` | Cả ba số đếm bằng 0 |
| R6 | Thời gian node so với các lần trước | `r02`, `r04`, `r08`, `r09`, `r11` | Mọi lần dưới 30 phút, chênh lệch được giải thích |

**R4.** Thay `<v_before_run>` và `<v_after_run>` bằng hai version đã lưu trong `r09_node_run1.json`:

```sql
WITH a AS (SELECT poi_id, is_active, load_origin FROM lh_vv_gold.dbo.gld_srv_poi_info VERSION AS OF <v_before_run>),
b AS (SELECT poi_id, is_active, load_origin FROM lh_vv_gold.dbo.gld_srv_poi_info VERSION AS OF <v_after_run>)
SELECT count_if(a.is_active = false) AS false_before_n,
       count_if(a.is_active = false AND NOT (b.is_active <=> false)) AS lost_false_n,
       count_if(NOT (a.is_active <=> false) AND b.is_active = false) AS gained_false_n,
       count_if(a.is_active = false AND a.load_origin = 'LEGACY_INIT' AND b.load_origin IS NULL) AS takeover_false_n
FROM a LEFT JOIN b ON a.poi_id = b.poi_id;
```

Lưu `evidence/results/r10_retention.json` gồm bốn số và hai version.

- `lost_false_n` hoặc `gained_false_n` khác 0: **DỪNG**, gửi Main.
- `takeover_false_n` lớn hơn 0: đã chứng minh trên dữ liệu thật rằng node nhận dòng `LEGACY_INIT` inactive mà vẫn giữ `false`.
- `takeover_false_n` = 0: **DỪNG, người dùng quyết định.** Lần chạy này không có dòng `LEGACY_INIT` inactive nào được node nhận, nên hành vi đó chỉ được chứng minh bằng code và test. Ghi câu trả lời vào mục Kết quả.

**R1 sau khi chạy node** (sau R5). Chạy lại p11 đúng như ở Baseline, cùng `SCOPE = "gld"` và cùng pin. Lưu `evidence/results/r12_p11_after.json`. Ngoài hai số của R1, `info.source_inactive_n` phải bằng lần trước. `legacy_live_n` và `legacy_inactive_n` có thể giảm vì node nhận thêm dòng.

**R6.** Chạy lại K-DUR. Ghi `duration_ms` của bước 2, 6, 7 và lần chạy lại cạnh các lần trước đó. Phần việc thêm của node là một lần quét bảng đích có lọc và một join nhỏ. Chi phí trên F16 chưa từng được đo, nên chưa có số kỳ vọng ngoài ngưỡng 30 phút.

## Chạy lại để kiểm tra idempotency

Phần của `APPLY` đã kiểm ở bước 5 (R2). Phần của node (R5) làm như sau, sau khi R4 đạt:

1. Dựng `p_pinned_json` từ `src_versions_json` của lần `RUN` ép **lần một**. Chạy K-NODE với `EXEC_ID` của bước 7 và chép dòng `p_pinned_json = …` cuối output. `src_versions_json` có dạng `{"<bảng đầu vào>": {"v": …, "tid": …, "ts": …, "dirty": …}}`, còn tham số chỉ nhận `{"<bảng đầu vào>": <v>}`. Vì vậy không chép thẳng `src_versions_json`. Chuỗi phải có đủ 7 bảng và giống P0.
2. Chạy truy vấn khoá: `lock_exec_id` phải là NULL.
3. Chạy node:

| Tham số `srvinfoparam` | Giá trị |
|---|---|
| `p_exec_id`, `p_run_id`, `p_pl_name`, `p_trg_fq` | `""` |
| `p_pinned_json` | Chuỗi vừa dựng ở mục 1 |
| `p_mode` | `"RUN"` |
| `p_force` | `"true"` |
| `p_history_limit` | `"1000"` |

4. Chạy K-NODE và K-HIST, lưu `evidence/results/r11_node_run2.json`.

Kỳ vọng:

- `status` = `SUCCESS`; `inserted_rows`, `updated_rows`, `deactivated_rows` đều bằng 0.
- Log có `Không có dòng đổi -> bỏ qua MERGE (không tạo commit)`, không có MERGE mới trong lịch sử.
- `metrics.is_active_false_kept` bằng lần một.

**Dừng khi** có số khác 0. Không chạy thêm lần nữa. Gửi Main `r09`, `r11` và lịch sử bảng.

Sau bước này, trả `srvinfoparam` về mặc định: `p_pinned_json = ""`, `p_mode = "RUN"`, `p_force = "false"`. Không để P0 hay pin RUN 7.2 nằm lại trong notebook.

## Kiểm tra log và watermark

Lưu kết quả mục này vào `evidence/results/r13_log_lock.json`.

**1. Log node.** Dùng truy vấn này sau bước idempotency:

```sql
SELECT exec_id, status, get_json_object(qg_json, '$.mode') AS mode, get_json_object(qg_json, '$.force') AS forced,
       entity_rows, inserted_rows, updated_rows, deactivated_rows, trg_version, duration_ms,
       get_json_object(qg_json, '$.metrics.is_active_false_kept') AS is_active_false_kept,
       get_json_object(qg_json, '$.warns') AS warns, started_at
FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'gld_srv_poi_info'
ORDER BY started_at DESC LIMIT 10;
```

Kỳ vọng: bốn dòng của runbook (hai `DRY_RUN`, hai `RUN`) đều `SUCCESS`, `forced` = `true`, `is_active_false_kept` khác NULL. `actkeeppy` không ghi `ctrl_log_table_run`; bằng chứng của nó là JSON in ra và tag trong lịch sử Delta.

**2. Khoá luồng.** Chạy lại truy vấn khoá ở mục Điều kiện tiên quyết sau mỗi lần `APPLY` và mỗi lần node `RUN`. Kỳ vọng: `lock_exec_id` và `lock_at` là NULL. Sau node `RUN` thành công, `status` = `SUCCESS` và `last_run_id` = `exec_id` của lần đó. `actkeeppy` trả lại `status` cũ và không đổi `last_run_id`.

**3. Watermark cạnh.** Chạy tay node không tiến các dòng `wm_e__gld_srv_poi_info__*`; chỉ `NB_00` ghi chúng. Đây là hành vi đúng. Không sửa tay. Lần `NB_00` sau có thể tính lại node và đọc silver mới hơn P0.

```sql
SELECT watermark_id, last_src_version, status, last_run_id, updated_at
FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE watermark_id LIKE 'wm\_e\_\_gld\_srv\_poi\_info\_\_%'
ORDER BY watermark_id LIMIT 50;
```

Kỳ vọng: `last_run_id` không phải `exec_id` nào của runbook này.

**4. Lịch sử Delta.** Chạy K-HIST. Từ `head_version` của baseline tới hiện tại, chỉ được có: một MERGE mang tag `ACTKEEP:APPLY:` (nếu có ứng viên), một MERGE của node ở bước 7, và có thể có commit bảo trì như `OPTIMIZE`. Auto-compaction có thể mang cùng tag với `APPLY`; commit của `APPLY` là dòng có tag đó **và** `operation` = `MERGE`. Có MERGE lạ thì dừng, gửi Main.

## Rollback và forward recovery

**Ưu tiên forward.** Node đã sửa cộng `APPLY` đưa dữ liệu về đúng từ mọi trạng thái, miễn là `poi_master` đã pin còn đọc được. Không dùng `RESTORE`, vì lệnh đó xoá cả kết quả mà node và legacy ghi sau.

### Các tình huống khôi phục

| Tình huống | Trạng thái | Cách xử lý |
|---|---|---|
| Pre-check lỗi (`Dừng trước khi ghi`) | Chưa ghi gì, khoá đã nhả | Đọc `issues`, xử lý theo bảng G bên dưới, chạy lại từ `PLAN` |
| `mất khoá trước khi ghi` | Chưa ghi gì | Tìm run đang giữ khoá, chờ xong, chạy lại |
| Phiên chết trước khi MERGE commit | Chưa ghi gì, khoá có thể còn giữ | Chạy K-HIST: không có MERGE mới mang tag `ACTKEEP:APPLY:`. Xử lý khoá như dòng "Khoá kẹt", rồi chạy lại `APPLY` cùng tham số |
| Phiên chết sau khi commit, trước khi in | Cờ đã đúng, chưa có `v_apply` | Trong K-HIST, lấy version có `operation` = `MERGE` và tag `ACTKEEP:APPLY:` làm `v_apply`. Xử lý khoá, chạy lại `APPLY`: phải ra `updated_n` = 0. Ghi rõ là dòng `postcheck` bị thiếu và gửi Main |
| `hậu kiểm APPLY lệch` | Đã commit, `v_apply` đã in | Không chạy lại. Gửi Main dòng `postcheck`. Nếu thay đổi sai, người dùng quyết định `ROLLBACK` |
| `không tìm được đúng một commit MERGE mang tag` | Có thể đã commit | Xem K-HIST như trên, gửi Main |
| Khoá kẹt | `lock_exec_id` còn giá trị mà không còn run nào | Xác nhận trong Monitor hub là không còn phiên nào chạy. Chờ quá 90 phút kể từ `lock_at`, rồi chạy lại: `APPLY`, `ROLLBACK` và node `RUN` đều tự lấy khoá quá hạn. Không sửa tay dòng khoá |
| Node lỗi trước MERGE | Bảng đích không đổi | Sửa nguyên nhân, chạy lại cùng tham số |
| Node lỗi, không rõ MERGE đã xong chưa | Trạng thái cũ hoặc mới | Xem K-HIST, rồi chạy lại cùng `p_pinned_json`. Quy tắc giữ `false` cho cùng kết quả |
| **Lỡ chạy node cũ** sau RUN 7.2 hoặc sau `APPLY` | Các dòng node dựng thành `true`, gồm cả dòng nhận từ `LEGACY_INIT`. Dấu hiệu: log `RUN` có `is_active_false_kept` là NULL | Deploy bản đã sửa (bước 1), làm lại bước 2, rồi `PLAN`, `APPLY` với **cùng** `PINS_JSON` và `EXPECT_OLD_INACTIVE_N`. Các dòng đó nay thuộc node nên `APPLY` xử lý được. Sau đó tiếp từ bước 5 |
| **Bảng đích bị tạo lại hoặc rỗng** | Mất cờ; node cảnh báo `is_active_no_prior_state` | Không chạy node. Làm lại legacy PLAN và RUN scope `gld` theo runbook của task legacy, rồi `PLAN`, `APPLY` với `pins` và `info.old_inactive_n` của RUN mới. `candidate_n` = 0 là hợp lệ khi mọi dòng còn là `LEGACY_INIT`. Chỉ sau đó mới chạy node |
| Pin `poi_master` không còn đọc được | `APPLY` dừng trước khi ghi | Legacy PLAN và RUN mới với pin hiện tại, rồi `APPLY` với pin đó. Không tự đổi pin |

Ý nghĩa từng lỗi pre-check:

| Guard | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| G1 | `PINS_JSON` thiếu workspace hoặc sai định dạng | Chép lại nguyên object `pins` |
| G2 | Lệch schema | Gửi Main |
| G3 | Khoá trùng, hoặc `map_fanout_n` khác 0 (một khoá nguồn có nhiều `poi_id` hoặc `poi_id` NULL) | Không `APPLY`, gửi Main |
| G4 | Pin và `EXPECT_OLD_INACTIVE_N` không cùng một summary | Lấy lại cả hai từ RUN 7.2. Không sửa số kỳ vọng cho khớp |
| G5 | Chưa RUN 7.2 hoặc sai pin | Kiểm lại task legacy |
| G6 | POI cũ inactive chưa có ở đích | Kiểm lại RUN 7.2, gửi Main |

### ROLLBACK dữ liệu

**Cần người dùng quyết định từng lần, không chạy mặc định.** `ROLLBACK` đưa các dòng về `true`, là trạng thái trái với quy tắc D-04. Có thể chạy trước hoặc sau các lần chạy node.

Trước khi chạy: lịch và Copy Job còn dừng, khoá NULL, có `v_apply`, và chưa ai `VACUUM` bảng.

```python
ACTION = "ROLLBACK"
PINS_JSON = ""
EXPECT_OLD_INACTIVE_N = None
ROLLBACK_VERSION = <CẦN NGƯỜI DÙNG CUNG CẤP: v_apply trong r06_actkeep_apply.json>   # số nguyên
```

Lưu JSON vào `evidence/results/r14_rollback.json`. Kỳ vọng:

- `precheck`: `changed_n` bằng `updated_n` của `APPLY`. `to_restore_n` là số dòng trong đó còn `false`.
- `commit`: in `v_rollback`, tag `ACTKEEP:ROLLBACK:<v_apply>:<uuid>`.
- `postcheck`: `updated_n` = `to_restore_n`, `left_n` = 0.
- Chạy lại: `to_restore_n` = 0 và `updated_n` = 0, không có commit.

`ROLLBACK` chỉ đổi dòng mà đúng commit `APPLY` đó đã đổi và nay còn `false`. `updated_at` vẫn tiến lên để luồng copy tăng dần thấy thay đổi. Nếu có nhiều lần `APPLY` đã commit, rollback từng version, mới nhất trước.

**Dừng khi** cell báo version không phải commit `APPLY`, không đọc được version cũ, hoặc hậu kiểm lệch. Sau `ROLLBACK`, lịch vẫn phải dừng. Muốn quay lại trạng thái đúng thì chạy `PLAN`, `APPLY` như bước 3 và 4.

### Rollback node

Deploy lại bản cũ **không** trung tính: lần chạy kế tiếp ghi `true` lên mọi dòng nó dựng. Nếu buộc phải làm, giữ lịch dừng và không chạy node. Coi đó là bước tạm trước khi deploy một bản đã sửa rồi `APPLY` lại.

## Kết quả người dùng ghi nhận

Chỉ ghi số đếm, version, `exec_id`, thời gian và quyết định.

| Bước | File trong `evidence/results/` | Kết quả | Ghi chú, người và ngày |
|---|---|---|---|
| Điều kiện tiên quyết; người dùng xác nhận RUN 7.2 và 7.3 xong | task legacy `r06_run_gld.json`, `r07_rerun_gld.json`, `r09_checks_gld.json`; `r04` | Đạt | `exec_id` RUN 7.2: `lgp-70f89277…` (tag version 4). Pin và 3983 lấy từ summary RUN 7.2; commit deploy `01e0118` (chép tay); lịch và Copy Job dừng; khoá trống (`PLAN` `lock_owner` null), 2026-12-13 |
| Baseline: lịch sử, cờ, thời gian node | `r02_baseline.json` | Đạt | `head_version`: 4; không có node chạy sau RUN 7.2; cờ LEGACY false 2609, true 35250, NODE true 22360, 2026-12-13 |
| R1 trước APPLY | task legacy `r09_checks_gld.json` (p11 không chạy lại: version bằng nhau) | Đạt | `node_old_inactive_still_true_n`: 1374; `PLAN` xác nhận `candidate_live_n` 1374 |
| 1. Deploy hai notebook | `r04_node_dryrun_deploy.json` | Đạt | Chép tay từ commit `01e0118`; người dùng xác nhận các dấu hiệu, 2026-12-13 |
| 2. Node `DRY_RUN` ép, có `is_active_false_kept` | `r04_node_dryrun_deploy.json` | Đạt | `ae47af35-…`, `SUCCESS`, 0/0/0 (nguồn 22360), `duration_ms` 210102; `is_active_false_kept` = 0, `warns` rỗng, 7 pin (P0 trong `r04`); Spark UI: không OOM, `FetchFailed`, throttling (spill không báo), 2026-12-13 |
| 3. `PLAN`, `map_fanout_n` = 0 | `r05_actkeep_plan.json` | Đạt | `candidate_n` 1374 (live 1374, xoá mềm 0, NULL 0); `ok`, `issues` rỗng; fanout 0; 3983 khớp; `head_version` 4; 114.7 s; Spark UI: không OOM, `FetchFailed`, throttling, 2026-12-13 |
| 3. Main duyệt số ứng viên | — | Đạt | Main 2026-12-13: 1374 trùng số tham khảo, không có chênh lệch cần giải thích |
| 4. `APPLY` | `r06_actkeep_apply.json` | Đạt | **`v_apply` = 5** (`v_before` 4), `updated_n` 1374, mọi số hậu kiểm khớp, cột khác 0, `elapsed_s` 64.7; người dùng duyệt "Duyệt APPLY", 2026-12-13 |
| 5. `APPLY` lần hai, 0 dòng (R2) | `r07_actkeep_apply_rerun.json` | Đạt | `candidate_n` 0, `head_version` 5, `done` `updated_n` 0, `v_apply` null; K-HIST không chạy (cell không ghi khi không có ứng viên; version 5 kiểm lại ở bước 7), 2026-12-13 |
| 6. Node `DRY_RUN` ép có pin (GATE-002) | `r08_node_dryrun_pinned.json` | Đạt | `0df04bfc-…`, `SUCCESS`, 0/1374/0, `duration_ms` 93603; `is_active_false_kept` 1374 (bước 2: 0); mọi metric khác bằng bước 2; pin = P0. 1374 update là lần làm mới `row_hash` (`architecture.md` §4.3), 2026-12-13 |
| 7. Node `RUN` ép lần một (R3) | `r09_node_run1.json` | Đạt | `4548ffce-…`, 0/1374/0 và mọi metric bằng bước 6 (`is_active_false_kept` 1374); `v_before_run` 5, `v_after_run` 6; khoá trống; `duration_ms` 110283, 2026-12-13 |
| R4 giữ cờ | `r10_retention.json` | Đạt | `false_before_n` 3983, `lost_false_n` 0, `gained_false_n` 0, `takeover_false_n`: 0, 2026-12-13 |
| R4: người dùng chấp nhận nếu `takeover_false_n` = 0 | — | Đạt | Người dùng: "Chấp nhận" (chỉ chứng minh bằng code và test), 2026-12-13 |
| Idempotency: node `RUN` ép lần hai, 0 dòng (R5) | `r11_node_run2.json` | Đạt | `0fc9643c-…`, 0/0/0, bỏ qua MERGE, version vẫn 6, `is_active_false_kept` 1374, 86627 ms, 2026-12-13 |
| R1 sau khi chạy node | `r12_p11_after.json` | Đạt | `node_old_inactive_still_true_n` 0 (trước 1374), `r1_mismatch_n` 0, `source_inactive_n` 3983, 2026-12-13 |
| R6 thời gian; không OOM, fetch failure, throttling | `r02`, `r04`, `r06`, `r08`, `r09`, `r11` | Đạt | Node 210/94/110/87 s (trước đó 94-187 s), APPLY 64.7 s; không OOM, `FetchFailed`, throttling ở bước 2-3 (Spark UI các bước sau không báo), 2026-12-13 |
| Log, khoá, watermark, lịch sử | `r13_log_lock.json` | Đạt | 4 dòng log `SUCCESS` ép; khoá trống, `last_run_id` = `0fc9643c`; watermark cạnh vẫn của `561ee0c0`; lịch sử chỉ có v5 APPLY và v6 node, 2026-12-13 |
| Tham số hai notebook đã trả về mặc định | — | Đạt | Người dùng xác nhận cùng câu duyệt đóng ("Duyệt đóng"), 2026-12-13 |
| `ROLLBACK` (chỉ khi người dùng quyết định) | `r14_rollback.json` | Không làm | Quyết định: không cần, mọi kiểm tra đạt. Nếu cần sau này: `ROLLBACK_VERSION = 5` |

### Thông điệp gửi lại task D-13

Chỉ gửi khi R1 tới R6 đều đạt. Điền số từ các file kết quả:

> Task `20261212-gld-info-is-active-retention` đã xong phần runtime trên Fabric DEV.
> - Đã deploy `NB_GLD_SRV_POI_INFO` bản giữ `is_active = false` và `NB_CREATE_DDL`, commit `<CẦN NGƯỜI DÙNG CUNG CẤP: hash commit>`.
> - Backfill: `v_apply` = `<CẦN NGƯỜI DÙNG CUNG CẤP: từ r06>`, `updated_n` = `<CẦN NGƯỜI DÙNG CUNG CẤP: từ r06>`. `APPLY` lần hai: 0 dòng.
> - Node chạy ép: `lost_false_n` = 0, `gained_false_n` = 0, `takeover_false_n` = `<CẦN NGƯỜI DÙNG CUNG CẤP: từ r10>`. Chạy ép lần hai với đầu vào đã pin: 0 insert, 0 update, 0 xoá mềm.
> - p11 scope `gld`: `node_old_inactive_still_true_n` = 0, `r1_mismatch_n` = 0.
> - Điều kiện D-25 về node và backfill đã đạt. D-13 có thể chạy lại có ép ở bước 8 (R-D13-7 mục 2). Bước 11 (bật lịch) không còn bị D-25 chặn, nhưng vẫn theo các điểm dừng khác của D-13, gồm S2 và Phase B.
> - Lịch pipeline và Copy Job vẫn đang dừng. Task này không bật lại.
> - Chạy tay không tiến watermark cạnh, nên lần chạy `NB_00` đầu tiên có thể tính lại `gld_srv_poi_info` và có cập nhật nếu silver đã mới hơn bản pin. Vì vậy, lấy lần chạy ép thứ hai trên cùng đầu vào để xét `updated_rows = 0`.
> - Không `VACUUM` `lh_vv_gold.dbo.gld_srv_poi_info` cho tới khi D-13 đóng.
> - Giới hạn: node không tự bật lại `true`; Serving API chưa lọc `srv_poi_info.is_active`; `is_recommended` nằm ngoài phạm vi task này.
