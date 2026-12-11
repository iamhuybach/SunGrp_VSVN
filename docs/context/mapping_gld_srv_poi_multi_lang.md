Sau mỗi thay đổi nghiệp vụ của bảng trong file này, cùng task cập nhật file này trước review.

## 1. Table: `gld_srv_poi_multi_lang`

Lakehouse.schema: `lh_vv_gold.dbo`.

### 1.1. Xử lý

- `SPEC.inputs`: `multi_lang` = `slv_enr_poi_info_multi_lang`, `entity` = `slv_poi_entity_non_enrich`, `i18n` = `slv_pn_business_service_i18ns`, `dict` = `slv_ref_dictionary_amenities` (20261211-d13-label-code-contract). `required_inputs` = (`multi_lang`, `entity`, `dict`). `i18n` không bắt buộc. `multi_lang`, `entity`, `i18n` gọi `live_only=False`; `dict` chỉ dòng live. `write_mode = MERGE`.
- Bảng đích có hai nhóm dòng. P1 là dòng do `slv_enr_poi_info_multi_lang` dẫn. P2 là dòng chỉ có `slv_pn_business_service_i18ns`. Notebook hợp P1 và P2 bằng `unionByName` rồi MERGE một lần.
- P1: nguồn là `slv_enr_poi_info_multi_lang` LEFT JOIN `slv_poi_entity_non_enrich` theo `poi_id`. `source_name` lấy từ entity. Entity đổi bronze `sgm` thành `google`, nên P1 không còn `sgm`. Extract ghi `slv_enr_poi_info_multi_lang.source_name`, nhưng node không đọc cột này: `ML_COLS` không có `source_name`. `source_name` null thì notebook cảnh báo `multi_lang_source_name_null`. Cảnh báo này chỉ đếm P1. `source_name` khác null và không phải google hay partner thì cảnh báo `multi_lang_source_name_other`, giữ dòng, `poi_name` và `review_summary` là null, không dừng node.
- P1: partner là `lower(trim(source_name)) = 'partner'`. Null không phải partner.
- P1: partner LEFT JOIN `slv_pn_business_service_i18ns` khi `poi_id` bằng `uuid_md5(business_service_id, 'partner')` và `lang` = `locale`. Cùng cách `NB_SLV_POI_ENTITY_NON_ENRICH` tính `poi_id` dòng partner.
- P1: partner có `description` = `bio`, `bio` null thì `description` của enr. `experience` = `usps`, `usps` null thì `experience` của enr.
- P1: dòng không phải partner lấy `description` và `experience` của `slv_enr_poi_info_multi_lang`.
- `story` và `local_tips` chỉ từ `slv_pn_business_service_i18ns`, cùng join partner của `bio` và `usps`. P1 không phải partner thì null. P1 và P2 không fallback sang `slv_enr_poi_info_multi_lang`. Hai cột chỉ ở gold.
- P2: mỗi dòng `slv_pn_business_service_i18ns` tạo một dòng gold khi `slv_enr_poi_info_multi_lang` không có dòng cùng `(poi_id, lang)`, với `poi_id` = `uuid_md5(business_service_id, 'partner')` và `lang` = `locale`. So khớp bằng `left_anti` theo `(poi_id, lang)`. Không xét `source_name` của entity, nên P1 và P2 không trùng khoá.
- P2 lấy mọi `locale`. Không lọc dòng partner đã xoá, giữ như hiện tại (`live_only=False`). Dòng P2 vẫn tạo khi `bio` và `usps` cùng null.
- P2: `source_name` = `'partner'`. `description` = `bio`, `experience` = `usps`, không fallback. `time_to_spend`, `best_time`, `cost` = null. P2 không đọc `slv_poi_entity_non_enrich`. Mỗi cột P2 ép về kiểu của cột P1 cùng tên.
- P2: `business_service_id` hoặc `locale` null hoặc rỗng sau `trim` thì bỏ dòng và đếm vào cảnh báo `multi_lang_i18n_key_blank`. Số dòng P2 ghi vào cảnh báo `multi_lang_i18n_only_rows`.
- Khoá P2 có thêm dòng `slv_enr_poi_info_multi_lang` thì chuyển sang P1 (UPDATE cùng khoá). Dòng multi_lang mất mà dòng i18n còn thì chuyển sang P2. Cả hai trường hợp đều không xoá mềm.
- Bảng `slv_enr_poi_info_multi_lang` rỗng thì node vẫn FAILED vì `required_inputs`. P2 chỉ áp cho khoá không khớp, không áp cho bảng rỗng.
- MERGE theo grain `(poi_id, lang)`. `lang` nguồn `slv_enr_poi_info_multi_lang` là `STRING`; DDL landing không ghi `NOT NULL`. Target `gld_srv_poi_multi_lang.lang` là `STRING NOT NULL`. `quality_gate` trong `NB_LIB_TRANSFORM_SLV_GLD` chặn dòng khóa NULL, nên `poi_id` hoặc `lang` null thì dừng.
- `poi_name` P1 google lấy `slv_enr_poi_info_multi_lang.poi_name`. P1 partner lấy `name` của `slv_pn_business_service_i18ns` khi sau trim còn nội dung; giá trị lưu không bị trim. Hết nội dung, hoặc không có dòng i18n cùng `(poi_id, lang)`, thì lấy silver. P2 lấy `name` cùng cách, không có dòng silver để fallback.
- `review_summary` P1 google và partner lấy `slv_enr_poi_info_multi_lang.review_summary`, kể cả chuỗi rỗng. P2 ghi null trên INSERT và UPDATE.
- `pl_name` hiện hành: `PL_VV_TRANS_SLV_TO_GLD_30M` (`plcadpy` đổi từ `PL_VV_TRANS_SLV_TO_GLD_30P`). `load_mode = RECOMPUTE`, `priority = 1`. Bốn cạnh `slv_enr_poi_info_multi_lang`, `slv_poi_entity_non_enrich`, `slv_pn_business_service_i18ns`, `slv_ref_dictionary_amenities` (thêm bởi 20261211-d13-label-code-contract) → `gld_srv_poi_multi_lang`, `nb_name = NB_GLD_SRV_POI_MULTI_LANG`. Không gắn `PL_VV_TRANS_SLV_TO_ENR_15M`.
- Nhãn ngành / loại (20261211-d13-label-code-contract, D-05, D-06, D-09/A-2): sau `unionByName` P1 và P2, LEFT JOIN entity theo `poi_id` lấy mã `business_sector` và `business_category_code`, rồi `with_labels`. Mã của P2 cũng lấy từ entity. Luật nằm trong khối `BEGIN_LABEL_RULE`…`END_LABEL_RULE`, giống hệt bản trong `NB_SETUP_LEGACY_GOLD_POI` `lgppure` (test giữ khớp).
  - Quan hệ ngành `sec`: khoá (`business_sector_code`, `lang`), nhãn `min(business_sector)` trên dòng từ điển live cả hai `is_category` (D-97). Quan hệ loại `cat`: khoá (`business_sector_code`, `enum_code`, `lang`), dòng live `is_category = true`, nhãn `min(enum_label)`. Gộp trước join, nên số dòng không đổi.
  - `business_sector_label` = sec[ngành, lang] → sec[ngành, `en`] → `'other'` nếu ngành = `other` → NULL.
  - `business_category_label` = cat[ngành, mã, lang] → sec[mã, lang] (mã fallback D-92 là mã ngành) → nhãn cũ legacy theo `lang` (chỉ dòng legacy, D-06) → cat[ngành, mã, `en`] → sec[mã, `en`] → `'other'` nếu mã = `other` → NULL.
  - Mã NULL thì nhãn NULL. Nhãn NULL khi mã khác NULL chỉ xảy ra khi mã không có trong từ điển và khác `other`.
  - Cảnh báo node: `multi_lang_sector_label_missing`, `multi_lang_category_label_missing`, `multi_lang_label_en_fallback`. Legacy ghi cùng ba số và `category_from_legacy_n` vào `summary["multi_lang"]["label"]`.
