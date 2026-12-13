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
| GATE-001 | P1 | fixed (vòng 3 xác nhận) | G3 dừng trước khi ghi khi một `(source_id, legacy_ingestion_source)` không ứng với đúng một `poi_id` khác NULL. Vòng 2 chỉ ra bản đầu bỏ qua `poi_id` NULL; đã sửa, thêm hai ca NULL vào `test_actkeep_map_fanout_guard`. | |
| GATE-002 | P1 | accepted-risk | 2026-12-13: người dùng chấp nhận rủi ro ("Chấp nhận rủi ro"), không chạy vòng 4. Số đo F16: node `DRY_RUN` 210 s (ngưỡng 1800 s), `PLAN` 114.7 s, hậu kiểm APPLY trên v3/v4 27.7 s, phần đọc MERGE 8.5 s, 0 task lỗi trên 72 stage, không OOM, `FetchFailed`, throttling (`r04`, `r05`, `r15`). Rủi ro còn lại: spill, shuffle, peak memory chưa đo (REST Spark UI không gọi được). Giảm thiểu: cell in `v_apply` trước hậu kiểm; hậu kiểm lỗi thì `ROLLBACK` theo runbook; bước 4 ghi `elapsed_s` và Spark UI vào `r06`. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-13: trả lời câu hỏi "xác nhận đã trả tham số `srvinfoparam` và `actkeeppy` về mặc định, và duyệt đóng runtime gate cho cả hai task": "Duyệt đóng".
- 2026-12-13: R4 `takeover_false_n` = 0, việc node nhận dòng `LEGACY_INIT` đang `false` mà vẫn giữ `false` chỉ được chứng minh bằng code và test: "Chấp nhận".
- 2026-12-13: duyệt bước 4 (ghi `is_active = false` cho 1374 dòng node của `gld_srv_poi_info`): "Duyệt APPLY".
- 2026-12-13: GATE-002 sau vòng 3 `EVIDENCE_REQUIRED` và probe p01: "Chấp nhận rủi ro". Không chạy vòng review 4.
- 2026-12-12: "Mở task mới" (qua phiên D-13).
- 2026-12-12: lane Main: "Duyệt Claude Code làm Main".
- 2026-12-12: bật lại cờ: "Giữ false, ghi giới hạn".
- 2026-12-13: duyệt trực tiếp review vòng 3 cho task này: "Duyệt vòng 3".

## Lịch sử quyết định

