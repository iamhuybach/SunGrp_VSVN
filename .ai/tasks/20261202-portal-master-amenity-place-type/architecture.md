RESULT: EVIDENCE_REQUIRED

## Main brief

### Decision

- Verdict `EVIDENCE_REQUIRED`. Do not implement. `D-PROPOSAL` and `D-MODEL` are still pending in the ledger.
- `model-design.md` has no table, key, or writer for the data-platform-held attributes (its item 1), so the one-writer-per-row invariant cannot be met. Blocking step after evidence: `python scripts/vv.py run-author 20261202-portal-master-amenity-place-type --kind model`, then rerun the architect lane.
- Selected shape, conditional on option C: CDC → three `slv_pn_master_*` tables → a standalone builder notebook after the partner extract → one predicate-scoped MERGE per `ref_dictionary_*` table for `source_name = 'partner'` rows only. N6, N7, gold, serving, and `PL_VV_TRANS_SLV_TO_ENR_15M` are not edited.
- `scope.files` lacks the builder notebook, its test file, and the partner-extract pipeline JSON. Triage must add them before any edit.

### Invariants Main must preserve

- I1: builder writes only `source_name = 'partner'` rows; `google` row count and hash are equal before and after any builder run; seed writes no partner row after cutover.
- I2: DDL, key, and columns of both `ref_dictionary_*` tables unchanged; `SPEC.pk`, `SPEC.inputs`, `required_inputs` of N6 and N7 unchanged.
- I3: builder never updates `place_type`, `amenity_raw`, `amenity`; never deletes; retirement is `is_active = false`.
- I4: before commit, the slice has unique partner `place_type`, unique `trim(amenity_raw)` among active partner rows, non-null `category_group` on active place-type rows, non-null `amenity_en`, `business_sector`, `amenity_group`, `amenity`.
- I5: one Delta commit per table per publish; a no-change run issues no MERGE and creates no Delta version.
- I6: builder failure or invalid master leaves both tables at the last committed version and does not fail N6 or N7.
- I7: same inputs give the same slice; `amenity` comes from stored `value_code`, never from `amenity_code()`.
- I8: a value is published only when its set row, value row, and `en` label exist and are not deleted; otherwise it is held back and counted.
- I9: before the writer switch, candidate equals the landed partner rows on the seven compared columns, or each difference is explained in `evidence/`.
- I10/I11: N6, N7, gold do not read `slv_pn_master_*`; registry rows use the Portal id as key, no `HASH_*`, `json_path` as `a.b`.

### Edit list

All rows are blocked until the verdict is `PASS`. Rows 5–7 also need a scope extension.

| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_cfg_partner` | Registry rows for the three `slv_pn_master_*` tables, from the model-design rerun | `validate_rows` passes |
| 2 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_seed_ctrl` | Three `CDC` pipeline-config rows on `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00` | `test_initial_ddl_contract` green |
| 3 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` | `init_tables`, `init_seed_place_type`, `init_seed_amenity`, `init_seed_write` | Attribute tables and their upsert seed; at phase 5 remove partner rows from the `ref_dictionary_*` seed source | Seed source has zero partner rows; attribute counts match P3 |
| 4 | `notebooks/NB_CREATE_DDL.ipynb` | cell `28e2be98…` (`TABLE_CONFIGS`), new patch cell at the end, `dictseedpy` | Same content as rows 1–3 for existing environments | Identical registry rows in both notebooks |
| 5 | new builder notebook (add to scope) | whole file | Pure functions: complete-value filter, attribute join, validation, diff; shell with `p_mode = PLAN \| APPLY`, default `PLAN` | Builder tests green; `PLAN` writes nothing |
| 6 | new builder test file (add to scope) | whole file | Tests listed below | All pass |
| 7 | `pipelines/PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00/PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00.json` (add to scope) | activity after the partner extract; anchor not read, confirm first | Builder activity with dependency `Completed` | Extract failure and builder failure do not block each other |
| 8 | `notebooks/NB_SETUP_POI_ENTITY.ipynb` | `a1setupseed`, `a1setupmerge` | Phase 5: remove partner rows from the seed source | `test_poi_entity_contract` green after assertion update |
| 9 | `notebooks/NB_SETUP_POI_AMENITY.ipynb` | `c1setupseed`, `c1setupmerge` | Phase 5: remove partner rows from the seed source | `test_poi_amenity_contract` green after assertion update |
| 10 | six test files in scope | pinned seed-count and MERGE-source assertions | Update only what rows 3, 8, 9 change | No DDL or `SPEC` assertion edited |
| 11 | `docs/context/01_DATA_MODEL.md` | §5.1, §6.1 | Three new L1 tables; new writer of partner rows | Matches code |
| 12 | `docs/context/03_OPERATOR_GUIDE.md` | §2.9, §2.10, §2.12.1 | Lineage and operator steps for hold-back and rollback | Matches runbook |
| 13 | `docs/context/CTRL_TABLES_CONTEXT.md` | §3, §5 | New config and registry rows | Matches seed |
| 14 | `docs/context/mapping_gld_srv_poi_amenity.md`, `mapping_legacy_gold_to_gld_srv.md`, drawio | §0, §1; §4 | Source of partner rows; `amenity` from stored code | Matches code |
| — | `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_SETUP_LEGACY_GOLD_POI`, `local/once/legacy-init-sgr-visitvn-dev.ipynb` | — | No edit | Diff empty |

### Order and stop points

1. **STOP — user decision.** Accept or reject `D-PROPOSAL` and `D-MODEL`.
2. **STOP — evidence.** Write and run probes under `evidence/probes/`:
   - P1 `business_sector` values of `slv_pn_business_services` (blocks sector domain, question 5).
   - P2 distinct partner `primary_type` and `amenity_raw` with match counts, plus the latest `partner_primary_matched`, `partner_labels_unmatched` (blocks `payload_value` content, question 13, and the I9 baseline).
   - P3 dump of partner rows of both dictionaries and the `source_name` of the `other`/`other` rows (blocks Portal backfill and row ownership).
   - P4 repo scan of the 11 JSON files for enum keys repeated across sectors or differing only by spacing (blocks I4, questions 6 and 7).
   - P5 Portal/platform answer on database, connector include list, snapshot behaviour, `source.db`/`source.schema` (blocks CDC versus fallback, initial load, registry rows).
3. **STOP — user or Portal-team decisions.** Questions 1, 3, 4, 9, 10, 11, 12, 14, 15, 16, 19 of `proposal.md`; question 7 only if P4 finds a collision.
4. Run `python scripts/vv.py run-author 20261202-portal-master-amenity-place-type --kind model`, then rerun the architect lane. **STOP** until `RESULT: PASS`.
5. **STOP — scope.** Triage adds the builder notebook, its test file, and the partner-extract pipeline JSON to `scope.files`.
6. Rows 1–4 (registry, config, attribute tables). Rows 5–6 (builder and tests). Row 7 (pipeline) with the builder in `PLAN`.
7. **STOP — runtime evidence.** DEV phases 1–4: Portal backfill, silver counts, attribute seed counts, `PLAN` reconcile with zero unexplained differences (I9).
8. Record the Delta versions of both dictionaries. Rows 3 (phase-5 part), 8, 9, 10 and the switch to `APPLY` in one deployment.
9. **STOP — runtime evidence.** First `APPLY`, the next 15-minute run, second `APPLY` with unchanged Delta versions, injected-duplicate test, rollback rehearsal.
10. Rows 11–14 (docs). Then STG and PROD repeating steps 7–9.

### Tests and verification

- `python -m pytest tests/test_initial_ddl_contract.py tests/test_poi_entity_contract.py tests/test_poi_amenity_contract.py tests/test_enr_poi_contract.py tests/test_legacy_gold_poi_init_contract.py tests/test_poi_media_amenity_contract.py`
- New builder tests (names to use): `test_builder_touches_only_partner_rows`, `test_builder_never_updates_key_columns`, `test_builder_has_no_delete`, `test_validation_rejects_duplicate_place_type`, `test_validation_rejects_trim_collision`, `test_validation_rejects_active_place_type_without_category_group`, `test_incomplete_value_is_held_back`, `test_collision_keeps_published_row`, `test_immutable_violation_is_reported`, `test_same_input_gives_empty_diff`, `test_plan_mode_issues_no_merge`, `test_amenity_uses_value_code_not_amenity_code`.
- Static: no match for `slv_pn_master_` in `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, or any gold notebook.
- Runtime DEV: `google` row hash before and after `APPLY`; Delta history of both tables after a second `APPLY`; N6 and N7 status after an injected duplicate; `RESTORE` rehearsal.
- `python scripts/vv.py run-gate 20261202-portal-master-amenity-place-type` only after `PASS`.

