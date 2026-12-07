# Author input — model

Task: `20261204-amenity-place-type-design-lock`. Kind: `model`. Output: `model-design.md` (English; identifiers, paths, status tokens in English). Documents only (D-02): no notebooks, DDL files, pipelines, SQL files, portal schema, or UI.

## Locked input (by ID; do not restate or reopen)

- `decision.md` -> `Quyết định hiện hành`: D-01..D-65 are locked. Where `proposal.md` differs from `decision.md`, `decision.md` wins (notably D-34, D-35, D-40, D-41, D-51, D-52, D-57, D-58, D-61, D-65).
- `proposal.md` §1, §4–§6 by section only as needed. `problem-analysis.md` H2 for consumers; D-54 adds the missed ones.
- Evidence: `evidence/results/raw_amenity_place_type_forms.md` §Facts (F-01..F-09) only.
- Drafts: `docs/context/master-data-amentity/amenity_design.md`, `policy_design.md` (47 KB: read by section).
- Data: the 11 sector JSON files in `docs/context/master-data-amentity/amentity/` and `amentity/business_category_gg.json` (`_meta`, `sectors`, `business_category`, `gg_type_map`).
- Current dictionaries: `notebooks/NB_SETUP_POI_AMENITY.ipynb` (DDL and seed of `ref_dictionary_amenities`), `NB_SETUP_POI_ENTITY.ipynb` (`ref_dictionary_place_type`), `NB_SLV_POI_AMENITY.ipynb` cell `d1amenmatch` (`FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`). Naming: `docs/context/02_NAMING_CONVENTION.md` §1–§2. Invariants: `AGENTS.md` §7.

## Required model parts

1. Column-level design (name, type, NULL, key, source/derivation) for portal PostgreSQL `amenity` (D-03, D-08, D-27, D-34, D-35, D-45, D-46, D-57), `amenity_map_source` (D-04, D-43, D-44), `policy` (D-13, D-15, D-24, D-31, D-47, D-55, D-57). Include PK, UNIQUE, FK (if any), defaults, `amenity_hash` / `policy_hash` formula.
2. Business key of `amenity_map_source` (which columns are UNIQUE; whether `enum_map_value` is unique per `source`, `map_type`, sector). State what D-60 (one google type merged into an existing enum) and D-64 (sector filter) require of that key.
3. Bronze `lh_vv_bronze.dbo.brz_pm_amenity`, `brz_pm_amenity_map_source`, `brz_pm_policy` (D-36, D-56, D-63): columns, types after Copy Data Activity, technical columns (load time, pipeline run id, watermark), write mode.
4. Silver L1 `slv_pm_amenity`, `slv_pm_amenity_map_source`, `slv_pm_policy` (D-38, D-39): 1:1 columns, technical columns, key (all versions kept).
5. `lh_vv_silver.dbo.slv_ref_dictionary_amenities` and `slv_ref_dictionary_place_type` (D-10, D-40, D-42, D-44, D-45): grain, key, columns, latest-version rule from L1, multi-language shape, and the column mapping old -> new for every column consumers read today.
6. New grain and key of `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` (D-41, D-58), and their full column lists after the change (D-50, D-65).
7. Column drops on `slv_poi_entity_non_enrich` and `gld_enr_poi_info` (D-14, D-30, D-50, D-65), plus `NB_GLD_SRV_POI_INFO` `ENTITY_OUT_COLS`.
8. Technical columns per layer (portal, bronze, L1, dictionary, downstream), following the repository's current conventions.
9. Google amenity crosswalk (D-52): one table listing every current google row of the `ref_dictionary_amenities` seed and every element of `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` -> target `map_type` (`gg_bool` / `gg_type`, D-43) -> `enum_map_value` (D-04, D-44) -> `enum_code` (D-28). Exclude rows dropped by D-11, D-29, D-33. Rows with no matching JSON enum: mark `NO_TARGET` and raise one grouped user question; do not invent enums.
10. Row counts recomputed from the 11 JSON files and `business_category_gg.json` (D-21): per sector, amenity vs business category (D-35), values × languages = portal `amenity` rows, `amenity_map_source` rows by `source`/`map_type`, `policy` rows. Show the counting rule; reconcile with D-21 (412/419) and D-59 (64 / 300).
11. Consumer impact at column level for every consumer in `problem-analysis.md` H2 and D-54: old column -> new column or dropped.

## Rules

- Follow the drafts and the decisions. Deviate only where they contradict each other, are silent, or are not enough for the implementation task. Each deviation becomes one numbered user question.
- Never infer data characteristics (value sets, null rates, cardinality, raw forms) beyond the JSON files, the seed in the notebooks, F-01..F-09, and the D-21 / D-28 / D-59 counts. Where a design point needs an unknown fact, name the exact fact and probe.
- Platform invariants: separate bronze/silver/gold lakehouses; gold never reads gold; canonical entities in silver; D-05 forbids `slv_pn_`.
- Do not read or reuse artifacts of `20261202-portal-master-amenity-place-type`. Do not read `notebooks_lgc/`.
- Reference context by path and section; do not copy it.
- End with `## Câu hỏi cho người dùng`, numbered Q1..Qn; each with: question, detailed description, example, recommendation.

## User comments (verbatim, opening prompt of this phase)

- "chỉ trỏ tới D-03..D-65 theo ID, không chép lại;"
- "thiết kế mức cột (tên, kiểu, NULL, khóa, nguồn) cho portal amenity, amenity_map_source, policy; bronze brz_pm_*; silver slv_pm_*; slv_ref_dictionary_amenities, slv_ref_dictionary_place_type;"
- "grain và khóa mới của slv_poi_amenity, gld_srv_poi_amenity, apps.srv_poi_amenity (D-41, D-58); các cột bỏ ở slv_poi_entity_non_enrich, gld_enr_poi_info (D-50, D-65);"
- "khóa nghiệp vụ của amenity_map_source; cột kỹ thuật từng tầng;"
- "lập bảng đối chiếu google amenity của D-52 (seed ref_dictionary_amenities và FLAG_MATCH / TYPE_MATCH / JSON_MATCH → gg_bool / gg_type → enum_code);"
- "đếm lại số dòng từ 11 file JSON và business_category_gg.json (D-21);"
- "chỉ lệch khỏi nháp hoặc quyết định khi chúng mâu thuẫn, im lặng hoặc thiếu, và mỗi chỗ lệch thành một câu hỏi cho tôi;"
- "không suy đoán dữ liệu."
