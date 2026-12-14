# Hướng dẫn kiểm chứng runtime (Local Smoke & Bước 10.6 của D-13)

Trạng thái: `PASS`.

## Phạm vi và môi trường

- **Mục tiêu 1 (Local smoke — D-12):** Kiểm chứng bản build API mới cục bộ trên `D:\git\SunGrp_VSVN\services\data-serving-service` với PostgreSQL 18 (`docker compose`), áp DDL `sql/postgres/gld_srv_serve.pg.sql` và dữ liệu tổng hợp.
- **Mục tiêu 2 (Bước 10.6 của D-13 — B-3):** Kiểm chứng trên PostgreSQL DEV sau khi D-13 hoàn tất bước 10.2–10.5 (`R11-D13` PASS), chuyển mã nguồn sang `D:\git\SunGrp_VSVN_API`, chạy test tại repo đích, người dùng push nhánh `develop` để ADO `pipeline.yml` build image `data/data-serving-service:<Build.BuildNumber>` và deploy DEV, sau đó ghi nhận B-3 vào `handoffs/d13-phase-b-inputs.md` và chuyển trạng thái handoff sang `COMPLETE`.
- **Ràng buộc an toàn:**
  - Tuyệt đối không chạy bản build API mới vào PostgreSQL DEV **trước** bước 10.2 (I-12: `SrvPoiMultiLang` đọc 2 cột nhãn mới nên mọi endpoint đọc `multi_lang` và `amenities` sẽ lỗi 500 trên schema cũ).
  - Tuyệt đối không copy/push sang `D:\git\SunGrp_VSVN_API` trước khi D-13 báo `R11-D13` đạt (`evidence/results/r05_phase_b.txt`).
  - Không ghi mật khẩu, bearer token hay connection string thật vào file trong repo hoặc chat.

## Điều kiện tiên quyết

1. **Cho Local smoke & `ak verify`:**
   - Docker Desktop đang chạy, JDK 26 đã cài đặt.
   - `python -m pytest -q tests/test_srv_poi_serving_contract.py` PASS (không còn `T3_PENDING`).
   - `cd services/data-serving-service; .\mvnw.cmd -q -B test` PASS toàn bộ (gồm `@SpringBootTest` Testcontainers).
   - `ak verify --task 20261213-serving-api-copy-job` PASS (không dùng `--diagnostic`), parallel specialist review và adversarial risk gate đã PASS.
2. **Cho Bước 10.6 (Deploy DEV):**
   - D-13 Phase B bước 10.1–10.5 hoàn tất, `R11-D13` PASS.
   - Copy Job `CJ_SYNC_DATA_TO_SERVING_DB` vẫn đang tắt lịch (chỉ bật lại ở bước 11 của D-13 sau 10.6).
   - Người dùng duyệt các probe chỉ đọc P-1..P-5 trước khi chạy.

## Baseline trước khi chạy

Chạy các probe chỉ đọc từ `spec.md` §5 (lưu kết quả đã lọc dữ liệu nhạy cảm vào `evidence/results/`):

- **P-1 (PostgreSQL DEV — `BEGIN READ ONLY`, có thể chạy trước 10.2):** kiểm tra index và quy mô `apps.srv_poi_media_gallery` (xác định có cần đề xuất index trên `(poi_id)` không) và số POI thiếu `cover_blob_url` trên `apps.srv_poi_info`:
  ```sql
  BEGIN READ ONLY;
  SELECT indexdef FROM pg_indexes WHERE schemaname='apps' AND tablename='srv_poi_media_gallery';
  SELECT count(*) AS n, pg_relation_size('apps.srv_poi_media_gallery') AS bytes,
         count(*) FILTER (WHERE deleted_at IS NULL AND coalesce(is_active,true) AND is_cover) AS live_cover_n,
         count(*) FILTER (WHERE deleted_at IS NULL AND coalesce(is_active,true) AND is_cover AND coalesce(trim(blob_url),'')='') AS live_blank_cover_n
  FROM apps.srv_poi_media_gallery;
  SELECT count(*) FILTER (WHERE coalesce(trim(cover_blob_url),'')='') AS no_info_cover_n,
         count(*) FILTER (WHERE cover_id IS NOT NULL AND coalesce(trim(cover_blob_url),'')='') AS id_without_blob_n
  FROM apps.srv_poi_info WHERE deleted_at IS NULL;
  ROLLBACK;
  ```
