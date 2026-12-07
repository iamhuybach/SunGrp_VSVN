RESULT: PASS

## Main brief

### Decision

- PASS. One no-Spark master pipeline: Copy portal → `brz_pm_*` (append, `updated_at >= max − 10 min`) → `slv_pm_*` (full overwrite from bronze). Watermark is derived from `slv_pm_<t>`, not stored in ctrl.
- The two dictionaries are `RECOMPUTE` nodes inside `PL_VV_TRANS_SLV_TO_ENR_15M`; they own latest-version selection, `is_active` filter, the (`enum_group_code`, `enum_code`) join, the D-35 split, and quarantine of bad map rows.
- Deactivation propagates by the existing soft-delete chain; no DROP.
- Six user questions (full document §18) gate specific paragraphs only. `business_category_gg.json` needs no further edit.
- Recomputed totals: `amenity` 336 values / 1,008 rows; `amenity_map_source` 812 (254 + 300 + 216 + 42); `policy` 168 / 504; dictionaries 1,134 and 1,302 rows.

### Invariants Main must preserve

- Fabric generates no master key or hash; IDs and hashes are carried as read (D-08, D-83).
- `brz_pm_*` append-only; `slv_pm_*` = same rows and columns as bronze, all versions, no business rule (D-38, D-74).
- Latest version, `is_active`, and the join on (`enum_group_code`, `enum_code`) appear only in the dictionary build (D-66). No text says "map by `enum_code`" alone.
- Downstream amenity key written everywhere as (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `amenity_raw` and `service_flags` absent (D-70, D-65).
- Sector filter: partner lookups and google amenity lookups; NULL-sector POI matches nothing; google place type lookup unfiltered (D-64, D-69).
- Unmatched raw value writes no row and is logged (D-48, D-87).
- No rejected option appears as a parallel design: no `amenity_i18n`, no four policy tables, no `deleted_at` / `row_hash` / `ingestion_ts` / `enum` on portal `amenity`, no Copy Job, no `brz_portal_*`, no old dictionary names as targets.
- Sector code spelled `accommodation`; the file name `accomodation.json` and folder `amentity` stay as spelled (D-18).
- Points pending §18 answers are not written as locked.
- Only the two design files and task artifacts change.

### Edit list

| # | file | anchor | change | done-when |
|---|---|---|---|---|
| A1 | `docs/context/master-data-amentity/amenity_design.md` | title + intro (L1–L4) | Retitle to amenity and place type master data; fix JSON path to `docs/context/master-data-amentity/amentity/`; add `business_category_gg.json` as second seed input | No `amentity 2/`; both inputs named |
| A2 | same | `## 1. Mô hình` | Replace with boundary table: portal tables → `brz_pm_*` → `slv_pm_*` → two dictionaries → consumers, with owner and writer per layer (full doc §4) | Each layer has table names, owner, writer |
| A3 | same | `## 2. Phạm vi lấy từ file` | Keep key rules; exclusions per D-67 (`other.json`, `supported_languages` not loaded), D-29, D-33, D-32; counts from full doc §5; D-35 place type groups; `public_poi` (D-61) | Totals 336 / 1,008; no 412, 416, 1236 |
| A4 | same | `## 3. Bảng amenity` | One table, grain value × `lang`; columns per `model-design.md` §Columns/Portal with D-34, D-57, D-75; key (`amenity_id`, `lang`), `amenity_hash` (D-03) | Column list matches; types `text` / `timestamptz` |
| A5 | same | `## 4. Bảng amenity_i18n` | Replace with `amenity_map_source`: columns, UNIQUE (`source`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`), three `map_type`, storage of leaf key / google type / JSON enum (D-04, D-43, D-44, D-66) | No `amenity_i18n` in file |
| A6 | same | `## 5. Quy tắc amenity_code` | Rename to `enum_code`; rule = `business_sector_code` + `-` + snake(enum) (D-28); note the two codes shared by `specialty_tags` and `main_cuisine` and why the join uses the group | Examples carry sector prefix |
| A7 | same | new `## 6` Luồng nạp Fabric | Master pipeline steps, derived watermark, overlap, technical columns, reset by `p_full_reload`, commit boundaries (full doc §6.1, §8, §11). Guard paragraph only after Q1; name/schedule after Q2 | Steps 1–4 present; no ctrl watermark row |
| A8 | same | new `## 7` Hai bảng từ điển | Names (D-40), grain, columns from `model-design.md` §Dictionaries, build steps 1–5, gates and quarantine, edges in the 15M flow (full doc §6.2, §12). Key and `category_group_code` after Q4 | Old → new column table present |
| A9 | same | new `## 8` Rule tra cứu | Google place type (`primary_type`, then `types_json`), partner place type path and `vehicle_types` first element (D-80, D-84, D-85), google amenity `gg_bool` / `gg_type`, partner amenity, normalization (D-44), sector filter, dedupe to key. Unmatched fallback after Q5 | Four branches described |
| A10 | same | new `## 9` Bảng hạ nguồn và consumer | Downstream columns and consumer list from `model-design.md` §Downstream tables, §Consumer impact, with D-50, D-54, D-70, D-71, D-77, D-78, D-82 | Every consumer of D-54 listed |
| A11 | same | new `## 10` Vận hành | Deactivation chain (D-45), partial-failure table, observability metrics (full doc §12, §13), security (§14) | Table present |
| A12 | same | new `## 11` Cutover và rollback | Eight-step order, API dependency, rollback, `[VERIFY]` list V1–V7 (full doc §15, §17) marked as implementation-task work | Steps and list present |
| A13 | same | `## 6`–`## 8` samples (old) | Renumber; rename columns; merge code and label samples into one-table samples; add D-81 values, one `amenity_map_source` sample per `map_type`, google crosswalk reference (D-68, D-79, D-86) | Samples use new column names only |
| A14 | same | `## 9. Lưu ý` (old) | Keep still-true notes; add seed assertions (full doc §17), Portal backlog lists of D-87 (18 leaf keys from F-03; 196 types from the P-01 raw output), items left to later tasks (API D-17, `gld_srv_poi_policy` D-26, hash owner D-83) | Both backlog lists complete |
| P1 | `docs/context/master-data-amentity/policy_design.md` | intro + `## 1. Mô hình` | One table `policy`, grain `policy_code` × `lang`, key (`policy_id`, `lang`), `policy_hash` (D-47, D-72); fix JSON path | No `policy_field`, `policy_enum` table names |
| P2 | same | `## 2. Phạm vi lấy từ file` | Keep scope; state `operating_hours`, `holiday_exceptions`, `f_n_b.menu` are out (D-15); 168 values / 504 rows | Counts 168 / 504 |
| P3 | same | `## 3`–`## 6` (four tables) | Replace with one column table: `model-design.md` §Columns/Portal `policy` rows + D-55 (`enum`, `sort_order`), D-57, D-72, D-75; dropped columns of D-15 not listed | No `data_type`, `item_type`, `is_required`, `is_repeated`, `has_enum`, `default_value`, `format`, `validate_regex` |
| P4 | same | `## 7. Quy tắc policy_code` | D-24 (field without enum: `group_policy_code` = `policy_code`), D-31 (enum field) | Both cases with example |
| P5 | same | `## 8`–`## 10` samples | Rewrite to the single table; fix the three stale section references (D-22) | No reference to removed sections |
| P6 | same | new section Luồng nạp Fabric | `brz_pm_policy` → `slv_pm_policy`, same pipeline; stops at L1; `gld_srv_poi_policy` is a future consumer (D-26); refer to `amenity_design.md` §6 | No dictionary or map table for policy |
| P7 | same | `## 11. Lưu ý` | Keep accepted losses (D-15), NULL labels, unit note (D-24) | Notes match ledger |
| J1 | `docs/context/master-data-amentity/amentity/business_category_gg.json` | whole file | No change; verify only | 300 `gg_type_map` rows; no ` -> ` |

### Order and stop points

1. STOP (user decision): present full document §18 Q1–Q6; record answers in `decision.md`.
2. STOP (user decision, Q4): if the user agrees, run `python scripts/vv.py run-author 20261204-amenity-place-type-design-lock --kind model` before A8; otherwise record the two model points as decisions.
3. A1–A6, then P1–P5 (no dependency on open answers).
4. A7–A12, P6 using the recorded answers; leave out any paragraph whose question is unanswered and list it under A14 as left to a later task.
5. A13, A14, P7.
6. Run the checks below; then `python scripts/vv.py run-gate 20261204-amenity-place-type-design-lock` for review. STOP if the reviewer lane is not `claude-fable-5-2` effort `medium`.

### Tests and verification

No executable tests (documents only). Commands, run from the repository root:

- `python scripts/vv.py validate 20261204-amenity-place-type-design-lock` → PASS.
- `rg -n "amenity_i18n|policy_field|policy_enum|amentity 2/|ingestion_ts|validate_regex|item_type|data_type|brz_portal_|Copy Job" docs/context/master-data-amentity/amenity_design.md docs/context/master-data-amentity/policy_design.md` → no match (a "Copy Job is not used" sentence is not needed).
- `rg -n "\b(412|416|1236|783|954)\b" docs/context/master-data-amentity/amenity_design.md` → no match.
- `rg -n "accomodation" docs/context/master-data-amentity/*.md` → only as the file name `accomodation.json`.
- `rg -n "slv_ref_dictionary_amenities|slv_ref_dictionary_place_type|brz_pm_|slv_pm_|enum_group_code|business_category_code" docs/context/master-data-amentity/amenity_design.md` → present.
- `rg -c "\"map_type\": \"gg_type\"" docs/context/master-data-amentity/amentity/business_category_gg.json` → 300; `rg -n " -> " ` on the same file → no match.
- `git status --short` → only the two design files, the JSON already modified, and `.ai/tasks/20261204-amenity-place-type-design-lock/`.

### Read only if needed

- §3 Invariants → all rows.
- §4 State ownership → A2.
- §5 Grain and keys (recomputed totals) → A3, A13, P2.
- §6.1 Master pipeline, alternatives → A7, P6.
- §6.2 Dictionary nodes → A8.
- §6.3 Consumers → A9, A10.
- §7–§11 Ordering, commit boundaries, idempotency, concurrency, recovery → A7, A11.
- §12 Partial failure, §13 Observability, §14 Security → A11.
- §15 Rollout and rollback → A12.
- §17 Verification (`[VERIFY]` V1–V7, seed assertions) → A12, A14.
- §18 Open questions → stop points 1–2.

# Architecture — 20261204-amenity-place-type-design-lock

Documents-only task (D-02). This file fixes the architecture that `amenity_design.md` and `policy_design.md` must describe. It does not write model design: grain, keys and columns are cited from `model-design.md` as amended by the ledger (D-66 to D-87). Six points need a user answer before Main writes the affected paragraphs (§18). None blocks the rest of the rewrite.

## 1. Scope

- Flow: Portal PostgreSQL (`amenity`, `amenity_map_source`, `policy`) → Copy Data Activity → `lh_vv_bronze.dbo.brz_pm_*` → `lh_vv_silver.dbo.slv_pm_*` → `slv_ref_dictionary_amenities`, `slv_ref_dictionary_place_type` → existing consumers.
- Decided here: pipeline shape, watermark owner and storage, commit boundaries, ordering against `PL_VV_TRANS_SLV_TO_ENR_15M`, version tie-break, where bad map data is stopped, deactivation propagation, cutover order, rollback.
- Output of this task: the two design files rewritten in place.

## 2. Non-goals

- No notebook, DDL, pipeline JSON, SQL, test, portal schema, or Fabric object (D-02).
- `gld_srv_poi_policy` (D-26), API output shape (D-17), Portal UI, Portal hash implementation (D-83).
- No new model design. No change to `scripts/` or agent configuration.

## 3. Invariants

| # | Invariant | Source |
|---|---|---|
| I1 | Fabric never generates or rewrites a master key or hash; `amenity_id`, `enum_map_id`, `policy_id`, `*_hash` are carried as read. | D-08, D-83 |
| I2 | `brz_pm_*` is append-only; no update, delete, or dedupe. | D-63, `02_NAMING_CONVENTION.md` §1 |
| I3 | `slv_pm_*` holds exactly the rows of `brz_pm_*` (same columns, all versions). No business rule. | D-38, D-74 |
| I4 | Latest-version selection, `is_active` filter, and the `amenity` ⋈ `amenity_map_source` join exist only in the two dictionary nodes. Join key is (`enum_group_code`, `enum_code`). | D-38, D-66 |
| I5 | A raw value without a live dictionary row writes no downstream row; it is counted in the node log. | D-48, D-87 |
| I6 | Lookups for partner values and google amenities are filtered by the POI's `business_sector_code`; a NULL-sector POI matches nothing. Google place type lookup is not sector-filtered (it determines the sector). | D-64, D-69, D-42 |
| I7 | Downstream amenity key is (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `poi_id` never contains language. Two raw values that map to one value produce one row per `lang`. | D-70, `AGENTS.md` §7 |
| I8 | Adding or changing a value, label, or map row in the portal requires no notebook edit and no DROP in Fabric. | request, D-43, D-45 |
| I9 | A dictionary node never soft-deletes a row whose portal key is absent from L1 (portal has no hard delete). Absence means incomplete L1; the node fails and keeps the previous state. | D-27 |
| I10 | Gold reads silver only; the two dictionaries are silver nodes; the old `ref_dictionary_*` and the new dictionaries never feed the same consumer at the same time. | `AGENTS.md` §7, D-52 |

## 4. State ownership

| State | Owner | Writer | Readers |
|---|---|---|---|
| Master values, labels, map rows, `is_active`, `updated_at`, hashes | Portal | Portal FE/BE; one-time seed script D-23 | Copy Data Activity (read-only role) |
| `brz_pm_*` | Data platform | Master pipeline, Copy activity, append | L1 copy only |
| `slv_pm_*` | Data platform | Master pipeline, Copy activity, full overwrite from bronze | Dictionary nodes; pipeline Lookups; later `gld_srv_poi_policy` task (`slv_pm_policy`) |
| Read watermark | Derived, not stored: `max(updated_at)` of `slv_pm_<t>` | — | Master pipeline Lookup |
| `slv_ref_dictionary_*` | Data platform | Nodes `NB_SLV_REF_DICTIONARY_AMENITIES`, `NB_SLV_REF_DICTIONARY_PLACE_TYPE` in `PL_VV_TRANS_SLV_TO_ENR_15M` | `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, two legacy init notebooks (D-77) |
| Edge mailboxes `wm_e__*`, flow lock `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` | NB_00 (`CTRL_TABLES_CONTEXT.md` §4) | NB_00 | NB_00, nodes |
| Unmapped google keys and types (D-87) | Portal configuration backlog | Portal users | — |

No new `ctrl_*` table, column, or row type. New rows are only `RECOMPUTE` edges in `ctrl_mng_pipeline_config`.

## 5. Grain and keys

Cited, not redefined:

- Portal, bronze, L1, downstream: `model-design.md` §Entities and grain, §Keys, §Columns, with these ledger amendments: map business key and join (D-66); downstream key (D-70); `business_category_code`, `business_category` = `en` label, `business_category_vi` dropped (D-71, D-82); `policy_group_code` and `policy_hash` inputs (D-72); explicit shared IDs in the seed (D-73); technical columns (D-74); physical types (D-75).
- Dictionary key: `model-design.md` §Keys lists the pre-D-66 key. Applying D-66 mechanically gives map business key × `lang`: (`source_name`, `map_type`, `enum_map_value` | `place_type`, `enum_group_code`, `enum_code`, `lang`). This is a model amendment and is user question Q4; it is not written into the design files until answered.
- Each sector has exactly one place type `enum_group_code` (`business_category_gg.json` → `sectors`, 10 sectors read). `gg_type_map` rows carry no `enum_group_code`; the seed script takes it from `sectors[<business_sector_code>].enum_group_code`.

Recomputed first-load totals (D-67 case A + D-68 + D-79 + D-86):

| Table | Slice | Rows |
|---|---|---|
| `amenity` | values: 254 JSON + 64 new business categories + 18 new amenities = 336 (142 business category, 194 amenity) | 1,008 (× 3 `lang`) |
| `amenity_map_source` | `partner` / `enum` | 254 |
| | `google` / `gg_type`, place type | 300 |
| | `google` / `gg_type`, amenity: 14 `TYPE_MATCH` + 201 `JSON_MATCH` tokens + 1 (D-86) | 216 |
| | `google` / `gg_bool`: 14 pinned with target + 13 (D-68a) + 10 (D-68c: T07, T08, S01, S02, S03 ×2, F29, F33 ×2, A14) + 5 (D-79) | 42 |
| | total | 812 |
| `policy` | 168 values (87 fields without enum + 81 enum values) | 504 |
| `slv_ref_dictionary_place_type` | (78 partner + 300 google) map rows × 3 | 1,134 |
| `slv_ref_dictionary_amenities` | (176 partner + 216 + 42) map rows × 3 | 1,302 |

The A14 row is counted as `gg_bool` (Q6). Dictionary totals assume every seed row is active and every map row joins one value per `lang`; the seed script asserts both.

## 6. Selected design and alternatives

### 6.1 Master pipeline

One Data Pipeline, `[PROPOSED]` name `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (Q2), concurrency 1, own schedule, parameters `p_full_reload` (bool, default false) and `p_tables` (default all three). It contains no notebook. For each table, sequentially:

1. `Lookup_WM`: SQL analytics endpoint of `lh_vv_silver`: `SELECT MAX(updated_at) FROM dbo.slv_pm_<t>`. `lower` = that value − 10 minutes; NULL when the table is empty or `p_full_reload` is true (D-63).
2. Idle-skip guard (Q1): `Lookup_SRC_FP` on the portal and `Lookup_L1_FP` on the endpoint compute (`count(*)`, `max(updated_at)`, sum of `updated_at` in epoch microseconds) over `updated_at >= lower`; the L1 side is restricted to the batch with the greatest `_loaded_at`. Equal → skip steps 3–4 for this table.
3. `Copy_BRZ`: portal query `SELECT <explicit columns> FROM <t> WHERE updated_at >= lower` (no filter when `lower` is NULL); sink `brz_pm_<t>`, append; additional columns `_loaded_at` = pipeline trigger time, `_pipeline_run_id` = `@pipeline().RunId`, `_watermark_from` = `lower` (D-74). Explicit column mapping (D-53).
4. `Copy_L1`: source Lakehouse table `brz_pm_<t>` (whole table, not the SQL endpoint), sink `slv_pm_<t>`, overwrite.

| Decision | Selected | Alternative | Why |
|---|---|---|---|
| Watermark storage | Derived from `slv_pm_<t>` | Row in `ctrl_mng_watermark` | A pipeline cannot write a Delta ctrl table without a Spark notebook; a new row type would give `watermark_value` a filtering role that `CTRL_TABLES_CONTEXT.md` §4 denies. Derived state commits atomically with the data and heals itself. Reset = `p_full_reload`. A stale endpoint returns an older maximum, which only widens the read. |
| Watermark source table | L1 | Bronze | If `Copy_L1` fails after `Copy_BRZ`, L1 still shows the old maximum and old batch, so the next run copies again. With bronze as source, L1 would stay stale until the next portal edit. |
| L1 load | Full overwrite from the bronze Lakehouse table | Append of the new batch through the SQL endpoint | The endpoint can lag a fresh append; overwrite is idempotent and matches D-38 ("as Full Load"). Cost grows with bronze size, which the guard bounds. |
| Dictionary build | Two `RECOMPUTE` nodes in `PL_VV_TRANS_SLV_TO_ENR_15M` | Notebook activity in the master pipeline; separate recompute flow | `build_dag` forbids a fast flow reading a node of a slower flow (`CTRL_TABLES_CONTEXT.md` §3). Inside the 15M flow the nodes get the flow lock, edge mailboxes (they run only when an L1 version changes), `row_hash` MERGE, soft delete, `ctrl_log_table_run`, and `ctx.input` live-only reads. The master pipeline needs no Spark session. |
| Bad map data | Quarantine the offending rows in the dictionary node, write the rest, log counts | Fail the node | A portal typo must not stop POI processing for every sector. Structural faults still fail (§12). |

Without the guard, D-63 re-reads on every run all rows within 10 minutes of the maximum. After the seed all rows of a table share that window, so each run appends the whole table (1,008 + 812 + 504 rows) until the first later edit of that table; `policy` may never be edited. The guard removes idle appends and keeps the overlap on every real load.

### 6.2 Dictionary nodes

Inputs by role: `slv_pm_amenity`, `slv_pm_amenity_map_source` (non-node tables, read as-is by `ctx.input`, so portal `updated_at` is available). Build:

1. Latest version per portal key ((`amenity_id`, `lang`); `enum_map_id`): order `updated_at` DESC, `_loaded_at` DESC, `_pipeline_run_id` DESC. Rows equal on key and `updated_at` with different content are counted as `version_conflict` (portal invariant D-27 broken); the later load wins.
2. Completeness gate (I9), before any filter.
3. Keep `is_active = true` on both sides (D-45).
4. Inner join on (`enum_group_code`, `enum_code`); one row per `lang`.
5. Split by the D-35 set (D-42). Quarantine, then write by `row_hash` MERGE.

Edges added on `PL_VV_TRANS_SLV_TO_ENR_15M`: each of the two L1 tables → each dictionary (4 edges); `slv_ref_dictionary_place_type` → `slv_poi_entity_non_enrich`; `slv_ref_dictionary_amenities` → `slv_poi_amenity`. The two old `ref_dictionary_*` edges are set inactive at cutover. Resulting order: dictionaries → `slv_poi_entity_non_enrich` → `slv_poi_amenity` → `gld_enr_poi_info`.

### 6.3 Consumers

Change list: `model-design.md` §Consumer impact at column level, D-50, D-54, D-70, D-71, D-77, D-78, D-80, D-85. Architectural rules on top:

- Normalization stays in the consumer (D-44). The google source value `sgm` is mapped to `google` before the lookup (D-12).
- `NB_SLV_POI_AMENITY` deduplicates to the I7 key after the lookup (two parking keys map to one value).
- `NB_ENR_POI_INFO` keeps `slv_poi_amenity` as an input only if it still reads a column other than `poi_id`; otherwise the edge is removed in the implementation task.
- Consumers keep their own duplicate-key `QualityGateError` as defence; with quarantine upstream it should not fire.

## 7. Ordering

- Inside one table: bronze before L1. Tables are independent; a map row may arrive before its value (logged as orphan, resolves on the next load).
- Master pipeline and the 15M flow are not coordinated. A node reads pinned Delta versions (`read_at`), so an L1 overwrite during a flow run is seen on the next run.
- Worst-case portal → `apps` latency = master interval + 15 min + gold interval (`PL_VV_TRANS_SLV_TO_GLD_1H`) + gold → `apps` transfer.
- Version order is portal `updated_at` (UTC, D-46), never Fabric time.

## 8. Transaction and commit boundaries

| Boundary | Atomic unit | Failure in between |
|---|---|---|
| Portal seed (D-23) | One transaction for the whole `.sql` file | Nothing visible to Fabric |
| Portal edit | One row (D-46); a new value is three `lang` rows plus map rows | A load may see part of a value; the next load completes it |
| `Copy_BRZ` | One Delta append | No commit, or the batch is in bronze only |
| `Copy_L1` | One Delta overwrite `[VERIFY single commit]` | L1 keeps its previous version; watermark and guard still point at the old batch |
| Dictionary node | One MERGE per dictionary | Previous dictionary stays; edge not advanced; node reruns |
| Consumers | Existing node MERGE | Unchanged |

There is no cross-table transaction. Every boundary is safe to repeat.

## 9. Idempotency

- Bronze: repeating a load adds duplicate versions; effect is nil after step 1 of §6.2.
- L1 overwrite and dictionary MERGE: same input → same table; node reports 0 / 0 / 0 and no new target version, so consumers do not recompute.
- Seed script: guarded by business-key uniqueness (`amenity_hash`, `policy_hash`, D-66 key); a second run fails on the constraints and changes nothing.

## 10. Concurrency

- Master pipeline concurrency 1; no ctrl lock needed because it writes no node table.
- Dictionary nodes and consumers run under `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M`.
- Portal writers during a Copy: PostgreSQL gives one statement snapshot per table; a transaction still open with an older `updated_at` is covered by the 10-minute overlap.
- The two legacy init notebooks are hand-run and read the dictionary live rows only.

## 11. Retry and recovery

- Copy activities: activity retry (2, 60 s). The scheduled next run repeats the same window because the watermark did not move.
- Row missed outside the overlap (commit more than 10 minutes late): not detected; recovered by the next edit of that row or by `p_full_reload = true` (accepted by D-63).
- Bronze or L1 dropped: `p_full_reload = true` reloads current portal state; version history is lost, dictionaries are unaffected.
- Dictionary node failed on I9: fix L1 (rerun the master pipeline), then the node reruns on the next flow or with `p_force_nodes`.

## 12. Partial failure

| Case | Behaviour |
|---|---|
| Portal or connection down | Master pipeline fails; L1 and dictionaries keep last state; POI flows continue |
| Bronze written, L1 not | Self-heals on the next run (§6.1) |
| L1 empty or missing known keys | I9 gate: `QualityGateError`, no soft delete. Whether NB_00 skips descendants of a failed node is `[VERIFY]` (`NB_00_ORCHES_SLV_TO_GLD.md`); if it does, POI nodes pause until L1 is repaired |
| Map row whose (`enum_group_code`, `enum_code`) has no active value in a `lang` | Dropped by the inner join; counted `orphan_map_rows` |
| Map row joining more than one value row for a `lang` | Quarantined; counted |
| Google `gg_type` value resolving to more than one place type | All rows of that value quarantined; counted; affected POIs fall to the unmatched behaviour (Q5) |
| Partner value resolving to more than one `enum_code` within (sector, `enum_group_code`) | Same |
| Value deactivated | Dictionary rows soft-deleted → `slv_poi_amenity` → `gld_srv_poi_amenity` → `apps.srv_poi_amenity` rows get `deleted_at` on their next recompute and transfer; the API already filters `deleted_at` (D-45). No DROP |
| Place type deactivated | POIs of that type become unmatched on the next recompute |

Accepted residual: a legitimate mass deactivation and an operator mistake look the same; no percentage threshold is set because no evidence supports a number. `deactivated_rows` exposes it.

## 13. Observability

- Master pipeline: Fabric run history and failure alert; per row `_loaded_at`, `_pipeline_run_id`, `_watermark_from`. It writes no `ctrl_log_*` row (no Spark). Idle runs leave no data trace, so freshness is judged from run status.
- Dictionary nodes: `ctrl_log_table_run` (`inserted_rows`, `updated_rows`, `deactivated_rows`, `qg_json`). `qg_json` metrics: `l1_rows`, `l1_duplicate_versions`, `version_conflict`, `orphan_map_rows`, `inactive_rows`, `quarantined_rows` by rule, `l1_max_updated_at`.
- Consumers: unmatched raw values by source and sector (D-48), NULL-sector POIs, `vehicle_types` arrays longer than one (D-85), keys outside the POI's sector (D-84).

## 14. Security

- Fabric connection to the portal uses a read-only role with `SELECT` on the three tables only; the credential lives in the Fabric connection, never in pipeline JSON, notebooks, or the repository; the connection is rebound per environment.
- Master tables hold no personal data. Pipeline queries interpolate only pipeline-computed timestamps. Notebooks use portal text as data in DataFrame joins, never as SQL text.

## 15. Rollout, rollback, forward recovery

This task: Main rewrites two files. Rollback = restore the two files from Git.

Implementation task (the design files state this order; `runtime-runbook.md` there carries the steps, `AGENTS.md` §8):

1. Portal DDL and seed (D-23) with the assertions of §17.
2. One DEV copy to record lakehouse types (D-74); resolve the `[VERIFY]` list.
3. DDL for `brz_pm_*`, `slv_pm_*`, dictionaries; deploy the master pipeline; first run reads everything.
4. Build both dictionaries with their consumer edges inactive; reconcile against the old dictionaries (place type per POI, amenity rows per POI). Stop for user review.
5. Stop the schedules of the 15M and gold flows; wait until `wm_flow__*` locks are free.
6. Deploy consumer notebooks; switch edges; recreate the tables whose key or columns shrink (`slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`; column drops on `slv_poi_entity_non_enrich`, `gld_enr_poi_info`) and delete their `wm_e__` rows. `apps.srv_poi_amenity` changes together with the API release (D-17); this is a hard dependency.
7. Run the flows; verify; rerun the two legacy init notebooks (D-19).
8. Retire `ref_dictionary_*` only after verification.

Rollback before step 8: redeploy the previous notebooks, reactivate the old edges, recreate the old-shape tables, let `RECOMPUTE` rebuild from silver L1. Forward recovery: fix the map or value in the portal, or the node, and rerun; no table is hand-edited.

## 16. Implementation plan (this task)

1. Main records the answers to §18 in `decision.md`.
2. Main rewrites `amenity_design.md` to the outline of the Main brief (boundary, portal tables, code rule, load flow, dictionaries, lookup rules, downstream and consumers, operations, cutover, seed and counts, Portal backlog).
3. Main rewrites `policy_design.md` to one table `policy` (D-13, D-15, D-24, D-31, D-47, D-55, D-57, D-72) and refers to `amenity_design.md` for the load flow.
4. Review gate (`sql-data-reviewer`, EX-REVIEW).

`business_category_gg.json` needs no further edit (D-76 done).

## 17. Verification

Tests: Not applicable: no executable code changes in this task.

Document checks: listed in the Main brief. Seed assertions the design files must require from the D-23 script: zero duplicate `amenity_hash`, `policy_hash`, and D-66 key; one `amenity_id` per value across three `lang`; every map row joins exactly one value per `lang`; each google place type value and each partner (sector, group, value) resolves to one `enum_code`; totals of §5.

`[VERIFY]` list for the implementation task (recorded in the design, not needed for this task): V1 Copy overwrite to a Lakehouse table is one Delta commit and keeps the table id; V2 `timestamptz` keeps microseconds and UTC through Copy and the SQL endpoint (otherwise the guard never matches and only growth is affected); V3 Lakehouse-table Copy source reads the Delta table directly; V4 additional columns on a Lakehouse sink; V5 NB_00 handling of descendants of a failed node; V6 library hook for the I9 gate (it compares L1 keys with live target rows); V7 the gold → `apps` transfer carries `deleted_at` and supports the new key (mechanism not found in the files read).

## 18. Open questions for the user

1. Idle-skip guard. D-63 makes every run re-read the last 10 minutes; after the seed that is the whole table on every run. Example: hourly schedule, no portal edit → about 55,000 duplicate rows per day in bronze and L1. Recommendation: accept the guard of §6.1 (skip the copy when the portal window is identical to the last loaded batch). Alternative: no guard, accept the growth.
2. Master pipeline name and schedule. Example: `PL_VV_TRANSFORM_PM_TO_SILVER_FL_00`, every 30 minutes → worst case about 30 + 15 + 60 minutes plus the `apps` transfer. Recommendation: that name, 30 minutes, plus manual trigger.
3. Source code `pm`. `02_NAMING_CONVENTION.md` §1 reserves `slv_pm_` `[PROPOSED]` for "POI management"; D-39 and D-56 use it for portal master. Recommendation: `pm` means portal master; the implementation task updates the convention and the POI-management proposal takes another code.
4. `model-design.md` is older than D-66 to D-87, while the acceptance criteria require it to match. Two model points are not in the ledger: (a) dictionary key = D-66 key × `lang` (§5); (b) `slv_ref_dictionary_place_type` has no `category_group_code`, which the D-80 path `<category_group_code>.[classification.]<enum_group_code>` needs unless nine paths are pinned in the notebook. Recommendation: accept (a); add `category_group_code` for (b); rerun `python scripts/vv.py run-author 20261204-amenity-place-type-design-lock --kind model` so the file matches the ledger.
5. Unmatched POI. D-87 says such a POI "has no place type"; today the google branch writes `other` / `other` / `Other`. Recommendation: keep each branch's current fallback and set `business_category_code` NULL.
6. A14 (`serves_meals`): `map_type` is not stated. F-02 lists it as a leaf key with zero POIs at `true`. Recommendation: `gg_bool`.
