# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-D13 | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác mặc định (Author/Architect qua `run-author`/`run-gate`, review Codex `gpt-5.6-sol`). `models.main.actual` = `claude-opus-5-5`. Người dùng: "Duyệt exception claude code model Opus 5.5 effort medium" (qua phiên cutover), xác nhận lại trong phiên này: "Yes, approve". | `task-state.yaml` `exceptions` | 2026-12-11 |
| D-01 | Phạm vi | Thực hiện D-13 của task `20261210-amenity-consumer-cutover`: đổi hợp đồng cột mã/nhãn ở `gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_amenity`, bản `gld_init_*` và `apps.srv_poi_*`; sửa notebook để chạy lại ra đúng schema mới. Nhận bước 12, 13 của runbook task cutover (D-14); S6 `amdictdroppy` hỏi người dùng. Không sửa `services/data-serving-service` (T3). | `request.md` Scope | 2026-12-11 |
| D-02 | Phân loại | complexity `high`, risk `high`, cần architecture và runtime; evidence chưa cần (Architect có thể yêu cầu). Signal `data_model_change` nên cần `model-design.md` trước Architect. Reviewer dự kiến: state-correctness, spark-runtime, sql-data, api-contract, jpa-performance, risk-gate. | `request.md` Classification rationale | 2026-12-11 |
| D-03 | MD câu 4: nguồn `category_group` của amenity | Phương án S: `NB_SLV_POI_AMENITY` mang thêm `category_group_code`, `category_group` (nhãn theo `lang`) từ dòng từ điển đã khớp (`is_category = false`) vào `slv_poi_amenity`; gold `gld_srv_poi_amenity` đổi tên 1-1. Đây là thay đổi silver (ngoại lệ của `request.md` Out of scope), thêm `NB_SLV_POI_AMENITY` vào scope. Quy tắc xung đột theo khoá và nullability: Architect quyết. | `model-design.md` câu 4; người dùng 2026-12-11 "Add to silver (Recommended)" | 2026-12-11 |
| D-04 | MD câu 5: `business_sector` của amenity | Giữ là mã, không thêm nhãn. Nhãn theo `lang` nằm ở `gld_srv_poi_multi_lang.business_sector_label`. | `model-design.md` câu 5; người dùng "Keep code only (Recommended)" | 2026-12-11 |
| D-05 | MD câu 11: thiếu nhãn | `business_sector_label` / `business_category_label`: không có nhãn cho `lang` của dòng thì lấy nhãn `en` của cùng mã; mã `other` (ngành fallback, không có trong từ điển) ghi đúng chữ `'other'` (giống entity hiện tại). Mã NULL thì nhãn NULL. | `model-design.md` câu 11; người dùng "Ghi chữ 'other'" | 2026-12-11 |
| D-06 | MD câu 3: nhãn cũ của POI legacy ngành `other` (D-11 task cutover) | Dòng multi_lang của POI legacy mà từ điển không có nhãn (gồm mã `other`): `business_category_label` = nhãn `business_category` cũ theo `lang` từ `poi_master` nguồn; ưu tiên hơn quy tắc D-05. Không có nhãn cũ cho `lang` đó thì theo D-05. | `model-design.md` câu 3; người dùng "Đưa nhãn cũ vào multi_lang (Khuyến nghị)" | 2026-12-11 |
| D-07 | MD câu 7: `business_sector` của entity | Đã là mã: `b1entitybuild` của `NB_SLV_POI_ENTITY_NON_ENRICH` ghi `business_sector` = `business_sector_code` của từ điển (hoặc `other`), nhãn chỉ dùng cho `business_category`. Câu trong `handoffs/author-input.md` ("entity carries only label") sai. Node info không cần tra mã ngành. | `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` `b1entitybuild` | 2026-12-11 |
| D-08 | A-1: nơi tính nhãn multi_lang | `NB_GLD_SRV_POI_MULTI_LANG` đọc `slv_ref_dictionary_amenities` qua cạnh mới GLD_30M (dictionary → `gld_srv_poi_multi_lang`). Quy tắc nhãn là một khối `BEGIN_LABEL_RULE`/`END_LABEL_RULE`, chép y hệt vào `lgppure` của `NB_SETUP_LEGACY_GOLD_POI`; test kiểm hai bản giống nhau. | `architecture.md` §3 A-1, §9 | 2026-12-11 |
| D-09 | A-2: quan hệ và thứ tự ưu tiên nhãn | Ngành: khoá (`business_sector_code`, `lang`), nhãn `min(business_sector)` trên dòng live cả hai `is_category` (D-97). Loại: khoá (`business_sector_code`, `enum_code`, `lang`), dòng live `is_category = true`, `min(enum_label)`. Gộp trước join. `business_sector_label`: sec[ngành, lang] → sec[ngành, en] → `'other'` nếu ngành = `other` → NULL. `business_category_label`: cat[ngành, mã, lang] → sec[mã, lang] → nhãn cũ legacy theo lang (D-06, chỉ dòng legacy) → cat[ngành, mã, en] → sec[mã, en] → `'other'` nếu mã = `other` → NULL. Mã NULL thì nhãn NULL. | `architecture.md` §3 A-2 | 2026-12-11 |
| D-10 | A-3: `business_sector` legacy | `lower(trim(poi_master.business_sector))` của dòng được chọn, rỗng thì NULL; PLAN báo `sector_normalized_n`. | `architecture.md` §3 A-3 | 2026-12-11 |
| D-11 | A-4: vị trí cột | Amenity: mã và khoá trước, nhãn sau (`architecture.md` §8). Multi_lang: hai nhãn sau `review_summary`, trước `row_hash` (gold, init); `apps`: sau `experience` trong `CREATE`, cuối bảng ở DB đã migrate. `slv_poi_amenity`: hai cột sau `enum_label`. Info bỏ `business_category_code`. | `architecture.md` §3 A-4, §8 | 2026-12-11 |
| D-12 | A-5: xung đột `category_group` | `category_group_code`, `category_group` vào `VALUE_COLS` theo khoá: silver dừng (`value_cols_conflict`), legacy bỏ khoá và đếm `label_drop_n`. Hai cột nullable; silver `null_value_cols` thêm hai cột. `d13py` kiểm trước xung đột từ điển (P01 = 0). | `architecture.md` §3 A-5 | 2026-12-11 |
| D-13 | A-6: `apps.srv_poi_multi_lang` | Chỉ thêm hai nhãn; `story`, `local_tips`, `review_summary` vẫn chỉ ở gold. | `architecture.md` §3 A-6 | 2026-12-11 |
| D-14 | A-7, A-8: migrate bảng Fabric | Info và amenity (4 bảng gld/gld_init): backup có manifest `_bak_20261211`, DROP, CREATE đúng DDL, một `INSERT … SELECT` từ backup map cột cũ → mới. `slv_poi_amenity` và multi_lang (3 bảng): `ALTER TABLE … ADD COLUMNS … AFTER`. Giữ `row_hash` cũ để lần chạy node/legacy sau tính lại đúng một lần. Giá trị sau migrate, trước lần chạy lại: info `business_category` ← `business_category_code` cũ; amenity đổi tên, `category_group*` NULL; nhãn multi_lang NULL. Cell `d13constpy`, `d13py`, `d13rbpy` trong `NB_CREATE_DDL`. | `architecture.md` §3 A-7, A-8; §11, §12 | 2026-12-11 |
| D-15 | A-9: PostgreSQL | Một transaction: tạo lại `apps.srv_poi_amenity` (đổi khoá); `ALTER TABLE apps.srv_poi_info DROP COLUMN IF EXISTS business_category_code`; `apps.srv_poi_multi_lang` `ADD COLUMN` ×2 (cuối bảng). Điều kiện: Copy Job map theo tên cột (B-1), nếu không thì dừng. | `architecture.md` §3 A-9 | 2026-12-11 |
| D-16 | A-10: thời điểm bước 12 | Mặc định theo D-08/D-14 task cutover: lịch pipeline và Copy Job dừng tới khi Phase B đạt. Ở DỪNG S2 hỏi người dùng phương án bật lịch pipeline sau khi Fabric đạt, chỉ giữ Copy Job dừng. | `architecture.md` §3 A-10 | 2026-12-11 |
| D-18 | Scope ngoài edit list: `NB_SETUP_POI_AMENITY` | Theo quy tắc S0 (task cutover D-09): test `test_amenity_ddl_matches_node`, `test_columns_match_sources` fail vì `c1setupddl` còn tạo và kiểm `slv_poi_amenity` 11 cột cũ, nên sau `d13py` notebook này dừng `ConfigError`. Thêm file vào `scope.files`; `c1setupddl` thêm `category_group_code`, `category_group` (sau `enum_label`, nullable) vào CREATE và `EXPECTED`, gợi ý `d13py`. Architecture bỏ sót consumer này. | `tests/test_poi_amenity_contract.py`; task cutover D-09 | 2026-12-11 |
| D-19 | Khoảng trống T3 trong test serving | `T3_PENDING` (cơ chế task cutover D-04, GATE-006) thêm `srv_poi_multi_lang` exclude đúng hai cột `business_sector_label`, `business_category_label`; bỏ mục `srv_poi_info` `business_category_code` (gold không còn cột này). Mục `srv_poi_amenity` giữ nguyên (T3 thay cả mục). Assert tự fail khi entity Java đổi. Test cột không phát hiện được `business_category` của info đổi nghĩa nhãn → mã: T3 phải xử lý. | `tests/test_srv_poi_serving_contract.py` | 2026-12-11 |
| D-17 | Không cần `ctrl_cfg_schema_registry` | Registry chỉ seed schema nguồn bronze; không dòng nào mô tả các bảng này (MD câu 1). | `architecture.md` §2 | 2026-12-11 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- `NB_GLD_SRV_POI_MULTI_LANG` `srvmlbuild`: `OUT_COLS` viết dạng tuple literal 14 cột kèm `assert OUT_COLS == BASE_COLS + LABEL_COLS` (§10 ghi dạng biểu thức), để test đọc bằng `ast.literal_eval` không vỡ. Cùng nghĩa.
- Metric nhãn (`multi_lang_label_en_fallback`, `en_fallback_n`, `category_from_legacy_n`): khối `BEGIN_LABEL_RULE` bỏ cột slot nên node (`_label_warns`) và legacy (`_m_*`) thêm vài broadcast join ngoài khối chỉ để đếm; không đổi nhãn. Legacy gộp `en_fallback_n` một số cho cả hai nhãn.
- Guard schema của ba node gold dùng `table_exists`/`table_columns` trong `build` (chạy trước `ensure_target`), để `ensure_target` không `ALTER ADD` cột mới lên bảng cũ.
- `d13py` (§11): `NEW` dựa trên dấu fill đã kiểm (TBLPROPERTY) thay vì count = `vv.bak.rows` lúc chạy lại, vì node chạy ép sau đó đổi số dòng. (Bản đầu coi `NEW` khi không rỗng; sửa theo GATE-001.)
- `d13py`: `load_origin` tuỳ chọn ở `gld_srv_*` (installer mới không tạo cột này; môi trường mới phải ra toàn SKIP); khi tạo lại thì giữ `load_origin` chỉ khi backup có. `gld_init_*` và silver vẫn kiểm chặt.
- `d13py` thêm pre-check: cột backup khớp danh sách cũ; cạnh mẫu `src_schema = lh_vv_silver.dbo`; cạnh mới `DONE` chỉ khi payload trùng cạnh mẫu. Cạnh mới chép mọi cột của dòng mẫu, `id` = max + 1. `d13rbpy` mang bản helper khoá/backup riêng (chạy được không cần `d13py`). JSON before/after có thêm `plan`.
- Legacy: dừng sớm nếu từ điển thiếu `LABEL_DICT_COLS` hoặc `category_group_code`/`category_group`.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P0 | `fixed` | Vòng 1. Bỏ sai lệch "`NEW` khi không rỗng": `d13py` ghi TBLPROPERTY đánh dấu fill đã kiểm (count = `vv.bak.rows`, khoá distinct = count) ngay sau fill; `NEW` chỉ khi có dấu khớp manifest backup, không có dấu thì kiểm lại (đạt → ghi dấu; rỗng → `NEW_EMPTY`; lệch → `DRIFT`, dừng); hậu kiểm cuối đòi dấu ở mọi bảng REWRITE. | |
| GATE-002 | P1 | `fixed` | Vòng 1. `countDistinct` nhiều cột bỏ tuple có NULL: silver `d1amenbuild`/`aggregate_conflicts` và pre-check `cg_conflict_n` của `d13py` dùng `countDistinct(F.struct(...))`; `d13py` thêm `cg_null_n` = 0; NULL bị chặn trước khi ghi. Probe P01 thêm `p01_null_n` (đúng probe reviewer yêu cầu, `bad_n = 0`). | |
| GATE-003 | P1 | `fixed` | Vòng 1. DEV `apps` không có cột mã để đổi tại chỗ, nên: backup cả ba bảng `apps.*_bak_20261211`; Copy Job chu kỳ đầu phải ghi lại mọi dòng (full reload hoặc upsert theo khoá sau bước chạy ép đã đổi `row_hash`/`updated_at` mọi dòng); R11-D13 thêm đối chiếu md5 (khoá + mã/nhãn + `row_hash`) gold vs `apps`; API mới chỉ deploy sau khi đạt; không đạt → full reload bảng lệch hoặc RB-3 (RB-3 khôi phục nhãn info từ backup). Sửa header `gld_srv_serve.pg.sql`, runbook bước 10, R11-D13, RB-3, test `test_d13_pg_migration_note_present`. | |
| GATE-004 | P1 | `fixed` | Vòng 1. Legacy multi_lang: persist DataFrame đã gắn nhãn một lần, gom metric vào một aggregate, unpersist sau consumer cuối. Thời gian chạy đo ở runtime DEV (bước 7 runbook). | |
| API-001 | P1 | (mở, chờ evidence runtime) | Review vòng 2 (`EVIDENCE_REQUIRED`): GATE-001..005 resolved, không còn P0/P1 trong code. Còn thiếu bằng chứng runtime: trước deploy API, ba cặp gold/`apps` (info, multi_lang, amenity) trùng `n` và md5 có thứ tự trên khoá + mọi cột mã/nhãn D-13 + `row_hash`. Runbook bước 10.5 R11-D13 đã mở rộng md5 amenity đủ cột; lệch thì full reload hoặc khôi phục `_bak_20261211`. Đóng khi `r05_phase_b.txt` đạt. | |
| GATE-005 | P1 | `fixed` | Vòng 1. `d13py`/`d13rbpy` gọi `_refresh()` ngay trước mỗi `SET TBLPROPERTIES` (manifest, dấu fill) và `DROP TABLE`; mất lease thì dừng. | |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-11: duyệt EX-MAIN-D13: "Duyệt exception claude code model Opus 5.5 effort medium"; trong phiên task: "Yes, approve".
- 2026-12-11: trả lời câu hỏi model design: câu 4 "Add to silver (Recommended)"; câu 5 "Keep code only (Recommended)"; câu 11 "Ghi chữ 'other'"; câu 3 "Đưa nhãn cũ vào multi_lang (Khuyến nghị)".
- 2026-12-11 (task cutover, D-13): "Chạy RUN 10.2 trước. Có thể migrate cột nhưng notebook phải sửa để lần sau chạy lại ra được đúng result mong muốn chứ không chỉ migrate mỗi data"; ngữ nghĩa info: "Đúng"; "nếu mở task mới phải chạy đủ workflow".

## Lịch sử quyết định

- 2026-12-11: Tạo task bằng `vv.py new`, ghi EX-MAIN-D13, D-01, D-02.
- 2026-12-11: Runtime DỪNG S1 ĐẠT (`evidence/results/p01_p03_d13_baseline.txt`, người dùng chạy ở Fabric DEV, kết quả chuyển qua phiên task cutover): `p01_conflict_n` 0, `p01_null_n` 0; P02 không có lang ngoài từ điển, `sector_no_en_label_n` 11 (sẽ ra `label_missing`/`'other'` theo D-05), `category_no_en_cat_label_n` 0; P03 7 bảng ở schema cũ (so theo tập tên cột của `d13constpy`, `gld_srv_poi_multi_lang` có `poi_id`/`lang` nullable nhưng `d13py` không so nullability), chưa có `_bak_20261211`, ba khoá `wm_flow__` rảnh, cạnh mẫu id 85 đúng 1, chưa có cạnh từ điển. Bước tiếp: commit (người dùng yêu cầu) + deploy, rồi `d13py`.