- **P-2 (PostgreSQL DEV — sau chu kỳ Copy Job 10.4):** xác nhận chọn cover đầu tiên không bị `display_order IS NULL` thắng node khi có 2 cover (`first_pick_null_order_n = 0`), và `poi_with_cover_n`/`two_cover_n` khớp gold gallery (nếu lệch nghĩa là incremental gallery chưa mang bản sửa cover 12-13 → reset & nạp lại `srv_poi_media_gallery` trong Copy Job):
  ```sql
  WITH c AS (
    SELECT poi_id, display_order,
           row_number() OVER (PARTITION BY poi_id ORDER BY display_order ASC NULLS LAST, media_id ASC) AS rn,
           count(*) OVER (PARTITION BY poi_id) AS k
    FROM apps.srv_poi_media_gallery
    WHERE deleted_at IS NULL AND coalesce(is_active,true) AND is_cover AND coalesce(trim(blob_url),'')<>''
  )
  SELECT count(*) FILTER (WHERE rn=1) AS poi_with_cover_n,
         count(*) FILTER (WHERE rn=1 AND k>1) AS two_cover_n,
         count(*) FILTER (WHERE rn=1 AND k>1 AND display_order IS NULL) AS first_pick_null_order_n
  FROM c;
  ```
- **P-3 (Gold SQL analytics endpoint & `apps.srv_poi_amenity` sau 10.4):** kiểm tra phân bố `lang`, độ nhất quán `amenity_group_label`/`category_group`, và số dòng tối đa mỗi POI.
- **P-4 (Local git — ngay trước 10.6, cần người dùng duyệt đọc `D:\git\SunGrp_VSVN_API`):**
  ```powershell
  git -C D:\git\SunGrp_VSVN_API rev-parse HEAD
  git -C D:\git\SunGrp_VSVN_API status --porcelain
  git diff --no-index --name-status --ignore-cr-at-eol D:\git\SunGrp_VSVN\services\data-serving-service\src D:\git\SunGrp_VSVN_API\src
  ```
  Kỳ vọng: HEAD vẫn là `696d52c` và worktree sạch; nếu khác phải rà soát lại D-08 trước khi chuyển.

## Các bước thực hiện

### Phần A — Local Docker Compose Smoke (trước 10.6)

1. Đặt biến môi trường trong phiên PowerShell (hoặc `.env` bị git-ignore; **không** commit):
   ```powershell
   $env:POSTGRES_USER = "<user>"
   $env:POSTGRES_PASSWORD = "<password>"
   $env:POI_API_BEARER_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(32))")
   ```
2. Khởi chạy stack cục bộ và áp DDL `apps`:
   ```powershell
   Set-Location D:\git\SunGrp_VSVN\services\data-serving-service
   docker compose up -d --build
   docker compose exec -T postgres psql -U $env:POSTGRES_USER -d vv_data_serving -c "CREATE SCHEMA IF NOT EXISTS apps;"
   docker compose cp ..\..\sql\postgres\gld_srv_serve.pg.sql postgres:/tmp/gld_srv_serve.pg.sql
   docker compose exec -T postgres psql -U $env:POSTGRES_USER -d vv_data_serving -v ON_ERROR_STOP=1 -f /tmp/gld_srv_serve.pg.sql
   ```
3. Nạp tối đa <= 50 dòng dữ liệu tổng hợp (synthetic) cho `srv_poi_info`, `srv_poi_multi_lang`, `srv_poi_amenity`, `srv_poi_media_gallery` (gồm ca 2 cover sống, ca cover rỗng `blob_url`, ca `cover_id` có nhưng `cover_blob_url` rỗng, ca amenity đa ngôn ngữ `vi`/`en`).
4. Gọi kiểm tra `/actuator/health` (anonymous, kỳ vọng `UP`) và từng endpoint với `Authorization: Bearer $env:POI_API_BEARER_TOKEN`:
   - `POST /api/v1/pois/compact`
   - `GET /api/v1/pois/features`
   - `GET /api/v1/pois/{poi_id}/practical_info` và `POST /api/v1/pois/practical_info?required_fields=cover,business_tags`
   - `GET /api/v1/pois/{poi_id}/amenities?lang=vi`, `?lang=en`, `?lang=ko`
