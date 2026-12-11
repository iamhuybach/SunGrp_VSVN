# Review round 2: 20261210-amenity-consumer-cutover

## 1. Model and reviewer manifest

- Model: `claude-fable-5-2`, effort `medium`, under lane exception EX-REVIEW (replaces `gpt-5.6-sol` for this round only). No model mismatch.
- Specialists, each spawned independently without a context fork and without another specialist's findings:

| Reviewer | Verdict | Round-1 findings re-checked |
|---|---|---|
| state-correctness-reviewer | PASS | GATE-001, 002, 003, 005 |
| spark-runtime-reviewer | FIX_REQUIRED (SPARK-001) | GATE-001, 002, 003 |
| sql-data-reviewer | PASS | GATE-001, 003, 004, 005 |
| fabric-pipeline-reviewer | PASS | GATE-002, 004 |
| api-contract-reviewer | FIX_REQUIRED (API-001) | GATE-006 |
| jpa-performance-reviewer | PASS | GATE-006 |

- `risk-gate` ran after the specialists: FIX_REQUIRED, with a user decision needed inside GATE-102.
- Deviation from the handoff: no shell tool was available in this run, so no `git diff` was executed. Reviewers read the on-disk cells `amcutpy` and `amdictdroppy`, the setup edge cells and the named tests instead; state-correctness and spark-runtime did not open the two changed test files.
- Nothing was executed on Fabric, pytest or Maven; all conclusions are static. No repository file was edited.

## 2. Gate verdict: `FIX_REQUIRED`

GATE-101 needs a code fix. GATE-102 needs a user decision between two options before the gate can pass.

Round-1 re-check:

| Round-1 ID | Status | Basis |
|---|---|---|
| GATE-001 (P0) | Resolved | Backups are `CTAS … VERSION AS OF v` with the `vv.bak.*` manifest, validated before every DROP/ALTER (`notebooks/NB_CREATE_DDL.ipynb:8309-8341`, `:8587-8601`). A crash between CTAS and the manifest write stops the retry before any write. |
| GATE-002 (P1) | Resolved | Acquire is a conditional UPDATE on NULL or expired lease; release is owner-fenced, per lock, and re-verified; `_refresh()` re-proves ownership before each write (`:8345-8381`, `:8611-8642`). Manual unlock is in `runtime-runbook.md:107-118`. |
| GATE-003 (P1) | Resolved | Missing `gld_srv_poi_info` stops; the init set may be absent only whole and without backup (`:8431-8445`). |
| GATE-004 (P1) | Resolved | Setup UPSERT edges equal `SPEC.inputs` (7 entity, 5 amenity); the test compares sets with `==` (`tests/test_poi_amenity_contract.py:336-345`). |
| GATE-005 (P1) | Resolved in logic, blocked by GATE-101 | Every SUCCESS after the version-0 cut-off is checked and at least one is required (`:8659-8667`), but the cut-off query itself is the GATE-101 defect. |
| GATE-006 (P1) | Stays rejected for runtime (user decision, D-04) | `T3_PENDING` is narrow and self-expiring (`tests/test_srv_poi_serving_contract.py:146-179`); the new PK keeps leading `poi_id`. The disposition's premise is false for the build/test lane: see GATE-102. |

## 3. P0/P1 findings (deduplicated)

| ID | Sev | file:line | Failure | Fix |
|---|---|---|---|---|
| GATE-101 (= SPARK-001) | P1 | `notebooks/NB_CREATE_DDL.ipynb:8626` | `SELECT timestamp FROM (DESCRIBE HISTORY …) WHERE version = 0` puts a Delta command in a subquery, which is expected to raise `ParseException` on Fabric, so `amdictdroppy` would stop in its precheck every time (fail-closed, nothing written) and step 8 could never complete. | Use the DataFrame form already at `:8584` (`spark.sql("DESCRIBE HISTORY …").where("version = 0")`), compare `started_at` against that column instead of `TIMESTAMP '{python datetime}'` (`:8630`), and make `test_amdictdrop_checks_every_post_cutover_success` forbid the subquery form. |
| GATE-102 (= API-001) | P1 | `sql/postgres/gld_srv_serve.pg.sql:94-108`; `services/data-serving-service/pom.xml:101-106`; `services/data-serving-service/src/test/java/vn/visitvietnam/dataserving/TestcontainersConfiguration.java:19-20` | The service's Testcontainers database loads the canonical PG file, so the new amenity table (no `amenity_raw`/`amenity`) meets the unchanged entity and integration tests, and `mvnw test` is expected to go red on main until T3 merges. | User decides: (a) keep the pre-cutover amenity block in the canonical file and stage the new block in a Phase B file that T3 swaps in, or (b) record in `decision.md` that the Maven lane stays red until T3, with T3 as a merge-order prerequisite; either way correct the GATE-006 disposition text. |

Notes on GATE-102:
- It is a new fact, not a re-raise of GATE-006: the user's rejection covered runtime (`apps`, Copy Job, Phase B after S5), not the repo test lane.
- The pom and Testcontainers wiring were confirmed by the coordinator; the test failure itself is deduced, not run.
- This task's `verification/verify.log:30,64` shows `maven: SKIP`, because `scripts/vv.py` triggers the Maven lane only on files under `services/data-serving-service/`. The same blind spot will recur for any future change to the PG file.

## 4. P2/P3 count

About 33 raw across the specialists and risk-gate (8 + 7 + 7 + 4 + 2 + 0, plus 5 from risk-gate), not deduplicated and not written up. None were promoted.

## 5. Probes

- GATE-101, only if the fix is disputed: in Fabric DEV run `spark.sql("SELECT timestamp FROM (DESCRIBE HISTORY lh_vv_silver.dbo.slv_poi_amenity) WHERE version = 0").show()`. A `ParseException` confirms the finding; a returned row downgrades it to P3.
- GATE-102, to confirm the static deduction: `cd services/data-serving-service && mvnw.cmd -q -B test` on the working tree, with Docker up.

## Pass conditions

1. GATE-101 is fixed in `amdictdroppy`, the contract test is updated, and pytest is green. The helper functions are duplicated between `amcutpy` and `amdictdroppy`, so check `amcutpy` (`:8289-8511`) for regressions from that edit.
2. GATE-102 has a user decision recorded in `decision.md`: option (a) implemented with the Maven lane run green, or option (b) explicitly accepted with the T3 merge-order prerequisite.
