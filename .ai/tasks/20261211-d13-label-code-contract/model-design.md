# Model design: 20261211-d13-label-code-contract

## Scope

Base task: `20261210-amenity-consumer-cutover` (T2). Its `model-design.md` is the base model, and its `architecture.md` §5.3, §5.5, §5.6, §5.10, §7 and Appendix C describe the current contract. This task carries out cutover ledger D-13 and takes over runbook steps 12–13 (cutover D-14). Scope is set by ledger D-01 and `request.md` Scope.

Model sources:

- **No proposal.** The task has no `proposal.md`, `problem-analysis.md` or `requirements-analysis.md`. This design therefore cannot cite `proposal.md` `## Dòng thay đổi` or `## ctrl_cfg_schema_registry`; it cites the request instead (item 1).
- **Request.** `request.md` "User outcome" items 1–3, Scope and Acceptance criteria. These restate cutover D-13 word for word.
- **Task ledger** (`decision.md` `## Quyết định hiện hành`): D-01 (scope), D-02 (classification).
- **Cutover ledger, cited and not changed:**
  - D-04: Copy Job and `apps` dependants are unknown and owned by T3.
  - D-07: legacy `business_category_code`, option A.
  - D-11: legacy sector `other`.
  - D-12: one legacy notebook with `p_scope`.
  - D-13: this change.
  - D-14: `apps` migrates once, straight to the final schema.
- **Design-lock rows, cited and not changed:** D-10, D-41, D-42, D-57, D-64, D-69, D-91, D-92, D-96, D-97, as `amenity_design.md` §7–§9 quote them.
- **Repo facts read:**
  - `NB_SETUP_INITIAL_DDL` `init_tables`;
  - `NB_GLD_SRV_POI_INFO` `srvinfobuild`, `NB_GLD_SRV_POI_AMENITY` `srvamenitybuild`, `NB_GLD_SRV_POI_MULTI_LANG` `srvmlbuild`;
  - `NB_SETUP_LEGACY_GOLD_POI`: `lgpconst`, plus the info, multi_lang and amenity stages of `lgpmain`. These were read by search because this run has no shell for `scripts/vv.py toc`;
  - `sql/postgres/gld_srv_serve.pg.sql`;
  - both mapping docs.

