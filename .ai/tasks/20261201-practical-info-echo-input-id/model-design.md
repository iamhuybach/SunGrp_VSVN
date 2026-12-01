# Model design: 20261201-practical-info-echo-input-id

## Scope

Base task: `20261201-practical-info-echo-input-id`. Signal `data_model_change` (`task-state.yaml`).

There is no `proposal.md`, `problem-analysis.md`, or `requirements-analysis.md` in the task, so there is no `## Dòng thay đổi` or `## ctrl_cfg_schema_registry` to cite. This design implements these `decision.md` ledger rows:

- D-LANG-SRC: `apps.srv_poi_legacy_id_map.lang` is the language of `legacy_poi_id` (the old-model `poi_id`), not of the new `poi_id`.
- D-G2, option A: the repository projects `lang`, `legacy_ingestion_source`, `source_id`, and `source_name`, which exist in gold `MAP_COLS` and in the user's DDL. The key stays `legacy_poi_id`.

The only model change is the repository's column list for `apps.srv_poi_legacy_id_map`. Gold schema, silver schema, notebooks, and control tables do not change.

At the time of this design, the working tree already contains the projection in `sql/postgres/gld_srv_serve.pg.sql` (`CREATE TABLE apps.srv_poi_legacy_id_map`), `SrvPoiLegacyIdMap.java`, and the `legacy_poi_id` row of `docs/context/01_DATA_MODEL.md` section 8. All eight columns in that SQL and in the entity match the user's DDL in name and nullability. The SQL also matches its types and order.

## Entities and grain

| table | layer | grain | node notebook |
|---|---|---|---|
| `apps.srv_poi_legacy_id_map` | PostgreSQL serving | One row per `legacy_poi_id` | None. Serving copy of the gold table; the named files show no load job (item 2). |
| `lh_vv_gold.dbo.gld_poi_legacy_id_map` | gold (source, unchanged) | One row per `legacy_poi_id`: the MERGE key `lgpmain`, as cited in the `gld_srv_serve.pg.sql` header | Schema: `NB_CREATE_DDL` cell `legacyidpy`. Row writer: see item 1. |

The new columns do not change the grain. `lang` is an attribute of the legacy id and is not part of the grain or of any key.

## Keys

| table | primary key | business key | foreign keys |
|---|---|---|---|
| `apps.srv_poi_legacy_id_map` | `legacy_poi_id`, constraint `srv_poi_legacy_id_map_pkey` in the user's DDL | `legacy_poi_id` | None declared. `poi_id` is a nullable logical reference to the new-model POI identifier. |
| `lh_vv_gold.dbo.gld_poi_legacy_id_map` | None declared in `MAP_COLS`; MERGE key `legacy_poi_id` | `legacy_poi_id` | None declared. |

- The repository DDL declares an unnamed `PRIMARY KEY (legacy_poi_id)`. PostgreSQL's default name for it is `srv_poi_legacy_id_map_pkey`, barring a name collision, so it agrees with the user's DDL.
- The new-model `poi_id` is copied from gold and never recomputed here. Its formula source is `AGENTS.md` section 7: third party `uuid_format(md5(concat(source_name, source_id)))`; partner `uuid_format(md5(concat(id, 'partner')))`. It never includes language.
- `legacy_poi_id` has no formula in this design. `docs/context/01_DATA_MODEL.md` describes `ref_poi_legacy_id` as harvested, without guessing the old formula. `lang` is never derived by splitting it (author input, `Constraints`).
- `source_id` and `source_name` are projected attributes, not a key. The files show no uniqueness on (`source_name`, `source_id`) or (`poi_id`, `lang`), so neither may be treated as unique.

## Columns

Source `G` is `lh_vv_gold.dbo.gld_poi_legacy_id_map` (`MAP_COLS`). Gold `STRING` maps to PostgreSQL `text` under the type mapping in the `gld_srv_serve.pg.sql` header.

