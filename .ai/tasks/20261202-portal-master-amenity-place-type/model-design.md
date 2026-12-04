# Model design — 20261202-portal-master-amenity-place-type

Status: draft, not accepted by the user (`D-MODEL`). Names marked `[PROPOSED]` are new and not yet fixed (`02_NAMING_CONVENTION.md` header rule). `unknown` means the cited files do not show the value; each `unknown` has a question in `## Conflicts and questions`.

## Scope

- Base task: `20261202-portal-master-amenity-place-type` (`task-state.yaml`, `status: waiting_evidence`).
- Implements from `proposal.md`:
  - `## Giải pháp đề xuất` → "Thách thức 1" (one consolidated Portal master of three tables; `ref_dictionary_place_type` and `ref_dictionary_amenities` kept separate with current keys), "Thách thức 3" (`amenity_raw` is not a Portal column; the name stays on the serving chain), and the four key/lifecycle decisions (Portal-assigned ids, immutable stored payload string as business key, stored immutable value code, labels at grain value × `lang`).
  - `## Dòng thay đổi` → all rows, except that every mention of CDC is replaced by the copy path below.
  - `## ctrl_cfg_schema_registry` → last bullet only (Copy Data Activity: no registry row is affected).
- Ledger rows applied (`decision.md` → `Quyết định hiện hành`):
  - `D-COPY` (closed): integration is a daily full Copy Data Activity from Web Portal PostgreSQL into bronze, then a silver transform. No CDC, Debezium, `partner_raw_data`, or `json_path` is modelled.
  - `D-OLD-DATA` (closed): no analysis of the old data. Missing value domains are listed as questions and do not remove any entity, grain, key, or column.
  - `D-PROPOSAL` (not fully accepted): only the unrejected structural choice is used. "Thách thức 4" and data-flow step 2 of `proposal.md` are superseded by `D-COPY`.
  - `D-DRAFT`, `D-MODEL`: not accepted; this document replaces the earlier CDC-based model content.
- Ownership boundary used here: Portal owns the partner vocabulary (stored payload string, value code, labels, usage state). The data platform owns `source_name = google` rows, `category_group`, the estimate columns, and `service_flags`.
- Out of scope: Portal UI, policy tables, source edits, architecture (state ownership mechanics, commit boundaries, ordering, idempotency, retry, recovery, rollout), `notebooks_lgc/`, `docs/context/3p-google/*.txt`.
- `requirements-analysis.md` does not exist in the task folder.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `master_value_set` `[PROPOSED]` (working name, `proposal.md` "Thách thức 1") | Web Portal PostgreSQL (source) | One finite-value field of one business sector | Not applicable (Portal-owned) |
| `master_value` `[PROPOSED]` | Web Portal PostgreSQL (source) | One value of one value set | Not applicable (Portal-owned) |
| `master_value_i18n` `[PROPOSED]` | Web Portal PostgreSQL (source) | One value × one language | Not applicable (Portal-owned) |
| Bronze landing of `master_value_set` — name unknown (question 1) | `lh_vv_bronze.dbo` | Same as source: one value set, full image of the latest daily copy | Not applicable (written by Copy Data Activity, `D-COPY`) |
| Bronze landing of `master_value` — name unknown (question 1) | `lh_vv_bronze.dbo` | Same as source: one value | Not applicable (Copy Data Activity) |
| Bronze landing of `master_value_i18n` — name unknown (question 1) | `lh_vv_bronze.dbo` | Same as source: one value × one language | Not applicable (Copy Data Activity) |
| `slv_pn_master_value_set` `[PROPOSED]` | `lh_vv_silver.dbo` (silver L1, source structure) | One value set | unknown (question 3) |
| `slv_pn_master_value` `[PROPOSED]` | `lh_vv_silver.dbo` (silver L1, source structure) | One value | unknown (question 3) |
| `slv_pn_master_value_i18n` `[PROPOSED]` | `lh_vv_silver.dbo` (silver L1, source structure) | One value × one language | unknown (question 3) |
| `ref_dictionary_place_type` (rows `source_name = partner` only) | `lh_vv_silver.dbo` (ref) | Unchanged: one (`source_name`, `place_type`) | unknown for the partner-row build (question 3). Today: seed in `NB_SETUP_INITIAL_DDL`, `NB_SETUP_POI_ENTITY`, `NB_CREATE_DDL` (H-03, H-05) |
| `ref_dictionary_amenities` (rows `source_name = partner` only) | `lh_vv_silver.dbo` (ref) | Unchanged: one (`source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`) | unknown for the partner-row build (question 3). Today: seed in `NB_SETUP_INITIAL_DDL`, `NB_SETUP_POI_AMENITY`, `NB_CREATE_DDL` (H-03, H-05) |
| `slv_poi_entity_non_enrich` | `lh_vv_silver.dbo` (silver L2, N6) | Unchanged: `poi_id` | `NB_SLV_POI_ENTITY_NON_ENRICH` (no change) |
| `slv_poi_amenity` | `lh_vv_silver.dbo` (silver L2, N7) | Unchanged: (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) | `NB_SLV_POI_AMENITY` (no change) |
| `gld_enr_poi_info` | `lh_vv_gold.enr` | Unchanged | `NB_ENR_POI_INFO` (no change) |
| `gld_srv_poi_amenity` | `lh_vv_gold.dbo` | Unchanged: same grain as `slv_poi_amenity` (H-15) | Not named in the files read; no change |
| `apps.srv_poi_amenity` | Serving PostgreSQL | Unchanged: same grain as `gld_srv_poi_amenity` | Not applicable |

