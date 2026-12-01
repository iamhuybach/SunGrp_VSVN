# Evidence plan

## Decision to resolve

Which column in `slv_pn_products`, `slv_pn_product_posts`, or `slv_pn_product_variants` produces `58774-09-09 16:50:00.000000`, and what token is stored in bronze `after` for that field: digit length 10, 13, 16, or a non-numeric string.

## Existing evidence

- Pipeline log: `NB_SLV_PN_PRODUCT_SALE` failed at 92% with `SparkUpgradeException` `PARSE_DATETIME_BY_NEW_PARSER` on `58774-09-09 16:50:00.000000`. `gld_srv_product_offer` did not start.
- Registry: `src_created_at` and `src_updated_at` on all three tables, plus `validity_from` and `validity_to` on `slv_pn_product_posts`, use `EPOCH_S_TS` (`timestamp_seconds`). `deleted_at` from the source is `string`.
- `docs/context/mapping_slv_pn_product_l2.md` question 4: the `EPOCH_S_TS` unit on running data is not concluded.
- `NB_SLV_PN_PRODUCT_SALE` `build` does not select those timestamp columns. `NodeContext.is_empty` reads `SELECT *` before `build`.

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| `p1_product_sale_datetime.py` | Fabric DEV, Spark notebook on `lh_vv_silver` / `lh_vv_bronze` | Which column throws or formats as a 5-digit year, and what is the bronze token length? | Section A names the column or prints the Spark exception for that column. Section B prints digit-length counts for `created_at`, `updated_at`, `validity_from`, `validity_to`, and `deleted_at`. | `evidence/results/p1_product_sale_datetime.txt` |
| `p2_rewrite_path.py` | Fabric DEV, new Spark session, policy `EXCEPTION` | E1 token lengths of `updated_at` and `validity_to`, including deletes. E2 a full read that works. E3 whether active stats hold a five-digit year. E4 deletion vectors, column mapping, partitions, protocol. E5 range of bad stored values and how many are deleted. | Every section prints OK or the exception text. No table is written. | `evidence/results/p2_rewrite_path.txt` |
| `p3_other_digit_lengths.py` | Fabric DEV Spark, bronze only | What are the tokens whose length is not 10 and not 13? | A and B give counts. C shows at most 20 token texts per group. | `evidence/results/p3_other_digit_lengths.txt` |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
