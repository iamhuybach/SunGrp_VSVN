# Author input: model

## User comments

Đây là DDL của bảng srv_poi_legacy_id_map. Nếu context chưa có hãy bổ sung vào context. Ngoài ra phần lang này chỉ là phần ngôn ngữ của legacy_poi_id (poi_id theo model cũ):

```sql
CREATE TABLE apps.srv_poi_legacy_id_map (
    legacy_poi_id text NOT NULL,
    lang text NULL,
    legacy_ingestion_source text NULL,
    source_id text NULL,
    source_name text NULL,
    poi_id text NULL,
    poi_id_status text NOT NULL,
    ingestion_ts timestamp NULL,
    CONSTRAINT srv_poi_legacy_id_map_pkey PRIMARY KEY (legacy_poi_id)
);
```

## Files and anchors

- `notebooks/NB_CREATE_DDL.ipynb` cell `legacyidpy`, assignment `MAP_COLS`
- `sql/postgres/gld_srv_serve.pg.sql` `CREATE TABLE apps.srv_poi_legacy_id_map`
- `docs/context/01_DATA_MODEL.md` section `8. Định danh`, row `legacy_poi_id`
- `.ai/tasks/20261201-practical-info-echo-input-id/decision.md` rows D-LANG-SRC and D-G2
- `services/data-serving-service/src/main/java/vn/visitvietnam/dataserving/domain/entity/SrvPoiLegacyIdMap.java`

## Constraints

- No `proposal.md`. Ledger D-G2 option A is the source: project the four existing gold columns; do not invent columns.
- Grain and primary key stay `legacy_poi_id`. `lang` is the language of that legacy id, not of the new `poi_id`.
- `ingestion_ts` is PostgreSQL-only. Gold types come from `MAP_COLS`.
- Do not change notebooks. Do not derive lang by splitting `legacy_poi_id`.
