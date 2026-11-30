# Model design: 20261130-enr-ml-poi-name-review-summary

## Scope

Base task: `20261130-enr-ml-poi-name-review-summary`.

`proposal.md` does not exist in the task directory (section 6, item 1). This design implements `request.md` `## Scope` / `### In scope`, as amended by `decision.md` `## Quyết định hiện hành` D-01 to D-07. Where they differ, the ledger wins.

| Part | Source |
|---|---|
| Silver columns and bronze paths | `request.md` In scope, silver bullet; D-02, D-04, D-05 |
| Gold `poi_name` rules | `request.md` In scope, gold bullet; D-06 |
| Gold `review_summary` rules | `request.md` google rule; D-02, D-05, D-06 |
| Legacy init `review_summary` | `request.md` `load_init` bullet; D-01, D-03, D-07 |

`review_summary` stays off PostgreSQL and the API (`request.md` In scope). It belongs to the gold-only column group.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `lh_vv_silver.dbo.slv_enr_poi_info_multi_lang` | silver | `(poi_id, lang)`, unchanged | `NB_EXTRACT_ENRICHMENT_CDC_BRZ_TO_SLV`, `event_type` LANG |
| `lh_vv_gold.dbo.gld_srv_poi_multi_lang` | gold | `(poi_id, lang)`, unchanged | `NB_GLD_SRV_POI_MULTI_LANG` (pipeline rows); `NB_SETUP_LEGACY_GOLD_POI` cell `lgpmain` (`LEGACY_INIT` rows) |

Pipeline rows have two groups, unchanged from `mapping_gld_srv_poi_multi_lang.md` section 1.1:

- P1: rows driven by `slv_enr_poi_info_multi_lang`.
- P2: rows of `slv_pn_business_service_i18ns` with no silver multi-lang row on the same `(poi_id, lang)`.

Neither new value adds or removes a row from P1, P2, or the init set (D-06, D-07).

## Keys

| table | primary key | business key | foreign keys and join keys |
|---|---|---|---|
| `slv_enr_poi_info_multi_lang` | `(poi_id, lang)`, unchanged | `(poi_id, lang)` | `poi_id` to `slv_poi_entity_non_enrich.poi_id`. The evidence has 3 silver rows with no entity |
| `gld_srv_poi_multi_lang` | `(poi_id, lang)`, `NodeSpec.pk` in cell `srvmlbuild`, unchanged | `(poi_id, lang)` | P1: `poi_id` to `slv_poi_entity_non_enrich.poi_id`. Partner text: `poi_id` = `uuid_md5(business_service_id, 'partner')` and `lang` = `locale` of `slv_pn_business_service_i18ns` |

Formula source for `poi_id`:

- Third party: `uuid_format(md5(concat(source_name, source_id)))`, `AGENTS.md` section 7.
- Partner: `uuid_format(md5(concat(id, 'partner')))`, `AGENTS.md` section 7. Cell `srvmlbuild` uses `uuid_md5(F.col("business_service_id"), F.lit("partner"))`.
- P1: carried from `slv_enr_poi_info_multi_lang.poi_id`, not recomputed.
- Legacy init: carried from `gld_poi_legacy_id_map.poi_id`, with rows restricted to `poi_id_status = 'OK'` in cell `lgpmain`.

`poi_id` never includes language. No key is added.

