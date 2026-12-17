# data-serving-service

Spring Boot read-only API over PostgreSQL schema `apps` (`srv_poi_info`, `srv_poi_multi_lang`, `srv_poi_amenity`, `srv_poi_media_gallery`, `srv_poi_review`, `srv_poi_legacy_id_map`). Root `AGENTS.md` applies first; this file adds the API rules. Stack: Java 26, Spring Boot 4.1.x (`pom.xml`), Spring Data JPA, springdoc, Testcontainers. Imported from ADO repo `data-serving-service` commit `20bca8a` on 2026-11-06.

## Contract

- Columns and types come from gold `lh_vv_gold.dbo.gld_srv_poi_*` (`catalog/tables/gold/*.yaml`) plus PG-only columns (`ingestion_ts` on all tables; `cover_cdn_url`, `cover_file_id`, `cover_blur_hash`, `cover_width_px`, `cover_height_px`, `cover_mime_type` on `srv_poi_info`; `width_px`, `height_px`, `cdn_url`, `file_id`, `blur_hash`, `mime_type` on `srv_poi_media_gallery`, populated by the external CDN uploader and excluded from Fabric Copy Job); primary keys come from NodeSpec `pk` in `lakehouse/nodes/gold/*.py`. `sql/postgres/gld_srv_serve.pg.sql` and `db/generated/srv_poi_tables.pg.sql` are the PostgreSQL DDLs derived from them. Entities and DTOs expose only columns that exist there. `tests/test_srv_poi_serving_contract.py` enforces this.
- Keys: `srv_poi_info(poi_id)`, `srv_poi_multi_lang(poi_id, lang)`, `srv_poi_amenity(poi_id, amenity_group, amenity, lang)`, `srv_poi_media_gallery(media_id, poi_id)`, `srv_poi_review(review_id)`, `srv_poi_legacy_id_map(legacy_poi_id)`. Composite keys use `@IdClass`. Map columns kept from `MAP_COLS` are `legacy_poi_id`, `lang`, `legacy_ingestion_source`, `source_id`, `source_name`, `poi_id`, `poi_id_status`, plus PostgreSQL `ingestion_ts`. `lang` is the language of `legacy_poi_id` (the old-model poi id), not a language stored on the new `poi_id`. The map primary key is the `lgpmain` MERGE key, not a NodeSpec (D-LEGACY-MAP).
- Codes & labels (D-13): `business_sector`, `business_category`, `amenity_group`, `amenity`, `category_group` are returned verbatim as codes. Labels come only from stored `*_label` columns (`srv_poi_multi_lang.business_sector_label`/`business_category_label` with `effectiveLang` -> `vi` fallback; `srv_poi_amenity.*_label` with `requested lang` -> `vi` -> `en` -> lexicographically smallest `lang` fallback). Missing labels are JSON `null` (never substitute a code).
- Cover selection & gallery CDN filter (D-04/D-26 + 20261216-add-cdn-url-media-gallery): never return a cover or gallery item with null/blank `cdn_url` (never expose `blob_url` or `cover_blob_url` in responses). `compact`, `features`, and `practical_info` (GET/POST) check `srv_poi_info.cover_cdn_url` first (ignoring `cover_id`/`cover_blob_url` alone), then fall back in one batch to `srv_poi_media_gallery` (live, active, `is_cover = true`, non-blank `cdn_url`, ordered by `display_order ASC NULLS LAST, media_id ASC`). All 7 cover fields (`id` = `file_id`/`cover_file_id`, `media_id` = `media_id`/`cover_id`, `cdn_url`, `blur_hash`, `width_px`, `height_px`, `mime_type`) always come from the same row. `GET /gallery` returns only active, non-deleted rows with non-blank `cdn_url`.
- Resolution: id `x` becomes `srv_poi_legacy_id_map.poi_id` only when `legacy_poi_id = x`, `poi_id_status = 'OK'`, `poi_id` is not null, and no `srv_poi_info` row has `poi_id = x` (deleted or not). Otherwise `x` stays `x`. The predicate text is `HIT_RULE` once. `RESOLVE_SQL` uses `HIT_CTE`. The practical-info page uses `HIT_LANG_CTE`, which is the only select list that reads `lang`.
- `poi_id` never includes language. `srv_poi_review` has no `source` or `lang` (D-10 of task `20261106-agent-system-unify-api`). `srv_poi_review.source_name` is the gold literal `google` (D-3 of task `20261112-poi-destination-name-api`, superseding D-10 for `source_name` only).
- Read-only: no writes, `spring.jpa.hibernate.ddl-auto: none`, no Flyway, no DDL at runtime. The schema and tables are created by the data side with the repo DDL.
- Query schema `apps` only. Never join to `public`, `poi_mgmt`, `destination_mgmt`, or `admin_ref`.
- Every list endpoint is paginated (`size` ≤ 100). Filters go through `PoiSpecifications`, except fixed native SQL with bound parameters in `SrvPoiInfoRepository` (`findFeatureIds`, `countFeatures`) and `SrvPoiLegacyIdMapRepositoryImpl`. There, ORDER BY comes only from enum constants. Id lists bind as one `text[]` with `= ANY`; never `@>`, never `IN` over 100 ids. Never concatenate request values into JPQL or SQL.
- Responses use `ApiResponse` / `PageResponse`; errors go through `GlobalExceptionHandler`; `lang` resolves through `LanguageResolver`.
- Do not log or return `email`, `phone`, or `author_name` beyond the fields a DTO already exposes. Test fixtures are synthetic.
- `/api/v1/pois/**` requires `Authorization: Bearer <token>` equal to `POI_API_BEARER_TOKEN` (SHA-256 + constant-time compare, `config/SecurityConfig`). Missing or blank config returns 401 on every POI call; the app still starts. Other paths, including `/actuator/health`, `/v3/api-docs`, and `/swagger-ui.html`, stay anonymous. The 401 body is the `ApiResponse` envelope with `meta.error_code=ERR_UNAUTHORIZED`, written by `common/web/BearerTokenAuthenticationEntryPoint`. Never log or echo the token.

