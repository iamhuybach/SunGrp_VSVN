# Checklist B-1 (Copy Job) và B-3 (build API hiện tại)

Môi trường: Fabric DEV (`sgr_visitvn_dev`). Chỉ đọc: không sửa, không bật, không chạy Copy Job. Copy Job vẫn dừng (D-08 cutover, D-29 D-13).
Kết quả: điền vào `evidence/results/b1_copy_job_checklist.md` (chép file này, điền cột "Kết quả"). Không ghi connection string, host, tên đăng nhập, secret.

## 1. Chạy probe

`b1_copy_job_definition.py` trong một notebook tạm trên Fabric DEV, lưu output vào `evidence/results/b1_copy_job.json`. Nếu REST không trả định nghĩa (202 hoặc lỗi quyền), làm mục 3 trên UI.

## 2. Câu hỏi bắt buộc

| # | Câu hỏi | Lấy ở đâu | Kết quả |
|---|---|---|---|
| 1 | Tên item Copy Job (một hay nhiều item) phục vụ `apps.srv_poi_*` | Workspace → lọc type Copy job | |
| 2 | Với mỗi bảng `srv_poi_info`, `srv_poi_multi_lang`, `srv_poi_amenity`, `srv_poi_media_gallery`: nguồn (Lakehouse `lh_vv_gold` table hay SQL endpoint, tên bảng nguồn) và đích (`apps.<bảng>`) | Copy Job → Source / Destination | |
| 3 | **Column mapping**: tự động theo tên (auto mapping) hay có mapping tường minh? Nếu tường minh, chép danh sách cặp `nguồn → đích` của ba bảng (chỉ tên cột). Có cột nào map theo vị trí không? | Copy Job → Mapping của từng bảng | |
| 4 | Cột chỉ có ở gold có đang bị loại không: info `old_address`, `price_level`, `price_min`, `price_max`, `load_origin`; multi_lang `story`, `local_tips`, `review_summary`, `load_origin`; amenity `load_origin`. Nếu auto mapping, Copy Job xử lý cột nguồn không có ở đích thế nào (bỏ qua hay lỗi)? | Mapping; lịch sử chạy gần nhất (có lỗi cột?) | |
| 5 | `ingestion_ts` (chỉ PostgreSQL) được ghi thế nào: Copy Job thêm cột, default DB, hay để NULL? | Mapping / Additional columns | |
| 6 | Copy mode của từng bảng: Full copy hay Incremental copy. Nếu incremental: cột watermark (`updated_at`?) | Copy Job → Copy mode | |
| 7 | Write behavior / update method ở đích: Append, Overwrite, hay Merge/Upsert. Nếu upsert: danh sách key column của từng bảng. Ghi riêng key hiện tại của `srv_poi_amenity` | Destination settings | |
| 8 | Dòng xoá mềm (`deleted_at` khác NULL) có được chép không? Copy Job có lọc nguồn (query/filter) không? | Source settings | |
| 9 | Có thể đổi key `srv_poi_amenity` sang `poi_id, amenity_group, amenity, lang` mà không tạo lại Copy Job không? Mapping amenity có tự nhận cột mới (`amenity`, `category_group`, `category_group_label`, `amenity_group_label`, `amenity_label`) sau khi bảng đích đổi schema không, hay phải refresh/sửa mapping tay? | Mở bảng amenity trong Copy Job, xem nút refresh schema / edit mapping (không lưu) | |
| 10 | Nạp lại đầy đủ amenity vào bảng rỗng: nếu incremental, Copy Job có cách reset watermark/chạy full một lần (tên tuỳ chọn trên UI) không? Nếu không, cách T3 đề xuất (vd tạm đổi sang Full copy cho một chu kỳ) | Copy Job settings; tài liệu nội bộ | |
| 11 | Hai cột nhãn mới của multi_lang (`business_sector_label`, `business_category_label`) sẽ nằm cuối bảng đích sau `ADD COLUMN`. Mapping có cần thêm tay hai cột này không? | Mapping multi_lang | |
| 12 | Lịch Copy Job (chu kỳ) và trạng thái hiện tại (đang dừng) | Schedule | |
| 13 | Run gần nhất thành công: thời điểm, số dòng đọc/ghi mỗi bảng (nếu UI có) | Monitoring hub | |

## 3. Nếu REST không dùng được

Chụp màn hình Mapping và Destination settings của ba bảng (che host/tài khoản), lưu `evidence/results/b1_copy_job_*.png`, hoặc chép tay vào bảng trên.

## 4. B-3 chuẩn bị (thông tin hiện tại, chưa phải build mới)

| # | Câu hỏi | Kết quả |
|---|---|---|
| 14 | API DEV đang chạy bản nào (image tag / commit) và deploy bằng gì (pipeline ADO, k8s manifest `k8s/`, tay) | |
| 15 | Quy ước định danh build/tag cho bản mới (vd `data-serving-service:<commit>`), ai build và ai deploy | |
| 16 | Có thể rollback API về tag cũ trong cửa sổ 10.2–10.6 không, bằng lệnh/pipeline nào | |

## Tiêu chí

- Câu 3 trả lời "map theo tên cột" (auto theo tên, hoặc mapping tường minh theo tên) cho cả ba bảng. Nếu **không**: báo Main ngay; D-13 DỪNG (D-15 của D-13).
- Câu 4, 7, 9, 10 có câu trả lời cụ thể; "không biết" thì ghi rõ và Main sẽ hỏi lại trước khi viết handoff.