Out of scope: every invariant, ordering, commit boundary, migration and rollout decision (Architect); `services/data-serving-service` (T3); `slv_ref_dictionary_amenities` (T1).

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `lh_vv_gold.dbo.gld_srv_poi_info` | Gold serving | Unchanged. One row per `poi_id` (`srvinfobuild` `pk=("poi_id",)`). Holds node rows and `LEGACY_INIT` rows (`load_origin`) | `NB_GLD_SRV_POI_INFO` (`srvinfobuild`), `PL_VV_TRANS_SLV_TO_GLD_30M`. Legacy rows: `NB_SETUP_LEGACY_GOLD_POI` `p_scope = gld` |
| `lh_vv_gold.dbo.gld_init_srv_poi_info` | Gold init (setup) | Same as `gld_srv_poi_info` | DDL: `NB_SETUP_GLD_INIT_DDL`. Rows: `NB_SETUP_LEGACY_GOLD_POI` `p_scope = gld_init` (cutover D-12) |
| `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | Gold serving | Unchanged. One row per (`poi_id`, `lang`) (`srvmlbuild` `pk=("poi_id", "lang")`). The two new label columns depend on that row's `lang` | `NB_GLD_SRV_POI_MULTI_LANG` (`srvmlbuild`), `PL_VV_TRANS_SLV_TO_GLD_30M`. Legacy rows: `NB_SETUP_LEGACY_GOLD_POI` `gld` |
| `lh_vv_gold.dbo.gld_init_srv_poi_multi_lang` | Gold init (setup) | Same as `gld_srv_poi_multi_lang` | DDL: `NB_SETUP_GLD_INIT_DDL` (not read, item 14). Rows: `NB_SETUP_LEGACY_GOLD_POI` `gld_init` |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | Gold serving | Unchanged in value: one POI × one amenity value × one `lang`. The key is renamed (`## Keys`) | `NB_GLD_SRV_POI_AMENITY` (`srvamenitybuild`), `PL_VV_TRANS_SLV_TO_GLD_1H`. Legacy rows: `NB_SETUP_LEGACY_GOLD_POI` `gld` |
| `lh_vv_gold.dbo.gld_init_srv_poi_amenity` | Gold init (setup) | Same as `gld_srv_poi_amenity` | DDL: `NB_SETUP_GLD_INIT_DDL`. Rows: `NB_SETUP_LEGACY_GOLD_POI` `gld_init` |
| `apps.srv_poi_info` | PostgreSQL serving | One row per `poi_id` | None in the repo. Gold → `apps` Copy Job, configuration unknown (cutover D-04) |
| `apps.srv_poi_multi_lang` | PostgreSQL serving | One row per (`poi_id`, `lang`) | Same Copy Job (D-04) |
| `apps.srv_poi_amenity` | PostgreSQL serving | Same as `gld_srv_poi_amenity` | Same Copy Job (D-04) |
| `lh_vv_silver.dbo.slv_poi_amenity` | Silver | Unchanged: (`poi_id`, `enum_group_code`, `enum_code`, `lang`). Two value columns are added only if the Architect chooses option S of item 4 | `NB_SLV_POI_AMENITY`, `PL_VV_TRANS_SLV_TO_ENR_15M` |
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | Silver, input only | Unchanged. Key `poi_id` (cutover architecture §7) | `NB_SLV_POI_ENTITY_NON_ENRICH` |
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | Silver, input only | Unchanged | Landing, DDL only |
| `lh_vv_silver.dbo.slv_ref_dictionary_amenities` | Silver reference, input only (T1) | Unchanged: one active map row × one `lang` (§7) | `NB_SLV_REF_DICTIONARY_AMENITIES` (T1) |

**Control rows.** No `ctrl_*` schema change.

- If `NB_GLD_SRV_POI_MULTI_LANG` reads the dictionary (item 6, option A), `ctrl_mng_pipeline_config` needs one new edge in `PL_VV_TRANS_SLV_TO_GLD_30M`: `slv_ref_dictionary_amenities` → `gld_srv_poi_multi_lang`.
- If `NB_GLD_SRV_POI_AMENITY` reads it (item 4, option G), it needs the edge `slv_ref_dictionary_amenities` → `gld_srv_poi_amenity` in `PL_VV_TRANS_SLV_TO_GLD_1H`.

The Architect decides both.

## Keys

`poi_id` does not change and never contains a language (`AGENTS.md` §7). Formula sources:

- **Third party:** `uuid_format(md5(concat(source_name, source_id)))` (`HASH_MD5_UUID`, `AGENTS.md` §7).
- **Partner:** `uuid_format(md5(concat(id, 'partner')))` from `slv_pn_business_services.id` or `slv_pn_business_service_i18ns.business_service_id` (`AGENTS.md` §7). `srvmlbuild` uses this formula for P2 rows (`uuid_md5(business_service_id, 'partner')`).
- **Legacy rows:** `poi_id` of the OK row in `gld_poi_legacy_id_map`, joined by `legacy_poi_id` (`lgpmain`: `mp`, `vi_key._new`). The formula behind the map is not in the files read. It is unchanged by this task.

**`gld_srv_poi_info`, `gld_init_srv_poi_info`, `apps.srv_poi_info`**

- Primary / MERGE key: (`poi_id`). Unchanged.
- `business_sector` and `business_category` become codes but stay outside the key.
- Logical references, not enforced:
  - `business_sector` → `slv_ref_dictionary_amenities.business_sector_code`;
  - `business_category` → `enum_code` of `is_category = true` rows, or a sector code on fallback (D-92), or `other` (D-11, §8).

**`gld_srv_poi_multi_lang`, `gld_init_srv_poi_multi_lang`, `apps.srv_poi_multi_lang`**

