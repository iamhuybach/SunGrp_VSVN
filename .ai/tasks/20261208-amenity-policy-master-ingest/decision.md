# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-74 | Kiểu Lakehouse do Copy ghi | Kiểu Lakehouse mà Copy Data Activity ghi ra cho `text`, `boolean`, `timestamptz`, `integer`: task implement chạy một lần copy ở DEV và ghi schema trước khi viết DDL. | `docs/context/master-data-amentity/amenity_design.md` §6 | 2026-12-08 |
| OBS-COPY-1 | Kiểu đã thấy trên `brz_pm_copy_probe` | Spark: `text` → `string`, `boolean` → `boolean`, `timestamptz` → `timestamp`, `integer` → `int`. Ba cột thêm là `string`. SQL endpoint: `varchar`, `bit`, `datetime2` scale 6, `int`, và `varchar` cho ba cột thêm. Mọi cột nullable. Giá trị `c_timestamptz` trên Spark và SQL endpoint là `2026-12-08 02:30:00.123456`. | `evidence/results/p01_copy_sink_contract.txt` | 2026-12-08 |
| OBS-V1 | Overwrite không giữ table id | `Copy_L1` với `tableActionOption` `OverwriteSchema`, source và sink đều Lakehouse, 2 dòng. Id silver trước overwrite `da8eb7c8-47a9-4a47-b695-bb372bb066d9` (0 file). Id sau overwrite `10852ade-9928-4273-b1b8-f136f074fb9e` (2 file). V1 không đạt. | `evidence/results/p01_copy_sink_contract.txt` | 2026-12-08 |
| V1-ACCEPT | Chấp nhận table id mới | Chấp nhận. Mỗi lần Copy overwrite L1 có thể đổi table id. Pipeline vẫn ghi đè theo tên bảng. Người đọc không ghim id cũ qua lần nạp sau. | Người dùng, 2026-12-08 | 2026-12-08 |
| AD-1 | Cột thêm là string | `_loaded_at` và `_watermark_from` giữ `string` theo OBS-COPY-1. `_loaded_at` luôn là `formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ss.ffffffZ')`. `_watermark_from` là literal `lower` hoặc NULL. Chỉ `_pipeline_run_id` dùng additionalColumns. | `architecture.md` §3 câu 1 | 2026-12-08 |
| AD-2 | NOT NULL của từ điển | DDL từ điển `NOT NULL` trên 6 cột khóa, `is_category` và các cột nghiệp vụ còn lại. Cột kỹ thuật nullable. Dòng L1 có PK portal hoặc `updated_at` NULL là lỗi cấu trúc, `QualityGateError`. | `architecture.md` §3 câu 2 | 2026-12-08 |
| AD-3 | DDL pm khớp Copy | DDL `brz_pm_*` và `slv_pm_*` khớp OBS-COPY-1: mọi cột nullable, không `TBLPROPERTIES`, hai tầng cùng danh sách cột. | `architecture.md` §3 câu 4 | 2026-12-08 |
| AD-4 | Khóa đếm quarantine | `qg_json.metrics.quarantined_rows` là object `map_multi_value`, `gg_type_multi_category`, `partner_value_multi_code`. Mỗi số là số dòng output, map × `lang`. | `architecture.md` §3 câu 7 | 2026-12-08 |
| AD-5 | Cổng ENR và metric nạp | Lý do cổng `PM_MASTER_CHANGED`. Metric thêm `l1_max_loaded_at`. | `architecture.md` §3, Main brief | 2026-12-08 |
| SCOPE | Phạm vi cutover | Triển khai bước 1–4 của mục 11. Consumer không đổi. Hai edge mới sang consumer ở trạng thái inactive. S0: bốn path seed và test nằm trong `scope.files`. Thêm `sql/portal/patch_pm_updated_at_trigger.pg.sql` và `docs/context/master-data-amentity/portal_handoff_amenity.md` khi xử lý GATE-003. | `amenity_design.md` §11; người dùng 2026-12-09 | 2026-12-09 |
| D-98 | Chủ sở hữu DDL portal | Team Data (người dùng) sở hữu thiết kế, DDL và dữ liệu khởi tạo của ba bảng portal PostgreSQL amenity, amenity_map_source, policy. Team Portal quản lý và xử lý dữ liệu sau khi seed (FE/BE sửa dòng); đổi schema phải qua team Data. Quyết định này thay câu "Portal DDL belongs to the Portal team" trong architecture.md, cột chủ sở hữu ở amenity_design.md §1 và phần D-83 nói team Portal quyết cách tính hash. | Người dùng, 2026-12-08 | 2026-12-08 |
| D-99 | Schema portal | `poi_mgmt` | Người dùng, 2026-12-08 | 2026-12-08 |
| D-100 | Hash portal | Lần init đầu do team Data (tôi) tự hash. Phần Portal BE không cần quan tâm hoặc sẽ gửi lại sau. | Người dùng, 2026-12-08 | 2026-12-08 |
| D-102 | `updated_at` portal | Thêm trigger BEFORE UPDATE gán updated_at = now() cho amenity, amenity_map_source, policy bằng file patch mới trong sql/portal/ (không sửa file DDL init đã chạy; init môi trường mới phải gồm cả patch). Thay D-101. | Người dùng, 2026-12-09 | 2026-12-09 |
| D-103 | Exception Main (EX-MAIN) | {id: EX-MAIN, kind: model_override, role: main, model: claude-opus-5-5, effort: medium, runtime: claude-code, approved_by: user, approved_on: '2026-12-09', scope: main lane of this task until closeout; same authority as Main in AGENTS.md §2}. models.main.actual = claude-opus-5-5. Lý do: Grok 4.7 hết quota. | Người dùng, 2026-12-09 | 2026-12-09 |
| OBS-P06 | Catalog portal DEV | `server_version_num` 180006, `server_encoding` UTF8. Không có relation `amenity`, `amenity_map_source`, `policy`. Không có function `pm_set_updated_at`. Schema: `admin_ref`, `apps`, `destination_mgmt`, `enrichment`, `poi_mgmt`, `public`. `poi_mgmt` đã có và không trùng tên với ba bảng. | `evidence/results/p06_portal_catalog.txt`; `architecture.md` §5.7.6 | 2026-12-08 |
| AD-6 | DDL portal và grant | File init Prod `sql/portal/init/portal_master_ddl.pg.sql`, seed cạnh nó `sql/portal/init/portal_master_seed.pg.sql`. Không nằm cạnh `sql/postgres/gld_srv_serve.pg.sql` vì đó là database serving. Một dòng `SET LOCAL search_path TO poi_mgmt`. Không GRANT, không tên role, không tạo schema. Tên: `amenity_pkey`, `amenity_hash_key`, `policy_pkey`, `policy_hash_key`, `amenity_map_source_pkey`, `amenity_map_source_bk_key`, `amenity_updated_at_idx`, `amenity_map_source_updated_at_idx`, `policy_updated_at_idx`, `amenity_map_source_type_ck`, `amenity_hash_formula_ck`, `policy_hash_formula_ck`. | Người dùng, 2026-12-08; `architecture.md` §3.2 câu 6, 8, 9, 10 | 2026-12-08 |
| AD-7 | Biểu thức hash và default | Hash explicit: `md5(c1 \|\| '\|' \|\| … \|\| '\|' \|\| lang)::uuid::text`, CHECK cùng biểu thức. Default `gen_random_uuid()::text` trên ba ID; `created_at` và `updated_at` default `now()`. Seed ghi hash và `updated_at`. Trigger `BEFORE UPDATE` nằm ở file patch D-102, không nằm trong file init đã chạy. | D-100; D-102 | 2026-12-09 |
| OBS-R00 | DDL portal DEV đã commit | Người dùng xác nhận DDL portal commit trên portal DEV. Không có log client. Script raise trước `COMMIT` nếu không đủ 41 cột, hash không generated, hai CHECK công thức, và không trigger. Chạy lại file sẽ raise ở preflight. | Người dùng, 2026-12-08; `evidence/results/r00_portal_ddl.txt` | 2026-12-08 |
| OBS-R01 | Seed portal DEV đã commit | Câu đếm `poi_mgmt`: amenity 1008, amenity_map_source 812, policy 504. Seed COMMIT, không `RAISE EXCEPTION`. Các kiểm tra mục 13 nằm trong transaction đó nên đã đạt. Không chạy lại file seed. | Người dùng, 2026-12-08; `evidence/results/r01_seed.txt` | 2026-12-08 |
| OBS-S2 | S2 đạt | DDL đã commit (OBS-R00). Schema `poi_mgmt` đã có (OBS-P06), không tạo schema. P07 qua kết nối Fabric role chỉ đọc đạt kỳ vọng: `u` true, `r` true, `w` false. Seed và số dòng đạt (OBS-R01). | Người dùng, 2026-12-08; `evidence/results/r00_portal_ddl.txt`; `evidence/results/r01_seed.txt`; `architecture.md` §16 S2 | 2026-12-08 |
| OBS-P04 | P04 đạt, S3 qua | Copy Append vào `lh_vv_bronze.dbo.brz_pm_ddl_probe` Succeeded, 1 dòng. 21 dòng `SPARK_FIELDS` sau copy trùng lần before. Table id giữ `1bc00093-7658-4969-883d-4ea452edeea2`. `SCHEMA_RESULT PASS`. | Người dùng, 2026-12-09; `evidence/results/p04_append_schema.txt`; `architecture.md` §16 S3 | 2026-12-09 |
| OBS-S4 | S4 đạt | Cell `pmddlpy` in `pm ddl 7` lần đầu và lần chạy lại. Endpoint bronze có `brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy`. Endpoint silver có `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy`, `slv_ref_dictionary_amenities`. | Người dùng, 2026-12-09; `evidence/results/s04_pmddl.txt`; `architecture.md` §16 S4 | 2026-12-09 |
| OBS-P02 | P02 đạt | Cổng ENR trên `lh_vv_ctrl` trả một dòng, không lỗi. `gate_reason` `NO_DATA`. `pm_loaded_at` NULL. `seen` NULL. `edge_on` 0. Nhánh `PM_MASTER_CHANGED` không bật. | Người dùng, 2026-12-09; `evidence/results/p02_enr_gate.txt`; `architecture.md` §5.4 | 2026-12-09 |
| OBS-S5 | S5 đạt | P02 một dòng `NO_DATA`, `edge_on` 0 (OBS-P02). `Lookup_WM`: amenity, amenity_map_source, policy đều `lower_iso` rỗng. `Lookup_L1_FP`: ba bảng `n` 0, `mx` và `sm` rỗng. | Người dùng, 2026-12-09; `evidence/results/p02_enr_gate.txt`; `evidence/results/p03_lookup_endpoint.txt`; `architecture.md` §16 S5 | 2026-12-09 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Probe `p01_copy_sink_contract` dùng một dòng literal PostgreSQL, không đọc bảng portal. Bảng `amenity`, `amenity_map_source`, `policy` chưa được seed trong task này. Đối chiếu `MAX(updated_at)` của L1 với portal là kiểm runtime sau khi pipeline thật có, trước lần nạp incremental đầu tiên (mục 11 V2). Probe không thay kiểm đó.