- Dòng legacy (`NB_SETUP_LEGACY_GOLD_POI`): mã lấy từ `gld_srv_poi_info` dòng node live (`load_origin IS NULL`), thiếu thì từ info legacy; nhãn cũ = `min` `business_category` khác rỗng của `poi_master` theo (`poi_id`, `lang`).
- Bảng đích thiếu `business_category_label` thì node dừng `ConfigError`: chạy `d13py` của `NB_CREATE_DDL`. `d13py` `ADD COLUMNS` hai nhãn sau `review_summary`; nhãn NULL tới lần chạy node hoặc legacy kế tiếp.

### 1.2. Field Mapping

| Source Field | Data Type | Transform | Target Field |
|---|---|---|---|
| P1: slv_enr_poi_info_multi_lang.poi_id<br>P2: slv_pn_business_service_i18ns.business_service_id | string NOT NULL | P1: transform 1-1<br>P2: uuid_md5(business_service_id, 'partner') | poi_id |
| P1: slv_enr_poi_info_multi_lang.lang<br>P2: slv_pn_business_service_i18ns.locale | string | P1: transform 1-1<br>P2: transform 1-1, mọi locale | lang |
| P1: slv_enr_poi_info_multi_lang.poi_name; partner ưu tiên slv_pn_business_service_i18ns.name<br>P2: slv_pn_business_service_i18ns.name | string | P1: google lấy silver; partner lấy name khi sau trim còn nội dung, không thì silver<br>P2: name khi sau trim còn nội dung, không thì null | poi_name |
| P1: slv_poi_entity_non_enrich.source_name | string | P1: transform 1-1 theo poi_id<br>P2: hằng 'partner', không đọc entity | source_name |
| P1: slv_enr_poi_info_multi_lang.time_to_spend | string | P1: transform 1-1<br>P2: null | time_to_spend |
| P1: slv_enr_poi_info_multi_lang.best_time | string | P1: transform 1-1<br>P2: null | best_time |
| P1: slv_enr_poi_info_multi_lang.cost | string | P1: transform 1-1<br>P2: null | cost |
| P1: slv_pn_business_service_i18ns.bio, fallback slv_enr_poi_info_multi_lang.description<br>P2: slv_pn_business_service_i18ns.bio | string | P1: partner: bio, bio null thì description enr; nguồn khác: description enr<br>P2: bio, không fallback | description |
| P1: slv_pn_business_service_i18ns.usps, fallback slv_enr_poi_info_multi_lang.experience<br>P2: slv_pn_business_service_i18ns.usps | string | P1: partner: usps, usps null thì experience enr; nguồn khác: experience enr<br>P2: usps, không fallback | experience |
| P1: slv_pn_business_service_i18ns.story<br>P2: slv_pn_business_service_i18ns.story | string | P1: partner: story, không fallback; nguồn khác: null<br>P2: story, không fallback | story |
| P1: slv_pn_business_service_i18ns.local_tips<br>P2: slv_pn_business_service_i18ns.local_tips | string | P1: partner: local_tips, không fallback; nguồn khác: null<br>P2: local_tips, không fallback | local_tips |
| P1: slv_enr_poi_info_multi_lang.review_summary<br>P2: không đọc | string | P1: google và partner lấy silver, kể cả chuỗi rỗng; nguồn khác: null<br>P2: null | review_summary |
| slv_poi_entity_non_enrich.business_sector (mã) + slv_ref_dictionary_amenities | string | P1 và P2: nhãn ngành theo `lang` của dòng, thứ tự ưu tiên A-2 ở §1.1; mã NULL thì null | business_sector_label |
| slv_poi_entity_non_enrich.business_category_code (mã) + slv_ref_dictionary_amenities | string | P1 và P2: nhãn loại theo `lang` của dòng, thứ tự ưu tiên A-2 ở §1.1; mã NULL thì null | business_category_label |
| | timestamp | field hệ thống | created_at |
| | timestamp | field hệ thống | updated_at |

