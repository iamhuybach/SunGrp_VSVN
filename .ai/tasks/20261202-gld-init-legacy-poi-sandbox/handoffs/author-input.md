# Author input — model

No `proposal.md`. The accepted scope is `request.md` (verbatim user request) and `decision.md` `## Quyết định hiện hành` rows D-01 through D-06. Do not design notebook control flow.

User comments, verbatim:

```
Sáu bảng ghi, schema, grain và khóa giữ nguyên bảng gốc, chỉ đổi tiền tố gld_ thành gld_init_:
gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery.
Không tạo slv_init_* cho bảng silver mà map chỉ đọc. ref_dictionary_amenities đọc nguyên lh_vv_silver hiện tại.
Chỉ đặt tên slv_init_* khi architecture chứng minh có bảng silver mới được ghi. Không nhân bản silver nguồn.
Không thêm cột nghiệp vụ.
```

Read only:

- `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/request.md`
- `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/decision.md` section `Quyết định hiện hành`
- `notebooks/NB_SETUP_INITIAL_DDL.ipynb` `id:init_tables`: the five `lh_vv_gold.dbo.gld_srv_poi_*` specs only
- `notebooks/NB_CREATE_DDL.ipynb` `id:legacyidpy`: `MAP_COLS` and `OWNER` / `OWNER_TABLES` only
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` `id:lgpconst` and `id:lgpmain`: `*_FQ` names and each `write_insert_only` key tuple
- `docs/context/mapping_legacy_gold_to_gld_srv.md` sections 1–5
- `docs/context/02_NAMING_CONVENTION.md` §2, §2.1, and §5
- `AGENTS.md` §7 for `poi_id` formulas

Constraints:

- Copy column name, type, and nullability from those DDL cells. `id:init_tables` is the current spec for the five serving tables. `gld_poi_legacy_id_map` is absent there; use `MAP_COLS`. If `load_origin` is only in `id:legacyidpy`, include that one column and cite the cell. Any other column missing from both goes under Conflicts and questions. Do not invent a column, type, grain, or key.
- Rename only the six write tables with prefix `gld_init_`. They stay in `lh_vv_gold.dbo`.
- Do not define an `slv_init_*` table. `ref_dictionary_amenities` stays `lh_vv_silver.dbo.ref_dictionary_amenities`, read only.
- Keys are the `write_insert_only` tuples in `id:lgpmain`, not a new key design.
- Lineage may show reads of `sgr_visitvn_prd_batch.lh_vv_gold.dbo` and current silver. Record gold-reads-external-gold as a conflict with platform invariant §7. Do not redesign the read.
- Scheduled pipeline edges in `id:init_seed_ctrl` are out of scope. Do not copy them onto `gld_init_*`.
