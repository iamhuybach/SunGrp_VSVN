# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Hai notebook chạy tay | Hai notebook chạy tay, cùng kiểu NB_SETUP_INITIAL_DDL và NB_SETUP_LEGACY_GOLD_POI. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-02 | Notebook INIT | Notebook INIT tạo bảng mới và seed tối thiểu để bảng dùng được. Mặc định chỉ in (p_apply = false). | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-03 | Nguồn và đích map | Notebook Setup map Legacy POI giữ logic map của NB_SETUP_LEGACY_GOLD_POI. Nguồn gold cũ vẫn là sgr_visitvn_prd_batch.lh_vv_gold.dbo. Đích ghi là bảng gld_init_*, không ghi gld_srv_poi_* hay gld_poi_legacy_id_map. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-04 | Sáu bảng ghi | Sáu bảng ghi, schema, grain và khóa giữ nguyên bảng gốc, chỉ đổi tiền tố gld_ thành gld_init_: gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-05 | Silver chỉ đọc | Không tạo slv_init_* cho bảng silver mà map chỉ đọc. ref_dictionary_amenities đọc nguyên lh_vv_silver hiện tại. Chỉ đặt tên slv_init_* khi architecture chứng minh có bảng silver mới được ghi. Không nhân bản silver nguồn. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-06 | Không đụng vận hành | Không thêm cột nghiệp vụ. Không trỏ pipeline định kỳ sang bảng init. Không sửa dữ liệu bảng slv_* và gld_* đang vận hành. | request.md §User outcome, Cách làm đã chốt | 2026-12-02 |
| D-07 | Vị trí DDL sandbox | DDL for `gld_init_*` lives only in `NB_SETUP_GLD_INIT_DDL`. `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL` stay unchanged. This is a deliberate deviation from `02_NAMING_CONVENTION.md` §2.1 rule 1: the tables are a hand-run sandbox, not part of the environment definition. The contract test enforces column parity with the repo DDL. | architecture.md §Decisions taken here | 2026-12-02 |
| D-08 | Tên notebook | Notebook names are `NB_SETUP_GLD_INIT_DDL` (INIT) and `NB_SETUP_GLD_INIT_LEGACY_POI` (map), following the §2 pattern `NB_SETUP_<LUỒNG>`. | architecture.md §Decisions taken here | 2026-12-02 |
| D-09 | Không khoá ctrl | The map notebook takes no `PL_VV_TRANS_SLV_TO_GLD_30M` flow lock and writes no `ctrl_*` row. Concurrency relies on Delta optimistic concurrency plus a single-operator rule in the runbook. | architecture.md §Decisions taken here | 2026-12-02 |
| D-10 | Lệch sandbox đã nhận | Accepted deviations for a hand-run sandbox: (a) gold reads old gold and reads `gld_init_poi_legacy_id_map`, as in the original logic (C-1). (b) `load_origin STRING` (nullable, last column) is on all five `gld_init_srv_*` tables and not on the map. This follows `id:legacyidpy` `OWNER_TABLES` and is a technical column, not a business column (C-2, C-3). (c) `DICT_FQ` stays `{TARGET_WS}.lh_vv_silver.dbo.ref_dictionary_amenities` (C-4). | architecture.md §Decisions taken here | 2026-12-02 |
| D-11 | MERGE sandbox hội tụ | SPARK-001: MERGE sandbox chỉ UPDATE dòng `load_origin = LEGACY_INIT` khi cột nghiệp vụ hoặc `row_hash` đổi (so sánh null-safe). `updated_at` không nằm trong điều kiện đó, nên lần RUN thứ hai với cùng pins không tạo version mới và không đổi `updated_at` của năm bảng serving. `gilpure` giữ nguyên so với `lgppure`. | reviews/round-1.md SPARK-001 | 2026-12-02 |
| D-12 | Sửa data lỗi ngoài notebook | Đây là data lỗi cho tôi lệnh update riêng về dạng đúng, không sửa trong notebook. | Người dùng, 2026-12-03 | 2026-12-03 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có. D-07 chốt DDL sandbox chỉ ở `NB_SETUP_GLD_INIT_DDL`.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SPARK-001 | P1 | fixed | RUN thứ hai `gil-d0898fd9217d451398f62f477ed96219`: sáu slot `inserted=0`, `v_pre=1`, `v_post=1`, `commit=NOT_COMMITTED`. Probe sau đó giống `spark001_after_first_run.json` từng `version`, `n`, `checksum`. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- D-01 đến D-06, nguyên văn trong request ngày 2026-12-02.

## Lịch sử quyết định

- 2026-12-02: Ghi D-01 đến D-06 từ khối "Cách làm đã chốt" trong request. Câu hỏi §2.1 để ở `Giả định còn lại` đến khi architecture trả lời.
- 2026-12-02: Ghi D-07 đến D-10 nguyên văn từ architecture.md `## Decisions taken here`, trước khi sửa notebook. D-07 là lệch có chủ đích so với §2.1 rule 1.
- 2026-12-02: D-11 / SPARK-001. Guard SQL vào `gilmain`. Round 2 không nhận test tĩnh, đòi probe DEV. Dòng finding bỏ `fixed` cho tới khi có hai file JSON.
- 2026-12-03: INIT `p_apply=false` trên `sgr_visitvn_dev` pass (`evidence/results/init_apply_false.json`). `source_drift` chỉ báo `gld_srv_poi_multi_lang.poi_id` và `lang` nullable trên bảng đang chạy, trong khi DDL repo là NOT NULL. Không đổi DDL. CREATE theo repo.
- 2026-12-03: INIT `p_apply=true` pass. `created` đủ sáu bảng (`evidence/results/init_apply_true.json`). `source_drift` giữ nguyên, không đổi DDL.
- 2026-12-03: Map `PLAN` dừng ở `destination.decision=USER_DECISION` (`evidence/results/map_plan.json`). `NOT_JSON=1443`, `conflict_n=0`. `RUN` sẽ raise trước khi ghi. Chưa chọn cách xử lý.
- 2026-12-03: Probe pin 1596 (`evidence/results/destination_not_json.json`). 1443 dòng đều `google`, dạng list Python mở bằng `[`, không phải JSON. 20 preview và 5 mẫu là `['fh2ik0okgqebb0cfcds25e46']`. Chưa đếm số giá trị khác nhau trong 1443 dòng. Chưa sửa cổng.
- 2026-12-03: D-12. Người dùng yêu cầu lệnh UPDATE riêng, không sửa notebook. Lệnh ghi `sgr_visitvn_prd_batch.lh_vv_gold.dbo.poi_master`, chỉ dòng Google dạng `['id']`.
- 2026-12-03: SPARK-001 `fixed`. RUN thứ hai không tăng version. Hai probe trùng `version`, `n`, `checksum`.
- 2026-12-03: Người dùng duyệt thêm một vòng review. `review_plan.extra_round_approved_on` = 2026-12-03.
- 2026-12-03: Review vòng 3 trả `USER_DECISION`. Hai specialist không xác nhận `gpt-5.6-sol` medium. SPARK-001 chưa được review lại. File: `reviews/round-3.md`.
- 2026-12-03: Người dùng duyệt thêm một vòng review nữa. `review_plan.second_extra_round_approved_on` = 2026-12-03.
- 2026-12-03: Review vòng 4 `PASS`. Model `gpt-5.6-sol` medium được xác nhận. SPARK-001 đóng. File: `reviews/round-4.md`.
- 2026-12-03: Người dùng yêu cầu chuyển `ready_to_merge`, commit và push `main`.