- Primary / MERGE key: (`poi_id`, `lang`). Unchanged.
- The labels come from dictionary relations keyed by code + `lang` (`## Columns`). They are aggregated to one row per relation key before the join, so the join cannot multiply rows (D-97 pattern).

**`gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `apps.srv_poi_amenity`**

- Current key: (`poi_id`, `enum_group_code`, `enum_code`, `lang`) (`srvamenitybuild`, `init_tables`, PG PK, Appendix C `am_key`).
- Target key: (`poi_id`, `amenity_group`, `amenity`, `lang`) (request item 3; cutover D-13).
- The rename is 1-1 on values:
  - target `amenity_group` = today's `enum_group_code`;
  - target `amenity` = today's `enum_code`.

  So the grain and the set of key values do not change, and the rename alone creates no duplicates. Each writer keeps its duplicate-key guard: silver `QualityGateError`; legacy `dup_key_n` = 0.
- `category_group` (code) and `business_sector` stay outside the key.
- Logical reference, not enforced: (`amenity_group`, `amenity`, `lang`) → `slv_ref_dictionary_amenities` (`enum_group_code`, `enum_code`, `lang`) with `is_category = false`.
- Name reuse:
  - `amenity_group` and `category_group` already exist with label meaning: today's `amenity_group` in gold, and `category_group` in the dictionary.
  - `amenity` is a column name that the cutover dropped.

  After the change, gold `amenity_group` and `category_group` hold codes. Item 9 covers what this means for the Copy path.

**`slv_poi_amenity`**: key unchanged (`poi_id`, `enum_group_code`, `enum_code`, `lang`).

## Columns

Types are given as Lakehouse / PostgreSQL. "NN" means `NOT NULL`. Only affected columns are listed; all other columns keep the `init_tables` spec. Positions marked "proposed" are not stated by the user (item 10).

### `gld_srv_poi_info`, `gld_init_srv_poi_info`, `apps.srv_poi_info`

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| all three | `business_sector` | `STRING` / `text` | yes | **Node:** `slv_poi_entity_non_enrich.business_sector`, 1-1 (unchanged mapping). **Legacy:** `lower(trim(poi_master.business_sector))` of the `vi` row (proposed; item 8) | Request item 2: "`business_sector` holds the code". §9 entity row and mapping info §1 l.32 say the entity value is already the code. The author input says it is a label (item 7). Position 4, unchanged |
| all three | `business_category` | `STRING` / `text` | yes | **Node:** `slv_poi_entity_non_enrich.business_category_code`, 1-1. Includes the D-92 fallback (sector code), the D-97 rule and google `other` (§8). **Legacy:** the value that `lgpmain` computes today as `business_category_code`: D-07 option A match within the sector; else `lower(trim(business_sector))`; `other` accepted (D-11); NULL when the sector is blank | Request item 2; acceptance "`business_category` hold dictionary codes (fallback rules D-92, D-97, D-11 `other` kept)". Position 5, unchanged. The entity's `business_category` (an `en` label) is no longer read by `srvinfobuild` |
| all three | `business_category_code` | `STRING` / `text` | yes | — | **Dropped** (request item 2). Removed from `ENT_COLS`, `OUT_COLS`, the `srvinfobuild` select, the `init_tables` spec and the PG file. Today it is the last `OUT_COLS` item, and physically after `load_origin` (mapping info l.31). DEV `apps.srv_poi_info` never received it, because Phase B was not run (D-14) |
| `gld_*` (2) | `load_origin` | `STRING` | yes | Legacy notebook (`legacyidpy` of `NB_CREATE_DDL`) | Unchanged; gold-only; excluded from `apps` (cutover §5.10 B-1) |
| `gld_*` (2) | `old_address`, `price_level`, `price_min`, `price_max` | unchanged | yes | unchanged | Unchanged; gold-only; excluded from `apps` (B-1; mapping info l.30) |
| `apps.srv_poi_info` | `ingestion_ts` | `timestamp without time zone` | yes | PostgreSQL only | Kept (PG file header; exception D-3 of `20261116-srv-poi-info-is-active`) |
| all three | `row_hash` | `STRING` / `text` | yes | node library | `sha2(to_json(struct(business columns)), 256)` (`02_NAMING_CONVENTION.md` §5.2 table). The input drops `business_category_code`, and `business_category` changes value, so every live row gets a new hash once |

Target `apps.srv_poi_info` = the repo `CREATE TABLE` without `business_category_code`. The other columns, their order and PK (`poi_id`) are unchanged.

### `gld_srv_poi_multi_lang`, `gld_init_srv_poi_multi_lang`, `apps.srv_poi_multi_lang`

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| all three | `business_sector_label` | `STRING` / `text` | yes | The row POI's sector code: node = entity `business_sector` by `poi_id`; legacy = the legacy info sector code. Looked up in the D-97 relation at (`business_sector_code`, row `lang`), where the label = `min(business_sector)` over all live dictionary rows of the pair (both `is_category` values) | **Added** (request item 1). Rule from §8 "Không khớp" and D-97: one row per pair, aggregated before the join. No pair for that `lang`, sector `other` (not in the dictionary, D-11), or NULL sector → NULL (proposed; item 11). Position: proposed after `review_summary`, before `row_hash` (gold); after `experience`, before `row_hash` (`apps`) |
| all three | `business_category_label` | `STRING` / `text` | yes | The row POI's category code: node = entity `business_category_code`; legacy = the new info `business_category`. Steps, in order: (1) the category relation on `is_category = true` live rows at (`enum_code`, `lang`), label = `min(enum_label)` with one row per key, aggregated before the join; (2) when there is no hit, the D-97 sector label at (code, `lang`), because a fallback code is a sector code (§8 D-92); (3) otherwise NULL | **Added** (request item 1). §8 "Nhãn ngôn ngữ khác của POI đã khớp" plus the D-97 fallback. `min` aggregation follows the D-97 pattern; §8 itself says "distinct" (item 12). Code `other` → NULL (proposed; item 11). Position: right after `business_sector_label` |
| all three | `row_hash` | `STRING` / `text` | yes | node library | Two business columns are added, so every live row gets a new hash once (as mapping info l.28, l.30 record for earlier additions) |
| `gld_*` (2) | `story`, `local_tips`, `review_summary` | `STRING` | yes | unchanged | Unchanged. Not in `apps.srv_poi_multi_lang` in the repo. Mapping info l.30 states `story` and `local_tips` are gold-only; `review_summary` is not stated (item 13) |
| `apps.srv_poi_multi_lang` | `ingestion_ts` | `timestamp without time zone` | yes | PostgreSQL only | Kept |

A P2 row of `srvmlbuild` (i18n only, `source_name = partner`) gets its labels through the same entity lookup by `poi_id`. No entity row → both labels are NULL.

### `gld_srv_poi_amenity`, `gld_init_srv_poi_amenity`, `apps.srv_poi_amenity`

Target column order (proposed, item 10): `poi_id`, `business_sector`, `category_group`, `amenity_group`, `amenity`, `lang`, `category_group_label`, `amenity_group_label`, `amenity_label`, `row_hash`, `created_at`, `updated_at`, `deleted_at`; then `load_origin` (gold) / `ingestion_ts` (`apps`).

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| all three | `poi_id` | `STRING` / `text` | NN | unchanged | Key |
| all three | `business_sector` | `STRING` / `text` | yes | Dictionary `business_sector_code` of the matched row (silver `d1amenbuild`; legacy Appendix C `values`) | **Unchanged: code** (mapping amenity l.21, l.35). Target not stated by the user (item 5) |
| all three | `category_group` | `STRING` / `text` | yes (proposed) | Dictionary `category_group_code` of the matched `is_category = false` row; carrier per item 4 | **Added under a new meaning** (request item 3: "`category_group_code` -> `category_group`"). There is no such column in gold or silver today |
| all three | `amenity_group` | `STRING` / `text` | NN | Today's `enum_group_code` (dictionary `enum_group_code`) | **Renamed from `enum_group_code`; key** (request item 3). Same name as today's label column, new meaning |
| all three | `amenity` | `STRING` / `text` | NN | Today's `enum_code` | **Renamed from `enum_code`; key** (request item 3) |
| all three | `lang` | `STRING` / `text` | NN | Dictionary `lang` | Key; unchanged (D-10, D-41) |
| all three | `category_group_label` | `STRING` / `text` | yes (proposed) | Dictionary `category_group` (label of `lang`) of the matched row; carrier per item 4 | **Added** (request item 3: "`category_group` -> `category_group_label`") |
| all three | `amenity_group_label` | `STRING` / `text` | yes | Today's `amenity_group` (dictionary `amenity_group`, label of `lang`, D-57) | **Renamed from `amenity_group`** (request item 3) |
| all three | `amenity_label` | `STRING` / `text` | yes | Today's `enum_label` | **Renamed from `enum_label`** (request item 3) |
| all three | `enum_group_code`, `enum_code`, `enum_label` | — | — | — | **Removed** as names (renamed above) |
| `gld_*` (2) | `load_origin` | `STRING` | yes | Legacy notebook | Unchanged; gold-only; excluded from `apps` (B-1) |
| `apps.srv_poi_amenity` | `ingestion_ts` | `timestamp without time zone` | yes | PostgreSQL only | Kept |
| all three | `row_hash` | `STRING` / `text` | yes | node library / `to_target` | The hashed JSON contains column names, so the rename and the two added columns rehash every row once. Today's hash inputs: `business_sector`, `enum_group_code`, `enum_code`, `lang`, `amenity_group`, `enum_label`. Target inputs: the nine business columns above |

**Value rule when one amenity key maps to several `category_group` values.** This case means the same (`amenity_group`, `amenity`, `lang`) for one POI, reached from more than one dictionary row with different `category_group_code`. The grain has no sector or map row, so the value set must be single-valued per key. Proposed rule: add `category_group` and `category_group_label` to the existing per-key value-conflict rule.

- **Silver:** `min()` aggregation plus the `value_cols_conflict` stop (mapping amenity l.19).
- **Legacy:** the `_labels_n` struct. The key is dropped and counted in `label_drop_n` (Appendix C).

Whether such rows exist is not shown (item 4).

### `slv_poi_amenity` (only under item 4, option S)

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_poi_amenity` | `category_group_code` | `STRING` | yes (proposed) | Matched dictionary row, `is_category = false` | Proposed addition; keeps dictionary names in silver. Needs a recorded decision (`request.md` Out of scope) |
| `slv_poi_amenity` | `category_group` | `STRING` | yes (proposed) | Matched dictionary row, label of `lang` | Same as above. Same per-key conflict rule as `amenity_group` and `enum_label` |