## Columns

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `slv_enr_poi_info_multi_lang` | `poi_name` | STRING | yes | `brz_enrichment_result.data.poi_name` | Carried for every source. Position: immediately after `translated_at` (D-02). Path: `request.md` In scope. `""` stays `""` (D-04) |
| `slv_enr_poi_info_multi_lang` | `review_summary` | STRING | yes | `brz_enrichment_result.data.review_summary` | Carried for every source, including partner (D-05). Position: immediately after `poi_name` (D-02). `""` stays `""` (D-04) |
| `gld_srv_poi_multi_lang`, P1 google | `poi_name` | STRING, existing | yes | `slv_enr_poi_info_multi_lang.poi_name` | `lower(trim(source_name)) = 'google'` (`request.md` In scope). Replaces the null write |
| `gld_srv_poi_multi_lang`, P1 partner | `poi_name` | STRING, existing | yes | `slv_pn_business_service_i18ns.name`, then `slv_enr_poi_info_multi_lang.poi_name` | i18n `name` when `trim` still leaves a value. When it is null or empty, or there is no i18n row for the key, the silver value (`request.md` In scope) |
| `gld_srv_poi_multi_lang`, P1 other | `poi_name` | STRING, existing | yes | none | `source_name` null or not google/partner: NULL. Keep the row, count a warning, do not fail (D-06) |
| `gld_srv_poi_multi_lang`, P2 | `poi_name` | STRING, existing | yes | `slv_pn_business_service_i18ns.name` | `name` when `trim` still leaves a value, otherwise NULL, because no silver row exists for the fallback (`request.md` In scope) |
| `gld_srv_poi_multi_lang`, P1 google | `review_summary` | STRING, new | yes | `slv_enr_poi_info_multi_lang.review_summary` | `request.md` In scope; D-05. Position: immediately after `local_tips` (D-02) |
| `gld_srv_poi_multi_lang`, P1 partner | `review_summary` | STRING, new | yes | `slv_enr_poi_info_multi_lang.review_summary` | D-05. Replaces the old rule that partner is always null. i18n is not a source |
| `gld_srv_poi_multi_lang`, P1 other | `review_summary` | STRING, new | yes | none | NULL on the same condition as `poi_name` (D-06) |
| `gld_srv_poi_multi_lang`, P2 | `review_summary` | STRING, new | yes | none | NULL on INSERT and UPDATE (D-05) |
| `gld_srv_poi_multi_lang`, `LEGACY_INIT` | `review_summary` | STRING, new | yes | `ai_enriched_poi.ref_review_summary` | D-01. Value reduction D-03, key set D-07, both below |

Classification of P1 uses `lower(trim(source_name))` of `slv_poi_entity_non_enrich`. A silver row with no entity has null `source_name`, so it falls in the D-06 class. `slv_enr_poi_info_multi_lang.source_name` is not read (`mapping_gld_srv_poi_multi_lang.md` section 1.1).

P1 gold carries the silver value as is. No blank-to-null conversion applies to `review_summary` or to silver `poi_name`, so `""` in silver gives `""` in gold. The `trim` test applies only to i18n `name`.

`LEGACY_INIT` `poi_name` is unchanged.

### Legacy init value reduction (D-03)

Per target key `(poi_id, lang)`, over the `ref_review_summary` values that map to it:

| Values on the key | Result |
|---|---|
| Exactly one distinct nonempty value, alone or with null or blank | that nonempty value |
| Two or more different nonempty values | NULL |
| Only blank, only null, or both | NULL |
| No AI row for the key | NULL |

This differs from the existing `story` / `local_tips` reduction, which takes a value only when the set of `(story, local_tips)` pairs has size 1. `review_summary` must be reduced separately, because adding it to that pair would change `story` and `local_tips` results.

### Legacy init key set (D-07)

1. Candidate keys come only from `poi_enrichment_display` joined to `gld_poi_legacy_id_map`, with the existing `lgpmain` filters.
2. The AI rows join the map on legacy id and `lang`, then attach by left join. They do not add a key.
3. The `gld_srv_poi_info` parent filter applies after that, as today.

### Evidence used

From `evidence/plan.md` `## Interpretation`:

- Bronze LANG: 66367 rows. `poi_name` is a JSON string on all of them, max length 225. `review_summary` is a JSON string on all of them: 65427 nonempty and 940 of length 0.
- Legacy `ref_review_summary`: Spark `string` at version 11726. 136754 rows: 1876 null, 5965 blank after trim, 128913 nonempty.
- Source class: GOOGLE 65517, PARTNER 846, NO_ENTITY 3, entity duplicates 0.
- Legacy value conflicts: every counter 0. Partner `LEGACY_INIT` keys: 3, none nonempty. So the D-05 null on P2 removes no known partner init value.
- Silver rows against bronze events: ONE 66363, NO_TUPLE 3, NO_EVENT 0, DUP_PAYLOAD 0.
- The NO_ENTITY rows are one `poi_id` in `en`, `ko`, `vi` with `load_origin` null. D-06 covers them.

