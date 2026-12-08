# Author input — model (amendment run 3, review round 1 remediation)

Task: `20261204-amenity-place-type-design-lock`. Kind: `model`. Output: the full amended `model-design.md` (English; identifiers, paths, status tokens in English). Documents only (D-02).

## Purpose

Review round 1 (`reviews/round-1.md`, SQL-001 P1) led the user to merge the two dictionary tables into one (D-96) and to fix the sector-label rule of the unmatched-place-type fallback (D-97). Amend `model-design.md` so it matches `decision.md` → `Quyết định hiện hành` D-01..D-97. Keep the existing structure and every still-true section. Do not reopen a locked decision; `decision.md` wins over the old text.

## Locked input (by ID; do not restate or reopen)

- `decision.md` → `Quyết định hiện hành`: D-01..D-97, all locked; no open point. Edited this phase: D-40, D-42, D-91, D-92. New: D-96, D-97.
- `reviews/round-1.md` §3 (SQL-001, SQL-002) for the failure being fixed.
- `architecture.md` §3, §5, §6.2 still describe two dictionaries; where they conflict with D-96 / D-97, the ledger wins. The Architect re-runs after this lane.
- Evidence: `evidence/results/raw_amenity_place_type_forms.md` §Facts (F-01..F-11, P-01d) only.

## Required changes

1. One dictionary `lh_vv_silver.dbo.slv_ref_dictionary_amenities`, node `NB_SLV_REF_DICTIONARY_AMENITIES` (D-96). Remove `slv_ref_dictionary_place_type` and `NB_SLV_REF_DICTIONARY_PLACE_TYPE` everywhere (entities, lineage, edges, consumers, cutover).
2. Grain: one active map row × one `lang`. Key (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`) (D-91 a as edited).
3. Columns: `is_category` (boolean, node computes `enum_group_code` in the D-35 set; the D-35 set lives only in this node); one raw column `enum_map_value` (no `place_type`); one label column `enum_label` (no dictionary `business_category`); every row carries `business_sector_code`, `business_sector`, `category_group_code`, `category_group`, `amenity_group`, `enum_map_id`, `amenity_id`, `row_hash`, `created_at`, `updated_at`, `deleted_at`. Give the full column table and the old-column → new-column table for both legacy `ref_dictionary_*` tables.
4. Consumers: `NB_SLV_POI_ENTITY_NON_ENRICH` reads `is_category = true` and maps `enum_label` (`lang = 'en'`) to entity `business_category`; partner path from `category_group_code` / `enum_group_code` (D-80, D-84, D-94). `NB_SLV_POI_AMENITY`, `NB_SETUP_GLD_INIT_LEGACY_POI`, `NB_SETUP_LEGACY_GOLD_POI` read `is_category = false` (D-77).
5. Unmatched place type fallback (D-92 + D-97): sector label for (`business_sector_code`, `lang`) = `min(business_sector)` over every dictionary row with that pair (both `is_category` values); exactly one row per pair; deterministic across reruns. Add a dictionary-node `qg_json` metric counting (`business_sector_code`, `lang`) pairs with more than one distinct `business_sector`.
6. Edges in `PL_VV_TRANS_SLV_TO_ENR_15M`: `slv_pm_amenity` → dictionary, `slv_pm_amenity_map_source` → dictionary, dictionary → `slv_poi_entity_non_enrich`, dictionary → `slv_poi_amenity`.
7. Row counts: one dictionary total. Rebuild it from the components behind the old 1,134 and 1,302 totals and show the arithmetic; do not invent new counts.
8. Quarantine rules (one `gg_type` → more than one place type; one partner value → more than one `enum_code` in a sector and `enum_group_code`) now apply to `is_category = true` rows of the merged table; state that explicitly.
9. Bring forward items Main already applied in the design file but `model-design.md` still lacks: `business_category_code` on `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info`; `business_category_vi` dropped (D-95); `classification` fallback path (D-94); Q1–Q4 answered (remove them).
10. Replace `## Conflicts and questions` and `## Câu hỏi cho người dùng` with what is still unresolved after D-97. If none, write "None" under both. Any new conflict becomes one numbered question (question, description, example, recommendation).

## Rules

- Never infer data characteristics beyond the JSON files, F-01..F-11 and the ledger counts.
- Do not read `notebooks_lgc/` or artifacts of `20261202-portal-master-amenity-place-type`.
- Reference context by path and section; do not copy it.

## User comments (verbatim, this phase)

- "SQL-001 là phần xử lý trên Fabric ? Phần này có nên gộp 2 bảng ref làm 1 không"
- Answers: table name "slv_ref_dictionary_amenities (Recommended)"; classification column "giống recommended những đổi tên cột thành is_category"; columns "enum_map_value + enum_label (Recommended)"; label rule "Union hai từ điển, min()"; process "Chạy lại Author model + Architect".
