# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-ACTIVE | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định. Người dùng chọn: "Duyệt Claude Code làm Main" (mô tả lựa chọn: "Exception riêng cho task này: claude-opus-5-5, effort medium, tới closeout"). | `task-state.yaml` `exceptions` | 2026-12-12 |
| D-01 | Phạm vi | Sửa `NB_GLD_SRV_POI_INFO` để giữ `is_active = false`; backfill một lần các POI cũ inactive do node sở hữu. Không gồm `is_recommended`, `NB_SETUP_LEGACY_GOLD_POI`, file của hai task nguồn, `services/data-serving-service`. | `request.md` Scope | 2026-12-12 |
| D-02 | Phân loại | complexity `high`, risk `high`; cần architecture và runtime; chưa cần evidence trước Architect. Reviewer: state-correctness, spark-runtime, sql-data, risk-gate. | `request.md` Classification rationale | 2026-12-12 |
| D-03 | Tín hiệu bật lại `true` | Chưa có tín hiệu "nguồn mới báo active". Node không tự bật lại: `false` giữ nguyên, ghi rõ giới hạn trong mapping và runbook. Người dùng chọn: "Giữ false, ghi giới hạn". | Người dùng, 2026-12-12 | 2026-12-12 |
| D-04 | Kết quả gate Architect | PASS (`claude-opus-5-5`, high). Phương án A: `build` đọc cờ hiện tại của chính bảng đích. Backfill là cell `actkeeppy` cuối `NB_CREATE_DDL` (`PLAN`, `APPLY`, `ROLLBACK`), một MERGE, chỉ ghi `is_active` và `updated_at`, gồm cả dòng đã xoá mềm; `row_hash` giữ nguyên. Rollback dựa trên Delta version của commit APPLY, nên không `VACUUM` bảng tới khi D-13 đóng. Không đổi DDL nên không cần `model-design.md`. | `architecture.md` §1, §4, §8 | 2026-12-12 |
| D-05 | Thứ tự runtime | Legacy xong 7.3 → deploy cả hai notebook → node `DRY_RUN` ép (phải có `is_active_false_kept`) → PLAN → APPLY → APPLY lần hai (0 dòng) → node ép → node ép lần hai với input đã pin (0 dòng). | `architecture.md` §9 | 2026-12-12 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- §8.3 G3: thêm `map_fanout_n = 0` (GATE-001).
- §7: `kept` được broadcast (GATE-002).
- §8.4 bước 7: hậu kiểm không join cả hai version; so nội dung trên tập POI cũ inactive, còn tổng số dòng của commit lấy từ `operationMetrics` (updated = số ứng viên, inserted = deleted = 0). Cùng đảm bảo: không dòng nào ngoài ứng viên bị ghi.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed (bản sửa sau vòng 2 chưa được review) | G3 dừng trước khi ghi khi một `(source_id, legacy_ingestion_source)` không ứng với đúng một `poi_id` khác NULL. Vòng 2 chỉ ra bản đầu bỏ qua `poi_id` NULL; đã sửa, thêm hai ca NULL vào `test_actkeep_map_fanout_guard`. | |
| GATE-002 | P1 | còn mở, chờ bằng chứng runtime | Broadcast tập `false` nhỏ ở node; hậu kiểm APPLY chỉ so trên tập khoá nhỏ; cell in `elapsed_s`. Thời gian chạy trên F16 chưa đo: runbook đặt ngưỡng node dưới 30 phút, APPLY dưới 90 phút. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-12: "Mở task mới" (qua phiên D-13).
- 2026-12-12: lane Main: "Duyệt Claude Code làm Main".
- 2026-12-12: bật lại cờ: "Giữ false, ghi giới hạn".
- 2026-12-13: duyệt trực tiếp review vòng 3 cho task này: "Duyệt vòng 3".

## Lịch sử quyết định

- 2026-12-12: Review vòng 1 `FIX_REQUIRED` (GATE-001, GATE-002), đã sửa. Vòng 2 `FIX_REQUIRED`: GATE-001 còn sót ca `poi_id` NULL (đã sửa, 585 test và `vv.py verify` PASS; `rounds.verification` giữ 2 vì cap cứng); GATE-002 chỉ đóng được bằng số đo trên F16; 1 mục P2 không được `round-2.md` nêu chi tiết. Hết cap review (2): chuyển `user_decision`.
- 2026-12-12: Main đề xuất: người dùng duyệt thêm vòng 3, chạy sau khi có kết quả bước 2 (node `DRY_RUN`) và bước 3 (`PLAN`) của runbook. Hai bước này chỉ đọc bảng đích nên không cần review PASS trước; `APPLY` và node `RUN` vẫn chờ vòng 3 PASS.
- 2026-12-12: Phiên legacy chuyển lời người dùng: "Đồng ý duyệt Review vòng 3 ở D-13." Chưa tính là duyệt: lời chuyển tiếp, và câu nguyên văn ghi "ở D-13" chứ không nêu task này. Chờ người dùng xác nhận trực tiếp; `extra_round_approved_on` chưa đặt.
- 2026-12-13: Người dùng duyệt trực tiếp vòng 3; đã đặt `extra_round_approved_on`. Vòng 3 chạy sau khi có kết quả runbook bước 2 (node `DRY_RUN`) và bước 3 (`PLAN`), vì GATE-002 chỉ đóng được bằng số đo trên F16. Chưa chạy.
- 2026-12-13: Task legacy báo xong RUN 7.2 (`lgp-70f89277224f44ccb4173a29d154e823`) và 7.3. Main đối chiếu JSON gốc: pins 7.2 = 7.3 = p11, `old_inactive_n` 3983, `legacy_inactive_n` 2609, `node_old_inactive_still_true_n` 1374, `r1_mismatch_n` 0, `source_poi_not_live_n` 0. Đã điền pin và 3983 vào runbook. Chưa commit, chưa deploy.