### Read only if needed

| Heading in `architecture.md` | Justifies |
|---|---|
| Verdict and blocking step | Stop points 1–5 |
| Alternatives and selected trade-off, A | Rows 3, 4 (attribute tables) |
| Alternatives and selected trade-off, B | Rows 5, 7; no edit to N6, N7 |
| Alternatives and selected trade-off, C and D | Row 5 validation, hold-back, and completeness rules |
| Transaction and commit boundaries; Idempotency | Row 5 MERGE shape; I5 |
| Partial failure | Row 6 fixtures |
| Observability | Row 5 metrics; row 12 |
| Rollout; Rollback and forward recovery | Stop points 7–9; rows 8–10 |
| Required evidence | Stop points 2, 3 |

# Architecture — 20261202-portal-master-amenity-place-type

## Verdict and blocking step

This design cannot pass. Three independent blockers:

1. **`model-design.md` cannot satisfy invariant I1 (one writer per row).** `model-design.md` `## Conflicts and questions` item 1 leaves the data-platform-held attributes (`category_group`, the five estimate columns, `business_category`, `business_category_vi`, `service_flags`, `amenity_group` of landed rows) without a table, key, or writer. This design selects the mechanism (section "Alternatives", decision A2), but the entity, grain, key and columns are model design and are not written here.
2. **`model-design.md` leaves columns open that the write path depends on.** Items 2, 3, 4, 5, 6, 8 of the same heading: Portal column types, `json_path`, the set-selection rule, the usage-status column, the `en`-label rule, trim. Without them no registry row, builder join, or reconcile query can be specified.
3. **The ledger has `D-PROPOSAL` and `D-MODEL` pending.** Option C is not accepted. Everything below is conditional on option C.

Blocking step, after the probes and user answers in "Required evidence" are recorded:

`python scripts/vv.py run-author 20261202-portal-master-amenity-place-type --kind model`

Then rerun this architecture lane. No source edit, no task-state edit, and no assumption is made here.

Also blocking implementation, not this document: `scope.files` contains no builder notebook, no pipeline JSON, no builder test file, and not `NB_LIB_TRANSFORM_SLV_GLD` or `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV`. Section "Implementation plan" lists the paths that triage must add.

What is settled below does not depend on the missing evidence unless a line says so.

## Scope

- Portal PostgreSQL master (three tables) → existing CDC path → three `slv_pn_master_*` tables → a builder step that derives the `source_name = partner` rows of `ref_dictionary_place_type` and `ref_dictionary_amenities` → unchanged N6, N7, gold, serving.
- Grain and keys: `model-design.md` `## Entities and grain`, `## Keys`. Lineage: `model-design.md` `## Lineage`.
- Cutover from seed-written partner rows to builder-written partner rows, and the way back.

## Non-goals

- Portal UI, Portal application code, Portal DDL authoring.
- Any change to `google` rows, `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH`, or the `json_type` conditions.
- Any change to N6 or N7 match rules, `SPEC.pk`, `SPEC.inputs`, gold DDL, `apps.srv_poi_amenity`, or the amenities API JSON.
- Policy tables. `ko` labels beyond `slv_pn_master_value_i18n`.
- Copy Data Activity. It is designed only if probe P5 answers "the connector cannot capture the tables"; that is a new architecture round.

## Invariants

