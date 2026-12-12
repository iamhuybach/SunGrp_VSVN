# Kết quả legacy RUN 7.1, 7.2, 7.3 cho D-13 (đầu vào S2)

Từ task `20261211-legacy-gold-init-reconcile`, 2026-12-13. Chỉ có số đếm. Evidence nằm ở `evidence/results/` của task này (gitignored, chỉ có trên máy đã chạy).

## Kết quả

| RUN | `exec_id` | Kết quả | `total_s` |
|---|---|---|---|
| 7.1 `gld_init` | `gil-0ca65eae20b74227b7db0fb8a80c0c46` | PASS số liệu | 362.62 (mục tiêu 360, D-11) |
| 7.2 `gld` | `lgp-70f89277224f44ccb4173a29d154e823` | PASS số liệu, trùng PLAN | 3867.66 (mục tiêu 900, D-13 của task này) |
| 7.3 `gld`, cùng pin | `lgp-7b6f0613154c446097ab0d31e2d39f98` | PASS, sáu bảng `NOT_COMMITTED` | 5373.01 |

Version sau RUN, theo thứ tự map, info, multi_lang, review, media, amenity:

| Scope | Trước | Sau |
|---|---|---|
| `gld_init` | 1/2/3/2/1/2 | 1/3/4/2/2/3 |
| `gld` | 5/3/35/20/22/3 | 6/4/36/21/23/4 |

Khoá `PL_VV_TRANS_SLV_TO_GLD_30M` đã nhả. Trên `gld`: lệch `is_active` và `is_recommended` của dòng legacy = 0, media thiếu và thừa = 0, `legacy_cg_null_n` = 0, trùng khoá = 0. Nhãn loại cũ của mã `other`: 3245 dòng legacy + 2054 dòng node = 5299.

## D-13 cần xử lý

1. **Trước khi bật lịch:** `NB_GLD_SRV_POI_INFO` phải giữ `is_active = false`. Trên `gld` hiện có 2609 dòng `LEGACY_INIT` đang `false`; node bản cũ sẽ bật lại `true` khi ghi đè.
2. **Backfill:** đo lại sau 7.3, vẫn còn 1374 POI do node sở hữu có nguồn cũ inactive mà `is_active = true`. 2609 + 1374 = 3983 = toàn bộ POI inactive ở nguồn. Sau backfill, số này phải về 0 (`info.node_old_inactive_still_true_n`, probe `evidence/probes/p11_post_run_checks.py`).
3. **Cover không có ảnh (mới, cần chốt trước khi bật lịch hoặc sync PostgreSQL):** 21798 POI có hai cover sống, một `LEGACY_INIT` và một của node. API sắp theo `display_order` (NULL cuối) rồi `media_id` (`SrvPoiMediaGalleryRepository.findActiveCoversByPoiIdIn`), nên luôn chọn cover node. Với **20505** POI, cover node đó có `blob_url` NULL trong khi cover legacy có `blob_url`. Tình trạng này có sẵn ở version 22, trước RUN 7.2. Đây là dữ liệu gold; chưa kiểm PostgreSQL hay response thật của API. Node chép `blob_url` từ silver; NULL ở silver 3P đã được ghi nhận là dữ liệu nguồn hợp lệ (task `20261014-3p-raw-payload-field-corrections`).

## Người dùng giao D-13: sửa cover (2026-12-13, D-14 của task này)

Quy tắc đã chốt, sửa ở tầng gold (`gld_srv_poi_media_gallery`):

1. Chỉ chọn cover trong các ảnh có `blob_url`.
2. Mỗi POI chỉ giữ một cover. Node có ảnh thì dùng cover của node; không có thì dùng cover legacy.

Phân nhóm 21798 POI hai cover (`r09b_explain_gld.json`): 20505 cover node không có `blob_url`; 1134 hai ảnh khác nhau; 159 cùng `blob_url`.

Điểm D-13 cần thiết kế hoặc hỏi người dùng:

- Quy tắc phải bền qua các lần chạy node, và cần một lần sửa dữ liệu đã có. Nếu hạ cờ `is_cover` trên dòng `LEGACY_INIT`, một RUN legacy sau này sẽ đặt lại `true`.
- POI không có ảnh nào có `blob_url`: chưa có quy tắc.
- Cover node có `blob_url` về sau: cover cần chuyển từ legacy sang node.
- Ảnh không có `blob_url` trong gallery, và `info.cover_id` có phải khớp cover được chọn không: chưa chốt.

Đo lại bằng phần C của `evidence/probes/p13_explain_gld.py` (đổi sang version mới): `multi_n` và `multi_api_picks_null_blob_n` phải về 0. Hai số này chỉ xét POI nhiều cover; cần đếm thêm POI chỉ có một cover mà `blob_url` NULL trong khi POI có ảnh khác.

## Cần biết

- Sửa tay `is_active` hoặc `is_recommended` trên dòng `LEGACY_INIT` sẽ bị đặt lại ở lần RUN legacy sau, khi nguồn cũ vẫn `false`.
- GATE-011: Serving API không lọc `srv_poi_info.is_active`, nên POI inactive vẫn được trả về.
- GATE-012: `cover_from_non_vi_n` = 3. Các POI này có `info.cover_id` không lấy từ en/ko (D-08). Phần hai cover ở mục 3 trên.
- RUN 7.2 xoá mềm 226 media partner mà nguồn prd đã bỏ, và chuyển 114 review từ 24 POI sang 24 POI khác theo nguồn; mọi POI liên quan đều đang sống.
- `is_recommended` trên dòng node chưa đo.
- Task này không cần chạy thêm legacy RUN. Chưa tìm ra nguyên nhân `multi_lang` chậm.
