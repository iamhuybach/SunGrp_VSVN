# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Parent set | `lh_vv_silver.dbo.slv_3p_poi` (all rows; silver L1 has no `deleted_at`). | architecture.md §3 | 2026-12-04 |
| D-02 | Mechanism | A new edge and input role `poi` on both nodes. `left_semi` on `poi_id` before any projection (review) or on the google branch only (media). `poi` is in `required_inputs`. Dropped orphan POIs are counted with `ctx.warn("orphan_poi_dropped", n)`; this is not a block. | architecture.md §3 | 2026-12-04 |
| D-03 | `ctrl_cdc_state` | Delete, in the same runbook step, every `ctrl_cdc_state` row with `src_tbl = 'brz_3rd_crawler_poi_stream'` whose `entity_key` is in the global orphan set (any `trg_tbl`). Also delete state rows keyed by the row key of orphan review and media rows (only relevant for an old `state_key = row` history). Roll back by re-insert from the captured version; `RESTORE` is forbidden because partner shares the table. | architecture.md §3 | 2026-12-04 |
| D-04 | DEV config apply | Runbook SQL `INSERT … WHERE NOT EXISTS` on the natural key, in a window where GLD_30M is paused and its flow lock is free. Code and config switch together in that window. | architecture.md §3 | 2026-12-04 |
| D-05 | Order | Gate first (deploy and RECOMPUTE, so the gate is proven on its own), then a clean-baseline run, then the silver delete, then RECOMPUTE with an expected zero downstream row change. | architecture.md §3 | 2026-12-04 |
| D-06 | Mốc LEGACY lúc chạy | R3 so số `LEGACY_INIT` với mốc R0, không với số 4 của evidence buổi sáng. Info mồ côi `LEGACY_INIT` là 36853 `poi_id`. Cổng cha không xoá các dòng này. Sau RUN, count này và số dòng LEGACY không đổi. | `r0_r3_continue.py` | 2026-12-04 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Vòng 3: rollback `ctrl_cdc_state` đối chiếu cả dòng bằng `EXCEPT ALL` hai chiều trên mọi cột, lọc `src_tbl`, cả hai chiều 0 dòng. Count vẫn phải khớp mốc. Không `RESTORE` bảng ctrl. | |
| SQL-001 | P1 | fixed | Câu mồ côi đổi từ `COUNT(DISTINCT poi_id)` sang `orphan_rows = COUNT(*)` và `null_poi_id`. Cả hai phải bằng 0. `COUNT(DISTINCT)` bỏ qua `poi_id` NULL nên có thể ra 0 giả. | |
| PIPE-001 | P1 | fixed | Vòng 3: tắt lịch bốn pipeline trước khi chờ run. Trước mốc và trước `DELETE`, lịch vẫn tắt, run đã kết thúc, `lock_exec_id` của `wm_flow__` và `wm_transform_brz_3rd_crawler_poi_stream` là NULL. Giữ đến khi kiểm tra sau nạp đạt hoặc rollback xong. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-04: duyệt thêm một vòng review. `review_plan.extra_round_approved_on` = 2026-12-04.
- 2026-12-04: duyệt thêm một vòng review nữa. `review_plan.second_extra_round_approved_on` = 2026-12-04.
- 2026-12-04: đồng ý xoá, gồm 271 dòng `ctrl_cdc_state` của `slv_3p_poi`.
- 2026-12-04: R6 xoá xong 7 bảng con đúng số 271×5, review 5, media 10. `slv_3p_poi` vẫn version 5, 22765 dòng. State chưa xoá vì time travel version 9 không còn.
- 2026-12-04: Người dùng xác nhận R10 và R11 đạt. Bốn lịch đã bật. PostgreSQL không còn review và gallery live của poi rò. `gates.runtime` = pass.

## Lịch sử quyết định

- 2026-12-04: ghi D-01..D-05 từ `architecture.md` §3, đúng câu của Architect.
- 2026-12-04: `test_review_source_name_literal` chấp nhận đúng 2 literal `slv_3p_poi` của cổng cha (nhãn `_require` và `SPEC.inputs`). D-02 không đổi.
- 2026-12-04: GATE-001 fixed ở vòng 1. Mục kiểm tra trước/sau khi xoá 9 bảng bổ sung cho câu thứ tự ở architecture.md §19.1. D-01..D-05 không đổi.
- 2026-12-04: Vòng review 2 mở GATE-001 và thêm SQL-001, PIPE-001. Cả ba đã sửa trong hai tài liệu context. Hết 2 vòng review nên chưa có vòng xác nhận. D-01..D-05 không đổi.
- 2026-12-04: Người dùng duyệt thêm một vòng review.
- 2026-12-04: Vòng 3 đóng SQL-001, mở lại GATE-001 và PIPE-001. Đã sửa `EXCEPT ALL` cả dòng và tắt lịch trước khi xả run. Chưa có vòng xác nhận tiếp.
- 2026-12-04: Người dùng duyệt thêm một vòng review nữa.
- 2026-12-04: R0 trên DEV. `LEGACY_INIT` live: info 37776 dòng / 37776 poi; review 847209 dòng / 52822 poi. Info mồ côi `LEGACY_INIT` > 50 poi, chưa có count đúng. Review không-LEGACY mồ côi vẫn 1 poi `55b1a432-428e-a792-b9c2-f85147b7fa72`, 5 dòng. Media google mồ côi là cùng poi, 10 dòng. Config version 39 đã chèn 2 cạnh. `NB_00` PLAN không chạy vì default lakehouse khác nhau.
- 2026-12-04: R5. Mồ côi con khớp 0/271×5/review 1 poi (5 dòng)/media 1 poi (10 dòng). `ctrl_cdc_state` của `slv_3p_poi` cho các poi đó là 271, không phải 0. Dừng trước R6.