| ID | Invariant | Test |
|---|---|---|
| I1 | Each `ref_dictionary_*` row has one writer, chosen by `source_name`. The builder writes only `partner` rows. Setup seeds write only `google` rows after cutover. | Count and hash of `google` rows are equal before and after any builder run. Seed MERGE source has no `partner` row after cutover. |
| I2 | DDL, key, and column set of both `ref_dictionary_*` tables do not change. `SPEC.pk`, `SPEC.inputs`, `required_inputs` of N6 and N7 do not change. | Existing contract tests stay green without edits to those assertions. |
| I3 | The builder never changes `place_type`, `amenity_raw`, or `amenity` of an existing row, and never hard-deletes. Retirement sets `is_active = false`. | Builder MERGE has no `DELETE` clause; its `UPDATE SET` list excludes key columns. |
| I4 | Every published partner slice passes, before commit: unique `place_type` among partner rows; unique `trim(amenity_raw)` among active partner rows; every active place-type row has non-null `category_group`; `amenity_en`, `business_sector`, `amenity_group`, `amenity` non-null. | Pure validation function, unit-tested with one failing fixture per rule. |
| I5 | One publish is one Delta commit per `ref_dictionary_*` table. A run whose candidate equals the current slice makes zero commits. | Second consecutive `APPLY` run: Delta history version unchanged on both tables. |
| I6 | A builder failure, or a master set that fails I4, leaves both `ref_dictionary_*` tables at their last committed version and does not fail or delay `PL_VV_TRANS_SLV_TO_ENR_15M`. Depends on proposal question 14. | Inject a duplicate `payload_value`; N6 and N7 next run are `SUCCESS` or `NO_DATA`. |
| I7 | The published slice is a function of (the three `slv_pn_master_*` tables, data-platform attributes, current partner slice). No clock, no run id, no generated code or id in business columns. `updated_at` changes only on rows that changed. | Run twice on pinned input versions; row-level diff is empty. |
| I8 | A value is published only when complete: its set row, its value row, and its `lang = 'en'` label all exist and are not deleted. An incomplete value is held back, not failed. | Fixture: value row without `en` label → absent from candidate, counted in `held_back_incomplete`. |
| I9 | Before the writer switch, the candidate equals the landed partner rows on `place_type`, `amenity_raw`, `amenity`, `amenity_en`, `amenity_vi`, `business_sector`, `amenity_group`, or each difference has a recorded explanation. | Reconcile output stored under `evidence/`; zero unexplained rows. |
| I10 | N6, N7, and gold do not read `slv_pn_master_*`. Gold does not read gold. | Grep of `SPEC.inputs` and ctrl edges. |
| I11 | Registry rows for the three tables use the Portal id as key, no `HASH_*`, `json_path` in `a.b` form, one (`src_object_schema`, `src_object`) per target. | `validate_rows` passes in both DDL notebooks. |

## State ownership

| State | Owner (single writer) | Reader |
|---|---|---|
| `master_value_set`, `master_value`, `master_value_i18n` | Portal | Portal form, Debezium |
| `slv_pn_master_*` and their `ctrl_cdc_state`, `ctrl_cdc_reject` rows | `NB_EXTRACT_PARTNER_CDC_BRZ_TO_SLV` | Builder only |
| Data-platform attributes for partner values | Setup seed in the repo. Table defined by the model-design rerun (decision A2) | Builder only |
| `ref_dictionary_*`, `source_name = partner` | Seed before cutover; builder after cutover. Never both | N6, N7, legacy init |
| `ref_dictionary_*`, `source_name = google` | Setup seed, insert-only, unchanged | N6, N7, legacy init |
| `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` | `NB_SLV_POI_AMENITY`, unchanged | N7 |
| Edge watermarks `wm_e__slv_poi_entity_non_enrich__ref_dictionary_place_type`, `wm_e__slv_poi_amenity__ref_dictionary_amenities` | `NB_00_ORCHES_SLV_TO_ENR`, unchanged | `plan_run` |
| Builder run record | Builder, one row per run in `ctrl_log_run` | Operator |

The 17 `other`/`other` amenity rows have no owner until probe P3 shows their `source_name` (`model-design.md` item 8).

## Grain and keys

Not restated. See `model-design.md` `## Entities and grain` and `## Keys`. The builder joins by business key only (`place_type = payload_value`; `amenity_raw = payload_value`, `amenity = value_code`), as that document states. No Portal id is stored on `ref_dictionary_*`.

## Alternatives and selected trade-off

### A. Home of the data-platform attributes

