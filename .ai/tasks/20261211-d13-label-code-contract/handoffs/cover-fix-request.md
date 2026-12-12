# Request draft: one cover with an image per POI in the gallery (D-26)

Superseded by `.ai/tasks/20261213-gld-gallery-cover-image/request.md` for the data part. The section "API requirement" is still the input for T3. Input for a new task. D-13 has used 4/4 review rounds and does not change code for this.

## User decisions (2026-12-13)

1. A cover is chosen only among images that have `blob_url`.
2. One cover per POI: the node's image when it has one, otherwise the legacy image.
3. Scope: only `gld_srv_poi_media_gallery`. `cover_id` and `cover_blob_url` of `gld_srv_poi_info` are not changed. API compact and feature take the cover from info when info has one, otherwise from the gallery. (Replaces the earlier option S, silver table, and option G, both gold nodes.)
4. Timing: before proposing schedules and Copy Job, so before Phase B (D-27).

## Facts from code

- `with_cover` of `NB_SLV_POI_MEDIA_INFO` picks the first row by `display_order`, `_pos`, `media_id` and ignores `blob_url`. The gallery node copies it 1-1. `_pos` is not in silver.
- Node MERGE (`sql_merge_target`): unmatched `LEGACY_INIT` rows are untouched. A matched one loses its owner; if the node stops emitting it, it is soft-deleted.
- Legacy MERGE (`legacy_upsert_sql`) rewrites a `LEGACY_INIT` row whose content differs from its source, so it resets a demoted `is_cover` to `true`.
- D-13 I-9: node MERGE never soft-deletes `LEGACY_INIT` rows; legacy writes never change pipeline rows. It does not cover a node-side flag update of legacy rows.
- `tests/test_poi_media_amenity_contract.py` pins the gallery as a 1-1 node without `unique_checks`.

## Evidence limits

`r09b_explain_gld.json`: 21798 POIs with two covers; in 20505 the node cover has no `blob_url`. At least 19371 of those have a legacy image; the remainder is unknown because `blob_n` ignores NULL. `.ai/tasks/20261213-gld-gallery-cover-image/evidence/probes/p01_cover_candidates.py` measures the exact split and the `blob_url` form.

## Proposed design (for the Architect to challenge)

1. Gallery node recomputes `is_cover` from its silver input: first row with `blob_url` (not NULL, not blank) by `display_order` (NULL last), `media_id`; every other row `false`. This alone removes the empty node covers, and the legacy cover stays.
2. POIs where both sides have an image (at most 1293) still have two covers. After the node MERGE, one idempotent UPDATE sets `is_cover = false` on live `LEGACY_INIT` rows of POIs with a live node cover. `load_origin` stays `LEGACY_INIT`.
3. No DDL, no new table, no new edge, no silver or info change.

Questions for the Architect:

- The UPDATE is a second commit, and a manual `run_node` has released the flow lock by then. Where does it run, and under which lock?
- `row_hash` of a demoted row: recompute, or keep.
- A legacy RUN sets demoted rows back to `true`, and the node may not run while its input is unchanged. Proposal: the legacy runbook requires a forced gallery run afterwards.
- A node image that disappears later: the demoted legacy cover must return. With several legacy images the original cover is not recorded. Proposal: lowest `media_id` with an image, or a legacy RUN.
- A legacy cover without `blob_url` (count from p01) must not stay a cover (rule 1).

## Accepted consequences

- POI with no image: no cover in the gallery. `info.cover_id` can still be set with `cover_blob_url` NULL.
- `info` and gallery can show different covers for one POI (for example info still owned by `LEGACY_INIT`, 923 two-cover POIs). Compact and feature can then differ from practical-info.
- Rows without `blob_url` stay in the gallery.
- `cover_id` is not stable while node images gain `blob_url`.

## API requirement (T3, `services/data-serving-service`; not in the data task)

- "Info has a cover" means `cover_blob_url` is not NULL and not blank. Do not test `cover_id`: node-owned info copies the same silver row, so it can have `cover_id` with `cover_blob_url` NULL. `mapToCompactResponse` tests `cover_id != null || cover_blob_url != null` today, which would block the fallback.
- Take `id` and `file_key` from the same source. Never mix `info.cover_id` with a gallery `blob_url`.
- Compact and feature are lists: load the missing covers once per page with `findActiveCoversByPoiIdIn`, not per POI.
- A gallery cover without `blob_url` counts as no cover. Filter it in the cover queries (`findActiveCoverByPoiId`, `findActiveCoversByPoiIdIn`), so practical-info follows the same rule. User decision 2026-12-13 (D-08 of the gallery task): 43 POIs have no cover until the main flow has an image; 24 of them keep a blank `LEGACY_INIT` cover row, which practical-info would return with a null `file_key` without this filter.
- No cover in either source: compact `cover` null; feature keeps an object with null members.
- `srv_poi_media_gallery` has primary key (`media_id`, `poi_id`); see "Index" below.
- Update `docs/context/api-mapping/compact.md` and `features.md`. Reviewers: api-contract, jpa-performance.
- Deploy with the T3 build of step 10.6. Until then compact and feature keep today's behavior.

Measured 2026-12-13 (info v4, `r01_cover_before.json` of the gallery task): 19602 node-owned info rows have no `cover_blob_url` while the gallery has an image; 19586 info rows have `cover_id` without `cover_blob_url`, so a test on `cover_id` would block the fallback for them. Google `blob_url` values are absolute URLs, partner values are mostly keys, for node and legacy rows alike.

## Index

The repo DDL has no `poi_id` index on `srv_poi_media_gallery`, so a cover lookup by `poi_id` scans the table. This was left in backlog when info had about 292 rows (BACKLOG-INDEX of `20261110-serving-poi-read-apis`, D-IDX of `20261125-practical-info-query-legacy-poi-id`). The fallback adds that scan to compact and feature, and gold now has 55041 POIs with a cover. Revisit the index in Phase B or the T3 task; the live PostgreSQL has not been checked.

## Sequencing

- No file is shared with the is_active task if tests go to `tests/test_poi_media_amenity_contract.py`. Design and code can run in parallel.
- Deploy must not interleave with the pinned steps of the is_active runbook: both use the flow lock of `PL_VV_TRANS_SLV_TO_GLD_30M`.

## Acceptance

- Gallery: no POI with more than one live cover; no live cover without an image; no POI with an image and without a cover.
- A forced rerun updates 0 rows. `info` version is unchanged by this task.

## Classification proposal

Complexity high, risk high. Signals: `stateful_logic`, `idempotency`, `partial_failure`, `transaction_boundaries`, `runtime_proof_required`. No `data_model_change`, so no model design. Reviewers: state-correctness, spark-runtime, sql-data, risk-gate. Main on Claude Code needs its own `exceptions` entry.
