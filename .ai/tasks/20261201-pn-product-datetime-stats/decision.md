# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-1 | Model của Main (EX-MAIN) | Main của task này là `claude-sonnet-5-5`, effort `medium`, runtime `cursor`. Người dùng duyệt vì hết token Grok 4.7. `models.main.expected` giữ `grok-4.7`, `models.main.actual` = `claude-sonnet-5-5`. Architect, author, review giữ nguyên lane mặc định. Người dùng xác nhận giá trị effort `5` của phiên tương đương `medium`. | `task-state.yaml` → `exceptions[EX-MAIN]` | 2026-12-01 |
| D-2 | Nguồn handoff và D-4 cũ | Nguồn: `.ai/tasks/20261201-product-sale-datetime-parse/handoffs/cancel.md`. Mốc 9999 (D-4 của task cũ) không phải quyết định của task này cho đến khi người dùng chốt lại. | `request.md` §Constraints | 2026-12-01 |
| D-4 | Evidence cho kiến trúc | Evidence đủ để vào kiến trúc: sidecar `_stats` giữ năm 5 chữ số (e1, e2, e4); `INSERT OVERWRITE` không xoá, `CREATE OR REPLACE TABLE AS SELECT` và `DROP`+`CREATE` xoá (thí nghiệm scratch e5). DEV: registry và lib cùng `EPOCH_AUTO_TS`, git là `EPOCH_S_TS`, lock trống (e3). | `evidence/plan.md` §Results observed | 2026-12-01 |
| D-5 | U1–U3 | U1 khôi phục products từ v7; U2 duyệt CRTAS chín bảng; U3 git sang `EPOCH_AUTO_TS`. Không dùng mốc 9999. | `architecture.md` §7, câu trả lời người dùng | 2026-12-01 |
| D-6 | Nghiệm thu runtime | Người dùng nghiệm thu runtime gate 2026-12-01 dựa trên: `e6_after_repair` và `e6_after_extract` đều `E6_PASS`; run 30M `4321a522-b254-48d9-bb36-e7091045f63b` SUCCESS, node `slv_pn_product_sale` SUCCESS; `s3` cho 41/41 sản phẩm. Hai lịch vẫn tắt, người dùng tự bật lại; sau đó chạy e4 ở ba run theo lịch đầu tiên. | `evidence/results/` | 2026-12-01 |
| D-3 | Phân loại | complexity `high`, risk `high`, cần evidence, architecture, runtime. Không fast lane. `data_model_change` không đặt. Reviewer: state-correctness, spark-runtime, sql-data, cộng risk-gate. | `request.md` §Classification rationale | 2026-12-01 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Chưa đo: đọc `slv_pn_products` (v8, mốc 9999) dưới `EXCEPTION`; cơ chế gộp sidecar `_stats` (posts giữ 58774 sau overwrite, products v8 thì không); ảnh hưởng của `CREATE OR REPLACE` lên chín bảng thật; nguồn đọc sạch để dựng lại bảng. Architect xử lý hoặc trả `EVIDENCE_REQUIRED`.

## Sai lệch so với kiến trúc

- Cổng nguồn thêm một điều kiện fail-closed: bảng có comment cột hoặc comment bảng thì `BLOCKED` (CRTAS làm mất comment, vi phạm I9 sau khi đã ghi). Phù hợp ý định kiến trúc, không đổi thiết kế.
- Phiên bản repair notebook so sánh cả map property của `SHOW TBLPROPERTIES` (mọi khoá) trước và sau, không chỉ khoá `delta.*`. Chặt hơn kiến trúc, cùng hướng với I9.
- Probe `e6` và `e7` viết dạng `.py` (e7 cần `%run NB_LIB_EXTRACT_RAWDATA` ở cell riêng, ghi trong đầu file).

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Repair kiểm tra mọi khoá `wm_flow__%` trước khi nhận khoá, sau khi nhận và trước mỗi bảng ghi; khoá khác NULL thì dừng. | |
| GATE-002 | P1 | fixed | `DONE` cần chuỗi commit trên version mong đợi toàn tag của bảng, khoá duy nhất, `exceptAll` hai chiều với khung mong đợi từ version ghim, sidecar sạch, canary đọc được. | |
| GATE-003 | P1 | fixed | `acquire_lock` nằm trong `try`; `finally` nhả theo `exec_id` của chính phiên. | |
| GATE-004 | P1 | fixed | Vòng 1: `collect()` cả bảng. Vòng 2 reviewer còn P1: `toLocalIterator()` vẫn stream về driver. Đã sửa sau vòng 2: canary dùng `.rdd.mapPartitions(...).sum()`, giải mã trên executor, driver chỉ nhận một số. Người dùng duyệt vòng review thứ ba (2026-12-01); vòng 3 PASS xác nhận đã sửa, không còn P0/P1. | |
| GATE-005 | P1 | fixed | Bỏ `coalesce(1)`; giữ song song của nguồn. | |
| GATE-006 | P1 | fixed | Registry gate so khớp chính xác tập chín bảng x hai cột, mỗi khoá một dòng. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-01 U1: products khôi phục instant thật từ v7, không giữ mốc 9999 (mốc 9999 cũ không còn hiệu lực).
- 2026-12-01 U2: duyệt một lần `CREATE OR REPLACE TABLE AS SELECT` trên cả chín bảng, gồm bảy bảng chưa ghi.
- 2026-12-01 U3: duyệt git chuyển sang `EPOCH_AUTO_TS` (lib và seed registry 18 dòng).

- 2026-12-01: duyệt exception `EX-MAIN` (Main dùng Claude Sonnet 5.5, effort medium) vì hết token Grok 4.7.
- 2026-12-01: xác nhận effort `5` của phiên tương đương `medium`.

## Lịch sử quyết định

- 2026-12-01: tạo task, ghi exception EX-MAIN, phân loại triage.