## Lineage

| table | bronze read | silver read | gold read |
|---|---|---|---|
| `gld_srv_poi_info` | None | Unchanged: `slv_poi_entity_non_enrich`, `slv_enr_poi_destination`, `slv_enr_poi_info_multi_lang`, `slv_3p_poi_rating`, `slv_3p_poi_review`, `slv_poi_media_info`, `slv_3p_poi_price` (`srvinfobuild` `SPEC.inputs`). Entity columns read: `business_sector` and `business_category_code`; `business_category` is dropped from the read | None |
| `gld_srv_poi_multi_lang` | None | `slv_enr_poi_info_multi_lang`, `slv_poi_entity_non_enrich` (now also `business_sector`, `business_category_code`), `slv_pn_business_service_i18ns`. Plus `slv_ref_dictionary_amenities` (live rows, both `is_category` values) under item 6 option A | None |
| `gld_srv_poi_amenity` | None | `slv_poi_amenity` (edge 96). Plus `slv_ref_dictionary_amenities` only under item 4 option G | None |
| `slv_poi_amenity` | None | Unchanged (cutover model `## Lineage`) | None |
| `gld_*` legacy rows and `gld_init_*` (6) | None | `slv_ref_dictionary_amenities` at the pinned version (`DICT`, `lgpconst`): live `is_category = false` rows for amenity; `is_category = true` rows for the info code (D-07); for the new multi_lang labels, the same relations as the node | Source: the old gold of the source workspaces (`poi_master`, `poi_detail`, `poi_enrichment_display`, rating, review, map), per D-12. The notebook also reads its own target tables (`INFO_FQ` for parents and `prev`, `stale_count`). Both are existing behaviour of the setup notebook, not node reads, and this task does not change them |
| `apps.srv_poi_info` / `apps.srv_poi_multi_lang` / `apps.srv_poi_amenity` | — | — | Copy Job from the matching `gld_srv_poi_*` (D-04). Not a notebook read |