5. Kiểm tra log container (`docker compose logs data-serving-service`) không chứa PII (`email`, `phone`, `author_name`) hay bearer token.
6. Dọn dẹp: `docker compose down -v`.

### Phần B — Bước 10.6 của D-13 (Chạy thử DB DEV → Chuyển code → Push `develop`)

**Chỉ thực hiện sau khi D-13 bước 10.5 (`R11-D13`) PASS.**

1. **Chạy thử cục bộ với DB serving DEV (P-5 — cần người dùng duyệt cho lần chạy này):**
   - Khởi động API từ `D:\git\SunGrp_VSVN\services\data-serving-service` trỏ tới PostgreSQL DEV (qua biến môi trường phiên).
   - Gọi kiểm tra `compact`, `features`, `practical_info` (GET + POST `required_fields=cover,business_tags`) và `amenities` (`lang=vi`, `en`, và 1 ngôn ngữ vắng trong dữ liệu) cho 4 mẫu POI:
     1. POI có `srv_poi_info.cover_blob_url` khác rỗng;
     2. POI có `cover_id` nhưng `cover_blob_url` NULL/rỗng;
     3. POI thuộc nhóm `two_cover_n` (2 cover sống trong gallery);
     4. POI thuộc nhóm 24 POI chỉ có cover legacy rỗng `blob_url`.
   - Dừng process local sau khi xác nhận đạt.

