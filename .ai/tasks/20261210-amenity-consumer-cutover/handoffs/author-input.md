# Author input (`run-author --kind model`)

## User request, verbatim (2026-12-10)

"cutover bước 5–8 của docs/context/master-data-amentity/amenity_design.md mục 11: sửa mọi consumer ở mục 9 "Consumer phải sửa" để đọc slv_ref_dictionary_amenities (lọc is_category), đổi khóa và cột slv_poi_amenity, gld_srv_poi_amenity, apps.srv_poi_amenity, gld_init_srv_poi_amenity; thêm business_category_code ở slv_poi_entity_non_enrich, gld_enr_poi_info, gld_srv_poi_info, apps.srv_poi_info; bật hai edge inactive của T1; chạy lại hai notebook legacy; gỡ ref_dictionary_amenities, ref_dictionary_place_type sau cùng."

"p02_v7_gold_to_apps.md chưa cần ngay, tôi sẽ cung cấp trong task xử lý API."

## What the model must cover

- Entities after cutover: `slv_ref_dictionary_amenities` (input only, owned by T1, unchanged), `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `lh_vv_gold.dbo.gld_srv_poi_amenity`, `lh_vv_gold.dbo.gld_init_srv_poi_amenity`, `lh_vv_gold.enr.gld_enr_poi_info`, `lh_vv_gold.dbo.gld_srv_poi_info`, `lh_vv_gold.dbo.gld_init_srv_poi_info`, `apps.srv_poi_amenity`, `apps.srv_poi_info`; removed: `ref_dictionary_amenities`, `ref_dictionary_place_type`.
- For each: grain, key, full column list with type and nullability (current runtime -> target), columns dropped/added, owning node and pipeline, lineage, which `is_category` rows it reads.
- Amenity grain/key (`poi_id`, `enum_group_code`, `enum_code`, `lang`) per §9; aggregation of two raw values to one row per `lang` (§8).
- `business_category_code` / `business_category` rules: match, D-92 fallback, D-97 sector label (one row per (`business_sector_code`, `lang`), aggregated before the join), other-language labels (§8).
- Legacy rows: `gld_srv_poi_amenity`, `gld_srv_poi_info` and their `gld_init_*` copies carry `load_origin` and legacy rows written by `NB_SETUP_LEGACY_GOLD_POI` / `NB_SETUP_GLD_INIT_LEGACY_POI` (P03: gold 122848 rows vs silver 42552). Model how legacy rows get the new key/columns (§9 row for the two legacy notebooks).
- Edge rows (ids 63, 66 off; 130, 131 on) and `wm_e__` rows per target, from P03 (1a), (1b).
- Runtime columns that the repo DDL does not show: `gld_srv_poi_info` has `old_address`, `price_level`, `price_min`, `price_max`, `load_origin`; repo `apps.srv_poi_info` lacks them. Record as fact, do not resolve.

## Read

- `docs/context/master-data-amentity/amenity_design.md` §7, §8, §9, §11
- `.ai/tasks/20261210-amenity-consumer-cutover/request.md`
- `.ai/tasks/20261210-amenity-consumer-cutover/decision.md` `## Quyết định hiện hành` (EV-V5, EV-V7, EV-P03, D-04)
- `.ai/tasks/20261210-amenity-consumer-cutover/evidence/results/p03_state.txt` (runtime columns, edges, `wm_e__`, counts)
- `.ai/tasks/20261210-amenity-consumer-cutover/evidence/results/p01_v5.txt`, `p02_v7.txt` (summaries only)
- `.ai/tasks/20261208-amenity-policy-master-ingest/model-design.md` (`slv_ref_dictionary_amenities` entity; do not change it)
- `.ai/tasks/20261208-amenity-policy-master-ingest/evidence/results/r04_step4_compare.md` sections h5, h5', Duyệt
- `docs/context/mapping_gld_srv_poi_amenity.md`, `docs/context/mapping_gld_srv_poi_info.md`
- `sql/postgres/gld_srv_serve.pg.sql` (`apps.srv_poi_info`, `apps.srv_poi_amenity` blocks)
- `notebooks/NB_CREATE_DDL.ipynb` via `python scripts/vv.py show` only for the named tables

## Constraints

- Do not change design-lock decisions D-01..D-97 or T1 decisions; cite them.
- `services/data-serving-service` is out of scope (T3). The Copy Job write mode, key columns, mapping, and PostgreSQL dependants are unknown (D-04): list them in `## Conflicts and questions` as blocking for the `apps` step; do not assume them.
- `apps` keeps its PostgreSQL-only `ingestion_ts` (existing exception D-3 of `20261116-srv-poi-info-is-active`).
- `poi_id` never includes language (`AGENTS.md` §7).
- No DDL files, no code, no runbook. Model only.
- Open points (e.g. whether `gld_srv_poi_info` needs recreate or `ADD COLUMN`, whether `gld_enr_poi_info` keeps `slv_poi_amenity` as input) go to `## Conflicts and questions` for the Architect.