No `NB_GLD_*` node reads another gold table. Under option A of item 6 and option G of item 4, the extra read is silver (`slv_ref_dictionary_amenities`).

## Conflicts and questions

1. **No proposal.** `proposal.md`, `problem-analysis.md` and `requirements-analysis.md` are absent, so `## Dòng thay đổi` and `## ctrl_cfg_schema_registry` cannot be cited. The files read do not show whether `ctrl_cfg_schema_registry` has rows for the six gold tables that list columns or keys. Question: does the registry need rows updated for the renamed, added and dropped columns and the new amenity key?

2. **`NB_CREATE_DDL` and `NB_SETUP_GLD_INIT_DDL` not read.** They are outside the read set. The current columns here come from `init_tables`, the node cells and the mapping docs. Main should reconcile them with `vv.py show` before the Architect gate, in particular:
   - the physical position of `load_origin` and `business_category_code`;
   - the init DDL of all three `gld_init_*` tables.

3. **D-11 conflict on legacy `other` rows.** D-11 says that legacy rows with sector `other` "giữ nguyên nhãn `business_category` cũ". Under request item 2, `business_category` holds the code (`other`), so the old legacy label would no longer be stored anywhere. Options:
   - (a) accept the loss;
   - (b) write the old per-`lang` legacy label (from `poi_master` rows by `lang`) into `business_category_label` of the legacy multi_lang rows, for codes without a dictionary label;
   - (c) NULL.

   This design proposes (c), the same rule as node rows. It needs a user decision because it changes the effect of D-11.

