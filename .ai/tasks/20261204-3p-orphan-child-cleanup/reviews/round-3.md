## Manifest

Model: `gpt-5.6-sol` (`medium`). Reviewers: `sql-data-reviewer`, `spark-runtime-reviewer`, `state-correctness-reviewer`, `fabric-pipeline-reviewer`; `risk-gate` completed.

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| GATE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:219,238-240`; `docs/context/03_OPERATOR_GUIDE.md:558,560` | Rollback verifies only count and `(trg_tbl, entity_key)`, so incorrect watermark/state payload can pass and cause later CDC skips or replays. | Add a bidirectional, NULL-safe full-row comparison with the recorded snapshot, using `EXCEPT ALL` or deterministic hashes over every state column. |
| PIPE-001 | P1 | `docs/context/NB_EXTRACT_3RD_PARTY_CDC_BRZ_TO_SLV.md:215,221-234`; `docs/context/03_OPERATOR_GUIDE.md:557-562` | The procedure drains runs without explicitly disabling triggers and excluding concurrent writers, allowing a new run to invalidate snapshot/delete/rollback boundaries. | Disable all four triggers before draining; verify triggers disabled, all runs terminal, and applicable locks free before capture and first write; keep concurrency excluded through validation or rollback. |

`SQL-001` is closed. Overlapping `SPARK-001` and `STATE-002` are deduplicated into `PIPE-001`.

P2/P3: **0**.
