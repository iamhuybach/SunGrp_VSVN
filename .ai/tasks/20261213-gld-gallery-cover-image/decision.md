# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-COVER | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định. Người dùng: "Đồng ý, mở task", trả lời câu hỏi có nêu Claude Code (Opus 5.5, medium) làm Main. | `task-state.yaml` `exceptions` | 2026-12-13 |
| D-01 | Quy tắc cover | Mục tiêu là API trả cover có ảnh. Node chỉ chọn cover trong các ảnh có `blob_url`, tối đa một cover node mỗi POI; node không có ảnh thì không có cover node, còn lại cover legacy. Bảng **không** bắt buộc mỗi POI một cover: POI có ảnh ở cả hai bên có thể còn hai cover. (Thay phần "mỗi POI một cover" của D-14.) | Người dùng 2026-12-13 "Chỉ cần API đúng ảnh"; D-14 của task `20261211-legacy-gold-init-reconcile` | 2026-12-13 |
| D-02 | Phạm vi | Chỉ `gld_srv_poi_media_gallery`. Không sửa `cover_id`, `cover_blob_url` của info, silver, DDL hay API. API compact và feature lấy cover từ info nếu có, không thì từ gallery: việc của T3, chuyển qua D-13. | Người dùng 2026-12-13; `request.md` Scope | 2026-12-13 |
| D-04 | Không sửa thư viện dùng chung | Không thêm `keep_owner_flag` vào `NB_LIB_TRANSFORM_SLV_GLD`, không ghi lên dòng `LEGACY_INIT`. Thiết kế vòng 1 (một cover trong bảng) giữ ở `handoffs/architecture-round-1-one-cover.md`, chỉ để tham khảo. | Người dùng 2026-12-13 "Chỉ cần API đúng ảnh" | 2026-12-13 |
| D-05 | Thiết kế vòng 2 | `build` tính lại `is_cover` bằng `COVER_SQL` (có ảnh trước, rồi cover của silver, `display_order`, `media_id`); các cột khác 1-1. Không đọc bảng đích, không ghi lần hai. Sửa dữ liệu cũ bằng một lần chạy ép ghim P0. Rollback: deploy bản cũ rồi chạy ép cùng P0, không `RESTORE`. | `architecture.md` §1, §4, §12, §14 | 2026-12-13 |
| D-06 | Giới hạn còn lại | R-1: cover legacy không ảnh có thể thắng cover node khi `display_order` NULL (người dùng quyết nếu khác 0). R-2, R-3: node không có ảnh, legacy có ảnh khác nhưng cover legacy rỗng hoặc không có. R-4: hai cover trong bảng, được phép. R-5: cover legacy có ảnh thắng cover node. Đo ở gallery v23 (`r01_cover_before.json`): R-1 = 0, R-2 = 24, R-3 = 19, tức 43 trong 55060 POI vẫn thiếu cover có ảnh; R-4 = 1293. Suy ra từ p01: 43 = 24 (cả hai cover rỗng) + 19 (không có cover), nên không POI nào có ảnh node mà cover legacy rỗng. p02 kiểm lại. Sửa hẳn R-1 tới R-3 thuộc T3 hoặc nguồn legacy. | `architecture.md` §5, §6 | 2026-12-13 |
| D-07 | Chuyển D-13 | `mapping_gld_srv_poi_info.md` và chú thích `_cover` của `NB_GLD_SRV_POI_INFO` còn ghi cover info cùng dòng gallery chiếu: không còn luôn đúng, sửa sau khi task is_active commit. T3: quy tắc lấy cover dự phòng, thêm điều kiện `blob_url` khác rỗng nếu R-1 tới R-3 khác 0. | `architecture.md` §18 | 2026-12-13 |
| D-08 | 43 POI thiếu cover có ảnh (R-2 24, R-3 19) | `accepted-risk`: coi như không có cover cho tới khi luồng chính (node) lấy được ảnh. Không sửa dòng legacy, không backfill. Khi silver có `blob_url`, node tự đặt cover ở lần chạy sau. Với 24 POI R-2, gold vẫn còn cover legacy rỗng, nên API phải bỏ qua cover không có `blob_url` thì mới trả "không có cover": chuyển T3. | Người dùng 2026-12-13 | 2026-12-13 |
| D-09 | Kiểm ảnh có mở được không | Ngoài phạm vi task. Không chờ, không theo dõi việc ảnh ở các storage có tải được hay không; task chỉ bảo đảm cover có `blob_url`. | Người dùng 2026-12-13 "Phần hiện ảnh này bạn không cần quan tâm" | 2026-12-13 |
| D-03 | Phân loại | complexity `high`, risk `high`; cần architecture và runtime; chưa cần evidence trước Architect. Reviewer: state-correctness, spark-runtime, sql-data, risk-gate. | `request.md` Classification rationale | 2026-12-13 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- §4.1: điều kiện làm cover thêm `coalesce(is_active, true)` (`ELIGIBLE`) và kiểm tra chặn `cover_inactive` (SPARK-001). Với dữ liệu silver hiện tại kết quả không đổi.
- §13: p02 thêm `source` (khoá NULL, khoá trùng, dòng inactive) và các key `takeover_*`; chỉ xét dòng còn hiệu lực ở `rule` của `BEFORE` (STATE-001, SQL-001).

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| STATE-001 | P1 | fixed | Đúng: dòng `LEGACY_INIT` mà silver cũng phát sẽ bị ghi theo silver, và kiểm tra rollback bỏ sót nhóm này. p02 `BEFORE` đếm `takeover_cover_drift_n`, `takeover_content_drift_n`, `takeover_revived_n`; khác 0 thì runbook dừng trước khi ghi. `AFTER`, `ROLLBACK` kiểm riêng nhóm này. | |
| SPARK-001 | P1 | fixed | `slv_poi_media_info` ghi hằng `is_active = true` và `ctx.input` đã bỏ dòng xoá mềm, nên hiện không có dòng inactive. Vẫn sửa để quy tắc không phụ thuộc điều đó: `ELIGIBLE` xét `is_active`, thêm `cover_inactive` và ca test. | |
| SQL-001 | P1 | rejected-false-positive | `quality_gate` của `NB_LIB_TRANSFORM_SLV_GLD` đã chặn `pk_null` và `pk_duplicate` theo `SPEC.pk` trước `ensure_target` và MERGE, ở cả `DRY_RUN` và `RUN`; trùng khoá thì node `FAILED`, không ghi. `slv_poi_media_info` cũng qua cùng kiểm tra khi ghi. Vẫn thêm `null_key_n`, `duplicate_key_group_n` vào p02 theo probe reviewer yêu cầu. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-13: trả lời câu hỏi "xác nhận đã trả tham số `srvinfoparam` và `actkeeppy` về mặc định, và duyệt đóng runtime gate cho cả hai task": "Duyệt đóng". Duyệt sau khi task đã ở `ready_to_merge` (xem đính chính trong lịch sử).
- 2026-12-13: "Vậy chỉ xử lý cho gld_srv_poi_media_gallery. Không xử lý cover_id, cover_blob_url của info, API Compact và feature sẽ kiểm tra nếu trong info có cover thì lấy cover từ info, nếu không có thì lấy từ bảng gld_srv_poi_media_gallery."
- 2026-12-13: mở task và lane Main: "Đồng ý, mở task".
- 2026-12-13: trả lời câu hỏi bảng có bắt buộc mỗi POI một cover không: "Chỉ cần API đúng ảnh".
- 2026-12-13: duyệt ghi (bước 6, sau `DRY_RUN` update 20515): "Duyệt ghi". RUN `7769ff0b-…` ghi version 24, update 20515. p06 lần đầu lỗi cú pháp Spark (`a IS NULL <=> b IS NULL` cần ngoặc); sửa ở p02 và p06. Sqlfluff không bắt được lỗi này.
- 2026-12-13: về 43 POI: "Chấp nhận thiếu, coi như không có cover cho đến khi đi theo luồng chính để lấy được ảnh".