| table | column | type | nullable | source | rule |
|---|---|---|---|---|---|
| `apps.srv_poi_legacy_id_map` | `lang` | `text` | yes | `G.lang` STRING | Added to the projection; straight copy. Language of `legacy_poi_id`. D-LANG-SRC, D-G2. |
| `apps.srv_poi_legacy_id_map` | `legacy_ingestion_source` | `text` | yes | `G.legacy_ingestion_source` STRING | Added to the projection; straight copy. D-G2. |
| `apps.srv_poi_legacy_id_map` | `source_id` | `text` | yes | `G.source_id` STRING | Added to the projection; straight copy. D-G2. |
| `apps.srv_poi_legacy_id_map` | `source_name` | `text` | yes | `G.source_name` STRING | Added to the projection; straight copy. D-G2. |

- Column order in the repository DDL: `legacy_poi_id`, the four columns above in that order, `poi_id`, `poi_id_status`, `ingestion_ts`. The first seven follow `MAP_COLS`.
- Unchanged: `legacy_poi_id` (`text NOT NULL`), `poi_id` (`text`, nullable), `poi_id_status` (`text NOT NULL`), and `ingestion_ts` (`timestamp without time zone`, nullable). `ingestion_ts` is PostgreSQL-only and has no gold source.
- Entity mapping: the four columns are `lang`, `legacyIngestionSource`, `sourceId`, and `sourceName` in `SrvPoiLegacyIdMap`, each a nullable `String`.
- No default, check, accepted-value list, or normalization is defined for any of the four columns, because the files show none.

## Lineage

| table | bronze reads | silver reads | gold reads |
|---|---|---|---|
| `apps.srv_poi_legacy_id_map` | None | None | `lh_vv_gold.dbo.gld_poi_legacy_id_map`, as a serving copy of all seven `MAP_COLS` columns |
| `lh_vv_gold.dbo.gld_poi_legacy_id_map` | Not shown in the named files (item 1) | Not shown in the named files (item 1) | None introduced by this design |

The PostgreSQL copy is a serving projection, so this design adds no gold-to-gold read and no new edge into gold. Whether existing upstream lineage of the gold map complies with that rule cannot be confirmed here (item 1).

## Conflicts and questions

1. **Unknown: gold row writer.** Cell `legacyidpy` creates the gold table and writes no rows. The header cites MERGE key `lgpmain`, but its notebook is outside the files this run may read. Upstream reads, and how `lang` is populated, are therefore not stated. Question: which notebook and inputs populate `G.lang`? The answer is also needed to complete the gold lineage row.
2. **Unknown: serving load.** The header says the repository has no job that writes `ingestion_ts`, and the named files show no load from gold to `apps.srv_poi_legacy_id_map`. Question: does the external load already fill the four columns, and does it map by column name? Existing tables altered with `ADD COLUMN` have a different physical order from the `CREATE TABLE`.
3. **Unknown: `lang` values.** `lang` is nullable in both gold and serving. The `decision.md` history records the missing null and format probe. Until it runs, the null rate, code format, and domain are unknown, and consumers cannot assume non-null or a fixed list.
4. **Unknown: deployed starting state.** The user's DDL already has all eight columns. The header's manual `ALTER TABLE` adds four columns without `IF NOT EXISTS` and applies only where they are missing; it fails if any is already present. Question: does each deployed database match the user's DDL, or do any still lack some or all of the four columns?
5. **Document conflict: source of `legacy_poi_id`.** `docs/context/01_DATA_MODEL.md` section 8 takes `legacy_poi_id` from silver `ref_poi_legacy_id`, which also has `lang`, `source_name`, and `source_id`. The ledger takes `lang` from the gold map. The named files do not say whether the gold map is loaded from that reference table. This design follows D-LANG-SRC. Question: are these the same harvest?
6. **Document conflict: `ingestion_ts` position.** The header says `ingestion_ts` follows `deleted_at` on every `apps` table. This table has no `deleted_at`, and `ingestion_ts` is last. The user's DDL agrees with the table, so the header wording needs an exception; the model does not change.
7. **Naming: existing exception.** `gld_poi_legacy_id_map` does not follow the `gld_srv_` gold pattern in `docs/context/02_NAMING_CONVENTION.md` section 1, and the columns `legacy_ingestion_source` and `lang` are taken as they exist. This design renames nothing.
8. **Missing input: proposal.** The author role implements an accepted proposal and none exists. The author input names D-G2 option A as the source instead, so every `rule` above cites the ledger or the author input.