- 2026-12-13: Người dùng duyệt đóng. Đặt `gates.runtime: pass`, chuyển `ready_to_merge`.
- 2026-12-13: R5, R1, R6, log/khoá/watermark/lịch sử đều đạt (`r11`, `r12`, `r13`): chạy lại 0/0/0, bỏ qua MERGE, head 6; `node_old_inactive_still_true_n` 1374 -> 0; mọi lần chạy node dưới 4 phút. Runtime đủ bằng chứng. Theo `WORKFLOW.md` §6 mục 10, chỉ người dùng đánh dấu task sẵn sàng merge: giữ `waiting_runtime`, `gates.runtime: pending` cho tới khi người dùng xác nhận đã trả tham số và duyệt đóng.
- 2026-12-13: Bước 7 và R4 đạt (`r09`, `r10`): RUN `4548ffce-…` ghi version 6, 0/1374/0, `is_active_false_kept` 1374; giữa v5 và v6 không mất, không thêm cờ `false` (3983 = 2609 legacy + 1374 node). `takeover_false_n` = 0: chờ người dùng quyết định theo runbook.
- 2026-12-13: K-NODE bước 6 đạt (`r08`): `is_active_false_kept` 1374, mọi metric khác bằng bước 2, pin = P0. Thêm probe chỉ đọc `p02_step7_check.py` gộp truy vấn khoá, K-HIST, K-NODE và R4 cho bước 7.
- 2026-12-13: Bước 6 node `DRY_RUN` ép có pin `0df04bfc-…`: update 1374, 0 thêm, 0 xoá mềm, 94 s. Hướng dẫn trước của Main ("1374 thì dừng") sai: `architecture.md` §4.3 đã nêu APPLY giữ `row_hash` cũ (tính với `true`), nên lần chạy ép đầu tiên ghi lại đúng các dòng đó một lần. Chờ K-NODE xác nhận `is_active_false_kept` = 1374 trước bước 7.
- 2026-12-13: Bước 5 đạt (`r07_actkeep_apply_rerun.json`): `APPLY` lần hai không còn ứng viên, không commit, head vẫn 5 (R2).
- 2026-12-13: Bước 4 `APPLY` đạt (`r06_actkeep_apply.json`): `v_apply` = 5, hạ 1374 dòng node về `false`, chỉ đổi `is_active` và `updated_at`, không thêm hay xoá dòng, không còn ứng viên; 64.7 s (ngưỡng 5400 s). Spark UI không được báo. GATE-002 (đã `accepted-risk`): thời gian APPLY thật xa ngưỡng.
- 2026-12-13: Người dùng chấp nhận rủi ro GATE-002. Bỏ GATE-002 khỏi `open_findings`; `evidence`, `specialist_review`, `risk_gate` = `pass` theo quyết định chấp nhận rủi ro (cùng cách task `20261009-redesign-3p-silver-raw-payload`); chuyển `waiting_runtime`. Bước 4 `APPLY` vẫn chờ người dùng duyệt riêng.
- 2026-12-13: Người dùng chạy p01 (`r15_gate002_probe.json`): `actkeep_src` 3983 khoá; MERGE sẽ khớp 3983 và cập nhật 1374 (bằng `candidate_n`); hậu kiểm trên v3/v4 tổng 27.7 s; 0 task lỗi. Ước tính APPLY (PLAN 114.7 s + MERGE + hậu kiểm) vài phút, xa ngưỡng 5400 s. Số 2608 dòng đổi giữa v3 và v4 là MERGE `LEGACY_INIT` của RUN 7.2, không phải số của APPLY. Thiếu: spill, shuffle, peak memory.
- 2026-12-13: Review vòng 3 (`reviews/round-3.md`, `gpt-5.6-sol` medium): `EVIDENCE_REQUIRED`. GATE-001 xác nhận đã sửa. GATE-002 còn mở: cần đo đúng dạng truy vấn hậu kiểm APPLY trên F16, chạy sau `PLAN` trong cùng phiên, dùng hai version `HEAD-1`/`HEAD`. Main viết probe chỉ đọc `p01_apply_postcheck_shape.py` (thêm phần đọc của MERGE). Vòng review đã dùng hết (3/3): đóng GATE-002 cần người dùng duyệt thêm vòng (`second_extra_round_approved_on`) hoặc chấp nhận rủi ro dựa trên số đo. Lần chạy `run-gate --round 3` đầu tiên bị argparse từ chối (chỉ nhận 1, 2), không gọi Codex; chạy lại không truyền `--round`.
- 2026-12-12: Review vòng 1 `FIX_REQUIRED` (GATE-001, GATE-002), đã sửa. Vòng 2 `FIX_REQUIRED`: GATE-001 còn sót ca `poi_id` NULL (đã sửa, 585 test và `vv.py verify` PASS; `rounds.verification` giữ 2 vì cap cứng); GATE-002 chỉ đóng được bằng số đo trên F16; 1 mục P2 không được `round-2.md` nêu chi tiết. Hết cap review (2): chuyển `user_decision`.
- 2026-12-12: Main đề xuất: người dùng duyệt thêm vòng 3, chạy sau khi có kết quả bước 2 (node `DRY_RUN`) và bước 3 (`PLAN`) của runbook. Hai bước này chỉ đọc bảng đích nên không cần review PASS trước; `APPLY` và node `RUN` vẫn chờ vòng 3 PASS.
- 2026-12-12: Phiên legacy chuyển lời người dùng: "Đồng ý duyệt Review vòng 3 ở D-13." Chưa tính là duyệt: lời chuyển tiếp, và câu nguyên văn ghi "ở D-13" chứ không nêu task này. Chờ người dùng xác nhận trực tiếp; `extra_round_approved_on` chưa đặt.
- 2026-12-13: Runbook bước 1-3 đạt, bằng chứng cho vòng 3 (GATE-002): deploy tay từ `01e0118`; node `DRY_RUN` ép `ae47af35-…` `SUCCESS`, 0/0/0 trên 22360 dòng, `duration_ms` 210102 (ngưỡng 1800000), `is_active_false_kept` = 0 (đúng trước APPLY), `warns` rỗng, 7 pin (`r04_node_dryrun_deploy.json`); `PLAN` `ok`, `issues` rỗng, `map_fanout_n` 0, `old_inactive_n` 3983, `candidate_n` 1374 (live 1374, xoá mềm 0, NULL 0), `head_version` 4, `elapsed_s` 114.7 (`r05_actkeep_plan.json`). Spark UI hai phiên: người dùng báo không OOM, `FetchFailed`, throttling; không báo spill. Main duyệt số ứng viên 1374. Thời gian `APPLY` (ngưỡng 5400 s) chỉ đo được ở bước 4, sau vòng 3.
- 2026-12-13: Người dùng duyệt trực tiếp vòng 3; đã đặt `extra_round_approved_on`. Vòng 3 chạy sau khi có kết quả runbook bước 2 (node `DRY_RUN`) và bước 3 (`PLAN`), vì GATE-002 chỉ đóng được bằng số đo trên F16. Chưa chạy.
- 2026-12-13: Task legacy báo xong RUN 7.2 (`lgp-70f89277224f44ccb4173a29d154e823`) và 7.3. Main đối chiếu JSON gốc: pins 7.2 = 7.3 = p11, `old_inactive_n` 3983, `legacy_inactive_n` 2609, `node_old_inactive_still_true_n` 1374, `r1_mismatch_n` 0, `source_poi_not_live_n` 0. Đã điền pin và 3983 vào runbook. Chưa commit, chưa deploy.