Vị trí cột (D-11): hai nhãn sau `review_summary`, trước `row_hash` ở gold và `gld_init_srv_poi_multi_lang`. `apps.srv_poi_multi_lang` có hai nhãn sau `experience` trong `CREATE` của `sql/postgres/gld_srv_serve.pg.sql`; DB đã migrate có hai cột ở cuối bảng (`ADD COLUMN`, A-9), nên Copy Job map theo tên cột. `story`, `local_tips`, `review_summary` vẫn chỉ ở gold (D-13).

## 2. Grain silver đã chốt — 20261116-enr-lang-destination-from-bronze

Người dùng chốt ngày 2026-11-16. §1.1 và §1.2 dùng `cost`. Extract ghi `experience` từ `data.experiences`.

- `slv_enr_poi_info_multi_lang`: một dòng cho `(poi_id, lang)`. MERGE đúng cặp đó. `version` không nằm trong khoá. Cùng khoá thì giữ `version` lớn hơn; bằng `version` thì giữ `EventProcessedUtcTime` lớn hơn.
- Mảng `data.experiences` ghi vào cột đang có `experience` (STRING). Không thêm cột `experiences`.
- `cost_vnd` trên silver, gold và `apps.srv_poi_multi_lang` đổi thành `cost`. PostgreSQL giữ `text`. API đọc `cost`. `docs/context/api-mapping/practical_info.md` nằm trong phạm vi đổi này. `(ood).general-information.md` nằm ngoài phạm vi.