## Layout

`src/main/java/vn/visitvietnam/dataserving/`: `api/` + `api/dto/`; `service/` + `service/util/`; `domain/entity/` + `domain/repository/`; `common/` envelope, exceptions, filters; `config/`. Tests mirror the tree. `@WebMvcTest` needs no Docker; `@SpringBootTest` uses `TestcontainersConfiguration` (`postgres:18-alpine`, init scripts `db/00_create_schema_apps.sql` then `gld_srv_serve.pg.sql` from `../../sql/postgres` via Maven test resources). Tests use the fixed token in `src/test/resources/application.yml`; tests import `SecurityConfig` in `@WebMvcTest`.

## Commands

- Tests: `mvnw.cmd -q -B test` (POSIX `./mvnw -q -B test`). Needs JDK 26 and a running Docker daemon.
- Package: `mvnw.cmd -q -B package`. Image: `docker build -t data-serving-service .`
- Local run: copy `.env.example` to `.env` and fill `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POI_API_BEARER_TOKEN` (e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`), then `docker compose up -d`. Service on `8080`, PostgreSQL on `${POSTGRES_PORT:-55432}`. Apply the DDL once: `psql -c "CREATE SCHEMA IF NOT EXISTS apps"` then `psql -v ON_ERROR_STOP=1 -f ../../sql/postgres/gld_srv_serve.pg.sql`.
- Health: `GET /actuator/health`. OpenAPI: `/v3/api-docs`, `/swagger-ui.html`.

## Environment variables

`POSTGRES__DP_POI__URL`, `POSTGRES__DP_POI__HOST`, `POSTGRES__DP_POI__PORT`, `POSTGRES__DP_POI__DBNAME`, `POSTGRES__DP_POI__SSLMODE`, `POSTGRES__DP_POI__USERNAME`, `POSTGRES__DP_POI__PASSWORD`, `HIKARI_MAX_POOL_SIZE`, `HIKARI_MIN_IDLE`, `SERVER_PORT`, `LOG_LEVEL`, `OPENAPI_GATEWAY_URL`, `POI_API_BEARER_TOKEN`. Compose: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT`, `POI_API_BEARER_TOKEN`. Kubernetes: `k8s/configmap.yaml` carries an empty placeholder; the deploy pipeline injects the real value, preferably from a Secret. Provision the token to callers before deploying a build that enforces it. Values live only in the environment or an ignored `.env`; never in the repository, never in a prompt or task artifact.

## Local database for agents

The read-only PostgreSQL MCP server configured in `.agents/mcp_config.json` reads `VV_SERVING_PG_URL` from the OS environment. Point it at the compose database only. A DEV or production database needs the user's explicit approval for that run, as for Fabric probes.

## Review and verification

`python -m agent_kit verify` runs the `java_maven` lane for Java changes here and fails without JDK 26 or Docker. Reviewers routed by `agent-kit.yaml`: `api-contract-reviewer`, `app-security-reviewer`, `jpa-performance-reviewer`. Runtime proof: user-run `docker compose` smoke in `runtime-runbook.md`.
