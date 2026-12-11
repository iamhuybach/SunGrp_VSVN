# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. `models.main.actual` = `claude-opus-5-5`. Ghi ở `task-state.yaml` `exceptions`. | Người dùng duyệt, chat 2026-12-11 | 2026-12-11 |
| D-01 | Phạm vi | A + B của handoff `.ai/tasks/20261210-amenity-consumer-cutover/handoff-legacy-init.md`: B trước (đối chiếu p09a–p09e, sửa lỗi `NB_SETUP_LEGACY_GOLD_POI`, test, docs mapping), rồi A (runbook D-13 bước 7.1 RUN, 7.2 PLAN/RUN, 7.3 và phần legacy bước 8). Nhận chuyển giao theo D-24 của task `20261211-d13-label-code-contract`. Không sửa `services/data-serving-service`, không sửa file của task D-13 và task cutover. | `request.md` Scope; D-13 `decision.md` D-24 | 2026-12-11 |
| D-02 | Phân loại | complexity `high`, risk `high`; signal `idempotency`, `cross_state_impact`, `data_evidence_required`, `runtime_proof_required`. Cần evidence (p09) và runtime. Architecture chưa cần ở triage; phân loại lại sau evidence (cần nếu bản sửa đổi khoá, grain, xoá mềm, khoá ctrl, ưu tiên nguồn D-12, hoặc có nhiều phương án đáng kể). Reviewer: state-correctness, spark-runtime, sql-data, cộng `risk-gate`. | `request.md` Classification rationale; `WORKFLOW.md` §5, §7 | 2026-12-11 |
| D-03 | Probe | Chép p09a–p09e từ `evidence/probes/` của task cutover sang `evidence/probes/` của task này (nguyên văn), để sửa lỗi runtime của probe (nếu có) mà không chạm file task cutover. Pin = PLAN 7.1 (dev `poi_master` 1598, `poi_enrichment_display` 837, `poi_detail` 799, `poi_review` 145, `poi_rating` 134, `ai_enriched_poi` 2709; từ điển 1). | `evidence/plan.md` | 2026-12-11 |
| D-04 | `is_active` của POI cũ đang inactive | Người dùng chốt: (1) POI mới = `false` khi **bất kỳ** dòng ngôn ngữ cũ (vi/en/ko) nào có `is_active = false` (cách đếm `old_inactive_n`, 3768 ở PLAN 7.1). (2) Giữ `false` ở **cả** notebook legacy (`gld_init_srv_poi_info`, dòng `LEGACY_INIT` của `gld_srv_poi_info`) **lẫn** node `NB_GLD_SRV_POI_INFO` khi node ghi đè cùng `poi_id`; trạng thái inactive phải bền, không mất khi node đặt `load_origin` NULL. (3) Chỉ bật lại `true` khi nguồn mới báo active. Hiện tại: legacy và node ghi hằng `true` (node D-1, `mapping_gld_srv_poi_info.md`); nguồn mới chưa có cột cờ active (node không đọc `status`), nên tín hiệu "nguồn báo active" chưa định nghĩa: cần người dùng chọn tín hiệu và probe. Hệ quả: đổi chủ trạng thái `is_active` giữa hai writer, nên cần Architect; `NB_GLD_SRV_POI_INFO` thuộc scope task D-13, cần người dùng duyệt chuyển/phối hợp trong phiên D-13. | Người dùng, chat 2026-12-11 | 2026-12-11 |
| D-05 | Hiệu năng `NB_SETUP_LEGACY_GOLD_POI` | Yêu cầu người dùng: chạy xong trong 10 giây, không đổi logic; người dùng yêu cầu Main đề xuất cách tối ưu. Main: 10 giây không khả thi trên F16 (khởi động session, đọc tới 12 bản pin trên 2 workspace, tới 7 commit Delta MERGE). Đề xuất: đo thời gian từng stage trước; rồi (a) persist DataFrame nguồn của mỗi stage một lần, (b) gom các `count()` của summary thành một aggregate mỗi stage (83 `count()` hiện chạy lại toàn bộ lineage, gồm UDF Python), (c) giảm `spark.sql.shuffle.partitions` cho dữ liệu cỡ trăm nghìn dòng, (d) thay UDF Python bằng hàm native hoặc pandas UDF khi giữ được đúng kết quả. Tiêu chí: summary PLAN/RUN giống hệt với cùng pin. Mục tiêu số chốt sau khi đo. Người dùng duyệt kế hoạch ("Duyệt kế hoạch"). Bước 1 làm bằng probe `p10_legacy_stage_timing.py` (bản copy tạm, chỉ PLAN), không sửa notebook trước Architect; bước 2-4 vào `architecture.md` cùng D-04. | Người dùng, chat 2026-12-11 | 2026-12-11 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-11: duyệt EX-MAIN cho task này ("Main chạy claude-opus-5-5, effort medium, trong Claude Code, cùng quyền với Main ở AGENTS.md §2").

## Lịch sử quyết định

- 2026-12-11: Tạo task từ handoff của task cutover. Phân loại D-02. Chép p09a–p09e (D-03), giao người dùng chạy trên Fabric DEV; chờ kết quả JSON. RUN 7.1 vẫn tạm dừng tới khi đối chiếu xong.
- 2026-12-11: Người dùng nêu hai vấn đề: `is_active` cũ false thành true (D-04) và job legacy chạy quá lâu, mục tiêu 10 giây (D-05). Main đọc code: legacy và node đều ghi hằng `true`; node ghi đè dòng `LEGACY_INIT` khi trùng `poi_id`; `lgpmain` có 83 `count()`. Chờ người dùng trả lời quy tắc D-04 và cách đặt mục tiêu D-05.
- 2026-12-11: Người dùng trả lời D-04: "Bất kỳ dòng nào false", "Cả legacy lẫn node", "Nguồn mới báo active". D-05: "Hãy thách thức tôi với cách tối ưu của bạn". Main đặt `architecture_required = true` (đổi chủ trạng thái `is_active` giữa legacy và node).
- 2026-12-11: Người dùng "Duyệt kế hoạch" D-05. Main viết p10 (đo thời gian theo stage/action qua bản copy tạm `NB_TMP_P10_TIMING`, PLAN `gld_init` và `gld`); thử trên PySpark giả lập (đo, in báo cáo khi exit, khôi phục hàm gốc). Chưa chạy trên Fabric.
