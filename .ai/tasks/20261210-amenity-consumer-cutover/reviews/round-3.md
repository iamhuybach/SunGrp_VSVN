# Review vòng 3 — 20261210-amenity-consumer-cutover

## 1. Model và reviewer
- Lane: EX-REVIEW, `claude-fable-5-2`, effort `medium`, Claude Code (Codex hết quota trước risk-gate ở lần chạy `run-gate`; lần chạy đó không lưu kết quả).
- Specialist độc lập: `sql-data-reviewer` (FIX_REQUIRED), `state-correctness-reviewer` (FIX_REQUIRED), `spark-runtime-reviewer` (PASS). Sau đó `risk-gate`.
- Phạm vi: D-12 trong `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (gộp `NB_SETUP_GLD_INIT_LEGACY_POI`), test và docs liên quan. Carry-over GATE-101/102/006 không bị diff vòng 3 chạm.
- Repo không đổi trong lúc review (so `git status` + `git diff HEAD` trước/sau).

## 2. Verdict
`FIX_REQUIRED`

## 3. P0/P1
| ID | Maps to | Sev | file:line | Failure | Fix |
|---|---|---|---|---|---|
| GATE-201 | SQL-001 | P1 | `lgppure` `legacy_upsert_sql` claim clause; `lgpmain` media write (`claim_null=True`); lib `sd_when ... load_origin IS NULL` | Dòng media pipeline đã xoá mềm (`load_origin` NULL, `deleted_at` có, `row_hash` = payload legacy) bị claim thành LEGACY_INIT ở RUN 1 (giữ `deleted_at`), RUN 2 guard `t.deleted_at IS NOT NULL` hồi sinh; pipeline không xoá lại dòng đã có chủ; Copy Job đưa sang PostgreSQL, API phục vụ media đã gỡ; rerun trên input không đổi vẫn ghi. | Thêm `AND t.deleted_at IS NULL` vào claim clause; test hợp đồng. |
| GATE-202 | STATE-001 | P1 | `lgpmain` PINS (RUN nhận `p_pin_json` rỗng/thiếu, rơi về version mới nhất); ba lần đọc `DICT_FQ` không pin; amenity soft delete | Từ điển `slv_ref_dictionary_amenities` (ghi ở ENR_15M, ngoài khoá GLD_30M) đổi giữa PLAN và RUN -> amenity MERGE xoá mềm dòng LEGACY_INIT PLAN không báo, mã ngành info có thể khác; Copy Job đưa sang PostgreSQL. Cùng loại: RUN thiếu pin đọc nguồn legacy mới nhất. | RUN bắt buộc đủ pin mọi nguồn và mọi `LEGACY_TABLES`; thêm version từ điển vào `pins`, đọc một lần `VERSION AS OF`, dùng lại cho `cat_dict`, `dict_sectors`, `dictionary`; test. |

## 4. P2/P3
15 (sql-data 4, state-correctness 5, spark-runtime 6). Đáng chú ý: thông báo guard "dừng trước khi ghi" chạy sau MERGE map; info xoá mềm commit trước bảng con; amenity (node GLD_1H) chỉ giữ khoá GLD_30M; review/media/amenity không lọc theo `parents`; lệch schema dev/prd bị `allowMissingColumns` điền NULL; PLAN không phân tích SQL MERGE; ~60 `count()`; không trần `soft_delete_n`/`lost_n`; cache không unpersist; xoá mềm dùng `current_timestamp()` thay `batch_ts`.

## 5. Probe
Trước RUN D-12 đầu tiên (DEV): đếm dòng media `load_origin = 'LEGACY_INIT' AND deleted_at IS NOT NULL` có khoá trong nguồn legacy, ở `gld_srv_poi_media_gallery` và `gld_init_srv_poi_media_gallery`. Kỳ vọng 0; khác 0 cần người dùng quyết.

Điều kiện pass: sửa GATE-201, GATE-202 (a)(b) kèm test và runbook bước 10 nêu pin từ điển; verify xanh; review các sửa này cần vòng 4 (người dùng duyệt) hoặc kiểm tra lại có giới hạn do người dùng chấp nhận.
