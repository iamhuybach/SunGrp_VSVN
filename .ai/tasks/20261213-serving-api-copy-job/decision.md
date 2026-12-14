# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| EX-MAIN-SACJ | Ngoại lệ model lane Main | Main chạy trên Claude Code, `claude-opus-5-5`, effort `medium`, thay `grok-4.7`. Phạm vi: lane Main của task này tới closeout, cùng quyền với Main ở `AGENTS.md` §2. Các lane khác dùng model mặc định. `models.main.actual` = `claude-opus-5-5`. Phiên đã kiểm: model `claude-opus-5-5`, effort `medium`, khớp. Người dùng: "Tôi duyệt exception EX-MAIN cho task này: Main chạy claude-opus-5-5, effort medium, trong Claude Code, cùng quyền với Main ở AGENTS.md §2." | `task-state.yaml` `exceptions` | 2026-12-13 |
| D-01 | Phạm vi | (1) Đầu vào Phase B cho D-13: B-1 cấu hình Copy Job, B-2 đối tượng phụ thuộc trên ba bảng `apps` kèm lệnh DROP/CREATE (khớp P04), B-3 định danh build API; mỗi mục có probe hoặc checklist do người dùng chạy. (2) API theo contract D-13 và gỡ `T3_PENDING`. (3) Cover: bỏ cover có `blob_url` rỗng; chọn đúng một cover theo D-26 của D-13. (4) API mới chỉ deploy ở bước 10.6 của D-13. Không sửa notebook, DDL gold, file của task D-13/cutover/cover; cần đổi gold thì dừng và báo người dùng. | `request.md` Scope | 2026-12-13 |
| D-02 | Phân loại | complexity `high`, risk `high`, cần evidence, architecture và runtime. Signal: `cross_system`, `cross_state_impact`, `design_tradeoffs`, `data_evidence_required`, `runtime_proof_required`. Không đặt `data_model_change`: task không đổi bảng, cột, grain hay khoá (D-13 đã đổi); API chỉ theo schema đó. Reviewer: `api-contract-reviewer`, `jpa-performance-reviewer`, `risk-gate`. | `request.md` Classification rationale | 2026-12-13 |
| D-04 | Nguồn cover của API compact và feature (Q-01) | Theo D-26 của D-13: lấy cover từ info khi `srv_poi_info.cover_blob_url` khác rỗng (xét `cover_blob_url`, không xét `cover_id`); không có thì lấy từ `srv_poi_media_gallery`, chỉ ảnh có `blob_url` khác rỗng, chọn đúng một cover (node có ảnh trước, rồi legacy). Mọi API bỏ qua cover có `blob_url` rỗng. | Người dùng 2026-12-14: "Info trước, rồi gallery" | 2026-12-14 |
| D-05 | B-1 kết quả (một phần) | Copy Job `CJ_SYNC_DATA_TO_SERVING_DB`: mapping tường minh theo tên cột (đạt điều kiện D-15 của D-13); danh sách cố định nên 10.3 phải sửa mapping multi_lang (+2 nhãn) và thay toàn bộ mapping, khoá upsert amenity. Chế độ CDC `SnapshotPlusIncremental`, watermark `created_at`/`updated_at`, dòng watermark NULL bị bỏ qua; ghi `Upsert`. Lịch: UI tắt, không chạy từ 10/12 (người dùng 2026-12-14), dù định nghĩa ghi `enabled: true`. Còn mở: cách nạp lại đầy đủ sau khi đổi mapping/khoá, dòng gold có watermark NULL: probe `b1b_watermark_and_runs.md`. | `evidence/results/b1_copy_job.json`; `handoffs/d13-phase-b-inputs.md` | 2026-12-14 |
| D-06 | Đường deploy API (B-3) | Code API viết ở `SunGrp_VSVN` (task này); chỉ chuyển sang `D:\git\SunGrp_VSVN_API` khi người dùng yêu cầu; người dùng quyết định push. Push lên `develop` của repo ADO `data-serving-service` kích hoạt `pipeline.yml`: build image `data/data-serving-service:<Build.BuildNumber>` và deploy DEV. Vì vậy chuyển code + push chính là bước 10.6 của D-13, chỉ làm sau R11-D13. Bản DEV hiện tại: `develop` `696d52c`. B-3 = SHA commit `develop` + số build ADO. | Người dùng 2026-12-14; `SunGrp_VSVN_API/pipeline.yml` | 2026-12-14 |
| D-07 | Nạp lại đầy đủ sau Phase B | Copy Job reset được từng bảng; lần chạy sau reset lấy snapshot đầy đủ. Bước 10.3: sau khi sửa mapping và khoá, reset ba bảng `srv_poi_amenity`, `srv_poi_multi_lang`, `srv_poi_info` để chu kỳ đầu ghi lại mọi dòng. | Người dùng 2026-12-14 "3a có, 3b reset được từng bảng" | 2026-12-14 |
| D-08 | Lệch code API giữa hai repo (đầu vào Architect) | So `services/data-serving-service` với `SunGrp_VSVN_API` `696d52c` (bỏ qua CRLF): bản DEV thiếu `is_active` của `SrvPoiInfo` (commit `603ada0` ở repo này) và `ingestion_ts` ở 5 entity; `pom.xml` khác thư mục test resources (`../../sql/postgres` so với `src/test/resources`, DEV giữ bản copy `gld_srv_serve.pg.sql` cũ); DEV có `src/main/resources/db/migration/V1__init_srv_poi_tables.sql` nhưng pom không có Flyway nên không chạy. Khi chuyển code ở 10.6, bộ chuyển gồm cả các lệch này; Architect phải nêu danh sách file chuyển và cách xử lý test resources. Các cột này có ở `apps` và trong mapping Copy Job. | Main đọc 2026-12-14 | 2026-12-14 |
| D-09 | Xử lý khi API mới lỗi trên DEV | Sửa tiến: sửa ở `SunGrp_VSVN`, chuyển code và push lại theo D-06; không revert `develop`. Trước khi chuyển, chạy API cục bộ từ repo này với DB serving để gọi thử (repo đã có môi trường kết nối; mỗi lần chạy với DB DEV cần người dùng duyệt theo `services/data-serving-service/AGENTS.md`). Hệ quả chấp nhận: nếu bản mới lỗi sau 10.6, API DEV lỗi tới khi bản sửa được deploy. | Người dùng 2026-12-14: "Nếu bản API mới lỗi trên DEV, sửa trên repo hiện tại và thực hiện lại thao tác. Không cần revert." | 2026-12-14 |
| D-10 | B-2 kết quả | PostgreSQL DEV (18.6): ba bảng chỉ có PK + NOT NULL, chủ sở hữu `pgadmin`, `relacl` NULL; không có view/rule, FK, trigger, policy, grant, default ACL, publication, function, sequence, statistics, comment. 10.2 không phải gỡ/tạo lại đối tượng phụ thuộc nào; thêm `ALTER TABLE apps.srv_poi_amenity OWNER TO pgadmin` sau CREATE; không có GRANT cần khôi phục. DDL cũ cho RB-3 lấy từ P04. Phát hiện cho D-13: pre-query 10.0 báo nhầm "đã xong" vì bảng cũ đã có cột `amenity` (đề xuất kiểm tra `lang` + `amenity_label`, không còn `amenity_raw`). Gold không có watermark NULL. | `evidence/results/p04_b2_pg.txt`, `g01_gold_watermark.txt`; handoff B-2 | 2026-12-14 |
| D-03 | Thứ tự | Evidence B-1, B-2, P04 trước; kết quả B-1..B-2 vào `handoffs/d13-phase-b-inputs.md` ngay khi có, không chờ API. Sau đó Architect (`run-gate`), rồi sửa API. B-3 ghi vào handoff khi có build. | Người dùng: "ưu tiên cao nhất; D-13 đang chờ ở DỪNG S3" | 2026-12-13 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Câu hỏi mở