4. **Carrier of the amenity category group (silver vs gold).** `slv_poi_amenity` has no `category_group_code` or `category_group` today. Options:
   - **(S)** `NB_SLV_POI_AMENITY` carries them from the matched dictionary row (two silver columns), and gold stays a 1-1 rename. This keeps the shared lookup in silver (`AGENTS.md` §7) and needs no new gold edge, but it is a silver change that needs a ledger decision.
   - **(G)** `NB_GLD_SRV_POI_AMENITY` joins `slv_ref_dictionary_amenities` on (`business_sector_code`, `enum_group_code`, `enum_code`, `lang`) with `is_category = false`, aggregated before the join. This needs a new edge and repeats the lookup in gold.

   Recommendation: S.

   Unknown either way: whether one (`enum_group_code`, `enum_code`) has more than one `category_group_code`. It could happen within a sector, or across sectors that a POI cannot span. §7 does not say. The proposed rule (per-key conflict, stop in silver, drop in legacy) needs confirming, and nullability (dictionary NOT NULL vs proposed nullable) needs a decision.

5. **`business_sector` on amenity.** Today it holds a code (mapping amenity l.21). The user does not state the target. Options:
   - (a) keep it as a code with no label (recommended): it equals the POI sector because of the sector filter (D-64, D-69), and the per-`lang` label is in `gld_srv_poi_multi_lang.business_sector_label`;
   - (b) keep the code and add `business_sector_label` (D-97 relation at (code, `lang`));
   - (c) store a label.

6. **Where the multi_lang labels are computed.** The D-97 relation is built inside `NB_SLV_POI_ENTITY_NON_ENRICH` and is not persisted. Options:
   - **(A)** `NB_GLD_SRV_POI_MULTI_LANG` reads `slv_ref_dictionary_amenities` and builds both relations. This is a new edge (`## Entities and grain`), and the D-97 rule then exists in two nodes plus the legacy notebook.
   - **(B)** Silver persists the per-(code, `lang`) labels: a new silver table or new columns. This keeps the shared rule in silver (`AGENTS.md` §7) but is a silver change.

   This needs a decision. Main's recommendation is A, with the rule text cited from §8 and D-97, unless the Architect judges that §7 requires B.

