# Evidence plan — legacy init reconcile

Decision this evidence resolves: whether the current legacy init load is complete against the old gold model, and whether live `LEGACY_INIT` rows in the new gold model point at the same `poi_id` and lang.

Pass when every metric prefixed `fail_` is 0. Metrics prefixed `info_` are context. A non-zero `fail_` count is a difference to interpret, not a code change in this task.

Environment: Fabric DEV, same tenant. Old workspace `sgr_visitvn_prd_batch`. New workspace `sgr_visitvn_dev`. Lakehouse `lh_vv_gold`, schema `dbo`. Read-only. Current table versions, not the init pins.

Probes:

1. `evidence/probes/init_cross_table.sql` — new model only. Duplicate live keys, and `LEGACY_INIT` rows whose `poi_id` or `(poi_id, lang)` is absent from the map or from live `gld_srv_poi_info`.
2. `evidence/probes/init_old_vs_new.sql` — map coverage versus current `poi_master`, then direct-copy equality on live `LEGACY_INIT` rows.
3. `evidence/probes/init_drift_split.sql` — split the remaining non-zero counts into a missing current source row versus a different value. Also list the one duplicate map `(poi_id, lang)` and the child `poi_id`s with no live info.
4. `evidence/probes/init_residual_keys.sql` — keys for the 3 differing multi_lang names, the two legacy ids of the duplicate vi pair, and the current info-skip reason for orphan poi ids.

Not checked here: `operating_hours`, `holiday_exceptions`, amenity dictionary contents, media blob payloads. Those transforms are not direct copies.

Results: `evidence/results/init_cross_table.txt`, `evidence/results/init_old_vs_new.txt`, `evidence/results/init_drift_split.txt`, and `evidence/results/init_residual_keys.txt`. At most 50 key rows. No personal data.