| Option | Result |
|---|---|
| A1. Keep them on the partner row. Seed inserts, builder updates other columns of the same row. | Rejected. Two writers per row breaks I1. A value the Portal adds first gets NULL attributes that the insert-only seed can never fill, so the operator edits the table by hand. That is the outcome the request removes. |
| **A2. A separate data-platform table per dictionary, seeded from the repo with upsert semantics. The partner slice is a pure join of master and attributes.** | **Selected.** I1 and I7 hold by construction. A late attribute is a seed commit; the next builder run applies it. Cost: new entities, so the model design must be extended. |
| A3. Constants in the builder notebook. | Rejected. No table, but a fourth copy of the seed lists, not queryable, and against `01_DATA_MODEL.md` §6.1 (rules as data). |

### B. Where the builder runs and what it writes

Facts read from `NB_LIB_TRANSFORM_SLV_GLD`: a `run_node` target needs `row_hash`, `created_at`, `updated_at`, `deleted_at`; the node owns the whole target and soft-deletes rows missing from its build; a `FAILED` node makes its descendants `SKIPPED`.

| Option | Result |
|---|---|
| B1. Make the two `ref_dictionary_*` tables `run_node` targets in `PL_VV_TRANS_SLV_TO_ENR_15M`. | Rejected. Needs four technical columns on both tables (breaks I2 and the pinned DDL tests), moves `google` rows to a new writer, and a failed builder skips N6 and N7 (breaks I6). |
| B2. New node tables; N6 and N7 read them instead. | Rejected. Changes `SPEC.inputs`, the ctrl edges, and the legacy-init join. |
| **B3. A standalone builder notebook that runs after the partner extract and writes the partner slice with one predicate-scoped MERGE per table.** | **Selected.** No DDL change on `ref_dictionary_*`. `google` rows are outside the MERGE predicate. `PL_VV_TRANS_SLV_TO_ENR_15M` is not touched: the existing `RECOMPUTE` edges see the new Delta version and `plan_run` recomputes N6, N7 and descendants. A builder failure cannot reach the 15-minute pipeline. Cost: the builder needs its own run log and its own tests. |

Placement: last activity of the pipeline that runs the partner extract, with dependency condition `Completed`, not `Succeeded`, and its own failure not failing the pipeline run status used by the extract watermark. The activity anchor in `PL_VV_TRANSFORM_BRONZE_TO_SILVER_FL_00.json` was not read; Main confirms it.

### C. Behaviour on an invalid master set (proposal question 14, user decision)

| Option | Result |
|---|---|
| C1. Fail the builder, publish nothing. | Simple. Every valid edit queues behind one bad value. |
| **C2. Hold back the offending values, publish the rest, keep rows already published.** | **Recommended.** In a collision group, rows already in the current slice are kept and the others are held back. If none is published yet, the whole group is held back. Reported per value. |

C2 is the design default. If the user answers "stop", replace hold-back with C1; I6 still holds because of B3.

### D. Unit of a valid dictionary version (proposal constraint 2)

A Portal transaction arrives as separate events in two or three silver tables, and the builder may read them at different versions. No cross-table transaction marker is added. Reason: `payload_value` and `value_code` are immutable (`model-design.md` `## Keys`), so the only cross-row facts are existence and uniqueness. I8 covers existence per value; I4 covers uniqueness on the whole candidate. A half-arrived edit is a held-back value or an old label for one cycle, never an invalid slice. The two dictionaries share no value and are committed independently.

## Ordering

1. Portal commits. Insert order inside one transaction: set, value, i18n.
2. Debezium → Eventstream → `partner_raw_data`.
3. Partner extract writes the three `slv_pn_master_*` tables. Event order per entity is the existing (`cdc_ts_ms`, `cdc_lsn`, `raw_ingested_at`, `is_deleted`) rule of `ctrl_cdc_state`.
4. Builder: read → complete-value filter (I8) → join attributes → validate (I4) → diff against current slice → MERGE `ref_dictionary_place_type` → MERGE `ref_dictionary_amenities`.
5. Next `PL_VV_TRANS_SLV_TO_ENR_15M` run: N6 → N7 → `gld_enr_poi_info`, unchanged.
6. Serving gold and the serving copy, unchanged.

The builder is state-based: it reads the latest silver rows, so duplicate, late, or reordered events do not matter to it. Step 4 never runs before step 3 of the same pipeline run; if step 3 failed, step 4 still runs on the previous silver state and makes zero commits.

## Transaction and commit boundaries