## Sai lệch so với kiến trúc

- D-99 là `poi_mgmt`, schema đã có (OBS-P06). DDL không tạo schema.
- D-100 là explicit cho lần init: cột hash không `GENERATED`; seed ghi giá trị; CHECK giữ đúng công thức. Không viết hợp đồng Portal BE cho hash trong task này.
- D-102 thay D-101. File init đã commit trên portal DEV nên không sửa. Trigger `BEFORE UPDATE` nằm ở `sql/portal/patch_pm_updated_at_trigger.pg.sql`, không phải `BEFORE INSERT OR UPDATE` của architecture §5.7.2. INSERT vẫn dùng default `now()`. Môi trường mới chạy DDL init, rồi patch, rồi seed.
- GATE-002 lệch `architecture.md` §5.4 và AD-5. `l1_max_loaded_at` là object `amenity` và `map`, không còn một scalar. CTE `pm` có `amenity_at` và `map_at`. Cổng bật khi một trong hai token lớn hơn token đã thấy của đúng input đó. `_loaded_at` vẫn là `formatDateTime(pipeline().TriggerTime, …)` (AD-1). Lý do: một `MAX` chung bỏ sót commit thứ hai cùng TriggerTime khi từ điển chạy xen giữa. Architect đã hết round, không chạy lại.
- GATE-004 lệch thứ tự sắp ở §12. Thêm hash nội dung `_h` DESC sau `_pipeline_run_id`. `version_conflict` vẫn là metric, không raise `QualityGateError`. Người dùng chọn tie-break, không chọn fail.
- Bỏ `\set ON_ERROR_STOP on` khỏi `portal_master_ddl.pg.sql` và `portal_master_seed.pg.sql`. Đó là lệnh psql, không phải SQL. Client SQL gửi nguyên dòng và báo `syntax error at or near "\"` (42601). DDL lỗi tại position 559; seed lỗi tại dòng 7, position 513. Giao dịch `BEGIN`/`COMMIT` giữ nguyên.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| GATE-001 | P1 | fixed | Thiếu dấu phẩy giữa CTE `up` và `pm`. Pipeline Fabric đang chạy là mẫu cú pháp: các CTE nối bằng `),`. Repo giữ khung ARM, `@{pipeline().Pipeline}` và không chép GUID (`test_pipeline_timeouts` cấm `68c81db2-fa14-4fee-91f3-a9f31b1ca2c8`). Thêm `),` trước `pm AS`. Test bắt mẫu CTE dính không có dấu phẩy. | |
| GATE-002 | P1 | fixed | Chọn token theo từng input, không chọn token hoàn tất nguyên tử. `_loaded_at` vẫn là TriggerTime nên hai bảng trong một lần chạy dùng cùng một chuỗi. Metric và cổng ENR nhớ riêng `amenity` và `map`. Test xen: từ điển ghi nhận amenity xong, map commit cùng token, cổng vẫn `PM_MASTER_CHANGED`; so một scalar `MAX` thì không. | |
| GATE-003 | P1 | fixed | D-102. File `sql/portal/patch_pm_updated_at_trigger.pg.sql`. Không sửa `sql/portal/init/portal_master_ddl.pg.sql`. | |
| GATE-004 | P1 | fixed | Tie-break cuối là hash nội dung `_h` DESC. Giữ metric `version_conflict`. Test đảo thứ tự dòng và chạy lại cho cùng một dòng thắng. | |
| GATE-005 | P1 | fixed | `translator` của `Copy_BRZ` là sibling của `source` và `sink` trong `typeProperties`. Contract test sửa theo vị trí đó. | |
| P2-ROUND1 | P2 | backlog | `reviews/round-1.md` chỉ ghi `P2/P3: 2/0`, không có ID, file, hay câu mô tả. Không có nội dung để sửa. | Hai P2 của round 1 khi review nêu nội dung |

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-08: Chấp nhận. Mỗi lần Copy overwrite L1 có thể đổi table id. Pipeline vẫn ghi đè theo tên bảng. Người đọc không ghim id cũ qua lần nạp sau.
- 2026-12-08: Team Data (người dùng) sở hữu thiết kế, DDL và dữ liệu khởi tạo của ba bảng portal PostgreSQL amenity, amenity_map_source, policy. Team Portal quản lý và xử lý dữ liệu sau khi seed (FE/BE sửa dòng); đổi schema phải qua team Data. Quyết định này thay câu "Portal DDL belongs to the Portal team" trong architecture.md, cột chủ sở hữu ở amenity_design.md §1 và phần D-83 nói team Portal quyết cách tính hash.
- 2026-12-08: Schema portal: `<public | tên khác>`. Hash: `<generated (GENERATED ALWAYS AS … STORED) | explicit (seed ghi; Portal BE tự tính khi sửa)>`. updated_at: `<trigger BEFORE UPDATE gán now() | Portal BE gán>`.
- 2026-12-08: D-99 `poi_mgmt`. D-100: Lần init đầu do team Data (tôi) tự hash. Phần Portal BE không cần quan tâm hoặc sẽ gửi lại sau. D-101: Lần init đầu do team Data (tôi) tự gán. Phần Portal BE không cần quan tâm hoặc sẽ gửi lại sau.
- 2026-12-09: GATE-001 fixed. Đây là Pipeline PL_VV_TRANS_SLV_TO_ENR_15M hiện tại, có thể sử dụng để chuẩn hóa lại pipeline PL_VV_TRANS_SLV_TO_ENR_15M trong repo. Bản export người dùng dán: `objectId` `e9b802e2-f324-4c39-bdb5-ecb0acf64c5b`, connection `ab0e5ac6-2a04-4705-94b6-80af208479dc`, `nb_orches_id` `23a1adbf-4b7a-41fa-b4b0-9aa215898ab3`, `workspace_id` `68c81db2-fa14-4fee-91f3-a9f31b1ca2c8`, `lastPublishTime` `2026-11-18T04:18:38Z`. SQL cổng của bản đó không có CTE `pm`; các CTE `up_pl`, `me`, `up` nối bằng `),`. Repo giữ khung ARM và `@{pipeline().Pipeline}`, không chép GUID vào file pipeline, và nối CTE `pm` bằng cùng dấu phẩy đó.
- 2026-12-09: GATE-002 fixed theo gợi ý review (token theo từng input hoặc token hoàn tất nguyên tử); Main chọn một cách, ghi lý do, kèm test xen kẽ. Main chọn token theo từng input.
- 2026-12-09: GATE-003 fixed: thêm trigger BEFORE UPDATE gán updated_at = now() cho amenity, amenity_map_source, policy bằng file patch mới trong sql/portal/ (không sửa file DDL init đã chạy; init môi trường mới phải gồm cả patch). Thay D-101 bằng một dòng D- mới.
- 2026-12-09: GATE-004 fixed: tie-break cuối theo hash nội dung, giữ metric version_conflict; test chạy lại cho cùng kết quả.
- 2026-12-09: GATE-005 fixed: translator thành sibling của source/sink trong typeProperties; sửa contract test.
- 2026-12-09: P2: ghi backlog nếu không sửa.
- 2026-12-09: Exception đã duyệt (lý do: Grok 4.7 hết quota): EX-MAIN, Main lane chạy Claude Code, claude-opus-5-5, effort medium, tới closeout; cùng quyền Main theo AGENTS.md §2.

