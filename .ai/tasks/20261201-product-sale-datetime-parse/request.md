# Request

## User outcome

`PL_VV_TRANS_SLV_TO_GLD_30M` completes `NB_SLV_PN_PRODUCT_SALE` and then runs `NB_GLD_SRV_PRODUCT_OFFER`. The Spark job no longer fails with `PARSE_DATETIME_BY_NEW_PARSER` on `58774-09-09 16:50:00.000000`.

## Scope

### In scope

- The failure of `lh_vv_silver.dbo.slv_pn_product_sale` in `NB_SLV_PN_PRODUCT_SALE`.
- `src_created_at` and `src_updated_at` on the nine partner tables whose bronze `created_at` or `updated_at` has 13-digit tokens: `products`, `product_posts`, `product_variants`, `product_attribute_translations`, `product_attribute_values`, `product_attributes`, `product_business_service_relation`, `product_translations`, `product_variant_translations`.
- The extract conversion and the silver rewrite for those columns.

### Out of scope

- Setting `spark.sql.legacy.timeParserPolicy` to `LEGACY` or `CORRECTED` as the fix.
- `hotel_rate_plans.valid_to` and other hotel timestamp columns.
- Partner tables whose bronze `created_at` and `updated_at` have no 13-digit token.
- `validity_from` and `validity_to` on `product_posts`.

## Acceptance criteria

- A Fabric DEV probe names the column and shows whether the raw bronze token is a 10-digit second, a 13-digit millisecond, a longer integer, or a datetime string.
- The pipeline run of this node does not raise `PARSE_DATETIME_BY_NEW_PARSER` for `58774-09-09 16:50:00.000000`.

## Constraints

- Do not infer the epoch unit from the formatted year alone. `docs/context/mapping_slv_pn_product_l2.md` §3 still says the `EPOCH_S_TS` unit on the running data is not concluded.
- Samples at most 50 rows. No personal data, secrets, or production extracts.

## Classification rationale

- Complexity: medium. One bronze `created_at` column mixes 10-digit and 13-digit integers. `EPOCH_S_TS` sends both through `timestamp_seconds`.
- Risk: medium. The repair rewrites timestamp values on the three L1 tables. Rollback is a reload with the previous conversion. Watermark ownership is not decided here.
- Architecture: required. The conversion change and the silver rewrite have more than one viable shape.
- Evidence: satisfied by `evidence/results/p1_product_sale_datetime.txt`.
- Runtime proof: required. Only a Fabric DEV rewrite can show the three tables scan without `PARSE_DATETIME_BY_NEW_PARSER`.
- Reviewer routing: after implementation, `spark-runtime-reviewer` and `sql-data-reviewer`.