- Portal: its own transaction. Not visible to Fabric.
- Extract: one MERGE per `slv_pn_master_*` table and one `ctrl_cdc_state` MERGE per run, as today.
- Builder: validation and diff finish before any write. Then one Delta MERGE per dictionary table. The MERGE source is the precomputed diff set (rows to insert, rows to update, rows to deactivate), with `ON t.source_name = 'partner' AND <key equality>`. No `WHEN NOT MATCHED BY SOURCE`, so no runtime feature is assumed.
- There is no transaction across the two dictionary tables. Decision D makes that safe.
- Run log row is written after the commits; a lost log row does not change data.

## Idempotency

- Extract: unchanged; `ctrl_cdc_state` refuses to move backward.
- Builder: I5 and I7. The diff is empty on a rerun, so no MERGE is issued and no Delta version is created. This matters for cost: an empty MERGE would still create a commit and make `plan_run` recompute N6, N7 and `gld_enr_poi_info` every cycle.
- `amenity` comes from stored `value_code`; `amenity_code()` is not called by the builder.
- Initial load replayed twice gives the same silver rows (same key, same ordering tuple).

## Concurrency

- Builder versus N6/N7: they read pinned Delta versions. Each committed version is a valid slice (I4).
- Two builders (pipeline plus manual run): Delta optimistic concurrency. The loser raises a concurrent-modification error and writes nothing. No lock table is added; the builder is single-instance by pipeline concurrency 1. Manual `APPLY` while the pipeline is active is forbidden by the runbook.
- Builder versus setup seed: disjoint row sets after cutover (I1). A Delta conflict fails one of them cleanly; rerun.
- Builder versus extract: the builder may read the three silver tables at different versions. Covered by I8.

## Retry and recovery

- Builder retry: rerun. No cleanup step exists because nothing is written before validation passes.
- Extract retry: existing rules.
- Master fixed on the Portal after a hold-back: the next builder run publishes it. No operator action in Fabric.
- Attribute added by the data platform for a held-back place type: seed commit, setup run, next builder run publishes.
- Initial load: depends on probe P5. If the connector emits snapshot events (`op = r`) for newly captured tables, nothing else is needed. If not, the Portal team issues a no-op update on every master row after capture is on. A direct write into `slv_pn_master_*` is not allowed (breaks single-writer for silver L1).

## Partial failure

| Failure | State left | Effect downstream | Recovery |
|---|---|---|---|
| Value event lands, i18n event not yet | Value incomplete | Held back (I8). Old slice stays | Next cycle |
| i18n or value arrives before its parent | Orphan in silver | Held back, counted | Next cycle |
| Extract of one of three tables fails | Two tables newer than one | Builder sees held-back or stale values only | Extract retry |
| Builder fails before MERGE | Nothing written | None | Rerun |
| First MERGE commits, second fails | Place type new, amenities old | Each table valid alone (decision D) | Rerun; first diff is empty, second applies |
| Master violates I4 | Offenders held back (C2) | N6, N7 gates never see them | Fix on Portal |
| Value retired while POIs still carry it | Row `is_active = false` | N6: unmatched branch (`other`). N7: row kept with `amenity_group = specialty_tags`, labels NULL. Existing behaviour (H-10, H-12). Whether that display is acceptable is proposal question 11 | User decision |
| Portal changes `payload_value` or `value_code` in place | Silver holds the new text; ref row has the old key | Builder reports `immutable_violation`, keeps the old row, publishes nothing for that id | Portal reverts, or adds a new value and retires the old |
| Portal hard-deletes a value | `deleted = true` in silver | Treated as retired | — |
| Bad data published despite I4 | N6 or N7 gate stops the node (last line of defence, unchanged) | 15-minute flow stalls for that node | Rollback below |

## Observability

- One `ctrl_log_run` row per builder run. Whether the existing lib helper accepts a non-orchestrator caller was not verified; Main checks `write_run_log` before use.
- Metrics JSON, per dictionary: `candidate`, `inserted`, `updated`, `deactivated`, `unchanged`, `held_back_incomplete`, `held_back_orphan`, `held_back_collision`, `held_back_no_attribute`, `immutable_violation`, `committed_version` (NULL when no commit).
- Each held-back value is listed with `master_value.id`, set, `payload_value`, and reason. Destination table for that list is a model-design item.
- Alert conditions: any `immutable_violation`; any `held_back_*` older than a threshold set from proposal question 19; builder failed twice in a row.
- Existing signals stay the final check: N6 `partner_primary_matched`, N7 `partner_labels_unmatched`, `ctrl_cdc_reject` rows for the three tables.

