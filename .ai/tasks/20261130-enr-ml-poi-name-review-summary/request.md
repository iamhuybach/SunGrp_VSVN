# Request

## User outcome

`lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` carries `poi_name` and `review_summary` from the locked bronze paths, and `lh_vv_gold.dbo.gld_srv_poi_multi_lang` writes those two columns with the google and partner rules below. `review_summary` stays on gold only. The legacy init can carry `review_summary`, and the operator guide matches the locked rules.

## Scope

One task for silver, gold, legacy init, and the context docs. Do not split it.

### In scope

- `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang`, grain unchanged `(poi_id, lang)`.
  - Add `poi_name` STRING from `brz_enrichment_result.data.poi_name`.
  - Add `review_summary` STRING from `brz_enrichment_result.data.review_summary`.
  - Writer: `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV`, `event_type` LANG.
  - Current DDL and an idempotent patch live in the DDL notebook already used for this table (`NB_CREATE_DDL`, `NB_SETUP_INITIAL_DDL`).
- `lh_vv_gold.dbo.gld_srv_poi_multi_lang`, notebook `NB_GLD_SRV_POI_MULTI_LANG`. Match the source with `lower(trim(source_name))`, the same partner test the notebook already uses.
  - `poi_name` when `source_name` is google: `slv_enr_poi_info_multi_lang.poi_name`.
  - `poi_name` when `source_name` is partner: `slv_pn_business_service_i18ns.name` when trim still leaves a value. When that name is null, empty, or there is no i18n row for the same `(poi_id, lang)`, use `slv_enr_poi_info_multi_lang.poi_name`. On P2, no silver row for that key means the fallback is null.
  - `review_summary` when `source_name` is google: `slv_enr_poi_info_multi_lang.review_summary`.
  - `review_summary` when `source_name` is partner, including P2: null. Do not read silver `review_summary`.
  - `source_name` null or any value other than google and partner: stop with `USER_DECISION`. Do not apply the google rule.
- `review_summary` exists only on gold. Do not add it to `sql/postgres/gld_srv_serve.pg.sql`, entities, DTOs, or the API. If a contract test requires every gold column to be copied to PostgreSQL, keep `review_summary` in the gold-only column group.
- `load_init`:
  - `review_summary` is part of the `LEGACY_INIT` load in `NB_SETUP_LEGACY_GOLD_POI` and of `docs/context/mapping_legacy_gold_to_gld_srv.md`, section `gld_srv_poi_multi_lang`.
  - The runbook records a Fabric DEV rerun of that init. Insert only new keys and update only rows with `load_origin = LEGACY_INIT`. Do not modify pipeline rows. The agent does not run Fabric.
  - D-01, user 2026-11-30: `review_summary` comes from `ai_enriched_poi.ref_review_summary`. That column name is not in the repository. Do not invent its type, nullability, or grain. The probe `probe_legacy_ref_review_summary.py` must land before model design uses it.
- Context docs, updated in this task before review: every context file that describes columns or rules of `slv_enr_poi_info_multi_lang`, `gld_srv_poi_multi_lang`, or the `LEGACY_INIT` load of this gold table. Required: `mapping_gld_srv_poi_multi_lang.md`, `mapping_legacy_gold_to_gld_srv.md`, `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV.md`, and the matching sections of `03_OPERATOR_GUIDE.md`. Also `01_DATA_MODEL.md` where these tables appear, and `CTRL_TABLES_CONTEXT.md` where it states the enrichment registry column count and paths.

### Out of scope

- `services/data-serving-service`.
- `docs/poi-serving-api/`.
- Notebook or DDL edits before the evidence, model, and architecture gates this request requires.
- A second task for silver, gold, init, or docs.
- Invented columns, keys, grain, or legacy fields.

## Acceptance criteria

- Silver has both columns, and the LANG writer reads the two locked paths.
- Gold `poi_name` and `review_summary` follow the four google/partner rules above, including P2 and a missing i18n row.
- PostgreSQL and the API stay unchanged because of `review_summary`.
- `LEGACY_INIT` can carry `review_summary`, and the runbook has the init rerun step.
- The context docs listed above match the locked rules.
- `python scripts/vv.py verify 20261130-enr-ml-poi-name-review-summary` is PASS before review.

## Constraints

- Business reason: gold multi-lang currently writes `poi_name = NULL`. The per-language name and review summary come from enrichment. A partner name prefers the i18n translation.
- JSON paths `data.poi_name` and `data.review_summary` are locked.
- Do not invent a type, nullability, key, grain, or legacy source field.
- Fast lane does not apply: this changes behavior and columns across more than two files.

## Classification rationale

- Complexity: `medium`. The change adds columns and replaces the gold `poi_name` null write across the enrichment extract, the gold recompute, the legacy init, DDL, tests, and context docs. Signals: `data_model_change`, `data_evidence_required`, `runtime_proof_required`.
- Risk: `medium`. The behavior change is bounded. The existing LANG event-order predicate and the existing `LEGACY_INIT` insert/update predicate stay in place. New values are nullable strings. Rollback is the notebook and DDL revert. This is not fast lane (`complexity=low`, `risk_level=low`, no behavior change, at most two files).
- Architecture: required. The value crosses bronze JSON, silver, and gold, and the scoped source set is more than eight files. `data_model_change` also requires `model-design.md` before the Architect. Grain stays `(poi_id, lang)`.
- Evidence: required. `payload-shape.md` of `20261116-enr-lang-destination-from-bronze` lists `poi_name` and `review_summary` as keys only and says it does not assert types or nullability. No result file in that task counts either path. Type and null stay unresolved until the probe in this task.
- Runtime proof: required for the Fabric DEV `LEGACY_INIT` rerun. The agent does not run that step.
- Reviewer routing: `sql-data-reviewer` (Spark SQL and Delta MERGE, joins, types, grain), `spark-runtime-reviewer` (Fabric notebook and Delta write), `state-correctness-reviewer` (CDC MERGE durability and the rule that init does not update pipeline rows). Not `fabric-pipeline-reviewer` (no pipeline JSON). Not `api-contract-reviewer`, `app-security-reviewer`, or `jpa-performance-reviewer` (no API, entity, DTO, or PostgreSQL change). Not `risk-gate` (`risk_level` is `medium`).
