# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-LANG-SRC | Nguồn lang của legacy id | `apps.srv_poi_legacy_id_map.lang` là ngôn ngữ của `legacy_poi_id` (poi_id model cũ), không phải của `poi_id` mới. Cột đã có trong gold `MAP_COLS` (NB_CREATE_DDL cell legacyidpy) và trong DDL serving người dùng đưa. | DDL người dùng 2026-12-01; MAP_COLS | 2026-12-01 |
| D-G2 | Cột serving so với ràng buộc "không thêm cột" | Phương án A. Bốn cột `lang`, `legacy_ingestion_source`, `source_id`, `source_name` đã có trong DDL apps người dùng đưa và trong gold `MAP_COLS`. Task chiếu DDL repo cho khớp, không bịa cột. Signal `data_model_change` bật vì repo đổi danh sách cột. Khoá vẫn `legacy_poi_id`. | architecture.md G2; user DDL | 2026-12-01 |
| D-NULL-LANG | Map lang trống | Không kích hoạt. P2 chỉ có `OK` / `vi` 54167, `en` 54108, `ko` 53833, `blank_lang` false, `non_canonical` false. Nhánh phòng thủ `vi` giữ nguyên. | architecture.md G3; evidence/results/01_apps_legacy_lang.txt | 2026-12-01 |
| D-LANG-FORMAT | Chuẩn hoá lang | Không kích hoạt. P3 `only_normalized_match` = 0 cho vi, en, ko. API so khớp đúng chữ, không trim, không lowercase. | architecture.md G3; evidence/results/01_apps_legacy_lang.txt | 2026-12-01 |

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

- 2026-12-01: nguồn lang là `srv_poi_legacy_id_map.lang`, ngôn ngữ của `legacy_poi_id`. DDL serving người dùng đưa đã có cột này.

## Lịch sử quyết định

- 2026-12-01: D-LANG-SRC, lần 1. DDL repo và entity chưa có `lang`. Dừng.
- 2026-12-01: D-LANG-SRC, lần 2. Người dùng đưa DDL apps đủ `lang text NULL` và ba cột `legacy_ingestion_source`, `source_id`, `source_name`. Gold `MAP_COLS` đã có bốn cột đó. Chiếu `gld_srv_serve.pg.sql`, entity, contract test, `AGENTS.md` và một dòng `01_DATA_MODEL.md`.
- 2026-12-01: D-G2 phương án A. Kiến trúc vòng 1 `EVIDENCE_REQUIRED` vì thiếu `model-design.md` và thiếu probe null/format của `lang`.
- 2026-12-01: P1 `lang text` nullable, đúng tám cột. P2 không có lang trống. P3 `only_normalized_match` = 0. D-NULL-LANG và D-LANG-FORMAT không kích hoạt. `exact_lang_row` nhỏ hơn `live_poi` là dòng multi_lang thiếu, fallback `vi` hiện có.
- 2026-12-01: Người dùng yêu cầu chuyển trạng thái task, commit và push `main`. API dev đã ở `data-serving-service` `develop` `696d52c`.