## Security

- No new credential, connection, or network path: the data uses the existing Debezium → Eventstream route.
- The three master tables carry no personal data.
- The builder needs write on `lh_vv_silver` and `lh_vv_ctrl` only; no GUID in the notebook.
- Who may edit the master on the Portal and whether there is an approval step is proposal question 18; it changes the blast radius of I6 but not this design.

## Rollout

| Phase | Action | Exit condition |
|---|---|---|
| 0 | Probes P1–P5 and user answers recorded; model design rerun; this lane rerun and `PASS` | Ledger rows `D-PROPOSAL`, `D-MODEL` accepted |
| 1 | Portal creates the three tables and backfills them from the landed partner rows, so `value_code` equals the landed `amenity` | Portal team confirms row counts |
| 2 | Registry and pipeline-config rows; extract creates `slv_pn_master_*`; initial load | Silver counts equal Portal counts; zero `ctrl_cdc_reject` |
| 3 | Data-platform attribute tables seeded from the current partner seed rows | Counts equal 59 and 74 minus unowned rows from P3 |
| 4 | Builder in `PLAN` mode in DEV: compute, validate, diff, no write | I9 reconcile: zero unexplained differences |
| 5 | Writer switch, one deployment: builder `APPLY` on; partner rows removed from the seed MERGE source in the four seed notebooks. Record the Delta version of both tables first | First `APPLY` run commits zero or only explained rows; N6, N7 green on the next 15-minute run |
| 6 | STG, then PROD, repeating 2–5 | Same exit conditions per environment |

Fate of the hard-coded partner seed for a new environment is proposal question 15. Recommendation: remove it from the `ref_dictionary_*` seed and keep its attribute columns as the seed of the attribute tables; a new environment then has an empty partner slice until the master arrives, and N6 uses its unmatched branch.

## Rollback and forward recovery

- Rollback trigger: N6 or N7 gate failure traced to a partner row, or an unexplained change in `amenity` values at serving.
- Steps: (1) set the builder to `PLAN` (activity parameter); (2) `RESTORE TABLE` both dictionaries to the versions recorded in phase 5; (3) the next 15-minute run recomputes N6 and N7 from the restored version (use `p_force_nodes` if `plan_run` does not treat `RESTORE` as a data operation; not verified); (4) redeploy the previous seed notebooks only if the environment must be re-initialised.
- `RESTORE` is safe for `google` rows only while no seed commit happened after phase 5. If one did, restore the partner slice by MERGE from the version-as-of read instead.
- The silver master tables, registry rows and attribute tables stay in place on rollback; they have no reader other than the builder.
- Forward recovery is preferred for single bad values: fix on the Portal, the next run converges.
- Legacy init is not rerun on rollout or rollback unless I9 shows a label difference on a row the legacy join used (proposal question 16).

## Required evidence

Probes go under `evidence/probes/`. Each is read-only.

| ID | Probe | Blocks |
|---|---|---|
| P1 | DEV: `SELECT business_sector, COUNT(*) FROM lh_vv_silver.dbo.slv_pn_business_services GROUP BY business_sector` | Legal values of `master_value_set.business_sector`; I9 on `business_sector` (question 5) |
| P2 | DEV: distinct partner `primary_type` values in `slv_poi_entity_non_enrich`, and distinct partner `amenity_raw` in `slv_poi_amenity` with `amenity_en IS NULL` versus not NULL, with counts; plus the latest `partner_primary_matched` and `partner_labels_unmatched` from `ctrl_log_table_run` | What `payload_value` must contain (question 13); baseline for I9 and for the post-cutover match rate |
| P3 | DEV: full dump of `source_name = 'partner'` rows of both dictionaries, counts by `source_name`, and `source_name` of the `other`/`other` rows | Backfill of phase 1; owner of the 17 rows; phase 3 counts |
| P4 | Repo: over the 11 files in `docs/context/master-data-amentity/amentity/`, list every trimmed enum key that occurs in more than one sector, per field name, and every pair differing only by surrounding or inner spacing | Whether I4 can hold without a rule change in N6/N7 (questions 6, 7); trim rule (`model-design.md` item 6) |
| P5 | Platform/Portal team: database and schema where the three tables will live; whether the current connector's include list covers them; snapshot behaviour for a newly added table; observed `source.db`, `source.schema` values in `partner_raw_data` | CDC versus fallback (question 2); initial-load step; `src_object_schema`, `src_object` |