## Lineage

| affected table | bronze reads | silver reads | gold reads |
|---|---|---|---|
| `slv_enr_poi_info_multi_lang` | `brz_enrichment_result` (`data.poi_name`, `data.review_summary`, LANG) | none added | none |
| `gld_srv_poi_multi_lang`, P1 and P2 | none | `slv_enr_poi_info_multi_lang` (adds `poi_name`, `review_summary`); `slv_poi_entity_non_enrich` (`source_name`); `slv_pn_business_service_i18ns` (adds `name`) | none |
| `gld_srv_poi_multi_lang`, `LEGACY_INIT` | none | none added | Old workspace gold: `ai_enriched_poi` (adds `ref_review_summary`). Existing reads kept: `poi_enrichment_display`, `gld_poi_legacy_id_map`, `gld_srv_poi_info` parent filter |

The three `NodeSpec` inputs of `NB_GLD_SRV_POI_MULTI_LANG` are unchanged, and that node reads no gold. The init is a manually run setup notebook. Its gold reads already exist, and only the column `ref_review_summary` is added.

## Conflicts and questions

### Conflicts

1. `proposal.md` is absent, so `## Dòng thay đổi` and `## ctrl_cfg_schema_registry` cannot be cited. This document cites `request.md` and the ledger. The `problem-analysis.md` and `requirements-analysis.md` files are also absent.
2. `request.md` says partner `review_summary`, including P2, is null and silver is not read. D-05 supersedes it: P1 partner reads silver and P2 is null.
3. `request.md` says an unknown `source_name` stops with `USER_DECISION`. D-06 supersedes it: keep the row with both columns null and count a warning.
4. `request.md` says `review_summary` "exists only on gold", but also adds it to silver. Read here as "not on PostgreSQL or the API", consistent with its own explanation.
5. `mapping_gld_srv_poi_multi_lang.md` section 1.1 says `poi_name` is NULL on P1 and P2 because the source lacks the column. This task replaces that rule. The `(D-02)` cited there is not D-02 of this task's ledger.

Closed model questions: multi-value reduction (D-03), partner and P2 `review_summary` (D-05), unknown source (D-06), init key set (D-07).

### Open questions

6. **D-03, meaning of blank.** The ledger says `chuỗi rỗng`, and the probe counts blank after `trim`. The read files do not show whether a whitespace-only `ref_review_summary` counts as blank. Recommendation: blank means empty after `trim`, as in the probe, and a nonempty value is stored unchanged. User to confirm.
7. **D-03, meaning of different.** Not shown whether two nonempty values that differ only in surrounding whitespace are different. Recommendation: compare the stored strings exactly. Conflict counters are 0, so no known row depends on it.
8. **i18n `name` stored value.** `request.md` uses `trim` only as a test. Recommendation: store `name` unchanged, not trimmed. User to confirm.
9. **i18n `name` column.** Cell `srvmlbuild` does not read or require `slv_pn_business_service_i18ns.name`, and the read files do not show its type. The implementation must confirm the type from the current DDL. Gold `poi_name` is STRING.
10. **Registry rows.** `request.md` expects `CTRL_TABLES_CONTEXT.md` to describe the enrichment registry column count and paths. The read files do not show whether this target has `ctrl_cfg_schema_registry` rows. If it does, the stored form of `json_path`, the `column_order` values implied by D-02, and `convert_rule` must come from the existing rows. None is invented here.
11. **Missing path or JSON null.** The probe found neither for the two LANG paths. The ledger fixes only `""` (D-04). Recommendation: an absent path or JSON null gives NULL, consistent with the nullable columns. User to confirm if such a row appears.