Not built (per `proposal.md` → `## Dòng thay đổi`): `amenity`, `amenity_i18n`, `policy_field`, `policy_field_i18n`, `policy_enum`, `policy_enum_i18n`.

Rows `source_name = google` of both dictionaries are not affected and are not modelled here.

## Keys

`poi_id`: no new table in this design carries `poi_id`; the master is a vocabulary and is not attached to any POI. The tables that carry it (`slv_poi_entity_non_enrich`, `slv_poi_amenity`, `gld_enr_poi_info`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`) keep the current formula, unchanged: `AGENTS.md` §7 — third-party `poi_id = uuid_format(md5(concat(source_name, source_id)))` (`HASH_MD5_UUID`); partner `poi_id = uuid_format(md5(concat(id, 'partner')))` from `slv_pn_business_services.id` or `slv_pn_business_service_i18ns.business_service_id` (`uuid_md5(id, lit('partner'))`). `poi_id` never includes language.

| table | primary key | business key (unique) | foreign keys |
|---|---|---|---|
| `master_value_set` | `value_set_id` — assigned by the Portal, stable, never derived from file name, key name, or enum text (`proposal.md` key decision 1) | (`business_sector`, `field_code`). `field_code` must distinguish two same-named fields under different intermediate levels (`proposal.md` "Thách thức 1", H-31) | None |
| `master_value` | `value_id` — assigned by the Portal, stable | (`value_set_id`, `payload_value`): the stored payload string is the business key and is immutable (key decision 2). Additional unique constraint: (`value_set_id`, `value_code`), immutable (key decision 3) | `value_set_id` → `master_value_set.value_set_id` |
| `master_value_i18n` | (`value_id`, `lang`) | Same as primary key | `value_id` → `master_value.value_id` |
| Bronze landing ×3 | Same key columns as the source table; no surrogate added | Same as source | Logical only, same as source |
| `slv_pn_master_value_set` | `value_set_id` | (`business_sector`, `field_code`) | None |
| `slv_pn_master_value` | `value_id` | (`value_set_id`, `payload_value`); unique (`value_set_id`, `value_code`) | `value_set_id` → `slv_pn_master_value_set.value_set_id` (logical) |
| `slv_pn_master_value_i18n` | (`value_id`, `lang`) | Same as primary key | `value_id` → `slv_pn_master_value.value_id` (logical) |
| `ref_dictionary_place_type` | Unchanged: (`source_name`, `place_type`) (H-01, `01_DATA_MODEL.md` §6.1) | Same. For partner rows, `place_type` = `payload_value` | Logical lineage only: partner row ← `slv_pn_master_value` by `payload_value` within the sets selected for place type. No Portal id column is added to this table |
| `ref_dictionary_amenities` | Unchanged: (`source_name`, `business_sector`, `amenity_group`, `amenity_raw`, `amenity`) (H-02, `01_DATA_MODEL.md` §6.1) | Same. For partner rows, `amenity_raw` = `payload_value`, `amenity` = `value_code` | Logical lineage only, as above. No Portal id column is added |
| `slv_poi_entity_non_enrich` | Unchanged: `poi_id` | Unchanged | Unchanged: reads `ref_dictionary_place_type` (H-09) |
| `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` | Unchanged: (`poi_id`, `business_sector`, `amenity_group`, `amenity_raw`) (H-11, H-15) | Unchanged | Unchanged |
| `gld_enr_poi_info` | Unchanged | Unchanged | Unchanged |

Note on key scope mismatch: the Portal business key is scoped by value set (and therefore by sector), while `ref_dictionary_place_type` has no sector in its key and N7 matches `amenity_raw` without sector (H-10, H-12). See questions 9 and 10.

## Columns

Affected columns only. Every column of `source_name = google` rows, and every column of `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `gld_enr_poi_info`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`: no change (`proposal.md` → `## Dòng thay đổi`).

### Portal master (source of record for the partner vocabulary)

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `master_value_set` | `value_set_id` | unknown (question 2) | No | Assigned by Portal | PK. `proposal.md` "Thách thức 1" table; key decision 1 |
| `master_value_set` | `business_sector` | unknown (question 2) | No | Entered on Portal | Must equal the value of `slv_pn_business_services.business_sector` (`## Dòng thay đổi`, row `business_sector`; question 8) |
| `master_value_set` | `field_code` | unknown (question 2) | No | Entered on Portal | Business key with `business_sector`; must separate same-named fields at different intermediate levels (H-31). Format unknown (question 6) |
| `master_value` | `value_id` | unknown (question 2) | No | Assigned by Portal | PK. Key decision 1 |
| `master_value` | `value_set_id` | unknown (question 2) | No | `master_value_set.value_set_id` | FK |
| `master_value` | `payload_value` | unknown (question 2) | No | Entered on Portal | The stored payload string. Business key with `value_set_id`; never updated; a wording change is "add new value, retire old value" (key decision 2). This is the role that is called `amenity_raw` / `place_type` downstream; the Portal has no `amenity_raw` column ("Thách thức 3") |
| `master_value` | `value_code` | unknown (question 2) | No | Stored on Portal | Unique with `value_set_id`; never updated; never recomputed from a label (key decision 3). Generation rule for new values unknown (question 12) |
| `master_value` | usage state — column name and form unknown (question 11) | unknown | unknown | Portal | "Trạng thái dùng" of the value (`proposal.md` "Thách thức 1" criteria table). Hard delete, flag, or timestamp is not decided |
| `master_value` | `display_order` | unknown (question 2) | Yes | Entered on Portal | "Thứ tự hiển thị", only stated for policy enum values (`proposal.md` "Thách thức 1" criteria table). Counts from 1 (`02_NAMING_CONVENTION.md` §5.1 `*_order`). Not read by any dictionary |
| `master_value_i18n` | `value_id` | unknown (question 2) | No | `master_value.value_id` | PK part, FK |
| `master_value_i18n` | `lang` | unknown (question 2) | No | Entered on Portal | PK part. Adding a language adds rows (key decision 4) |
| `master_value_i18n` | `label` | unknown (question 2) | unknown (question 13) | Entered on Portal | Label of the value in `lang`. Sector, group, and field labels are not repeated here (key decision 4) |

Set labels are a Portal form concern and are not modelled for Fabric (key decision 4). Portal audit columns are not shown in any cited file and are not invented (question 2).

### Bronze landing (three tables)

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| Bronze landing of each master table | Every column of the source table, same name | Same as copied; unknown (question 2) | Same as source | Web Portal PostgreSQL table of the same grain, daily full Copy Data Activity | `D-COPY`. One landing table per source table. No added column is designed here; whether the copy stamps a load time or run id is unknown (question 4) |

### Silver L1 (three tables, source structure)

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_pn_master_value_set` | `value_set_id` | unknown (question 2) | No | Bronze landing, same column | PK. `## Dòng thay đổi`, row "Ba bảng `slv_pn_*`": source structure |
| `slv_pn_master_value_set` | `business_sector` | unknown | No | Bronze landing, same column | Same |
| `slv_pn_master_value_set` | `field_code` | unknown | No | Bronze landing, same column | Same |
| `slv_pn_master_value` | `value_id` | unknown | No | Bronze landing, same column | PK |
| `slv_pn_master_value` | `value_set_id` | unknown | No | Bronze landing, same column | FK (logical) |
| `slv_pn_master_value` | `payload_value` | unknown | No | Bronze landing, same column | Copied as stored. Whether it is stored trimmed is unknown (question 10) |
| `slv_pn_master_value` | `value_code` | unknown | No | Bronze landing, same column | Copied, never recomputed (key decision 3) |
| `slv_pn_master_value` | usage state — name and form unknown (question 11) | unknown | unknown | Bronze landing | Copied as stored |
| `slv_pn_master_value` | `display_order` | unknown | Yes | Bronze landing, same column | Copied; no reader in this task |
| `slv_pn_master_value_i18n` | `value_id` | unknown | No | Bronze landing, same column | PK part |
| `slv_pn_master_value_i18n` | `lang` | unknown | No | Bronze landing, same column | PK part. All languages are kept, including `ko` (`proposal.md` risk "Nhãn `ko`") |
| `slv_pn_master_value_i18n` | `label` | unknown | unknown (question 13) | Bronze landing, same column | Copied |
| All three `slv_pn_master_*` | Technical columns | unknown (question 5) | — | Silver transform | `02_NAMING_CONVENTION.md` §5.2 defines sets for CDC partner L1, 3P snapshot L1, and L2/gold recompute; none is defined for a daily full copy. If the source has `created_at` / `updated_at`, they are named `src_created_at` / `src_updated_at`, `TIMESTAMP` (§5.2) |

### `ref_dictionary_place_type` — rows `source_name = partner`

Column set, types, and nullability of the landed DDL do not change (13 columns; only `source_name`, `place_type` are `NOT NULL`, H-01). "Unchanged" in the type column means the landed DDL type, which the cited files do not list.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `ref_dictionary_place_type` | `source_name` | Unchanged | No | Constant `partner` | `## Dòng thay đổi`, row `source_name`, `place_type` |
| `ref_dictionary_place_type` | `place_type` | Unchanged | No | `slv_pn_master_value.payload_value` of values in the sets N6 reads as `primary_type` | Same row. Which sets: unknown (question 7). Key unchanged |
| `ref_dictionary_place_type` | `business_sector` | Unchanged | Yes | `slv_pn_master_value_set.business_sector` | `## Dòng thay đổi`, row `business_sector` (question 8) |
| `ref_dictionary_place_type` | `business_category`, `business_category_vi`, `category_group`, `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | Unchanged | Yes | Data platform, keyed by (`source_name`, `place_type`) | `## Dòng thay đổi`, third row: landed rows keep their values; not sourced from Portal. Physical home of these attributes and behaviour for a new Portal value: questions 14, 15 |
| `ref_dictionary_place_type` | `is_active` | Unchanged | Yes | Usage state of `slv_pn_master_value` | `## Dòng thay đổi`, row `is_active`. Mapping unknown until question 11 |
| `ref_dictionary_place_type` | `updated_at` | Unchanged | Yes | unknown | The column exists (H-01) but has no row in `## Dòng thay đổi` (question 16) |

### `ref_dictionary_amenities` — rows `source_name = partner`

Column set, types, and nullability of the landed DDL do not change (10 columns; the first six DDL columns are `NOT NULL`, H-02; the DDL column order is not shown in the cited sections, question 13).

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `ref_dictionary_amenities` | `source_name` | Unchanged | No (key) | Constant `partner` | Key unchanged (H-02) |
| `ref_dictionary_amenities` | `business_sector` | Unchanged | No (key) | `slv_pn_master_value_set.business_sector` | `## Dòng thay đổi`, row `business_sector` (question 8) |
| `ref_dictionary_amenities` | `amenity_group` | Unchanged | No (key) | Landed rows: current value kept. New rows: unknown | `## Dòng thay đổi`, row `amenity_group` (question 17) |
| `ref_dictionary_amenities` | `amenity_raw` | Unchanged | No (key) | `slv_pn_master_value.payload_value` of values in the sets N7 reads | `## Dòng thay đổi`, row `amenity_raw`. Column name kept ("Thách thức 3"). Which sets: question 7 |
| `ref_dictionary_amenities` | `amenity` | Unchanged | No (key) | `slv_pn_master_value.value_code` | `## Dòng thay đổi`, row `amenity`: stored code, not recomputed from a label; landed rows keep the exact current value (questions 12, 18) |
| `ref_dictionary_amenities` | `amenity_en` | Unchanged | Per landed DDL (question 13) | `slv_pn_master_value_i18n.label` where `lang = 'en'` | `## Dòng thay đổi`, row `amenity_en`, `amenity_vi` |
| `ref_dictionary_amenities` | `amenity_vi` | Unchanged | Per landed DDL (question 13) | `slv_pn_master_value_i18n.label` where `lang = 'vi'` | Same row |
| `ref_dictionary_amenities` | `service_flags` | Unchanged | Yes | Data platform | `## Dòng thay đổi`, row `service_flags`: landed rows keep values; new values NULL until the data platform assigns one (question 14) |
| `ref_dictionary_amenities` | `is_active` | Unchanged | Per landed DDL | Usage state of `slv_pn_master_value` | `## Dòng thay đổi`, row `is_active` (question 11) |
| `ref_dictionary_amenities` | `updated_at` | Unchanged | Per landed DDL | Set when the partner row is rebuilt | `## Dòng thay đổi`, row `updated_at` |

`ko` labels stop at `slv_pn_master_value_i18n`; they do not reach `ref_dictionary_*`, gold, or the API in this task (`proposal.md` risk "Nhãn `ko`", K-11).

## Lineage

`ctrl_cfg_schema_registry`: no row is added, changed, or disabled (`proposal.md` → `## ctrl_cfg_schema_registry`, last bullet; `D-COPY`).

| affected table | bronze reads | silver reads | gold reads |
|---|---|---|---|
| Bronze landing ×3 | Not applicable — written by the daily full Copy Data Activity from Web Portal PostgreSQL `master_value_set`, `master_value`, `master_value_i18n` (`D-COPY`) | None | None |
| `slv_pn_master_value_set` | Bronze landing of `master_value_set` | None | None |
| `slv_pn_master_value` | Bronze landing of `master_value` | None | None |
| `slv_pn_master_value_i18n` | Bronze landing of `master_value_i18n` | None | None |
| `ref_dictionary_place_type` (partner rows) | None | `slv_pn_master_value_set`, `slv_pn_master_value`; plus the data-platform-owned classification attributes keyed by (`source_name`, `place_type`) (physical home: question 14) | None |
| `ref_dictionary_amenities` (partner rows) | None | `slv_pn_master_value_set`, `slv_pn_master_value`, `slv_pn_master_value_i18n` (`lang` `en`, `vi`); plus data-platform-owned `service_flags` and landed `amenity_group` (question 14) | None |
| `ref_dictionary_*` (google rows) | None | None — seed from the repo, unchanged (H-03) | None |
| `slv_poi_entity_non_enrich` (N6) | None | Unchanged: inputs per `01_DATA_MODEL.md` §6 row N6, including `ref_dictionary_place_type` | None |
| `slv_poi_amenity` (N7) | None | Unchanged: the five `SPEC.inputs` (H-22), including `ref_dictionary_amenities` | None |
| `gld_enr_poi_info` | None | Unchanged: `slv_poi_entity_non_enrich`, `slv_poi_amenity` (H-14) | None |
| `gld_srv_poi_amenity` | None | Unchanged: `slv_poi_amenity`, 1-to-1 (H-15) | None |
| `apps.srv_poi_amenity` | None | None | Unchanged: derived from `lh_vv_gold.dbo.gld_srv_poi_amenity` (`AGENTS.md` §7); this is serving PostgreSQL, not a gold table |

No gold table reads another gold table. No new gold table is introduced. The master is not exposed in `apps.*` in this design (question 19).

## Conflicts and questions

Conflicts with the proposal or ledger:

1. **Bronze table names.** `02_NAMING_CONVENTION.md` §1 lists only two fixed bronze names and says not to derive a naming rule for raw tables. The three landing tables therefore have no name in this design. What are the three bronze landing table names?
2. **Portal DDL and types.** No cited file shows the Portal PostgreSQL DDL (H-25), so every type of the nine master columns, the id type, any audit columns, and the final Portal table names are `unknown`. Who writes the Portal DDL, and what are the column types? (`proposal.md` question 3.) The `slv_pn_<bảng Postgres>` rule keeps the source table name, so the three `slv_pn_master_*` names follow the final Portal names.
3. **Notebook for the new silver tables and for the partner-row build.** `proposal.md` → `## Dòng thay đổi` says the three `slv_pn_*` tables are created "by the existing CDC extract"; `D-COPY` supersedes that. `02_NAMING_CONVENTION.md` §2 has `NB_EXTRACT_<NGUỒN>_CDC_BRZ_TO_SLV` (CDC, one per source) and `NB_<UPPER(trg_tbl)>` (one node, one target) but no pattern for a copy-landed source, and the partner rows of `ref_dictionary_*` are written today only by setup notebooks (H-03, H-05). Which notebook(s) build the three `slv_pn_master_*` tables and the partner rows? Related: §2.1 rule 7 says lib-created tables have no DDL in `NB_SETUP_INITIAL_DDL` / `NB_CREATE_DDL`; whether the new tables are lib-created or need DDL in both notebooks depends on this answer.
4. **Copy metadata columns.** Does the Copy Data Activity add a load timestamp or run id column to the landing tables? None is shown in the cited files, so none is modelled.
5. **`slv_pn_` prefix and technical columns under copy.** §1 defines `slv_pn_` as "partner (CDC)", and §5.2 gives its technical columns `deleted`, `_source_db`, `created_at`, `updated_at`, which come from Debezium fields that a copy does not have. Is `slv_pn_` still the right prefix for Web Portal master tables landed by copy, and which technical column set applies (for example the L2 recompute set `row_hash`, `created_at`, `updated_at`, `deleted_at`)?

Unknowns that the model depends on:

6. **`field_code` format.** What is the format of the field code so that same-named fields under different intermediate levels stay distinct (H-31), for example a full path such as the one N7 reads (`facilities.specialty_tags`)?
7. **Set selection.** Which (`business_sector`, `field_code`) sets feed `ref_dictionary_place_type` and which feed `ref_dictionary_amenities`? Today only `main_category` (N6) and `facilities.specialty_tags` (N7) are read (K-04, K-05). Is the selection a data-platform rule on `field_code`, or a Portal-owned attribute of the set? No selector column is modelled until this is answered. (`proposal.md` question 10; also question 8 there for `other.ggmap_amentities`.)
8. **`business_sector` spelling and domain.** Which exact values does `slv_pn_business_services.business_sector` carry (`proposal.md` question 5)? The master must use the same values.
9. **Cross-sector duplicates in place type.** The Portal key is scoped by set; `ref_dictionary_place_type` key is (`source_name`, `place_type`) without sector, and N6 stops on a duplicate partner `place_type` (H-10). If the same stored string exists in two sectors, the partner rows cannot both exist under the current key. Must the Portal keep the string unique across the selected sets? (`proposal.md` questions 6, 7.)
10. **Cross-sector duplicates and trim in amenity.** N7 joins partner on trimmed `amenity_raw` without `business_sector` and stops when one label matches several rows (H-12). Is `payload_value` stored trimmed on the Portal, and is it unique across sectors within the sets N7 reads? Which string does the POI payload store: the enum key, a label, or a code? (`proposal.md` questions 6, 13.)
11. **Usage state.** How does the Portal represent a retired value: hard delete, flag, or timestamp (`proposal.md` question 11)? The column name, type, and its mapping to `is_active` stay `unknown` until answered.
12. **Value code rule.** Which rule generates `value_code` for a new value: U-1 as landed, or another rule (`proposal.md` question 4)? Is `value_code` filled for values of sets that feed only place type, where no dictionary column reads it?
13. **Missing labels versus `NOT NULL`.** `ref_dictionary_amenities` has six leading `NOT NULL` columns (H-02); the cited sections do not show the DDL column order, so it is not confirmed whether `amenity_en` is one of them. What is the value of `amenity_en` / `amenity_vi` when the Portal has no `en` or `vi` label row for a value, and may `master_value_i18n.label` be NULL?
14. **Physical home of data-platform attributes.** `category_group`, the estimate columns, `business_category`, `business_category_vi`, `service_flags`, and the landed `amenity_group` are held today only as hardcoded seed (H-03). This design keeps them as columns of `ref_dictionary_*` and adds no overlay table. Whether a separate data-platform-owned table is needed so that Portal-driven rebuilds do not overwrite them is `proposal.md` → `## Ràng buộc cho Architect` item 1; if the Architect requires one, its grain and key must come back to this model.
15. **New place type without classification.** How is a Portal place-type value handled when it has no `category_group` and estimate columns (`proposal.md` question 9)? It decides whether such a value produces a partner row at all.
16. **`ref_dictionary_place_type.updated_at`.** The column exists (H-01), but `## Dòng thay đổi` lists `updated_at` only for `ref_dictionary_amenities`. Is it also set when a place-type partner row is rebuilt?
17. **`amenity_group` for new values.** Where does `amenity_group` come from for a new partner amenity: the `field_code` of the set, or a display group assigned by the data platform (`proposal.md` question 12)? The column is part of the key and cannot be NULL.
18. **Landed partner rows without a Portal counterpart.** The 74 landed partner amenity rows include 17 `other`/`other` rows created from the `service_flags` mapping (H-02). Do these 17 rows, and all 59 landed place-type rows, have a `master_value` row with identical `payload_value` and `value_code`? If not, who owns the rows that the Portal does not hold? The value domain is expected from the user (`D-OLD-DATA`).
19. **Serving exposure.** Does the master need to appear in `apps.*` for the API to return the vocabulary, or is it internal to the transform (`problem-analysis.md` question 26)? This design assumes internal only.
20. **`D-PROPOSAL` not accepted.** The consolidated three-table master and the retention of both `ref_dictionary_*` tables are still pending in the ledger. This model is built on them; a different decision invalidates `## Entities and grain` and `## Keys`.