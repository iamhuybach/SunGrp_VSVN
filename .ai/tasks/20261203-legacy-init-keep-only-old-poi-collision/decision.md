# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | Conflict init legacy | Chỉ giữ xử lý conflict khi hai hoặc nhiều poi_id cũ, lang = vi, sau công thức poi_id mới ra cùng một giá trị. Quy tắc chọn một dòng trong ca đó giữ nguyên như code hiện tại của từng notebook. Các xử lý conflict khác bỏ hết. | request.md ## Yêu cầu nghiệp vụ | 2026-12-03 |
| D-02 | Grain khi một khoá không chứa nhiều payload | Một khoá đích không chứa được nhiều payload khác nhau thì đó là đổi grain hoặc khoá. | request.md ## Yêu cầu nghiệp vụ | 2026-12-03 |
| D-03 | Phạm vi dòng thua vi_key | Mọi bảng đích của đúng notebook. Lang khác không thuộc nhóm này vẫn được ghi. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-04 | Payload info lệch giữa các lang | Giữ một dòng info. Lấy các cột đó từ đúng dòng vi_key đã chốt. Lang khác vẫn vào multi_lang. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-05 | destination_ids sai shape | Ghi nguyên chuỗi destination_ids. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-06 | Cùng khoá đích còn nhiều payload | Viết probe đếm từng loại trên Fabric DEV. Chưa đổi khoá trước khi có số. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-07 | Dừng enriched và max của media | Bỏ cả hai. Nhiều blob_url cho cùng media_id + poi_id sẽ thành câu hỏi grain riêng. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-08 | Khoá không có payload lệch | detail_vi_winner, rating_vi_winner và multi_lang có multi_payload_n = 0. Giữ nguyên khoá detail, rating và multi_lang. | evidence/results/p_legacy_init_same_key_payload.txt | 2026-12-03 |
| D-09 | Cột lệch trên khoá còn trùng | rating_count lệch trên cả 565 review_id. poi_id, title, review_text, rating, review_date, author_name và source_name không lệch. amenity, amenity_en và amenity_vi lệch cùng nhau trên cả 127 khoá amenity. service_flags không lệch. is_cover lệch trên cả 26278 khoá media. blob_url và source_name không lệch. | evidence/results/p_legacy_init_same_key_payload_diff.txt | 2026-12-03 |
| D-10 | Media một dòng | Giữ một dòng. Nếu vừa là cover vừa là gallery thì is_cover = true. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-11 | Review một dòng | Giữ một dòng mỗi review_id như luồng mới. Tôi sẽ nói thêm cách chọn một rating_count. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-12 | Amenity giữ khoá luồng mới | Giữ khoá luồng mới. Tôi sẽ nói thêm cách chọn một bộ nhãn. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-13 | Chọn một rating cho review | Lấy rating_count lớn hơn. Bằng nhau thì lấy rating_overall lớn hơn. Null xếp sau. | decision.md ## Quyết định của người dùng | 2026-12-03 |
| D-14 | Amenity hai bộ nhãn | Bỏ enum đó, như code hiện tại. Khoá không được ghi. | decision.md ## Quyết định của người dùng | 2026-12-03 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có proposal.md. `model-design.md` giữ grain hiện tại và chưa phản ánh D-03 đến D-07.
- D-04 lấy các cột info trong nhánh `_cmp`, `poi_name`, `district` và `destination_id` đã chuẩn hoá từ dòng `vi_key`. Chưa bịa cột.
- D-06: `multi_payload_n = 0` thì giữ nguyên khoá đó. `multi_payload_n > 0` thì chưa đổi khoá.
- Grain và cột đích không đổi. D-10 đến D-14 chọn một dòng hoặc bỏ enum. `data_model_change` được gỡ vì task không đổi bảng, cột, grain hoặc khoá.
- `mapping_legacy_gold_to_gld_srv.md` được sửa cho khớp notebook, gồm câu `rating_count` và `review_count` nếu đang lệch code. Công thức trong notebook giữ nguyên.
- Cột mà D-09 ghi là không lệch thì gom các giá trị giống hệt. Chưa có quy tắc chọn khi một pin sau này làm các cột đó lệch. Guard khoá trùng của `write_insert_only` vẫn còn.
- A-1: `poi_id` mới không có dòng map `lang = vi` thì không có dòng `vi_key`. Info lấy các dòng lang khác, `poi_name` và `district` NULL. Dòng giống hệt gộp một. Còn lệch thì `info.dup_key_n > 0` và RUN dừng trong `write_insert_only` trước MERGE.
- A-2: Review đã ghi từ `poi_id` cũ thua `vi_key` vẫn nằm ở bảng đích. Notebook báo `review.lost_present_n` và không xóa.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SQL-001 | P0 | rejected-false-positive | `review_id_null_n` = 0 và `amenity_pk_null_n` = 0 tại pin đã ghi. evidence/results/p_legacy_init_pk_nulls.txt | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-03: chốt D-01 và D-02 trong yêu cầu task.
- 2026-12-03, phạm vi dòng thua vi_key: Mọi bảng đích của đúng notebook. Lang khác không thuộc nhóm này vẫn được ghi.
- 2026-12-03, payload info lệch giữa các lang: Giữ một dòng info. Lấy các cột đó từ đúng dòng vi_key đã chốt. Lang khác vẫn vào multi_lang.
- 2026-12-03, destination_ids sai shape: Ghi nguyên chuỗi destination_ids.
- 2026-12-03, cùng khoá đích còn nhiều payload: Viết probe đếm từng loại trên Fabric DEV. Chưa đổi khoá trước khi có số.
- 2026-12-03, dừng enriched và max của media: Bỏ cả hai. Nhiều blob_url cho cùng media_id + poi_id sẽ thành câu hỏi grain riêng.
- 2026-12-03, media: Giữ một dòng. Nếu vừa là cover vừa là gallery thì is_cover = true.
- 2026-12-03, review: Giữ một dòng mỗi review_id như luồng mới. Tôi sẽ nói thêm cách chọn một rating_count.
- 2026-12-03, amenity: Giữ khoá luồng mới. Tôi sẽ nói thêm cách chọn một bộ nhãn.
- 2026-12-03, chọn rating: Lấy rating_count lớn hơn. Bằng nhau thì lấy rating_overall lớn hơn. Null xếp sau.
- 2026-12-03, amenity hai bộ nhãn: Bỏ enum đó, như code hiện tại. Khoá không được ghi.