7. **Entity `business_sector`: code or label?** The author input says the entity carries only the label. The files read say code:
   - §9 entity row ("`business_sector` = mã");
   - D-42;
   - mapping info l.32 (`business_category_code` fallback "bằng `business_sector`");
   - mapping amenity l.13 and l.16 (sector filter by `business_sector_code` = entity `business_sector`).

   If it is a label, `gld_srv_poi_info.business_sector` needs a code lookup that no file defines. Question: confirm with a runtime probe before the Architect gate.

8. **Legacy `business_sector` normalisation.** `lgpmain` writes `poi_master.business_sector` as is, and only the code lookup uses `lower(trim())` (D-11). The target says the column holds the code. Question: write `lower(trim(business_sector))` (proposed), or the raw value? D-07's P05 check covered only the lookup form.

9. **Same names, new meaning on the Copy path.** After the change, gold `amenity_group` and `category_group` hold codes, and `amenity_group` held a label before. In `apps` today, `amenity_group` is a label column. If the Copy Job maps by name (B-1, unknown), mixing old and new schemas on either side moves codes into label columns without any error. The same applies to `gld_srv_poi_info.business_category` (label → code). Blocking for Phase B, and not assumed here (D-04):
   - Copy Job mapping, key and write mode (B-1);
   - `apps` dependants (B-2);
   - API build (B-3).

10. **Column positions.** The user does not give an order. Proposed:
    - amenity: codes and key first, then labels;
    - multi_lang: labels appended before the technical columns.

    Positions matter for any positional Copy mapping and for in-place rename versus recreate (Architect).

11. **Missing labels.** The proposed rule is NULL when:
    - the row `lang` has no dictionary row (multi_lang `lang` values come from the enrich and i18n sources; their value set, and whether it matches dictionary `lang`, is not shown);
    - the code is `other`;
    - the sector is NULL.

    Alternative: fall back to the `en` label, or the literal `other`, which matches today's entity `business_category` for google. Question: which one?

12. **Category label relation key and aggregation.** §8 says "distinct (`enum_code`, `lang`, `enum_label`)" and does not include the sector. The proposed design uses key (`enum_code`, `lang`) with `min(enum_label)`, as in D-97. Two questions:
    - Must `business_sector_code` be part of the key, in case an `enum_code` repeats across sectors?
    - Should a category label lookup that hits a code equal to a sector code win over the sector label (proposed order: category first, then sector)?

13. **`apps.srv_poi_multi_lang` vs gold.** Repo `apps` lacks `story`, `local_tips` (gold-only per mapping info l.30) and `review_summary` (not stated). The target "final schema once" (D-14) needs to say whether `review_summary` is gold-only or missing in `apps`.

14. **`gld_init_srv_poi_multi_lang` columns.** `NB_SETUP_GLD_INIT_DDL` was not read. This design assumes the same columns as `gld_srv_poi_multi_lang` plus `load_origin`, as the init amenity and info tables have.

15. **T3 API impact** (out of scope; recorded only):
    - `SrvPoiAmenity` maps `enum_group_code`, `enum_code`, `enum_label`, `amenity_group` (label), which become `amenity_group` (code), `amenity`, `amenity_label`, `amenity_group_label`, plus `category_group` and `category_group_label`;
    - `SrvPoiInfo` loses `business_category_code`, and `business_category` changes from label to code;
    - the multi_lang entity gains two labels.

    No T3 task folder exists (`request.md` Constraints).

16. **Full rewrite volume.** Every live row of the six gold tables gets a new `row_hash` once (`## Columns`). Through the Copy Job, every `apps` row is rewritten. Row counts do not change, because no key changes value. This is for the Architect's runtime and Copy sizing.
