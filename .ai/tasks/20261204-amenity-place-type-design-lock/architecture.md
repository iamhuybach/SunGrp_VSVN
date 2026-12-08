RESULT: PASS

## Main brief

### Decision

- PASS, round 2. `model-design.md` matches the ledger D-01..D-97; no open question, no probe.
- One dictionary `slv_ref_dictionary_amenities`, one node `NB_SLV_REF_DICTIONARY_AMENITIES`, one MERGE, four edges; `is_category` computed in the node only (D-96).
- Sector label for the D-92 fallback is reduced in `NB_SLV_POI_ENTITY_NON_ENRICH` to one row per (`business_sector_code`, `lang`) by `min(business_sector)`; node metric named `sector_label_conflicts` (D-97).
- SQL-002 text is now in the architecture (§6.1, §17 V2); design file §6 steps 1, 3 and §11 V2 stay as they are.
- Round 2 edits touch only `amenity_design.md`. `policy_design.md` and `business_category_gg.json`: no change.

### Invariants Main must preserve

- No table, node, edge, consumer or cutover step names `slv_ref_dictionary_place_type` or `NB_SLV_REF_DICTIONARY_PLACE_TYPE`.
- Dictionary grain: one active map row × one `lang`; key (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`); `is_category` is not a key column.
- The dictionary has no `place_type` and no `business_category` column; raw column is `enum_map_value`, label column is `enum_label`.
- The D-35 set is written only for the dictionary node; every consumer text filters `is_category` (`true` place type, `false` amenity and legacy init).
- The only read across both `is_category` values is the sector label: `min(business_sector)` per (`business_sector_code`, `lang`), exactly one row per pair, aggregated before the join to POIs.
- The two single-place-type quarantine rules apply to `is_category = true` rows only; the map-row-joins-several-values rule applies to all rows.
- Join `amenity` ⋈ `amenity_map_source` on (`enum_group_code`, `enum_code`), latest version and `is_active` filter appear only in the one dictionary node.
- Edges: exactly four (`slv_pm_amenity` → dictionary, `slv_pm_amenity_map_source` → dictionary, dictionary → `slv_poi_entity_non_enrich`, dictionary → `slv_poi_amenity`).
- `lower` is a `timestamptz` literal with microseconds and explicit `+00:00`; V2 must pass before the first incremental run.
- Only `amenity_design.md` and task artifacts change; rejected two-table design is not kept as a parallel text.

### Edit list

All rows: `docs/context/master-data-amentity/amenity_design.md`.

| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| B1 | `amenity_design.md` | `## 1. Mô hình`, table row `Silver` | One table `slv_ref_dictionary_amenities`; grain "một dòng map active × một `lang`, place type và amenity chung bảng, phân biệt bằng `is_category`"; writer: one node `NB_SLV_REF_DICTIONARY_AMENITIES` | Row names one table and one node |
| B2 | same | `## 1. Mô hình`, `Quy tắc chung` bullet 3 | "hai node từ điển" → the one dictionary node; add that the D-35 set is written only there (D-96) | No "hai node từ điển" |
| B3 | same | `## 6. Luồng nạp Fabric`, `Ranh giới commit`, row `Node từ điển` | "Một MERGE mỗi từ điển" → one MERGE for the whole dictionary | Row says one MERGE |
| B4 | same | `## 7. Hai bảng từ điển` heading + intro + grain/key table | Retitle `## 7. Bảng từ điển`; one new table replaces the two old ones (D-40, D-96); one-row grain/key table; note `is_category` = `enum_group_code` in the D-35 set, non-key | Heading and single key row present |
| B5 | same | `## 7`, `**Cột:**` table | Replace with the column table of `model-design.md` §Columns → Dictionary (all rows on the one table; add `is_category BOOLEAN`; `category_group_code`, `category_group`, `amenity_group`, `enum_label` on every row; state `place_type`, `business_category`, `is_active` are not created) | No "cả hai" row label; `is_category` listed |
| B6 | same | `## 7`, `**Cột cũ → cột mới**` table | Replace with the old → new table of `model-design.md` §Columns → Dictionary (old place type table → `is_category = true` rows; `place_type` → `enum_map_value` + `map_type`; `business_category` / `_vi` → `enum_label` at `lang` `en` / `vi`; old amenities table → `is_category = false` rows) | Every new column is in `slv_ref_dictionary_amenities` |
| B7 | same | `## 7`, `**Các bước dựng**` | Steps per full doc §6.2 (1–8): no split; compute `is_category`; quarantine scope; metrics; one MERGE; `is_category` inside the hashed content | Step 5 has no "Tách" |
| B8 | same | `## 7`, `**Edge …**` list + order paragraph | Four edges per the invariant; old `ref_dictionary_*` edges inactive at cutover; order dictionary → entity → amenity → `gld_enr_poi_info`; add the trade-off sentence (a place-type-only change also wakes `slv_poi_amenity`, result 0 / 0 / 0) | Four edges, no "(4 edge)" + extra edge text |
| B9 | same | `## 8. Rule tra cứu`, intro + branch table | "hai bảng từ điển" → the dictionary; column "Từ điển, điều kiện": `is_category = true` for the two place type branches, `is_category = false` for the two amenity branches | Four rows carry an `is_category` condition |
| B10 | same | `## 8`, bullet `Đường dẫn place type partner` | Codes come from `is_category = true` rows of the POI's sector in `slv_ref_dictionary_amenities` | No `slv_ref_dictionary_place_type` |
| B11 | same | `## 8`, bullet `Không khớp` | Sector label rule: `min(business_sector)` per (`business_sector_code`, `lang`) over all live dictionary rows, both `is_category` values; one row per pair, aggregated before the join; same data → same label (D-97). Other-language lookup for a matched POI: `business_category_code` + `lang` with `is_category = true`, distinct (`enum_code`, `lang`, `enum_label`). Keep the D-92 text, `other` fallback, NULL-sector consequence | "trong hai từ điển" gone; `min(business_sector)` present |
| B12 | same | `## 9`, table `Bảng entity và gold info`, row `slv_poi_entity_non_enrich` | `business_category` = `enum_label` (`lang = 'en'`) of the matched `is_category = true` row; unmatched → sector code and D-97 label | Row cites D-96, D-97 |
| B13 | same | `## 9`, `Consumer phải sửa`, row `NB_SLV_POI_ENTITY_NON_ENRICH` | `SPEC.inputs["dict"]` → `slv_ref_dictionary_amenities`, `is_category = true`; match on `source_name` + `map_type` + `enum_map_value`; read `enum_label`; remove "thêm input … chỉ để tra nhãn ngành" (same input serves the D-97 reduction) | One dictionary input |
| B14 | same | `## 9`, rows `NB_SLV_POI_AMENITY`, legacy init notebooks, DDL notebooks | Add `is_category = false` to the dictionary read of `NB_SLV_POI_AMENITY` and the two legacy notebooks; DDL row: "hai từ điển mới" → one dictionary; add a first row for the new node `NB_SLV_REF_DICTIONARY_AMENITIES` (only place of the D-35 set, writes `sector_label_conflicts`) | Filters present; new node row present |
| B15 | same | `## 9`, `Lineage:` paragraph | Per `model-design.md` §Lineage: dictionary ← two L1 tables; entity ← current inputs + dictionary (`is_category = true` for matching, all rows for the sector label); amenity ← … + dictionary (`is_category = false`) | No place type dictionary in lineage |
| B16 | same | `## 10. Vận hành`, `Lỗi từng phần` table | Scope the two single-place-type rows to `is_category = true` rows; add row "một ngành có hơn một nhãn `business_sector` ở một `lang`": not quarantined, `min` picks, counted `sector_label_conflicts` (full doc §12) | New row present |
| B17 | same | `## 10`, `Quan sát`, bullet node từ điển | Add `category_rows`, `amenity_rows`, `sector_label_conflicts` (definition from full doc §13); consumer bullet: add POIs on the D-92 fallback | Metric named |
| B18 | same | `## 11. Cutover và rollback`, steps 3, 4, 6; `V6` | Step 3: DDL of the one dictionary. Step 4: build the dictionary with its two consumer edges inactive; reconcile `is_category = true` vs old place type, `false` vs old amenities. Step 6: add `gld_srv_poi_info`, `apps.srv_poi_info` to column changes. V6: "dòng live của từ điển" (one table). V2: leave as is | No "hai từ điển" in §11 |
| B19 | same | `## 13. Lưu ý`, seed checks, last bullet (totals) | `slv_ref_dictionary_amenities` 2,436 dòng = (378 `is_category = true` + 434 `is_category = false`) × 3; add assertion: one (`category_group_code`, `enum_group_code`) place type pair per sector | "2,436" present; no `slv_ref_dictionary_place_type` |
| B20 | same | `## 13`, `Để lại cho task sau` | Add: behaviour when a sector has more than one place type path pair (not locked; today one per sector); adding a new place type group needs an edit of the dictionary node (D-35 set) | Two bullets present |

### Order and stop points

1. B1–B3, then B4–B8 (§7 as one block), B9–B11, B12–B15, B16–B17, B18, B19–B20.
2. In `decision.md` → `Sai lệch so với kiến trúc`, remove the SQL-002 entry (architecture §6.1 and §17 V2 now match the design file). Keep the D-92 entry. In `Xử lý findings`, update the SQL-001 evidence text to "applied".
3. Run the checks below.
4. `python scripts/vv.py verify 20261204-amenity-place-type-design-lock`, then review round 2. STOP (user decision) if the review lane is not `claude-fable-5-2` effort `medium`; do not switch model, do not edit `scripts/`.
5. STOP (user decision) only if a reviewer raises the deferred item of B20 as blocking; it is not locked and must not be written as a rule without the user.

### Tests and verification

No executable tests (documents only). From the repository root:

- `python scripts/vv.py validate 20261204-amenity-place-type-design-lock` → PASS.
- `rg -n "slv_ref_dictionary_place_type|NB_SLV_REF_DICTIONARY_PLACE_TYPE|hai node từ điển|mỗi từ điển|trong hai từ điển|hai từ điển mới|Dựng hai từ điển|DDL .*hai từ điển" docs/context/master-data-amentity/amenity_design.md` → no match.
- `rg -n "is_category|sector_label_conflicts|min\(business_sector\)|2,436" docs/context/master-data-amentity/amenity_design.md` → each present.
- `rg -c "is_category = true" docs/context/master-data-amentity/amenity_design.md` and the same for `is_category = false` → both greater than 0; §8 table has two rows of each.
- `rg -n "\+00:00" docs/context/master-data-amentity/amenity_design.md` → present in §6 step 1 (unchanged).
- `rg -n "amenity_i18n|policy_field|policy_enum|amentity 2/|ingestion_ts|validate_regex|item_type|data_type|brz_portal_|Copy Job" docs/context/master-data-amentity/amenity_design.md docs/context/master-data-amentity/policy_design.md` → no match.
- `rg -c "\"map_type\": \"gg_type\"" docs/context/master-data-amentity/amentity/business_category_gg.json` → 300.
- `git status --short` → only the two design files and `.ai/tasks/20261204-amenity-place-type-design-lock/` (plus the JSON already added by D-59 if untracked).

### Read only if needed

- §3 Invariants (I4, I8, I11–I13) → all rows.
- §4 State ownership → B1, B2.
- §5 Grain and keys → B4, B19.
- §6.1 Master pipeline → B3 (no other change; SQL-002 already applied).
- §6.2 Dictionary node (steps 1–8, edges, alternatives table) → B4–B8.
- §6.3 Consumers → B9–B15, B20.
- §8 Commit boundaries → B3.
- §12 Partial failure → B16.
- §13 Observability → B17.
- §15 Rollout → B18.
- §17 Verification (seed assertions, V2, V6) → B18, B19.
- `model-design.md` §Columns → Dictionary, §Sector label, §Downstream tables, §Consumer impact, §Lineage → B5, B6, B11–B15.

# Architecture — 20261204-amenity-place-type-design-lock (round 2)

Documents-only task (D-02). This file fixes the architecture that `amenity_design.md` and `policy_design.md` must describe. Round 2 applies review round 1: one merged dictionary (D-96), the single-valued sector-label rule (D-97), and the corrected watermark and V2 text (SQL-002). The round 1 questions are closed by D-88 to D-95. Grain, keys and columns are cited from `model-design.md` (amended to D-01..D-97); nothing here extends the model. No open question remains.

## 1. Scope

- Flow: Portal PostgreSQL (`amenity`, `amenity_map_source`, `policy`) → Copy Data Activity → `lh_vv_bronze.dbo.brz_pm_*` → `lh_vv_silver.dbo.slv_pm_*` → `lh_vv_silver.dbo.slv_ref_dictionary_amenities` → existing consumers.
- Decided here: pipeline shape, watermark owner and literal form, commit boundaries, ordering against `PL_VV_TRANS_SLV_TO_ENR_15M`, version tie-break, where bad map data is stopped, where the sector label is reduced, deactivation propagation, cutover order, rollback.
- Output of this task: the two design files rewritten in place. Round 2 changes only `amenity_design.md`.

## 2. Non-goals

- No notebook, DDL, pipeline JSON, SQL, test, portal schema, or Fabric object (D-02).
- `gld_srv_poi_policy` (D-26), API output shape (D-17), Portal UI, Portal hash implementation (D-83).
- No model design. No change to `scripts/` or agent configuration.

## 3. Invariants

| # | Invariant | Source |
|---|---|---|
| I1 | Fabric never generates or rewrites a master key or hash; `amenity_id`, `enum_map_id`, `policy_id`, `*_hash` are carried as read. | D-08, D-83 |
| I2 | `brz_pm_*` is append-only; no update, delete, or dedupe. | D-63 |
| I3 | `slv_pm_*` holds exactly the rows of `brz_pm_*` (same columns, all versions). No business rule. | D-38, D-74 |
| I4 | Latest-version selection, the `is_active` filter, the `amenity` ⋈ `amenity_map_source` join, and the D-35 set exist only in the one node `NB_SLV_REF_DICTIONARY_AMENITIES`. The join key is (`enum_group_code`, `enum_code`). | D-38, D-66, D-96 |
| I5 | A raw amenity value without a live dictionary row writes no downstream row; it is counted in the node log. An unmatched place type takes the D-92 fallback and is counted. | D-48, D-87, D-92 |
| I6 | Partner lookups and google amenity lookups are filtered by the POI's `business_sector_code`; a NULL-sector POI matches nothing there. The google place type lookup is not sector-filtered. | D-64, D-69, D-42 |
| I7 | Downstream amenity key is (`poi_id`, `enum_group_code`, `enum_code`, `lang`); `poi_id` never contains language. Two raw values that map to one value give one row per `lang`. | D-70, `AGENTS.md` §7 |
| I8 | Adding or changing a value, label, or map row in the portal needs no notebook edit and no DROP in Fabric. Limit: a new place type group (`enum_group_code` outside the D-35 set) needs an edit of the dictionary node, the single place where the set is written. | request, D-43, D-45, D-96 |
| I9 | The dictionary node never soft-deletes a row whose portal key is absent from L1. Absence means incomplete L1; the node fails and keeps the previous state. | D-27 |
| I10 | Gold reads silver only; the dictionary is a silver node; the old `ref_dictionary_*` tables and the new dictionary never feed the same consumer at the same time. | `AGENTS.md` §7, D-52 |
| I11 | Every read of the dictionary filters `is_category` (`true` for place type, `false` for amenity) before matching. The only read across both values is the sector-label reduction of I12. | D-96; `model-design.md` §Keys |
| I12 | The sector label of (`business_sector_code`, `lang`) is `min(business_sector)` over all live dictionary rows of that pair; the reduction yields exactly one row per pair before any join to POI rows. | D-92, D-97 |
| I13 | `lower` reaches the portal as a `timestamptz` literal with microseconds and an explicit `+00:00` offset; no zone-less literal is used. | SQL-002 |

## 4. State ownership

| State | Owner | Writer | Readers |
|---|---|---|---|
| Master values, labels, map rows, `is_active`, `updated_at`, hashes | Portal | Portal FE/BE; one-time seed script D-23 | Copy Data Activity (read-only role) |
| `brz_pm_*` | Data platform | Master pipeline, Copy activity, append | L1 copy only |
| `slv_pm_*` | Data platform | Master pipeline, Copy activity, full overwrite from bronze | Dictionary node; pipeline Lookups; later `gld_srv_poi_policy` task (`slv_pm_policy`) |
| Read watermark | Derived, not stored: `max(updated_at)` of `slv_pm_<t>` | — | Master pipeline Lookup |
| `slv_ref_dictionary_amenities` (incl. `is_category`) | Data platform | Node `NB_SLV_REF_DICTIONARY_AMENITIES` in `PL_VV_TRANS_SLV_TO_ENR_15M` | `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, two legacy init notebooks (D-77) |
| D-35 set | Dictionary node code | Implementation task | Nobody else; consumers read `is_category` |
| Sector label per (`business_sector_code`, `lang`) | Derived, not stored | — | `NB_SLV_POI_ENTITY_NON_ENRICH` (computes it from its dictionary input) |
| Edge mailboxes `wm_e__*`, flow lock `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M` | NB_00 (`CTRL_TABLES_CONTEXT.md` §4) | NB_00 | NB_00, nodes |
| Unmapped google keys and types (D-87) | Portal configuration backlog | Portal users | — |

No new `ctrl_*` table, column, or row type. New rows are only `RECOMPUTE` edges in `ctrl_mng_pipeline_config`.

## 5. Grain and keys

Cited, not redefined: `model-design.md` §Entities and grain, §Keys, §Columns (Portal; Bronze and silver L1; Dictionary; Sector label; Downstream tables), §Row counts, §Lineage.

- Dictionary: grain one active map row × one `lang`; key (`source_name`, `map_type`, `enum_map_value`, `enum_group_code`, `enum_code`, `lang`); `is_category` is a non-key computed column (`model-design.md` §Keys, §Columns → Dictionary).
- First-load totals (`model-design.md` §Row counts): `amenity` 336 values / 1,008 rows; `amenity_map_source` 812 (254 + 300 + 216 + 42); `policy` 168 / 504; `slv_ref_dictionary_amenities` 2,436 = (378 `is_category = true` + 434 `is_category = false`) map rows × 3 `lang`. The dictionary total assumes every seed row is active, every map row joins one value per `lang`, and nothing is quarantined; the seed script asserts the first two.

## 6. Selected design and alternatives

### 6.1 Master pipeline

`PL_VV_TRANSFORM_PM_TO_SILVER_FL_00` (D-89): concurrency 1, every 30 minutes plus manual trigger, parameters `p_full_reload` (bool, default false) and `p_tables` (default all three). No notebook. For each table, sequentially:

1. `Lookup_WM`: SQL analytics endpoint of `lh_vv_silver`: `SELECT MAX(updated_at) FROM dbo.slv_pm_<t>`. `lower` = that value − 10 minutes; NULL when the table is empty or `p_full_reload` is true (D-63). The pipeline treats the endpoint value as UTC and formats `lower` for the portal as a `timestamptz` literal with microseconds and explicit offset, for example `'2026-12-08T09:30:00.123456+00:00'::timestamptz` (I13). A zone-less literal would be read in the session `TimeZone`.
2. Idle-skip guard (D-88): `Lookup_SRC_FP` on the portal and `Lookup_L1_FP` on the endpoint compute (`count(*)`, `max(updated_at)`, sum of `updated_at` in epoch microseconds) over `updated_at >= lower`; the L1 side reads only the batch with the greatest `_loaded_at`. Equal → skip steps 3–4 for this table.
3. `Copy_BRZ`: `SELECT <explicit columns> FROM <t> WHERE updated_at >= '<lower>'::timestamptz` with the literal of step 1 (no filter when `lower` is NULL); sink `brz_pm_<t>`, append; additional columns `_loaded_at`, `_pipeline_run_id`, `_watermark_from` (D-74). Explicit column mapping (D-53).
4. `Copy_L1`: source Lakehouse table `brz_pm_<t>` (whole table, not the SQL endpoint), sink `slv_pm_<t>`, overwrite.

| Decision | Selected | Alternative | Why |
|---|---|---|---|
| Watermark storage | Derived from `slv_pm_<t>` | Row in `ctrl_mng_watermark` | A pipeline cannot write a Delta ctrl table without Spark; derived state commits with the data and heals itself. Reset = `p_full_reload`. A stale endpoint returns an older maximum, which only widens the read. |
| Watermark source | L1 | Bronze | If `Copy_L1` fails after `Copy_BRZ`, L1 still shows the old maximum, so the next run copies again. |
| L1 load | Full overwrite from the bronze Lakehouse table | Append through the SQL endpoint | The endpoint can lag a fresh append; overwrite is idempotent and matches D-38. The guard bounds growth. |
| Literal form of `lower` | Explicit UTC offset, microseconds | Zone-less literal | A zone-less or shifted value can put `lower` after the true portal maximum; every Copy then reads 0 rows and edits never arrive until `p_full_reload`. |

Consequences are separate: lost microseconds make the guard never match (growth only); a UTC shift breaks the filter (data stops arriving). See V2 in §17.

### 6.2 Dictionary node

One `RECOMPUTE` node, `NB_SLV_REF_DICTIONARY_AMENITIES`, target `slv_ref_dictionary_amenities`. Inputs `slv_pm_amenity`, `slv_pm_amenity_map_source` through `ctx.input`. Build:

1. Latest version per portal key ((`amenity_id`, `lang`); `enum_map_id`): order `updated_at` DESC, `_loaded_at` DESC, `_pipeline_run_id` DESC. Rows equal on key and `updated_at` with different content are counted `version_conflict`; the later load wins.
2. Completeness gate (I9), before any filter: every `enum_map_id` and (`amenity_id`, `lang`) of a live dictionary row must exist in L1.
3. Keep `is_active = true` on both sides (D-45).
4. Inner join on (`enum_group_code`, `enum_code`); one row per `lang`.
5. Compute `is_category` = `enum_group_code` in the D-35 set. No split.
6. Quarantine (§12): the map-row-joins-several-values rule on all rows; the two single-place-type rules on `is_category = true` rows only (`model-design.md` §Keys).
7. Compute the metrics of §13 on the rows to be written, including `sector_label_conflicts`.
8. One `row_hash` MERGE; rows no longer in the result are soft-deleted. `is_category` is part of the hashed content, so a change of the D-35 set updates rows on the next run.

Edges on `PL_VV_TRANS_SLV_TO_ENR_15M` (four): `slv_pm_amenity` → dictionary; `slv_pm_amenity_map_source` → dictionary; dictionary → `slv_poi_entity_non_enrich`; dictionary → `slv_poi_amenity`. The edges of the two old `ref_dictionary_*` tables go inactive at cutover. Resulting order: dictionary → `slv_poi_entity_non_enrich` → `slv_poi_amenity` → `gld_enr_poi_info`.

| Decision | Selected | Alternative | Why |
|---|---|---|---|
| Number of dictionaries | One table, `is_category` flag (D-96) | Two tables split by the D-35 set (round 1) | One MERGE commits place type and amenity rows together, so consumers never see one half updated; the sector label has one source; four edges instead of six. Cost: every consumer must filter `is_category` (I11), and a place-type-only change also wakes `slv_poi_amenity` (and the reverse); that recompute ends 0 / 0 / 0. |
| Where the D-35 set lives | Dictionary node only | Portal column; repeated in consumers | Locked by D-96. One code location; consumers cannot drift. Limit stated in I8. |
| Where the node runs | `RECOMPUTE` node in the 15M flow | Notebook in the master pipeline; separate flow | `build_dag` forbids a fast flow reading a node of a slower flow (`CTRL_TABLES_CONTEXT.md` §3); in the flow the node gets the lock, mailboxes, MERGE, soft delete and `ctrl_log_table_run`. |
| Bad map data | Quarantine offending rows, write the rest, log counts | Fail the node | A portal typo must not stop POI processing for every sector. Structural faults still fail (I9). |
| Sector label | Reduction in the consumer: `min(business_sector)` per (`business_sector_code`, `lang`) over all live rows (D-97) | Separate sector table; label taken from any matching row | Locked by D-97. No new table or key; one row per pair, so the join cannot fan out; same dictionary state gives the same label. `min` is the Spark binary string order, not a locale collation. |

### 6.3 Consumers

Change list at column level: `model-design.md` §Downstream tables (lookup inputs) and §Consumer impact at column level. Architectural rules on top:

- All four lookup branches read `slv_ref_dictionary_amenities` with the `is_category` filter of I11; none reads `slv_pm_*`.
- `NB_SLV_POI_ENTITY_NON_ENRICH`: one dictionary input. From it the node derives (a) the place type rows (`is_category = true`), and (b) the sector-label relation of I12, aggregated before it is joined to POIs. Unmatched POI: `business_category_code` = POI `business_sector_code`; `business_category` = sector label at `lang = 'en'`; sector without a label: the branch's current fallback (`other` / `other`) (D-92). The partner path codes come from the `is_category = true` rows of the POI's sector (D-80, D-91 b, D-94).
- A lookup of another language by `business_category_code` + `lang` (D-82) filters `is_category = true` and takes distinct (`enum_code`, `lang`, `enum_label`); for a fallback code it uses the sector label of I12.
- Normalization stays in the consumer (D-44). Source `sgm` is mapped to `google` before the lookup (D-12).
- `NB_SLV_POI_AMENITY` deduplicates to the I7 key after the lookup.
- `NB_ENR_POI_INFO` keeps `slv_poi_amenity` as input only if it still reads a column other than `poi_id`.
- Consumers keep their own duplicate-key `QualityGateError` as defence.
- Not locked, left to the implementation task: behaviour when a sector has more than one distinct (`category_group_code`, `enum_group_code`) pair among its partner `is_category = true` rows. Today each sector has one (`business_category_gg.json` → `sectors`; seed assertion).

## 7. Ordering

- Inside one table: bronze before L1. Tables are independent; a map row may arrive before its value (counted as orphan, resolves on the next load).
- Master pipeline and the 15M flow are not coordinated. A node reads pinned Delta versions, so an L1 overwrite during a flow run is seen on the next run.
- Inside one flow run the dictionary commits before both consumers read it; both consumers read the same dictionary version.
- Worst-case portal → gold latency about 30 + 15 + 60 minutes, plus the gold → `apps` transfer (D-89).
- Version order is portal `updated_at` (UTC, D-46), never Fabric time.

## 8. Transaction and commit boundaries

| Boundary | Atomic unit | Failure in between |
|---|---|---|
| Portal seed (D-23) | One transaction for the whole `.sql` file | Nothing visible to Fabric |
| Portal edit | One row (D-46); a new value is three `lang` rows plus map rows; a sector-label edit is one row at a time | A load may see part of a value or two labels for one sector; the next load completes it; I12 keeps the label single-valued meanwhile |
| `Copy_BRZ` | One Delta append | No commit, or the batch is in bronze only |
| `Copy_L1` | One Delta overwrite (V1) | L1 keeps its previous version; watermark and guard still point at the old batch |
| Dictionary node | One MERGE for the whole dictionary | Previous dictionary stays; edges not advanced; node reruns |
| Consumers | Existing node MERGE | Unchanged |

No cross-table transaction. Every boundary is safe to repeat.

## 9. Idempotency

- Bronze: a repeated load adds duplicate versions; nil effect after step 1 of §6.2.
- L1 overwrite and dictionary MERGE: same input → same table; the node reports 0 / 0 / 0 and no new target version, so consumers do not recompute.
- Sector label: a pure function of the live dictionary rows.
- Seed script: guarded by `amenity_hash`, `policy_hash` and the D-66 key; a second run fails on the constraints and changes nothing.

## 10. Concurrency

- Master pipeline concurrency 1; no ctrl lock needed because it writes no node table.
- Dictionary node and consumers run under `wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M`.
- Portal writers during a Copy: one statement snapshot per table; a transaction committing late with an older `updated_at` is covered by the 10-minute overlap.
- The two legacy init notebooks are hand-run and read live dictionary rows with `is_category = false`.

## 11. Retry and recovery

- Copy activities: retry 2, 60 s. The next scheduled run repeats the same window because the watermark did not move.
- Row committed more than 10 minutes after its `updated_at`: not detected; recovered by the next edit of that row or `p_full_reload = true` (accepted, D-63).
- Shifted or zone-less `lower` (I13 broken): Copy reads 0 rows on every run; recovery is to fix the expression and run `p_full_reload = true`. Prevented by V2 before the first incremental run.
- Bronze or L1 dropped: `p_full_reload = true` reloads the current portal state; version history is lost, the dictionary is unaffected.
- Dictionary node failed on I9: rerun the master pipeline, then the node reruns on the next flow or with `p_force_nodes`.

## 12. Partial failure

| Case | Behaviour |
|---|---|
| Portal or connection down | Master pipeline fails; L1 and dictionary keep last state; POI flows continue |
| Bronze written, L1 not | Self-heals on the next run (§6.1) |
| L1 empty or missing keys of live dictionary rows | I9 gate: `QualityGateError`, no soft delete. NB_00 handling of descendants: V5 |
| Map row whose (`enum_group_code`, `enum_code`) has no active value in a `lang` | Dropped by the inner join; counted `orphan_map_rows` |
| Map row joining more than one value row for a `lang` (any `is_category`) | Quarantined; counted |
| Google `gg_type` value resolving to more than one place type among `is_category = true` rows | All `is_category = true` rows of that value quarantined; counted; affected POIs take the D-92 fallback. An `is_category = false` row with the same `enum_map_value` is neither counted nor quarantined |
| Partner value resolving to more than one `enum_code` within (`business_sector_code`, `enum_group_code`) among `is_category = true` rows | Same |
| One sector has more than one `business_sector` label in a `lang` | Not quarantined; I12 picks `min`; counted `sector_label_conflicts` |
| Consumer omits the `is_category` filter | Design fault, not a data fault: caught by the consumer's duplicate-key `QualityGateError` or by the reconciliation of cutover step 4 |
| Value deactivated | Dictionary rows soft-deleted → `slv_poi_amenity` → `gld_srv_poi_amenity` → `apps.srv_poi_amenity` get `deleted_at` on their next recompute and transfer (D-45). No DROP |
| Place type deactivated | POIs of that type take the D-92 fallback on the next recompute |

Accepted residual: a legitimate mass deactivation and an operator mistake look the same; no threshold is set because no evidence supports a number. `deactivated_rows` exposes it.

## 13. Observability

- Master pipeline: Fabric run history and failure alert; per row `_loaded_at`, `_pipeline_run_id`, `_watermark_from`. No `ctrl_log_*` row. Idle runs leave no data trace; freshness is judged from run status.
- Dictionary node: `ctrl_log_table_run` (`inserted_rows`, `updated_rows`, `deactivated_rows`, `qg_json`). `qg_json` metrics: `l1_rows`, `l1_duplicate_versions`, `version_conflict`, `orphan_map_rows`, `inactive_rows`, `quarantined_rows` by rule, `l1_max_updated_at`, `category_rows`, `amenity_rows`, and `sector_label_conflicts` = number of (`business_sector_code`, `lang`) pairs with more than one distinct `business_sector` among the rows written (D-97; name fixed here).
- Consumers: unmatched raw values by source and sector (D-48), POIs on the D-92 fallback, NULL-sector POIs, `vehicle_types` arrays longer than one (D-85), keys outside the POI's sector (D-84).

## 14. Security

- Fabric connection to the portal uses a read-only role with `SELECT` on the three tables only; the credential lives in the Fabric connection, never in pipeline JSON, notebooks, or the repository; the connection is rebound per environment.
- Master tables hold no personal data. Pipeline queries interpolate only pipeline-computed timestamps. Notebooks use portal text as data in DataFrame joins, never as SQL text.

## 15. Rollout, rollback, forward recovery

This task: Main edits `amenity_design.md`. Rollback = restore the file from Git.

Implementation task (the design file states this order; its `runtime-runbook.md` carries the steps, `AGENTS.md` §8):

1. Portal DDL and seed (D-23) with the assertions of §17.
2. One DEV copy to record lakehouse types (D-74); resolve the `[VERIFY]` list; V2 must pass before the first incremental run.
3. DDL for `brz_pm_*`, `slv_pm_*`, `slv_ref_dictionary_amenities`; deploy the master pipeline; first run reads everything.
4. Build the dictionary with its two consumer edges inactive; reconcile against the old dictionaries (`is_category = true` rows against place type per POI, `is_category = false` rows against amenity rows per POI). Stop for user review.
5. Stop the schedules of the 15M and gold flows; wait until `wm_flow__*` locks are free.
6. Deploy consumer notebooks; switch edges; recreate the tables whose key or columns change (`slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`; column changes on `slv_poi_entity_non_enrich`, `gld_enr_poi_info`, `gld_srv_poi_info`, `apps.srv_poi_info`) and delete their `wm_e__` rows. `apps.srv_poi_amenity` changes together with the API release (D-17): hard dependency.
7. Run the flows; verify; rerun the two legacy init notebooks (D-19).
8. Retire `ref_dictionary_amenities` and `ref_dictionary_place_type` only after verification.

Rollback before step 8: redeploy the previous notebooks, reactivate the old edges, recreate the old-shape tables, let `RECOMPUTE` rebuild from silver. Forward recovery: fix the map or value in the portal, or the node, and rerun; no table is hand-edited.

## 16. Implementation plan (this task)

1. Main applies the round 2 edit list of the Main brief to `amenity_design.md` (§1, §6 commit table, §7 to §11, §13).
2. Main removes the SQL-002 entry from `decision.md` → `Sai lệch so với kiến trúc`, because §6.1 and §17 here now carry the same text as the design file.
3. Document checks of the Main brief; `vv.py verify`; review round 2 (`sql-data-reviewer`, EX-REVIEW).

`policy_design.md` and `business_category_gg.json` need no change in round 2.

## 17. Verification

Tests: Not applicable: no executable code changes in this task.

Document checks: listed in the Main brief.

Seed assertions the design file must require from the D-23 script: zero duplicate `amenity_hash`, `policy_hash`, and D-66 key; one `amenity_id` / `policy_id` per value across three `lang`; every map row joins exactly one value per `lang`; each google place type value and each partner (sector, group, value) resolves to one `enum_code`; one (`category_group_code`, `enum_group_code`) place type pair per sector; totals of §5.

`[VERIFY]` list for the implementation task (recorded in the design, not needed for this task):

- V1: Copy overwrite to a Lakehouse table is one Delta commit and keeps the table id.
- V2: `timestamptz` keeps microseconds and UTC through Copy and the SQL endpoint. Lost microseconds: the guard never matches, only bronze growth. UTC shift: `lower` is wrong and may sit after the true portal maximum, Copy reads 0 rows on every run, and portal edits do not reach bronze or L1 until `p_full_reload = true`. V2 must pass before the first incremental run. Pass criterion: after one load, `MAX(updated_at)` of `slv_pm_<t>` read through the SQL endpoint equals `max(updated_at)` of the portal table, both compared in UTC.
- V3: Lakehouse-table Copy source reads the Delta table directly.
- V4: additional columns on a Lakehouse sink.
- V5: NB_00 handling of descendants of a failed node.
- V6: library hook for the I9 gate (compares L1 keys with the live rows of the one dictionary).
- V7: the gold → `apps` transfer carries `deleted_at` and supports the new key.

## 18. Open questions for the user

None. Round 1 Q1–Q6 are closed by D-88 to D-93; review round 1 by D-96, D-97 and the SQL-002 disposition.
