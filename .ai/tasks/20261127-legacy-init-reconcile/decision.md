# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-CUR-MAP | Phủ map | Mọi dòng `poi_master` hiện tại đều có trên map. `poi_id`, `lang`, `source_name`, `ingestion` khớp. Map có thêm 25345 `legacy_poi_id` không còn trong `poi_master` hiện tại. | evidence/results/init_old_vs_new.txt O1 | 2026-11-27 |
| D-REVIEW-NOW | Review hiện tại | Mọi `review_id` của `poi_review` hiện tại có trong review mới đang sống. Cột copy trên phần giao với `LEGACY_INIT` khớp. 254412 review `LEGACY_INIT` không còn trong `poi_review` hiện tại. | evidence/results/init_old_vs_new.txt O4 | 2026-11-27 |
| D-CROSS-KEY | Khóa nội bộ | Năm bảng `gld_srv` không trùng khóa sống. Mọi dòng `LEGACY_INIT` có `poi_id` trên map `OK`. Mọi multi_lang `LEGACY_INIT` có info sống. | evidence/results/init_cross_table.txt C1 | 2026-11-27 |
| D-NAME-SPLIT | Tên info | 8272 lệch `poi_name` trên info đều là không còn dòng `vi` trên `poi_master` hiện tại. Lệch giá trị khi dòng `vi` còn là 0. | evidence/results/init_drift_split.txt S3 | 2026-11-27 |
| D-ML-SPLIT | Multi_lang | 24644 / 24647 lệch tên là mất `poi_master` hiện tại. 3 dòng còn lại là một POI `1749e554-a5e7-4f63-9a53-03f1f8d8434f` ở lang en, ko, vi: mỗi lang còn một tên nguồn và tên đó khác tên init. 24647 lệch description đều là mất `poi_enrichment_display`. | evidence/results/init_residual_keys.txt R2 | 2026-11-30 |
| D-MAP-DUP | Map trùng lang | Hai `legacy_poi_id` `173ce6f5-67cc-ee6e-d827-695b05fa60ae` và `5c574275-faa0-47c4-48cd-4e415e098158` cùng `source_id` `32895ee7-d6e9-4a95-b40a-f7f3d1385065`, cùng `partner_portal`, cùng lang vi, cùng `poi_id` mới `f1468622-7ee3-74c1-7410-f87219148e5c`. Cả hai còn trong `poi_master`. | evidence/results/init_residual_keys.txt R1 | 2026-11-30 |
| D-ORPHAN | Thiếu info | 30 `poi_id` media không có info. 10 là `CMP_CONFLICT`: lang lệch cột chung nên init không ghi info; cả 10 có review, 7 có amenity. 20 là `NO_CURRENT_MASTER`: map còn, `poi_master` hiện tại không còn dòng; 7 có amenity, không có review. | evidence/results/init_residual_keys.txt R3 R4 | 2026-11-30 |
| D-READ-ON | Đọc tiếp | Lấy khóa của 3 tên multi_lang lệch, hai `legacy_poi_id` của cặp map `vi` trùng, và mã lý do các `poi_id` không có info. Không sửa notebook. | Người dùng, 2026-11-27 | 2026-11-27 |
| D-CLOSE | Đóng task | Người dùng yêu cầu chuyển `ready_to_merge`, commit và push `main`. Không sửa notebook. `local_verification` là `not_required` vì task chỉ thêm báo cáo đối chiếu. | Người dùng, 2026-11-30 | 2026-11-30 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Workspace đích của init là `sgr_visitvn_dev`, theo D-03 của task `20261119-legacy-gold-poi-init`.
- So với version hiện tại của bảng. Không time-travel theo pin của lần RUN.
- Khớp giá trị chỉ trên dòng sống `load_origin = LEGACY_INIT`. Dòng pipeline chỉ tính vào độ phủ khóa `review_id`.
- `operating_hours`, `holiday_exceptions`, amenity theo từ điển, và payload media không nằm trong probe.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-11-27: Đọc tiếp.
- 2026-11-30: Chuyển `ready_to_merge`, commit và push `main`.

## Lịch sử quyết định

- 2026-11-27: O1 cộng đúng 175797 − 150452 = 25345. C2 rỗng vì các `fail_` mà câu mẫu có đều bằng 0. Số 25345 trùng `drift_n` của lần init 2026-11-26, map không ghi đè dòng cũ.
- 2026-11-27: S2 cộng 24644 + 3 = 24647. S3 cộng 8272 + 0 = 8272. S4 mẫu đủ 14 amenity và 30 media, review chỉ 6 / 10 vì giới hạn 50 dòng.
- 2026-11-27: Người dùng chọn đọc tiếp. Cổng evidence về pending cho probe khóa còn lại.
- 2026-11-30: R3 cộng 10 + 20 = 30. R4: 10 `CMP_CONFLICT` đều có media và review; 7 trong số đó có amenity. 20 `NO_CURRENT_MASTER` đều có media, 7 có amenity, không có review. Probe không tách cột nào trong bộ cột chung bị lệch.
- 2026-11-30: Info chỉ ghi khi cùng `poi_id` mới có đúng một bộ cột chung. `CMP_CONFLICT` là bộ đó đang lệch giữa các lang, nên không có dòng info. `NO_CURRENT_MASTER` là `poi_master` hiện tại không còn dòng để dựng info; media init và map vẫn còn.
- 2026-11-30: Người dùng yêu cầu đóng task, commit và push `main`.
