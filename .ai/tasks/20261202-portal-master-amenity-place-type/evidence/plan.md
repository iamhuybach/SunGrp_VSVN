# Evidence plan

## Decision to resolve

`D-COPY` is closed: daily Copy Data Activity, not CDC and not realtime or NRT.

`D-OLD-DATA` is closed: old Fabric rows and the old JSON summaries are not design inputs. The user supplies the correct values after the model.

`D-MODEL`: `model-design.md` was redesigned for the daily copy path on 2026-12-02. The content is not accepted yet. Value domains stay open questions in that file.

## Existing evidence

| Item | Status |
|---|---|
| P1, P2, P3, P5 | Cancelled by `D-OLD-DATA` and `D-COPY`. Not executed. |
| P4 | Local repo scan only. Not a design input under `D-OLD-DATA`. |

## Required probes

| Probe | Environment | Question | Pass/fail criterion | Output file |
|---|---|---|---|---|
| User data | Supplied by the user | Correct amenity and place-type values for the model already written | Present before the next architecture run | Path the user names in the next chat |

## Data-handling limits

- Use Fabric DEV unless explicitly approved otherwise.
- Prefer aggregates; limit samples to 50 rows.
- Do not store personal data, secrets, or production extracts.
