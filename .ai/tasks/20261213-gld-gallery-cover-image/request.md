# Request

Source: D-26 and D-27 in `.ai/tasks/20261211-d13-label-code-contract/decision.md`; design notes in `.ai/tasks/20261211-d13-label-code-contract/handoffs/cover-fix-request.md` (named for reading). User opened this task on 2026-12-13 ("Đồng ý, mở task").

## User outcome

The serving API returns a cover that has an image whenever the gallery can supply one. The gallery node never marks a row without an image as cover, and its cover is the node image when the node has one; otherwise the legacy cover is the only cover left.

Changed by the user on 2026-12-13 ("Chỉ cần API đúng ảnh"): the table does not have to hold exactly one cover per POI, and the shared library is not changed. A POI with images on both sides may keep two covers (node and `LEGACY_INIT`). The earlier design is kept in `handoffs/architecture-round-1-one-cover.md` for reference only; do not extend it.

## Scope

### In scope

1. `notebooks/NB_GLD_SRV_POI_MEDIA_GALLERY.ipynb`: choose the node cover among silver images with `blob_url`, at most one per POI. `LEGACY_INIT` rows are not read or written.
2. Correct the existing rows once, through a forced node run if the design allows it.
3. Tests in `tests/test_poi_media_amenity_contract.py` (it pins the gallery as a 1-1 copy: `test_node_specs`, `test_gold_copy_one_to_one`).
4. `docs/context/mapping_poi_media_info.md` §2 and `docs/context/03_OPERATOR_GUIDE.md` §2.5.
5. Vietnamese runbook: baseline, deploy, forced run, checks, rerun, rollback.

### Out of scope

- `cover_id` and `cover_blob_url` of `gld_srv_poi_info`; `NB_GLD_SRV_POI_INFO`; `NB_CREATE_DDL`; `docs/context/mapping_gld_srv_poi_info.md` (owned by task `20261212-gld-info-is-active-retention`, uncommitted).
- `NB_LIB_TRANSFORM_SLV_GLD`; any write to `LEGACY_INIT` rows; `NB_SLV_POI_MEDIA_INFO`, silver tables, DDL, pipeline edges, `NB_SETUP_LEGACY_GOLD_POI`, `gld_init_*`.
- `services/data-serving-service` and PostgreSQL. The API requirement (compact and feature take the gallery cover when info has no `cover_blob_url`) goes to T3 through D-13.

## Acceptance criteria

- Node rows (`load_origin` NULL), live: at most one cover per POI; no cover without an image; every POI with a node image has a node cover. "Has an image": `blob_url` not NULL and not blank.
- The cover that practical-info picks (`display_order` NULL last, then `media_id`, over all live covers) has an image for every POI whose node rows have an image or whose legacy cover has one.
- Residual cases that this scope cannot fix are counted, not hidden: legacy cover without an image while another legacy image exists; a legacy cover that wins over a node cover because the node `display_order` is NULL.
- A second forced run changes 0 rows and leaves the same result.
- `LEGACY_INIT` rows that silver does not emit are unchanged in every column. Node rows without `blob_url` stay in the gallery. `gld_srv_poi_info` is unchanged by this task.
- Rollback restores the covers as they were before the first run.
- `vv.py verify` PASS; no P0/P1 review finding.

## Constraints

- Ownership (D-13 I-9): node MERGE never soft-deletes `LEGACY_INIT` rows; legacy writes never change pipeline rows.
- Gold reads no other gold table. A node may read its own target (`NodeContext.current_target`, `NodeSpec.reads_self`).
- `NB_LIB_TRANSFORM_SLV_GLD` is shared by every node. The user chose not to change it (2026-12-13).
- Schedules and Copy Job are paused; D-13 proposes them only after this task and the is_active task pass (D-27). Agents never run Fabric.
- Runtime steps must not interleave with the pinned steps of the is_active runbook. Both use the flow lock of `PL_VV_TRANS_SLV_TO_GLD_30M`.

## Facts already established

- `with_cover` of `NB_SLV_POI_MEDIA_INFO` picks the first row by `display_order` (NULL last), `_pos`, `media_id` and ignores `blob_url`. The gallery node copies silver 1-1. `_pos` is not a silver column.
- `sql_merge_target`: MATCHED updates every `build` column and sets `load_origin` to NULL; unmatched `LEGACY_INIT` rows are untouched; unmatched rows with `load_origin` NULL are soft-deleted. So a legacy row that the node emits once and later stops emitting is lost.
- `legacy_upsert_sql` (media: `claim_null`, `soft_delete`): a legacy RUN rewrites a `LEGACY_INIT` row whose content differs from the source, so it resets a demoted `is_cover`. It takes a NULL-owner row only when `row_hash` is equal.
- Legacy rows carry `media_id`, `poi_id`, `source_name`, `blob_url`, `is_cover`, `is_active`; the other business columns are NULL.
- API: practical-info reads live covers of the gallery ordered by `display_order` NULL last, `media_id`. With two covers it picks the node row today.
- Measured 2026-12-13, gallery v23 (`.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/results/r09b_explain_gld.json`): 55041 POIs with a cover; 21798 with two, always one legacy and one node; in 20505 the node cover has no `blob_url`. At most 1293 POIs can have an image on both sides.
- Not measured: POIs with no image at all; legacy covers without an image; POIs with several legacy images. `evidence/probes/p01_cover_candidates.py` measures them (read-only, not run yet). The design must be correct for any of these counts.

## Proposed design (for the Architect to challenge)

`build` stays a pure function of `slv_poi_media_info`: it recomputes `is_cover` in one window per `poi_id`. Rows with an image come first, then the silver cover (silver used `_pos`, which gold does not have), then `display_order` NULL last, then `media_id`. `is_cover` is true only for the first row and only when it has an image. Other columns stay 1-1. No self-read, no second write.

## Questions the design must answer

1. Whether the API order picks a cover with an image in every case listed in the acceptance criteria, and which cases remain.
2. Quality checks to add to `SPEC` (one node cover per POI, no cover without an image).
3. Effect of a later legacy RUN, and of a node image that disappears.
4. Rollback.
5. Deploy and run order relative to the is_active runbook.

## Classification rationale

- Complexity and risk stay `high` from the first round, so the review plan is unchanged; the change itself is now one stateless node.
- Architecture: required again because the approved design was replaced.
- Evidence: not required up front; the rule must hold for any distribution. p01 is the runtime baseline.
- Runtime proof: required (Fabric DEV).
- Reviewer routing: state-correctness, spark-runtime, sql-data, risk-gate (risk high).
