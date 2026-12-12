# Author input: runtime runbook

## User comments (verbatim)

- Lane Main: "Duyệt Claude Code làm Main".
- Reactivation: "Giữ false, ghi giới hạn" (the node never sets `true` back by itself; document the limit).
- Required runbook order: deploy node, backfill, forced node run, rerun (0 updated rows), rollback.

## Read

- `architecture.md` §8, §9, §11, §13, §15.2. `decision.md` ledger, "Sai lệch so với kiến trúc" and findings: they override the architecture.
- `notebooks/NB_CREATE_DDL.ipynb` cell `actkeeppy` (exact parameters and JSON output names).
- `notebooks/NB_GLD_SRV_POI_INFO.ipynb` cells `srvinfoparam`, `srvinfobuild`.
- `.ai/tasks/20261211-legacy-gold-init-reconcile/evidence/probes/p11_post_run_checks.py` (scope `gld`), and that task's `runtime-runbook.md` for how the user runs notebooks and reads `pins`.
- `docs/context/CTRL_TABLES_CONTEXT.md` for `ctrl_log_table_run` and the flow lock.

## Constraints

- Vietnamese prose; commands, identifiers, status tokens in English. Environment: Fabric DEV, run by the user only.
- Precondition (STOP): legacy RUN 7.2 and 7.3 done and the user confirms. Schedules and Copy Job stay paused during the whole runbook. Never run the old node after RUN 7.2.
- Do not invent numbers. 1374 and 2608 were measured before RUN 7.2 and are reference only. Take `PINS_JSON` and `EXPECT_OLD_INACTIVE_N` from the RUN 7.2 summary.
- State for each step: exact parameters, expected output, stop criterion, and the file name to save under `evidence/results/` (`r01_...json` onward). Counts and versions only.
- Bounded performance proof (GATE-002): pinned forced node `DRY_RUN` under 30 minutes, with `duration_ms` compared to earlier runs; `APPLY` including post-check (`elapsed_s`) under 90 minutes; no OOM, fetch failure or capacity throttling in the Monitor hub; record spill. Failure is a STOP.
- `map_fanout_n` must be 0 (GATE-001).
- Include R1 to R6 of `architecture.md` §15.2, with the full R4 SQL and how to build `p_pinned_json` for the second forced run from `src_versions_json`.
- ROLLBACK needs a user decision and is not run by default. Include recovery for: pre-check failure, session death before or after commit, stuck lock, old node run by mistake, table recreated. No VACUUM on `gld_srv_poi_info` until D-13 closes.
- No git push. Deploy of both notebooks happens by the user after their commit decision.
- End with a result table (all rows "Chưa chạy") and the message to hand back to task D-13 (unblocks its step 8 forced rerun and step 11 schedules).
