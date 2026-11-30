# Request

## User outcome

After the legacy gold init, the current rows loaded from the old gold model match the new gold model and are complete, and the INIT rows agree across the new gold tables.

## Scope

### In scope

- Read-only counts for `gld_poi_legacy_id_map` and live `LEGACY_INIT` rows on `gld_srv_poi_info`, `gld_srv_poi_multi_lang`, `gld_srv_poi_review`, `gld_srv_poi_amenity`, and `gld_srv_poi_media_gallery`.
- Key coverage against current `poi_master` and `poi_review` in `sgr_visitvn_prd_batch`.
- Direct-copy field equality for names, source, address and price, multi-lang text, story, local tips, and review fields. The expected value follows `NB_SETUP_LEGACY_GOLD_POI` and `docs/context/mapping_legacy_gold_to_gld_srv.md`.

### Out of scope

- Rewriting init, notebooks, DDL, or pipelines.
- Re-deriving `operating_hours`, `holiday_exceptions`, amenity dictionary matches, or media JSON payloads.
- Time travel to a previous init pin. The comparison uses the tables as they are now.

## Acceptance criteria

- Two read-only probes exist under `evidence/probes/`. Each states the environment, the pass/fail counts, and where to paste results.
- A result is PASS only when every fail metric in that probe is 0. Informational metrics are reported and do not fail the probe.
- No notebook or pipeline is executed by Main. The user runs the probes in Fabric DEV.

## Constraints

- Old gold is `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. New gold is `sgr_visitvn_dev.lh_vv_gold.dbo`. Use fully qualified names.
- Value equality applies to live `load_origin = 'LEGACY_INIT'` rows. A pipeline-owned row (`load_origin` null) counts toward key coverage only.
- Samples are at most 50 rows and contain only keys. No names, addresses, phone numbers, emails, or review text.
- No commit unless this turn asks for one.

## Classification rationale

- Complexity: medium. Several grains and the init conflict rules, across two workspaces. No write path.
- Risk: low. Read-only checks, no behavior change.
- Architecture: not required. No grain, key, ownership, or notebook change.
- Evidence: required. Completeness and equality depend on current Fabric data.
- Runtime proof: not required. There is no deployment to prove.
- Reviewer routing: none until a later change edits SQL or notebooks.
