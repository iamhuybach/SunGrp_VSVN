# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-01 | LEGACY_INIT review_summary | review_summary lấy từ ai_enriched_poi.ref_review_summary. | Người dùng, 2026-11-30 | 2026-11-30 |
| D-02 | Vị trí cột U-5 | Silver: `poi_name` và `review_summary` ngay sau `translated_at`. Gold: `review_summary` ngay sau `local_tips`. | Người dùng, U-5, 2026-11-30 | 2026-11-30 |
| D-03 | LEGACY_INIT nhiều giá trị U-2 | Nhiều `ref_review_summary` nonempty khác nhau trên một khóa thì NULL. Nonempty đi với null hoặc chuỗi rỗng thì giữ nonempty. Chỉ chuỗi rỗng, chỉ null, hoặc cả null và chuỗi rỗng thì NULL. | Người dùng, U-2, 2026-11-30 | 2026-11-30 |
| D-04 | Silver chuỗi rỗng | Writer LANG của `slv_enr_poi_info_multi_lang` giữ chuỗi rỗng `""`. Không đổi `""` thành null. | Người dùng, U-2, 2026-11-30 | 2026-11-30 |
| D-05 | Gold partner review_summary | Silver ghi `review_summary` cho partner như mọi nguồn. Gold P1 lấy `slv_enr_poi_info_multi_lang.review_summary`. P2 ghi null. | Người dùng, U-3 và P2, 2026-11-30 | 2026-11-30 |
| D-06 | Nguồn lạ U-4 | P1 có `source_name` null hoặc khác google và partner: giữ dòng, `poi_name` và `review_summary` là null, đếm cảnh báo, không dừng node. | Người dùng, U-4 phương án B, 2026-11-30 | 2026-11-30 |
| D-07 | Khóa init U-1 | `review_summary` chỉ điền vào khóa do `poi_enrichment_display` nối `gld_poi_legacy_id_map` tạo ra, sau lọc `poi_id` có trong `gld_srv_poi_info`. `ai_enriched_poi` không thêm khóa. | Người dùng, U-1, 2026-11-30 | 2026-11-30 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SQL-001 | P1 | fixed | `_no_tuple` là null trên `_src_version`, `_event_processed_at` hoặc `_event_id`. Guard trước khi ghi giữ nguyên. | |
| SQL-002 | P1 | fixed | `key_n` dùng `countDistinct(struct(poi_id, lang))` để đếm cả `lang` null. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-11-30: review_summary lấy từ ai_enriched_poi.ref_review_summary.
- 2026-11-30, U-2: ba trường hợp nonempty giữ như khuyến nghị. Chỉ chuỗi rỗng, chỉ null, hoặc cả null và chuỗi rỗng đều quy về null trên init. Rule silver giữ nguyên: `""` vẫn là `""`.
- 2026-11-30, U-3: silver vẫn xử lý `review_summary` cho partner. Gold ngừng gán null cho partner.
- 2026-11-30, U-4: đồng ý phương án B.
- 2026-11-30, U-1: đồng ý theo khuyến nghị.
- 2026-11-30, P2: đồng ý theo khuyến nghị. P2 ghi null.

## Lịch sử quyết định

- 2026-11-30 — D-01, bản đầu. Mapping không có `review_summary`. Quy tắc lúc đó: init ghi NULL, không tự chọn cột cũ.
- 2026-11-30 — D-01, người dùng: review_summary lấy từ ai_enriched_poi.ref_review_summary. Repo không có tên cột này trong `AI_TYPES`, select của cell `lgpmain`, hay `mapping_legacy_gold_to_gld_srv.md`.
- 2026-11-30 — Probe version 11726: cột có thật, Spark `string`, 136754 dòng, null 1876, blank sau trim 5965, nonempty 128913. `SUM_CHECK` PASS.
- 2026-11-30 — Architecture vòng 1: `EVIDENCE_REQUIRED`. Ba probe P-1, P-2, P-3 nằm ở `evidence/probes/`.
- 2026-11-30 — D-02, người dùng đồng ý U-5. Silver thêm `poi_name`, `review_summary` sau `translated_at`. Gold thêm `review_summary` sau `local_tips`.
- 2026-11-30 — D-03, người dùng U-2. Nonempty khác nhau thì NULL. Nonempty thắng null và chuỗi rỗng. Chỉ rỗng, chỉ null, hoặc cả hai thì NULL. Rule này cho init. Writer LANG của silver vẫn giữ chuỗi rỗng `""` cho đến khi có quyết định riêng.
- 2026-11-30 — Probe 3 dòng NO_ENTITY: cùng `poi_id` `00000000-0000-0000-0000-000000000001`, lang `vi`, `en`, `ko`. `poi_id` không null. `_src_version` null. Không có destination, không có event LANG. Gold có mỗi khóa một dòng, `load_origin` null.
- 2026-11-30 — D-04. Writer LANG silver giữ `""`.
- 2026-11-30 — D-05. Silver ghi `review_summary` cho partner. Gold P1 partner lấy cột silver, không gán hằng null. P2 chưa chốt.
- 2026-11-30 — D-05, người dùng P2. P2 ghi null trên INSERT và UPDATE. Không giữ `review_summary` gold hiện có. Ba khóa partner `LEGACY_INIT` không có nonempty.
- 2026-11-30 — SQL-001, SQL-002 fixed. Backfill không nhận tuple thiếu bất kỳ cột nào. Đếm khóa gồm `lang` null.
- 2026-11-30 — D-06. U-4 phương án B. Ba dòng POI `00000000-0000-0000-0000-000000000001` giữ hai cột null và không dừng node.
- 2026-11-30 — D-07. U-1. Init chỉ điền `review_summary` vào khóa của `poi_enrichment_display` và map. `ai_enriched_poi` không thêm khóa.