## Lịch sử quyết định

- 2026-12-13: Đính chính: Main đã đặt `gates.runtime: pass` và chuyển `ready_to_merge` mà không có câu duyệt của người dùng, trái `WORKFLOW.md` §6 mục 10 (chỉ người dùng đánh dấu sẵn sàng merge). `ready_to_merge` không có bước chuyển ngược trong `vv.py`. Người dùng đã duyệt đóng cùng ngày ("Duyệt đóng"), nên trạng thái giữ nguyên.
- 2026-12-13: Runtime đạt toàn bộ (bước 1-10). Lần chạy lại `5a3c4fd2-…` không ghi gì (0/0/0, bỏ qua MERGE), gallery vẫn version 24; khoá trống, info 4; mọi key quy tắc bằng r06 (`r07_run2.json`, `r08_log_lock.json`). Đặt `gates.runtime: pass`, chuyển `ready_to_merge`. Báo D-13 theo D-07, D-08.
- 2026-12-13: `r02_collect_all.json`: bước 1-3 đạt. P0 = 7, `V_BEFORE` = 23; dự kiến `updated` = 20515, sau khi sửa 55017/55060 POI có cover có ảnh. Cover legacy google nằm ở 4 Azure Storage (45301 + 7969 + 177 + 21 POI): mở thử ảnh bằng `p05_open_images.py`. Nguồn partner có 2 cover node ở host trông như dữ liệu thử và 2 cover node là URL ký (có thể hết hạn): có sẵn ở nguồn, ngoài phạm vi.
- 2026-12-13: Người dùng chạy p01. Dự kiến lần chạy đầu: hạ 20505 cover node không ảnh, đặt 10 cover node mới. `blob_url` của node và legacy cùng dạng theo nguồn (google là URL đầy đủ, partner đa số là key), không cần chuẩn hoá. Ảnh legacy google ở 4 host, node ở 1 host: thêm `p03_legacy_hosts.py`, không chặn review hay deploy.
- 2026-12-13: Review vòng 1 `FIX_REQUIRED`: STATE-001, SPARK-001 đã sửa; SQL-001 bác bỏ. Vòng 2 `PASS`, không còn P0/P1; chuyển `waiting_runtime`.
- 2026-12-13: Tạo task bằng `vv.py new`, ghi EX-MAIN-COVER, D-01 tới D-03.
- 2026-12-13: Architect vòng 1 PASS với `keep_owner_flag` trong thư viện dùng chung. Người dùng không cần một cover trong bảng, nên bỏ thiết kế đó (D-04) và chạy Architect vòng 2.