## Lịch sử quyết định

- 2026-12-03: Main bật `data_model_change` vì các khoá ghi trong `gilmain` / `lgpmain` không chứa nhiều payload sau khi bỏ nhánh conflict. Chi tiết khoá nằm ở request.md `## Keys that cannot hold the extra payloads`. Chưa bịa cột. `vi_key` giữ nguyên.
- 2026-12-03: `run-author --kind model` ghi `model-design.md` bằng claude-opus-5-5 medium. Tác giả không chọn grain. Main chuyển `user_decision` để Bách trả lời các câu đó trước architecture.
- 2026-12-03: Bách chốt D-03 đến D-07. Main viết probe `p_legacy_init_same_key_payload.py` cho D-06 và D-07. Chưa chạy probe. Chưa sửa notebook.
- 2026-12-03: Lần chạy Fabric DEV in ra PINS rồi dừng ở amenity: `detail` đã đổi `poi_id` thành `legacy_poi_id`, cell chọn lại `poi_id`. Main sửa dòng select. Chưa có `multi_payload_n`. PINS lần đó: ai_enriched_poi 2709, poi_detail 799, poi_enrichment_display 837, poi_master 1597, poi_rating 134, poi_review 145.
- 2026-12-03: Lần chạy đủ sáu metric. Áp D-06 thành D-08 cho ba metric bằng 0. Review, amenity, media còn payload lệch. Main thêm dòng `DIFF` vào cùng probe, ghim đúng PINS trên, và chưa đổi khoá.
- 2026-12-03: DIFF khớp số cũ. Main ghi D-09. Cột đã có tách được từng cặp, nhưng khoá mới của review, amenity và media chưa được Bách chốt.
- 2026-12-03: Bách hỏi luồng mới trước khi chốt khoá. Main chưa đổi khoá. Luồng mới: review một dòng mỗi `review_id` và dừng khi rating trùng `poi_id`; amenity khoá (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`); media khoá (`media_id`, `poi_id`), `is_cover` tính sau khi gộp.
- 2026-12-03: Bách chốt D-10, D-11, D-12. D-10 thay nửa media của D-07: một dòng, `is_cover = true` khi có cả hai. Cách chọn `rating_count` và bộ nhãn amenity còn chờ Bách.
- 2026-12-03: Bách chốt D-13 và D-14. Không thêm cột, không đổi khoá. Main gỡ signal `data_model_change` và chạy lại model để ghi thiết kế không đổi grain.
- 2026-12-03: Lần model thứ hai ghi `model-design.new.md`. Main thay `model-design.md` bằng bản đó. D-13 đứng thay cho việc dừng notebook của luồng review mới. D-10 không tính lại một cover cho mỗi `poi_id`.
- 2026-12-03: Review vòng 1 trả `EVIDENCE_REQUIRED` với `SQL-001` P0. Chưa sửa notebook. Probe `p_legacy_init_pk_nulls.py` đếm khoá null trước khi thêm guard.
- 2026-12-03: Probe trả `review_id_null_n` = 0 và `amenity_pk_null_n` = 0. `SQL-001` là `rejected-false-positive`. Không thêm guard.
- 2026-12-03: PLAN sandbox `NB_SETUP_GLD_INIT_LEGACY_POI` đạt R1. Mọi `dup_key_n` = 0. `info.no_vi_n` = 2 nhưng `info.dup_key_n` = 0. Chưa RUN.
- 2026-12-03: RUN đầu sandbox exec `gil-e3f912fa56ee4c10b806ca0df62b75bb`. Commit chỉ `COMMITTED` hoặc `NOT_COMMITTED`. Chưa có RUN lần hai.
- 2026-12-03: RUN lần hai sandbox exec `gil-ba4435c75a1b48fb9c06c10e84e3a7d7`. Mọi `inserted` = 0, mọi commit `NOT_COMMITTED`. R2 đạt. Chưa chạy notebook gốc.
- 2026-12-03: `p_legacy_init_sandbox_check` có `fail` rỗng. Info khớp dòng `vi_key`. Review `LEGACY_INIT` khớp `rating_count` được chọn. Media cover+gallery có `is_cover` true. Khoá amenity bị bỏ không có trong bảng.
- 2026-12-03: PLAN `NB_SETUP_LEGACY_GOLD_POI` exec `lgp-6a739134360a4fdebee6724b450930df` dùng pin hiện tại, không phải pin sandbox. Mọi `dup_key_n` = 0. `map.drift_n` = 25345 chỉ báo cáo, map insert-only. `destination_changed_n` = 8150 giữ `destination_id` đã ghi. Chưa RUN.
- 2026-12-03: RUN đầu exec `lgp-96fe5070fa64464ba73ed9b5dee83d0f`. Sáu bảng `COMMITTED`. Review inserted 0 nhưng version tăng, tức có cập nhật dòng `LEGACY_INIT`. Chưa có RUN lần hai.
- 2026-12-03: RUN lần hai exec `lgp-9fae2678bc184d6f864f8867ff83d9f6`. Mọi `inserted` = 0. Map không commit. Năm bảng còn lại vẫn commit vì notebook gốc cập nhật dòng `LEGACY_INIT` mỗi lần chạy. R2 theo `inserted = 0` và không có `UNKNOWN` đạt.
- 2026-12-03: Bách yêu cầu chuyển `ready_to_merge`, commit và push lên `main`.
