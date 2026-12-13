# Request

## User outcome

1. D-13 (`20261211-d13-label-code-contract`, waiting at STOP S3) receives the Phase B inputs B-1, B-2, B-3 in one handoff from this task, each backed by evidence the user collected on Fabric DEV / PostgreSQL DEV (no guessing).
2. `services/data-serving-service` reads the D-13 contract: `srv_poi_info.business_sector` / `business_category` are codes; labels per `lang` come from `srv_poi_multi_lang.business_sector_label` / `business_category_label`; amenity uses `amenity_group`, `amenity`, `*_label`, `category_group` with key `(poi_id, amenity_group, amenity, lang)`. `T3_PENDING` excludes in `tests/test_srv_poi_serving_contract.py` are removed once the API reads the new columns.
3. Cover: every API ignores a cover whose `blob_url` is empty; compact and feature APIs take the cover from `srv_poi_info` when `cover_blob_url` is non-empty, otherwise from the gallery (only images with `blob_url`) (D-04, user 2026-12-14 "Info trước, rồi gallery"); when the gallery holds two live covers for one POI, the API picks exactly one per D-26 (node image first, then legacy).
4. The new API is deployed only at D-13 Phase B step 10.6, after R11-D13 passes.

## Scope

### In scope

- B-1 probe/checklist: Copy Job item name on Fabric DEV, column mapping mode (by name or not), gold-only columns excluded, new amenity key, write mode, whether a full reload of amenity into an empty table works.
- B-2 probe: dependent objects on `apps.srv_poi_amenity`, `apps.srv_poi_info`, `apps.srv_poi_multi_lang` with DROP / re-CREATE statements; must match D-13 P04.
- B-3: build/tag identifier of the API build that reads the new columns (produced by this task).
- API changes in `services/data-serving-service` (entities, DTOs, service, repository, tests) and removal of `T3_PENDING` entries.
- Handoff file `handoffs/d13-phase-b-inputs.md` for the D-13 chat.

### Out of scope

- Notebooks, gold DDL, silver, `sql/postgres/gld_srv_serve.pg.sql` contents, and any file of tasks D-13 / cutover / cover. A required gold change stops the task and goes to the user.
- Running Fabric, PostgreSQL or deployments (user only).
- Phase B execution itself (D-13 runbook step 10).

## Acceptance criteria

- B-1, B-2, P04 evidence stored under `evidence/results/` without secrets, connection strings or personal data; if Copy Job does not map by column name, the user is told immediately and D-13 stops (D-15 of D-13).
- Handoff lists B-1..B-3 with evidence paths and the exact DROP/CREATE statements for 10.2 and RB-3.
- API: `mvnw test` green with Docker; `tests/test_srv_poi_serving_contract.py` green with no `T3_PENDING` entry for amenity and multi_lang; `vv.py verify` PASS (maven lane not skipped).
- Cover rules covered by integration tests: empty `blob_url` never returned; two live covers resolve to one per D-26.
- Local runtime smoke (docker compose) recorded in `runtime-runbook.md` before `gates.runtime`.

## Constraints

- EX-MAIN-SACJ: Main = Claude Code `claude-opus-5-5` `medium`; other lanes default.
- No push; commit only on the user's request. No secrets in the repo.
- Deploy order bound to D-13 Phase B 10.6; GATE-102 of the cutover task (merge order with the API change).

## Classification rationale

- Complexity: high. Cross-system (Fabric Copy Job, PostgreSQL `apps`, API), state across D-13 Phase B, cover selection trade-offs.
- Risk: high. Wrong Copy Job mapping or key silently corrupts `apps`; API/schema version skew during the 10.2–10.6 window.
- Architecture: required. More than eight source files in the API; cover selection and code/label resolution change read paths.
- Evidence: required. Copy Job configuration and PostgreSQL dependent objects are only knowable at runtime (D-04 of the cutover task: never assume Copy Job write mode or key).
- Runtime proof: required. Local docker compose smoke, then deploy at D-13 10.6.
- Reviewer routing: `api-contract-reviewer` (api/, dto/, entity/), `jpa-performance-reviewer` (repository, service, entities), `risk-gate` (high risk). `app-security-reviewer` only if config/pom changes.