## Lịch sử quyết định

- 2026-12-08: Tạo task. D-74 và V1–V4 chưa có trong repository. Ghi probe `p01_copy_sink_contract`. Chưa viết DDL `brz_pm_*` / `slv_pm_*`. Chưa chạy `run-author` hay Architect.
- 2026-12-08: Người dùng trả lời «Chấp nhận». Ghi V1-ACCEPT.
- 2026-12-08: Người dùng đồng ý S0. Thêm bốn path seed và test vào `scope.files`.
- 2026-12-08: Ghi D-98 nguyên văn. Ghi D-99, D-100, D-101 đúng chữ hai lựa chọn; không rút thành một giá trị. Tách năm path S0 đang dính một chuỗi YAML. Thêm `sql/postgres/portal_master_ddl.pg.sql`, `docs/context/master-data-amentity/amenity_design.md`, `docs/context/master-data-amentity/policy_design.md`. Không sửa file thiết kế khóa D-01..D-97. Chưa viết DDL hay seed.
- 2026-12-08: Người dùng dán P06. Ghi `evidence/results/p06_portal_catalog.txt` và OBS-P06. Đạt điều kiện §5.7.6 cho schema `public`. Không ghi đè D-99, D-100, D-101.
- 2026-12-08: Người dùng chốt D-99 `poi_mgmt`, D-100 và D-101 cho lần init do Team Data. Ghi AD-6, AD-7 và sai lệch: không generated, không trigger, chưa có hợp đồng Portal BE.
- 2026-12-08: Người dùng chạy DDL trên client SQL, lỗi 42601 tại `\set ON_ERROR_STOP on`. Bỏ dòng đó. Chưa có bảng nào được tạo.
- 2026-12-08: Người dùng xác nhận file DDL commit thành công. Ghi OBS-R00. Ba bảng `poi_mgmt` đang trống. Chưa chạy seed.
- 2026-12-08: Người dùng chạy seed trên client SQL, lỗi 42601 tại `\set` dòng 7. Bỏ dòng đó khỏi seed, cùng cách với DDL. Chưa có dòng seed nào được ghi.
- 2026-12-08: Người dùng xác nhận seed thành công và số dòng đủ. Ghi OBS-R01. Chuyển DDL và seed sang `sql/portal/init/` để init Prod, tách khỏi `sql/postgres/gld_srv_serve.pg.sql`. Sửa AD-6 tại chỗ.
- 2026-12-08: Đối chiếu `r01_seed.txt` với S1/S2. S1 đã có trong ledger (D-99, D-100, D-101, OBS-P06). S2 không đạt: file chỉ là xác nhận số đếm và ba tên kiểm tra (`formula_parity`, `python_parity`, một id cho ba `lang`). Thiếu output đếm, thiếu từng kiểm tra mục 13, thiếu P07. Phân loại unclear. Ghi S2-HOLD. Không triển khai tới P04.
- 2026-12-08: Người dùng dán số đếm 1008 / 812 / 504, xác nhận seed COMMIT và không `RAISE EXCEPTION`, và xác nhận P07 đạt kỳ vọng (`u` true, `r` true, `w` false). Sửa OBS-R01 tại chỗ. Thay S2-HOLD bằng OBS-S2. Bước tiếp là stop S3, probe P04.
- 2026-12-09: Người dùng dán P04. Schema trước và sau trùng, activity Succeeded, table id không đổi. Ghi OBS-P04. Cell `pmddlpy` còn gọi `to_bool(p_apply)`, nên viết lại theo `architecture.md` §5.2 trước bước S4. Không chạy `pmddlpy` trên DEV trong lượt này.
- 2026-12-09: Người dùng xác nhận hai lần `pm ddl 7` và dán đủ 7 tên bảng. Ghi OBS-S4. Bước tiếp là stop S5, probe P02 và P03. Chưa deploy pipeline.
- 2026-12-09: P02 một dòng `NO_DATA`, `edge_on` 0, `pm_loaded_at` NULL. Ghi OBS-P02. P03 chỉ có fingerprint `n` 0. Thiếu lưới `lower_iso`. Ghi S5-HOLD. Chưa deploy pipeline.
- 2026-12-09: Người dùng dán `Lookup_WM`: ba `lower_iso` rỗng. Thay S5-HOLD bằng OBS-S5. File `pipelines/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00/PL_VV_TRANSFORM_PM_TO_SILVER_FL_00.json` chưa có. Chưa giao S6.
- 2026-12-09: Người dùng chốt GATE-001..005 là fixed và P2 là backlog nếu không sửa. Thay dòng D-101 bằng D-102. Ghi sai lệch GATE-002 và GATE-004 trước khi sửa code. Architect không chạy lại.
- 2026-12-09: Ghi D-103 (EX-MAIN). Từ đây Main là claude-opus-5-5 medium trên Claude Code.