- Không có. Q-01 đã chốt ở D-04.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-13: duyệt EX-MAIN-SACJ; giao phạm vi D-01.
- 2026-12-14: Q-01 "Info trước, rồi gallery" (D-04).

## Lịch sử quyết định

- 2026-12-13: Tạo task, phân loại (D-02), viết probe B-1 (checklist Copy Job), B-2/P04 (SQL chỉ đọc trên PostgreSQL DEV). Chờ kết quả.
- 2026-12-14: Q-01: yêu cầu ban đầu ghi "compact và feature lấy cover từ gallery", lệch D-26 của D-13; người dùng chốt theo D-26 (info trước, rồi gallery), ghi D-04.
- 2026-12-14: Nhận `b1_copy_job.json` (người dùng lưu ở `evidence/results/` gốc repo; Main chuyển vào thư mục task). Không thấy host, email, secret. Ghi D-05, bản nháp handoff B-1, thêm probe `b1b_watermark_and_runs.md`.
- 2026-12-14: Người dùng: "Lịch đang tắt, từ 10/12 không có lần chạy nào"; yêu cầu Main hỏi thẳng trong chat thay vì đưa checklist để điền. Ghi `results/b1b_watermark_and_runs.md`.
- 2026-12-14: Người dùng: "Copy Job có mục reset để set lại các bảng chạy mode incremental."; "Nguồn của Copy Job là SQL analytics endpoint." Trả lời thêm: "3a có, 3b reset được từng bảng" (D-07).
- 2026-12-14: Người dùng mô tả đường deploy (D-06). Main đọc `SunGrp_VSVN_API` (chỉ đọc): `develop` `696d52c`, khớp `origin/develop`; `pipeline.yml` deploy DEV khi push `develop`.
- 2026-12-14: Nhận g01 (gold: không có watermark NULL) và P04/B-2 (DBeaver; bản đầu lỗi cú pháp trên DBeaver, Main bỏ comment và `::`). Ghi D-10, handoff B-2. B-1 và B-2 đủ; B-3 chờ build API.
