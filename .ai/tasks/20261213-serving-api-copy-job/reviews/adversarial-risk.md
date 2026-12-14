# Adversarial Risk Gate — 20261213-serving-api-copy-job

**Verdict: PASS.** I found no P0 or P1 in the implementation. Five P2 and two P3 findings remain; three of the P2s (RG-01, RG-03, RG-04) should be closed before Phase B / step 10.6, which the pending runtime gate still guards.

I did not run anything: this review is read-only over the code, spec, runbooks, handoff and existing surefire reports. I did not read `SunGrp_VSVN_API` or query PostgreSQL/Fabric.

## What I checked for P0/P1 and found clean

- **Data loss / writes:** the service is read-only (`ddl-auto: none`, every method `@Transactional(readOnly = true)`, no Flyway). No request value is concatenated into JPQL or SQL; `lang` is only a bind parameter or an in-memory comparator.
- **Schema–entity parity:** `SrvPoiAmenity` (14 columns, `@Id` = poi_id, amenity_group, amenity, lang), `PoiAmenityId` and `SrvPoiMultiLang` (+2 label columns) match `sql/postgres/gld_srv_serve.pg.sql`. The Copy Job target key in the handoff equals the gold NodeSpec pk and the PG PK.
- **Cover rules (I-5 to I-8):** both cover queries filter non-blank `blob_url` and order by `display_order ASC NULLS LAST, media_id ASC`; the service re-checks `isBlank()` and uses `putIfAbsent`, so id and file_key always come from one row. Info cover is tested on `cover_blob_url` only.
- **Statement budget (I-9):** compact and features issue at most one batched gallery statement, zero when every POI has an info cover. Amenities is one statement plus id resolution. No N+1.
- **Amenity grain (I-4):** one item per `(amenity_group, amenity)`; language chain is requested → vi → en → smallest lang; no key is dropped for a missing language; ordering is Java natural order.
- **Labels (I-2, I-3):** labels come only from stored `*_label` columns; a missing label is null, never the code. Practical-info loads multi_lang when only `business_tags` is selected.
- **Version skew / recovery:** I-12 (new build never on the pre-10.2 schema) is enforced by order in the runbook, and the RB-3-after-10.6 conflict is recorded in both runbook and handoff. A failed pipeline build deploys nothing.
- **10.6 transfer:** `TestcontainersConfiguration` loads `gld_srv_serve.pg.sql` from the classpath, so overwriting the API repo's `src/test/resources` copy and not copying `pom.xml` is consistent. No test reads a monorepo-relative path.

## Findings

| ID | Sev | Where | Issue |
|---|---|---|---|
| RG-01 | P2 | D-13 `runtime-runbook.md` 10.0 / 10.2 | Pre-query 10.0 still reports "done" on the old table, and the B-2 placeholders are still unfilled. Followed as written, backup and DDL are skipped and the info reload runs with no `_bak_20261211`. The handoff describes the fix; it is not yet applied. Must land before Phase B. |
| RG-02 | P2 | `handoffs/d13-phase-b-inputs.md` | "Do not start Phase B until COMPLETE" conflicts with the runbook setting COMPLETE only after 10.6. Split the status or record the user's approval. |
| RG-03 | P2 | `runtime-runbook.md` Part B | P-2 is not a blocking step. The gallery table is outside the D-07 reset and R11-D13, and PG predates the 12-13 cover fix, so stale covers could ship with R11-D13 green. Make P-2 pass a precondition of the copy. |
| RG-04 | P2 | `PoiService.resolveCovers` | Gallery fallback by `poi_id` now also runs on compact and features with no `poi_id`-leading index in the repo DDL. User-accepted backlog (D-11), but P-1 has not been run. Run it before 10.6. |
| RG-05 | P2 | `task.yaml` `last_verify` | The recorded verify covers only syntax and secret lanes. Surefire reports show the Testcontainers suites green (135 tests across the four main suites, 0 failures) but are not tied to current hashes; `resume.md` is stale. |
| RG-06 | P3 | handoff B-1 | Copy Job definition has the schedule enabled at 15 min while the UI is off; re-check after saving the 10.3 edit, not only before 10.4. |
| RG-07 | P3 | `PoiService.resolveCovers` | An info cover with null `cover_id` yields `{id: null, file_key: "..."}`. Within spec; add one count to P-1. |

## Conditions I would attach to the runtime gate

1. RG-01 fixed in the D-13 runbook before step 10.0 is executed.
2. P-1 run and recorded before 10.6; P-2 passing after 10.4 before the copy.
3. Full `mvnw -q -B test` and the pytest contract test recorded against the current tree.

## Severity note on JPA-001

A specialist rated the missing gallery index P1. I rate the part attributable to this task P2: it is one bounded statement per request (≤100 ids), DEV-only at 10.6, the user accepted it as backlog, and P-1 decides it before deploy. If P-1 shows no index and a large table, that becomes a user decision before 10.6, not after.