User or Portal-team decisions (not probes):

| Decision | Blocks |
|---|---|
| Accept or reject `D-PROPOSAL`, `D-MODEL` | Everything |
| Question 1: the Portal form reads the master tables | Reason for option C |
| Question 3: Portal DDL | Registry rows, `data_type`, key type |
| Question 4: code rule for new values | Portal-side generation; no Fabric change |
| Question 7 (only if P4 finds collisions) | Cross-set unique rule on the Portal, or a node rule change (new scope) |
| Questions 9, 10: new place type without attributes; which sets are place type | Builder set-selection and `held_back_no_attribute` |
| Question 11: representation of a retired value | Mapping to `is_active` |
| Question 12: `amenity_group` for new amenity values | Builder insert of new amenity rows (`NOT NULL`, part of the key) |
| Question 14: C1 or C2 | Builder validation behaviour |
| Questions 15, 16 | Phase 5 seed edit; legacy-init rerun |
| Question 19: accepted delay | Alert threshold |

## Implementation plan

Not executable until the verdict is `PASS`. Paths marked "add to scope" are missing from `scope.files`.

1. Model design rerun adds: the attribute entities (A2), the held-back list destination, the set-selection rule, registry rows.
2. `NB_SETUP_INITIAL_DDL` (`init_cfg_partner`, `init_seed_ctrl`, `init_tables`, `init_seed_place_type`, `init_seed_amenity`, `init_seed_write`) and `NB_CREATE_DDL` (`TABLE_CONFIGS` cell `28e2be98…`, one new patch cell at the end): registry rows, pipeline-config rows, attribute tables and their seed. Identical content in both.
3. New builder notebook with pure functions (complete-value filter, attribute join, validation, diff) and a thin Spark shell; parameter `p_mode = PLAN | APPLY`, default `PLAN`. Add to scope.
4. New builder contract test file. Add to scope.
5. Pipeline JSON of the partner extract: builder activity, `Completed` dependency. Add to scope.
6. Phase 5 edit: remove partner rows from the seed MERGE source in `NB_SETUP_INITIAL_DDL`, `NB_SETUP_POI_ENTITY` (`a1setupseed`, `a1setupmerge`), `NB_SETUP_POI_AMENITY` (`c1setupseed`, `c1setupmerge`), `NB_CREATE_DDL` (`dictseedpy`). Update the pinned seed assertions in the six test files.
7. Docs: `01_DATA_MODEL.md` §5.1, §6.1; `03_OPERATOR_GUIDE.md` §2.9, §2.10, §2.12.1; `CTRL_TABLES_CONTEXT.md` §3, §5; `mapping_gld_srv_poi_amenity.md` §0, §1; drawio.
8. `NB_SLV_POI_ENTITY_NON_ENRICH`, `NB_SLV_POI_AMENITY`, `NB_SETUP_LEGACY_GOLD_POI`, `local/once/legacy-init-sgr-visitvn-dev.ipynb`: no edit (I2, I10).

## Verification

- Local: existing six contract test files green; new builder tests cover I3, I4 (one fixture per rule), I5, I7, I8, the collision rule of C2, and `immutable_violation`.
- Static: grep shows no `slv_pn_master_` in N6, N7, or gold notebooks (I10); `validate_rows` passes on the new registry rows in both DDL notebooks (I11).
- Runtime DEV, recorded in `runtime-runbook.md`: phase 2 counts; phase 4 reconcile (I9); `google` row hash before and after first `APPLY` (I1); second `APPLY` leaves Delta versions unchanged (I5); injected duplicate does not stop the 15-minute run (I6); retire one test value and observe `is_active = false` and the N7 unmatched row; rollback rehearsal with `RESTORE` and one forced 15-minute run.
