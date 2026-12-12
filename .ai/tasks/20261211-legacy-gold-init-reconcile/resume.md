# Resume

## Status
`waiting_runtime`. Architecture, `vv.py verify`, specialist review and risk gate: PASS (2026-12-12). Code is uncommitted and has not run on Spark.

## Done this session
- `NB_SETUP_LEGACY_GOLD_POI`: R1, U6, U1, R2; tests and mapping docs.
- Review run manually with EX-REVIEW (`claude-fable-5-2`, medium): round 1 `FIX_REQUIRED` (GATE-001 name collision on `keep`, GATE-002 cover order), both fixed; round 2 `PASS`. `reviews/round-1.*`, `reviews/round-2.*`. Round cap (2) is used up.
- `runtime-runbook.md` written by the Author lane and checked by Main.

## Next action
1. User: runbook step 0 and baseline versions (K-VER), then step 1 PLAN `gld_init` with the old pins.
2. Main: compare the summary with `evidence/results/p10_plan_summary_before.json` (runbook step 1 table) before allowing RUN 7.1.
3. Step 2 and 2b: PLAN `gld`, explain `media.soft_delete_n`.
4. After 7.3: result note for D-13 (runbook step 7 list, GATE-011, GATE-012).
- Any further edit to `lgpmain` or `lgppure` needs a new review round and the user's approval for it.

## Read next
- `runtime-runbook.md`; `decision.md` D-04 to D-10 and `## Xử lý findings`.

## Waiting on
- User: deploy and runtime results; forwarding `handoffs/d13-node-request.md` to D-13.