2. **Chuyển mã nguồn sang `D:\git\SunGrp_VSVN_API` (chỉ khi người dùng yêu cầu):**
   - **Đồng bộ nguyên cây (mirror, gồm cả xóa file không còn ở nguồn):**
     - `services/data-serving-service/src/main/java/**` → `D:\git\SunGrp_VSVN_API\src\main\java\`
     - `services/data-serving-service/src/test/java/**` → `D:\git\SunGrp_VSVN_API\src\test\java\`
     - `services/data-serving-service/src/test/resources/application.yml` → `D:\git\SunGrp_VSVN_API\src\test\resources\application.yml`
     - `services/data-serving-service/src/test/resources/db/00_create_schema_apps.sql` → `D:\git\SunGrp_VSVN_API\src\test\resources\db\00_create_schema_apps.sql`
     - `services/data-serving-service/AGENTS.md` → `D:\git\SunGrp_VSVN_API\AGENTS.md`
   - **Ghi đè DDL test resource (bắt buộc để Testcontainers tại repo API tạo bảng amenity mới):**
     - `sql/postgres/gld_srv_serve.pg.sql` → `D:\git\SunGrp_VSVN_API\src\test\resources\gld_srv_serve.pg.sql`
   - **KHÔNG ghi đè:**
     - `pom.xml` (repo API giữ đường dẫn `<testResources>` riêng);
     - `pipeline.yml`, `k8s/`, `Dockerfile`, `docker-compose*.yml`, `.env*`;
     - `src/main/resources/application.yml` (trừ khi P-4 phát hiện lệch và người dùng duyệt);
     - `src/main/resources/db/migration/V1__init_srv_poi_tables.sql` (không dùng, không có Flyway; việc xóa là quyết định riêng của người dùng).

3. **Kiểm thử tại repo đích trước khi push:**
   ```powershell
   Set-Location D:\git\SunGrp_VSVN_API
   git status
   .\mvnw.cmd -q -B test
   ```

4. **Push và deploy DEV (người dùng thực hiện):**
   - Người dùng commit và `git push origin develop` trên `D:\git\SunGrp_VSVN_API`.
   - Theo dõi ADO pipeline (`pipeline.yml`) build image `data/data-serving-service:<Build.BuildNumber>` và deploy DEV.

5. **Cập nhật B-3 trong handoff:**
   - Ghi SHA commit `develop` của `SunGrp_VSVN_API` + `<Build.BuildNumber>` vào mục `## B-3 API build` của `handoffs/d13-phase-b-inputs.md` và đổi tiêu đề trạng thái handoff từ `DRAFT` sang `COMPLETE`.

## Kiểm tra kết quả

- Không có response nào trả `cover.file_key` là `null` hoặc chuỗi rỗng bên trong một object `cover` khác null (trừ `features` khi không có cover ở cả 2 nguồn thì `{id: null, file_key: null}`).
- `cover.id` và `cover.file_key` luôn thuộc cùng một dòng (không trộn `srv_poi_info` với `srv_poi_media_gallery`).
- `business_tags` trên `compact`, `features`, `practical_info` trả `business_sector`, `business_category` là mã, cùng `business_sector_label`, `business_category_label` từ `srv_poi_multi_lang` (thiếu thì `null`, không thay bằng mã).
- `GET /api/v1/pois/{poi_id}/amenities` trả đúng 1 item cho mỗi `(amenity_group, amenity)`, không có `service_flags`, chọn nhãn theo chuỗi `lang` → `vi` → `en` → `lang` nhỏ nhất.
- Không có lỗi HTTP 500 trên toàn bộ các ca kiểm thử.

## Chạy lại để kiểm tra idempotency

- Toàn bộ endpoint là `@Transactional(readOnly = true)`, không ghi dữ liệu; gọi lặp lại trả kết quả giống hệt nhau và thứ tự nhóm/item amenity, thứ tự cover luôn tất định.
- Chạy lại bước đồng bộ file sang `D:\git\SunGrp_VSVN_API` với cùng cây nguồn cho kết quả `git status` sạch (không phát sinh diff mới).

## Kiểm tra log và watermark

- Kiểm tra log pod/container sau 10.6 không rò rỉ PII (`email`, `phone`, `author_name`) và không in bearer token.
- Sau bước 10.4 của D-13, kiểm tra lại `max(updated_at)` và `max(ingestion_ts)` trên `apps.srv_poi_info`, `apps.srv_poi_multi_lang`, `apps.srv_poi_amenity` (ghi nhận quan sát từ B-2 mục 5 xem `ingestion_ts` đã cập nhật đúng theo chu kỳ Copy Job mới hay chưa).

## Rollback và forward recovery

- **Lỗi trong lúc build/test trên ADO pipeline:** không có gì được deploy; DEV giữ nguyên bản `696d52c` (trong cửa sổ bảo trì). Nguyên nhân hay gặp nhất là quên cập nhật `src/test/resources/gld_srv_serve.pg.sql` → sửa bản copy rồi push lại.
- **Lỗi runtime của bản API mới trên DEV sau 10.6 (theo D-09 — sửa tiến, không revert `develop`):**
  1. Sửa lỗi trong `D:\git\SunGrp_VSVN\services\data-serving-service`.
  2. Chạy lại `pytest`, `mvnw test`, kiểm thử cục bộ.
  3. Copy lại sang `D:\git\SunGrp_VSVN_API`, chạy `mvnw test`, người dùng push lại lên `develop`.
- **Cảnh báo xung đột với RB-3 của D-13:** Nếu D-13 phải chạy `RB-3` (khôi phục bảng `apps.srv_poi_amenity` cũ từ `_bak_20261211` hoặc xóa 2 cột nhãn trên `srv_poi_multi_lang`) **sau khi 10.6 đã deploy bản API mới**, bản API mới sẽ không tương thích (`amenities` lỗi 500; nếu xóa cột nhãn thì mọi endpoint đọc `multi_lang` đều lỗi 500). Vì D-09 không revert `develop`, tình huống RB-3 sau 10.6 bắt buộc dừng và xin quyết định tường minh của người dùng tại thời điểm đó.

## Kết quả người dùng ghi nhận

- **Local smoke (Phần A) — PASS (2026-12-14):** Chạy trên Docker Compose (`-p vv-smoke`, `postgres:18-alpine`, `vv_data_serving`, áp `sql/postgres/gld_srv_serve.pg.sql`, 11 dòng synthetic):
  - `GET /actuator/health`: `UP` (anonymous).
  - `POST /api/v1/pois/compact` (`lang=en`): `poi-info-cov` lấy cover từ info (`info-m1`, `pois/info-1.jpg`) + nhãn EN (`Attraction`/`Landmark`); `poi-two-cov` (info `cover_blob_url` rỗng + 2 cover sống) lấy `node-cov` (`pois/node.jpg`) + nhãn fallback VI (`Tham quan`/`Di tich`); `poi-blank-cov` trả `cover: null`, nhãn `null`.
  - `GET /api/v1/pois/features` (`lang=en`): `poi-info-cov` từ info, `poi-two-cov` từ gallery (`node-cov`), `poi-blank-cov` trả `{"id":null,"file_key":null}`.
  - `GET/POST /api/v1/pois/practical_info` (`required_fields=cover,business_tags`): `poi-two-cov` lấy `node-cov`, `poi-info-cov`/`poi-blank-cov` trả `cover: null` (gallery-only), nhãn đúng theo `lang` → `vi`.
  - `GET /api/v1/pois/poi-info-cov/amenities`: `lang=vi` trả `Tiep can`/`Do xe mien phi`/`Bai do xe`; `lang=en` trả `Accessibility`/`Free parking`/`Parking`; `lang=ko` fallback về `vi`; không có `service_flags`.
  - Kiểm tra log container (`docker compose logs data-serving-service`): `LOG_LEAK_CHECK: False` (0 PII, 0 bearer token). Đã dọn `docker compose -p vv-smoke down -v`.
- **Probe P-4 (read-only `D:\git\SunGrp_VSVN_API`) — PASS (2026-12-14):**
  - `HEAD` = `696d52c5a74ed6458ba676cb8a6ec3daa2bcbfca` (khớp `696d52c`), worktree sạch (`git status --porcelain` rỗng).
  - `src/main/resources/application.yml` không lệch.
  - Danh sách file cần chuyển ở bước 10.6 (0 file xóa trong `src/main/java` và `src/test/java`): 13 file main Java (`PoiController`, `CompactPoiResponse`, `PoiAmenityGroupResponse`, `PoiFeatureResponse`, `PoiPracticalInfoResponse`, `PoiAmenityId`, `SrvPoiAmenity`, `SrvPoiInfo`, `SrvPoiMediaGallery`, `SrvPoiMultiLang`, `SrvPoiReview`, `SrvPoiMediaGalleryRepository`, `PoiService`), 5 file test Java (`PoiControllerIntegrationTest`, `ApiBearerAuthTest`, `PoiRepositoryIntegrationTest`, `LegacyAndPracticalInfoIntegrationTest`, `PoiServiceTest`), `AGENTS.md`, và ghi đè `src/test/resources/gld_srv_serve.pg.sql` từ `sql/postgres/gld_srv_serve.pg.sql` (đã xác nhận `<testResources>` trong `D:\git\SunGrp_VSVN_API\pom.xml`).
  - Giữ nguyên tại repo API: `pom.xml`, `pipeline.yml`, `k8s/`, `Dockerfile`, `src/main/resources/application.yml`, `src/main/resources/db/migration/V1__init_srv_poi_tables.sql`.
- **Probe P-1 (PostgreSQL DEV — `evidence/results/p01_pg_gallery_cover.txt`) — ĐÃ ĐO (2026-12-14):**
  - `apps.srv_poi_media_gallery`: `n = 587,597`, `bytes = 388,071,424` (~370 MB), `live_cover_n = 85,032`, `live_blank_cover_n = 20,691`; **chỉ có PK `(media_id, poi_id)`**, chưa có index theo `poi_id`.
  - `apps.srv_poi_info`: `live_info_n = 55,285`, `no_info_cover_n = 19,977` (36,1%), `id_without_blob_n = 19,591` (xác nhận quy tắc I-6 xét `cover_blob_url` thay vì `cover_id` là bắt buộc).
  - Khuyến nghị tạo index (ngoài phạm vi code API, thuộc `JPA-001` backlog): `CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_srv_poi_media_gallery_poi_active ON apps.srv_poi_media_gallery (poi_id, display_order ASC NULLS LAST, media_id ASC) WHERE deleted_at IS NULL AND (is_active IS NULL OR is_active = true);`
- **Probe P-3 (Gold `dbo.gld_srv_poi_amenity` — `evidence/results/p03_gold_amenity_dist.txt`) — PASS (2026-12-14):**
  - `vi = en = ko = 120,664` (đối xứng tuyệt đối 361,992 dòng); `missing_vi_keys = 0`; `blank_amenity_label = 0`; `max_rows_per_poi = 72`.
  - `multi_cat_group = 7` (chứng minh đặt `category_group` ở cấp `item` trong `spec.md` §2.1 là đúng); `multi_group_label = 14` (được xử lý tất định theo `langOrder` rồi `amenity`).
- **Probe P-2 + `ingestion_ts` (PostgreSQL DEV sau 10.4 — `evidence/results/p02_pg_post_10_4.txt`) — PASS (2026-12-14):**
  - `poi_with_cover_n = 55,017` (khớp tuyệt đối Gold gallery v24 = `55,017`), `two_cover_n = 1,304`, `first_pick_null_order_n = 0` → gallery incremental đã mang đủ bản sửa cover 12-13, không cần reset `srv_poi_media_gallery`.
  - `max(ingestion_ts)` cả 4 bảng (`info`, `multi_lang`, `amenity`, `gallery`) đều đã cập nhật đúng chu kỳ 10.4 (`2026-12-14 07:13:32 UTC`).
  - 4 `poi_id` mẫu cho P-5: `00019fdf-2402-cb7f-93e3-cbf460daeb0f` (info cover), `082f5711-eb22-d9d9-c525-ab24ce3ba09a` (`cover_id` không có `cover_blob_url`), `005fc211-34c1-e59a-a56d-524557fecfaf` (2 cover sống), `07b3c4e6-6baf-396e-b2bf-880bab66ddfc` (chỉ có cover rỗng).
- **R11-D13 (bước 10.5):** **PASS 100%** (`.ai/tasks/20261211-d13-label-code-contract/evidence/results/r05_phase_b.txt`; MD5 và số dòng 3 bảng khớp tuyệt đối Fabric Gold, 0 orphan keys).
- **Bước 10.6b (chuyển mã nguồn sang `D:\git\SunGrp_VSVN_API` & `mvnw test`) — PASS (2026-12-14):**
  - Đã copy đúng 18 file Java (13 main + 5 test), `AGENTS.md`, và ghi đè `src/test/resources/gld_srv_serve.pg.sql`; giữ nguyên `pom.xml`, `pipeline.yml`, `k8s/`, `Dockerfile`, `application.yml`, `V1__init_srv_poi_tables.sql`.
  - `D:\git\SunGrp_VSVN_API\mvnw.cmd -q -B test`: **PASS 100%** (gồm toàn bộ `@SpringBootTest` Testcontainers PostgreSQL 18).
- **Probe P-5 (API mới chạy cục bộ với DB DEV qua `.env` — `evidence/results/p05_dev_api_smoke.txt`) — PASS 100% (2026-12-14):**
  - `HEALTH=UP`, 0 lỗi HTTP 500 trên toàn bộ 4 `poi_id` mẫu (`info_cover`, `id_no_blob`, `two_cover`, `blank_only`).
  - `compact` & `practical_info` (GET/POST): `info_cover`, `id_no_blob` (fallback gallery), `two_cover` (chọn đúng 1 cover) đều trả `file_key` khác rỗng; `blank_only` trả `cover: null`; nhãn `business_sector_label` & `business_category_label` khác null đầy đủ.
  - `features`: 5/5 phần tử không có cover rỗng (`blank_nonnull_cover=0`), nhãn đầy đủ.
  - `amenities` (`00019fdf-...`): `vi` → `"Tiện ích không gian"` / `"Bãi đỗ xe ô tô"`; `en` → `"Space & Services"` / `"Car Parking"`; `ja` (vắng) fallback về `vi`; `cat_grp=facilities`; `has_service_flags=False`.
- **Bước 10.6c (User push `develop` & ghi B-3 SHA + ADO build number) — PASS (2026-12-14):** Đã push `696d52c..539c8af` (`develop`) lên `data-serving-service`; ADO **`BUILD #20261214.1` SUCCEEDED** (image `data/data-serving-service:20261214.1`, deploy DEV thành công). Đã ghi B-3 vào `handoffs/d13-phase-b-inputs.md` (`COMPLETE`) và đóng cổng `gates.runtime: pass`.
