# Author input (`run-author --kind runbook`)

## User words, verbatim

- 2026-12-11 (cutover D-13): "Chạy RUN 10.2 trước. Có thể migrate cột nhưng notebook phải sửa để lần sau chạy lại ra được đúng result mong muốn chứ không chỉ migrate mỗi data"
- Cutover D-14: steps 12 (re-enable schedules and Copy Job) and 13 (S5 Phase B PostgreSQL, with T3) move to this task; "Đồng ý chuyển".

## What the runbook must cover

- `architecture.md` §25 Runbook requirements, in full: the steps of §13 with stops S1-S4; backup table list (`_bak_20261211`, 7 tables, plus `apps.srv_poi_amenity_bak_20261211`); §17 recovery table; §21 rollback levels with exact commands (`d13rbpy` in `NB_CREATE_DDL`, PG restore); manual unlock for lock prefixes `d13-` / `d13rb-` (same pattern as the cutover runbook "Gỡ khoá thủ công"); evidence file names (§18; `r01_d13.json`, `r02_installers.json`, `r09_d13_rollback.json`, `r05_phase_b.txt`, and the R-D13-1..8 / R11-D13 checks of §23).
- Probes: `evidence/probes/p01_p03_d13_baseline.py` (P01-P03, result `evidence/results/p01_p03_d13_baseline.txt`), P04 per `evidence/plan.md`.
- Step 12 timing per decision D-16 (ask the user at S2). S4: S6 `amdictdroppy` of the cutover task, yes or no (cutover runbook step 14).
- Phase B blockers B-1..B-3 come from T3 (no T3 task yet): write them as `<CẦN NGƯỜI DÙNG CUNG CẤP: …>` where values are unknown (Copy Job name, mapping mode, dependants list).
- Implementation deviations that change runtime behaviour: `decision.md` `## Sai lệch so với kiến trúc` (`d13py` `NEW` vs `NEW_EMPTY`, `load_origin` optional on `gld_srv_*`, extra pre-checks, edge insert copies the template row).

## Read

- `.ai/tasks/20261211-d13-label-code-contract/architecture.md` `## Main brief`, §11, §12, §13, §17, §18, §21, §23, §24, §25 (§25 also contains the PG `FILE:` block; read only its header comments for the Phase B transaction)
- `.ai/tasks/20261211-d13-label-code-contract/decision.md` `## Quyết định hiện hành`, `## Sai lệch so với kiến trúc`
- `.ai/tasks/20261211-d13-label-code-contract/evidence/plan.md`
- `.ai/tasks/20261210-amenity-consumer-cutover/runtime-runbook.md` lines 63-123 (style, steps 12-14, unlock section)
- `notebooks/NB_CREATE_DDL.ipynb` cells `d13md`, `d13constpy`, `d13rbmd` (parameters and constants only); `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cell `lgpparams`; `notebooks/NB_SETUP_GLD_INIT_DDL.ipynb` parameter cell; `notebooks/NB_SETUP_INITIAL_DDL.ipynb` parameter cell
- `sql/postgres/gld_srv_serve.pg.sql` header comments (migration note)

## Constraints

- Vietnamese prose; commands, identifiers, statuses English.
- Fabric DEV and PostgreSQL DEV only; production repeats in its own window (out of scope).
- `services/data-serving-service` is T3; the API deploy is a T3 step referenced, not described.
- No credentials in the runbook; PG access via the user's environment.
