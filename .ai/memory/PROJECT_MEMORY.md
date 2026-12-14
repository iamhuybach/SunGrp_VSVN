# Project Semantic Memory (PROJECT_MEMORY.md)
<!-- Strictly bounded durable facts & sharp edges loaded at SessionStart -->
- Always invoke sqlfluff via `python -X utf8 -m sqlfluff` so Vietnamese comments in `.sqlfluff` never raise cp1252 UnicodeDecodeError.
- Never run old `NB_GLD_SRV_POI_INFO` before deploying keep-false retention (`20261212-gld-info-is-active-retention`), as 2609 `LEGACY_INIT` rows hold `is_active = false`.
- In `gld_srv_poi_media_gallery`, choose `is_cover = true` strictly among live rows having a non-null `blob_url` (node first, then legacy).
- Bearer S2S auth is enforced at API Management gateway; `OpenApiConfig` reads `OPENAPI_GATEWAY_URL` from env and never hardcodes DEV gateway hosts.
- Local serving Postgres uses `VV_SERVING_PG_URL` in restricted read-only mode (`apps.srv_poi_*` from `sql/postgres/gld_srv_serve.pg.sql`, no Flyway).
- DEV serving PostgreSQL connection env vars live in git-ignored services/data-serving-service/.env (load in-memory for local API tests with explicit user approval per run; never print, log, or commit secret values).
