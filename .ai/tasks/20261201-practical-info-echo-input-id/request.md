# Request

## User outcome

Practical info response echoes the client input id in `data.id` and adds `data.poi_id` (the resolved `apps.srv_poi_info.poi_id` that `data.id` returns today). Applies to `GET /api/v1/pois/{id}/practical_info` and `POST /api/v1/pois/practical_info`. No other endpoint changes.

## Scope

### In scope

- `PoiPracticalInfoResponse`, `PracticalInfoProjection`, `PracticalInfoQuery`, `PoiService` (getPracticalInfo, searchPracticalInfo, assemble, buildPracticalInfo), `SrvPoiLegacyIdMapRepositoryImpl` (HIT_CTE, ID_SET, findPracticalInfoPage).
- `docs/context/api-mapping/practical_info.md`, `practical_info_list.md`.

### Out of scope

- New columns, tables, keys in apps or gold; schemas other than apps; notebooks; `timeParserPolicy`; resolve rule OK / NOT EXISTS; other endpoints.
- Guessing lang by splitting `legacy_poi_id`.

## Agreed behavior

1. Several input ids resolving to one POI return one element per distinct input id. Each legacy input id takes `apps.srv_poi_multi_lang` fields (description, time_to_spend, cost, best_time) by that legacy id's own lang. A new `poi_id` in the list takes the request lang (query `lang`, then Accept-Language, then `vi`). Missing lang row keeps the existing `vi` fallback.
2. `poi_name` only (no ids): no input id; `id` = `poi_id` = found poi_id; one element per poi_id; multi_lang by request lang.
3. `ids` + `poi_name`: union. Name-only row whose id is not in ids -> item 2. Row matching an input id -> item 1, no extra name element.
4. Unresolved id, deleted POI, or source-filtered POI: drop the element. An input id that is already `srv_poi_info.poi_id` is never mapped. Duplicate input ids count once. `required_fields` gains key `poi_id`. `sort_field=id` sorts by new poi_id, ties by input id ascending. `page`/`size` count response elements.

## Acceptance criteria

- legacy-1 and legacy-2 -> poi-new with different langs: two elements, ids legacy-1/legacy-2, poi_id poi-new, four multi_lang fields by each legacy's lang.
- List with legacy (vi) and poi-new: two elements; legacy by its lang, poi-new by request lang.
- POST poi_name only: id and poi_id equal the found poi_id.
- POST ids + poi_name: id-matched per item 1, name-only per item 2.
- GET single id: id = path id, poi_id = resolved id; legacy path id -> multi_lang by that legacy's lang.
- Existing API tests valid under new contract; maven lane PASS with Docker running.

## Constraints

- API follows gold. Do not invent a column, table, or key. `lang`, `legacy_ingestion_source`, `source_id`, and `source_name` already exist on `apps.srv_poi_legacy_id_map` (user DDL 2026-12-01 and gold `MAP_COLS`). Nothing outside schema apps.

## Classification rationale

- Complexity: medium. DTO contract, service assemble and paging SQL grain change.
- Risk: medium. HTTP contract meaning of `data.id` changes.
- Architecture: required (HTTP contract change); fast lane not applicable.
- Evidence: none yet; blocked earlier by missing lang source (see decision.md).
- Runtime proof: user runs docker compose per runtime-runbook.md after implementation.
- Reviewer routing: api-contract-reviewer (dto, mapping); jpa-performance-reviewer (practical info page SQL grain); app-security-reviewer only if diff touches common/web, config, yml, pom, Docker.
