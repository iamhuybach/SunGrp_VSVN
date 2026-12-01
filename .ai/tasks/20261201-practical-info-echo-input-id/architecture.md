RESULT: PASS

## Main brief

### Decision
**PASS.** G1 (model design), G2 (D-G2 option A) and G3 (P1-P3 on apps DEV) are closed. Implementation may start.
Page over (input id, poi_id, legacy lang, from_legacy) rows in SQL; choose lang per element in the service.
Keep `lang` out of the SQL that other endpoints share, so a database without the column fails only practical info.
D-NULL-LANG and D-LANG-FORMAT are not triggered: exact match, and a defensive `vi` for a blank map lang.
The evidence covers DEV only; every other database repeats P1-P3 before deploy.

### Invariants Main must preserve
- One element per distinct input id that resolves to a live POI passing `source`; `id` is the input as sent, `poi_id` is the resolved key.
- Name-only elements have `id = poi_id`; a POI resolved by any input id, including a legacy one, gets no name element.
- `from_legacy` (not `legacyLang != null`) decides map lang or request lang; per-field `vi` fallback stays.
- An input that is already a `srv_poi_info.poi_id`, deleted or not, is never mapped.
- `total_items`, `page` and `size` count elements, also past the last page.
- Order: sort column nulls last, `poi_id` ASC, input id ASC, for every sort and both directions.
- At most 3 statements per page; 1 when no lang or cover field is selected.
- `RESOLVE_SQL` never reads `lang`; the resolve predicate text exists once (`HIT_RULE`).
- ORDER BY only from constants; ids only as bound `text[]`; the new WARN logs a count only, no ids or text.
- No trim, lowercase or splitting of map lang; no use of the map's other new columns.

### Edit list
| # | file | anchor (cell id, function, or heading) | change | done-when |
|---|---|---|---|---|
| 1 | SrvPoiLegacyIdMapRepositoryCustom.java | `PracticalInfoSlice` | add `PracticalInfoRow(info, inputId, fromLegacy, legacyLang)`; slice holds rows of it | compiles |
| 2 | SrvPoiLegacyIdMapRepositoryImpl.java | `HIT_CTE`, `ID_SET`, `NAME_SET` | shared `HIT_RULE`; add `HIT_LANG_CTE`, `PICKED_CTE`, `UNION_CTE`; remove `ID_SET`, `NAME_SET` | `resolveSqlDoesNotReadLang` passes |
| 3 | same | `withClause`, `fromClause`, `pageSql`, `DEFAULT_ORDER_BY`, static block | copy "Design: repository SQL"; new `rowColumns`, `TIE`; keep the `ANY (ARRAY())` guard for IDS | order and plan tests pass |
| 4 | same | `findPracticalInfoPage` | scalars `input_id`, `legacy_lang`, `from_legacy`, `total_items` in that order; total is `cols[4]` | paging tests pass |
| 5 | PoiService.java | `getPracticalInfo`, `searchPracticalInfo` | pass `PracticalInfoRow` lists to `assemble` | GET and POST tests pass |
| 6 | same | `assemble`, `loadLangs` | distinct POI ids; new overload `loadLangs(List, Set)`; union of effective langs plus `vi`; one WARN `practical_info_legacy_lang_missing count={}` for blank legacy langs when lang fields are selected | statement-count tests pass |
| 7 | same | `buildPracticalInfo`, new `effectiveLang` | `id` from input, `poi_id` from info, lang per element | acceptance tests pass |
| 8 | PoiPracticalInfoResponse.java | record components | `@JsonProperty("poi_id") String poiId` second | JSON has both keys |
| 9 | PracticalInfoProjection.java | `value` | `case POI_ID -> dto.poiId()` | projection test passes |
| 10 | PracticalInfoQuery.java | `FIELD_REGEX`, `Field` | `poi_id` directly after `id` in both; `SORT_REGEX` unchanged | `fieldRegexMatchesEnumKeys` passes |
| 11 | PoiController.java | `searchPracticalInfo` `required_fields` | `@Size(max = 18)` becomes 19 | 19 keys return 200 |
| 12 | PoiRepositoryIntegrationTest.java | practical info tests, `idsOf` | read `row.info()`; three elements; new ORDER BY pattern; plan assertion; new tests | pass |
| 13 | PoiServiceTest.java | slices at lines 108, 449, 473, 579, 599 | wrap rows; add blank-lang test | pass |
| 14 | LegacyAndPracticalInfoIntegrationTest.java | `insertMap`, changed and new tests | 4-argument overload with lang (3-argument passes `vi`); new contract | pass |
| 15 | PoiControllerIntegrationTest.java | two `new PoiPracticalInfoResponse(` calls | second constructor argument; 19-key test | pass |
| 16 | PracticalInfoProjectionTest.java | `sample` | second constructor argument; `poiIdIsSelectedAfterId` | pass |
| 17 | docs/context/api-mapping/practical_info.md | overview, params, response, sample | `data.id` from the path, `data.poi_id` next; legacy lang rule; sample note | mapping pytest passes |
| 18 | docs/context/api-mapping/practical_info_list.md | overview, params, value tables, body, response, first sample | element grain, `poi_id` second, sort and lang text; drop "mỗi `poi_id` một lần" | mapping pytest passes |
| 19 | services/data-serving-service/AGENTS.md | Resolution bullet | `HIT_RULE`; `HIT_CTE` for `RESOLVE_SQL`; `HIT_LANG_CTE` for the page | matches code |
| 20 | resume.md, runtime-runbook.md (task dir) | whole | overwrite stale "waiting_evidence"; write preflight P1-P3, smoke for GET and POST, rollback | no placeholder left |

Java paths are under `services/data-serving-service/src/{main,test}/java/vn/visitvietnam/dataserving/`. The DDL, entity, contract test and `01_DATA_MODEL.md` are already edited; do not edit them again.

### Order and stop points
1. Rows 1-11 in one change: constructor and slice types break all call sites, so there is no compiling midpoint.
2. Rows 12-16, then 17-19.
3. **STOP (evidence):** Docker must be running for the maven lane; if it is down, ask the user to start it. Skipped tests are not a PASS.
4. Verify, then review by `api-contract-reviewer` and `jpa-performance-reviewer`.
5. Row 20. **STOP (user-run):** docker compose smoke.
6. **STOP (rollout, per database other than the probed DEV):** the user runs P1-P3 first. Schema and data before code. Run the header `ALTER` only where P1 lacks the columns. Any blank `OK` lang or `only_normalized_match` > 0 stops the deploy and reopens D-NULL-LANG or D-LANG-FORMAT.
7. **STOP (design):** if a plan or Hibernate test contradicts the SQL (collapsed rows, no index condition), return to the Architect; do not change the selection shape.

### Tests and verification
- Change: `everyPoiEndpointReturnsSameDataForLegacyAndNewId`, `postDedupesLegacyAndNewIdsOfSamePoi` (renamed `postReturnsOneElementPerInputIdOfSamePoi`), `newIdWinsWhenLegacyRowEqualsExistingPoiId`, `practicalInfoPageResolvesLegacyDedupesAndExcludesDeleted`, `practicalInfoPageSqlOrderByComesOnlyFromConstants`, `idPredicatesUsePrimaryKeyIndexesWhenSeqScanDisabled`.
- Add to `LegacyAndPracticalInfoIntegrationTest`: `postTwoLegacyIdsOfSamePoiUseTheirOwnLang`, `postLegacyAndNewIdUseMapLangAndRequestLang`, `postLegacyWithoutLangRowFallsBackToVi`, `postNameOnlyReturnsIdEqualToPoiId`, `postIdsAndNameDoNotRepeatPoiResolvedFromLegacy`, `postPagesOverElementsOfOnePoi`, `postSortIdDescBreaksTiesByInputIdAscending`, `postDuplicateInputIdCountsOnce`, `postDropsDeletedAndSourceFilteredLegacyTargets`, `getLegacyIdEchoesPathIdAndUsesMapLang`, `postRequiredFieldsPoiIdUsesOneStatement`.
- Add elsewhere: `resolveSqlDoesNotReadLang` and `practicalInfoPageReturnsLegacyFlagWhenLangIsNull` (repository), `legacyRowWithBlankLangUsesVi` (service), `postPracticalInfoAcceptsAllNineteenRequiredFields` (controller), `poiIdIsSelectedAfterId` (projection).
- `cd services/data-serving-service && mvnw.cmd -q -B test` (JDK 26, Docker).
- `python -m pytest tests/test_srv_poi_serving_contract.py tests/test_srv_poi_api_mapping_required.py`
- `python scripts/vv.py verify 20261201-practical-info-echo-input-id`
- No test was run for this design.

### Read only if needed
- Design: repository SQL: rows 1-4 (exact SQL and Java; read before editing)
- Design: service assembly: rows 5-7
- Design: HTTP contract: rows 8-11
- Verification: rows 12-16
- Design: mapping documents: rows 17-19
- Gate closure; Rollout; Rollback and forward recovery: row 20
- Alternatives and trade-offs: reviewer questions on rows 2, 3, 6

# Architecture: 20261201-practical-info-echo-input-id

Static design only. No test, build or query was run for this document. Docker is reported down in the context pack.

## Gate closure

The ids G1-G3 are kept because `decision.md` cites them.

| Gap (round 1) | Closed by | Remaining condition |
|---|---|---|
| G1 model design missing | `model-design.md`; signal `data_model_change` set | None |
| G2 request against working tree | D-G2 option A; `request.md` constraint reworded | None |
| G3 `lang` data unproven | `evidence/results/01_apps_legacy_lang.txt` | Proven for apps DEV only. Every other database repeats P1-P3 before deploy. |

Reading of the results:

- P1: eight columns, `lang text` nullable. The SQL below is valid on DEV. Ordinal numbers were not pasted. The API reads by name, so order does not matter here.
- P2: every row is `OK` with `vi`, `en` or `ko`. No blank and no non-canonical value. D-NULL-LANG and D-LANG-FORMAT are not triggered. A null map lang stays a defensive branch that uses `vi`.
- P3: `only_normalized_match` is 0, so exact match is correct.
- P3: `ok_rows - live_poi` is 31 + 30 + 17 = 78. Those legacy ids have no live target, so their element is dropped (GET 404), as today.
- P3: `live_poi - exact_lang_row` is 44 + 21 + 6 = 71. Those rows have no multi_lang row in their own lang and take the existing `vi` fallback. The 44 `vi` rows have no `vi` row, so their four fields are null.

Disposition of `model-design.md` `## Conflicts and questions`:

| Item | Disposition |
|---|---|
| 1 gold row writer | Found in source: `NB_SETUP_LEGACY_GOLD_POI` selects `poi_id AS legacy_poi_id, lang` from old `poi_master` into `map_src` and writes it with `write_insert_only` on `legacy_poi_id`. `lang` is copied unchanged. |
| 2 serving load | DEV `lang` is loaded (P2). The load job is outside the repository. Rollout preflight covers other databases. |
| 3 `lang` values | Answered for DEV by P2 and P3. No fixed list is assumed in code. |
| 4 deployed starting state | DEV has all columns (P1), so the header `ALTER` must not run there. Others: preflight. |
| 5 `ref_poi_legacy_id` and gold map | The API follows D-LANG-SRC and reads only the serving map. Not blocking. |
| 6, 7, 8 | Wording, naming and missing proposal. No effect on this design. |

## Scope

HTTP contract, page SQL, service assembly, tests and API mapping documents of `GET /api/v1/pois/{poi_id}/practical_info` and `POST /api/v1/pois/practical_info`. The column projection (DDL, entity, contract test, `01_DATA_MODEL.md`) is already in the working tree and needs no further edit. All edited files are in `scope.files`.

`PoiController` is in scope for a mechanical reason: `required_fields` has `@Size(max = 18)`. With 19 keys, a client that sends every key would get HTTP 422.

## Non-goals

Other endpoints and their SQL; the resolve rule; validation rules other than the size cap; notebooks; gold; indexes; DDL at runtime; deriving lang from `legacy_poi_id` text; using `legacy_ingestion_source`, `source_id` or the map's `source_name` in any query.

## Invariants

- I1. One element per distinct input id whose resolved POI exists, is not deleted, and passes `source`.
- I2. `id` is the input id exactly as sent. `poi_id` is `srv_poi_info.poi_id` of that row.
- I3. Name-only elements have `id = poi_id`. A POI resolved by any input id gets no name element, also when that input was a legacy id.
- I4. `from_legacy` is true only when the `hit` rule matched. Such an element uses `map.lang`; every other element uses the request lang. Both fall back to `vi` per field, as today.
- I5. An input that is already a `srv_poi_info.poi_id`, deleted or not, is never mapped.
- I6. `total_items`, `page` and `size` count elements, including when the offset is past the end.
- I7. The order is total: sort column with nulls last, then `poi_id` ascending, then input id ascending.
- I8. At most 3 SQL statements per non-empty page; 1 when no lang or cover field is selected.
- I9. `RESOLVE_SQL`, used by the other endpoints, never references `map.lang`.
- I10. The resolve predicate text exists once.

## State ownership

The API is read-only. Gold owns `lang`; the data side owns the copy into apps. The API owns only the response identity and the per-element choice of lang.

## Grain and keys

Table grain and keys: `model-design.md` `## Entities and grain`, `## Keys` and `## Columns`.

Response grain changes from one element per selected POI to one per distinct input id, plus one per name-only POI. The map key is `legacy_poi_id`, so the `hit` join cannot multiply an input id. `distinctNonBlank` removes duplicates before binding, so `unnest` yields each id once. `srv_poi_info(poi_id)` is the primary key, so the POI join cannot multiply either. Several map rows may share one `poi_id`; that is the intended fan-out. Per `model-design.md` `## Keys`, (`poi_id`, `lang`) is not unique in the map, and nothing here relies on it.

## Ordering

`ORDER BY <column> <dir> NULLS LAST, i.poi_id ASC, input_id ASC`, or `i.poi_id ASC, input_id ASC` by default. For `sort_field=id` the first term decides and input id breaks ties ascending in both directions. Text comparison uses the database collation, as `poi_id` does today. `input_id` is a bare output alias, so one constant works for all three selections. It is not a column of any joined table.

## Alternatives and trade-offs

1. Expand elements in Java after paging POIs. Rejected: page and total would count POIs (I6), and one POI's elements could not span pages.
2. Resolve all ids in Java, then page in memory. Rejected: the name selector is unbounded, and it adds a statement.
3. **Selected**: build (input id, poi_id, legacy lang, from_legacy) rows in SQL and page those.
4. Add `m.lang` to the shared `HIT_CTE`. Rejected: `RESOLVE_SQL` embeds it, so a database without `lang` would fail gallery, reviews, experiences, amenities and compact too. **Selected**: one shared predicate text with two select lists. Failure is confined to practical info.
5. Join `srv_poi_multi_lang` per element in the page SQL. Rejected: it reads wide text for unselected fields and duplicates fallback logic. **Selected**: one IN query with the page's distinct POI ids and the union of effective langs. It may read POIs x langs rows, at most 100 POIs per page and a handful of langs.
6. Plain join to `srv_poi_info` for ids. **Selected with a guard**: keep `i.poi_id = ANY (ARRAY(...))` beside the join for `IDS`, so bounded primary-key access does not depend on the planner estimate for `unnest`.
7. Decide by `legacy_lang IS NOT NULL` without a flag. Rejected: a null map lang would silently become the request lang.

## Design: repository SQL

In `SrvPoiLegacyIdMapRepositoryImpl`, `HIT_CTE` keeps its output. `ID_SET` and `NAME_SET` are removed; `rowColumns` is new.

```java
    /** Quy tắc resolve I1. Đây là định nghĩa SQL duy nhất. */
    private static final String HIT_RULE = """
              FROM apps.srv_poi_legacy_id_map m
              WHERE m.legacy_poi_id = ANY (CAST(:ids AS text[]))
                AND m.poi_id_status = 'OK'
                AND m.poi_id IS NOT NULL
                AND NOT EXISTS (SELECT 1 FROM apps.srv_poi_info x WHERE x.poi_id = m.legacy_poi_id)
            )
            """;

    public static final String HIT_CTE =
            "hit AS (\n  SELECT m.legacy_poi_id, m.poi_id\n" + HIT_RULE;

    /** Chỉ practical info đọc lang. Endpoint khác dùng HIT_CTE nên không phụ thuộc cột này. */
    static final String HIT_LANG_CTE =
            "hit AS (\n  SELECT m.legacy_poi_id, m.poi_id, m.lang\n" + HIT_RULE;

    public static final String RESOLVE_SQL =
            "WITH " + HIT_CTE + "SELECT h.legacy_poi_id, h.poi_id FROM hit h";

    /** Một dòng cho mỗi id nhập. */
    static final String PICKED_CTE = """
            , picked AS (
              SELECT u.id AS input_id, COALESCE(h.poi_id, u.id) AS poi_id,
                     h.lang AS legacy_lang, (h.legacy_poi_id IS NOT NULL) AS from_legacy
              FROM unnest(CAST(:ids AS text[])) AS u(id)
              LEFT JOIN hit h ON h.legacy_poi_id = u.id
            )
            """;

    /** Hợp id nhập với POI chỉ khớp tên. POI đã có id nhập thì không thêm dòng tên. */
    static final String UNION_CTE = """
            , sel AS (
              SELECT p.input_id, p.poi_id, p.legacy_lang, p.from_legacy FROM picked p
              UNION ALL
              SELECT n.poi_id, n.poi_id, CAST(NULL AS text), FALSE
              FROM apps.srv_poi_info n
              WHERE lower(n.poi_name) LIKE lower(:namePattern) ESCAPE '!'
                AND NOT EXISTS (SELECT 1 FROM picked q WHERE q.poi_id = n.poi_id)
            )
            """;

    private static final String TIE = "i.poi_id ASC, input_id ASC";
    static final String DEFAULT_ORDER_BY = TIE;

    static String withClause(Selection selection) {
        return switch (selection) {
            case NAME -> "";
            case IDS -> "WITH " + HIT_LANG_CTE + PICKED_CTE;
            case IDS_OR_NAME -> "WITH " + HIT_LANG_CTE + PICKED_CTE + UNION_CTE;
        };
    }

    static String rowColumns(Selection selection) {
        return selection == Selection.NAME
                ? "i.poi_id AS input_id, CAST(NULL AS text) AS legacy_lang, FALSE AS from_legacy"
                : "s.input_id AS input_id, s.legacy_lang AS legacy_lang, s.from_legacy AS from_legacy";
    }

    static String fromClause(Selection selection) {
        String source = switch (selection) {
            case IDS -> "FROM picked s JOIN apps.srv_poi_info i ON i.poi_id = s.poi_id\n"
                    + "WHERE i.poi_id = ANY (ARRAY(SELECT k.poi_id FROM picked k))\n";
            case NAME -> "FROM apps.srv_poi_info i\n"
                    + "WHERE lower(i.poi_name) LIKE lower(:namePattern) ESCAPE '!'\n";
            case IDS_OR_NAME -> "FROM sel s JOIN apps.srv_poi_info i ON i.poi_id = s.poi_id\n"
                    + "WHERE TRUE\n";
        };
        return source + "  AND i.deleted_at IS NULL\n"
                + "  AND (:source = '' OR lower(trim(i.source_name)) = :source)\n";
    }

    static String pageSql(Selection selection, String orderBy) {
        return withClause(selection) + "SELECT {i.*}, " + rowColumns(selection)
                + ", count(*) OVER () AS total_items " + fromClause(selection)
                + "ORDER BY " + orderBy + " LIMIT :limit OFFSET :offset";
    }
```

- Static block: each entry becomes `column.sql() + " ASC NULLS LAST, " + TIE` or `" DESC NULLS LAST, " + TIE`. All SQL pieces must stay compile-time constants so initialization order cannot matter.
- `COUNT_SQL` keeps the shape `withClause + "SELECT count(*) " + fromClause`. It counts elements because it uses the same rows.
- `bind` and `distinctNonBlank` do not change.
- `findPracticalInfoPage`: after `addEntity("i", ...)`, add scalars in this order: `input_id` STRING, `legacy_lang` STRING, `from_legacy` BOOLEAN, `total_items` LONG. Tuple indexes are 0 entity, 1 input id, 2 legacy lang, 3 from_legacy, 4 total. `total` moves from `cols[1]` to `cols[4]`.
- Two rows that share one POI hold the same managed entity. The test `practicalInfoPageResolvesLegacyDedupesAndExcludesDeleted` proves rows are not collapsed by Hibernate.

In `SrvPoiLegacyIdMapRepositoryCustom` (the slice comment must also say "total số phần tử"):

```java
    /** Một phần tử: id nhập, POI đã resolve, và lang của id cũ khi fromLegacy. */
    record PracticalInfoRow(SrvPoiInfo info, String inputId, boolean fromLegacy, String legacyLang) {}

    /** Một trang phần tử theo thứ tự SQL và tổng số phần tử khớp. */
    record PracticalInfoSlice(List<PracticalInfoRow> rows, long total) {}
```

Name-only deleted or source-filtered POIs enter `sel` but are dropped by the outer join filter, so the count and page agree.

## Design: service assembly

- `assemble(List<PracticalInfoRow> rows, String requestLang, EnumSet<Field> selected)`. POI ids are `rows.stream().map(r -> r.info().getPoiId()).distinct().toList()`, used for both the lang and the cover query.
- Keep `loadLangs(List<String>, String)` for other endpoints, with its present set-building, and delegate to a new `loadLangs(List<String> ids, Set<String> langs)`. Existing Mockito stubs match `List.of(..)` and `Set.of(..)` by equality, so ids stay a `List` and langs a `Set`.
- When a lang field is selected, `assemble` passes the set of effective langs of all rows plus `vi`.
- `buildPracticalInfo(row, langRows, effectiveLang, cover, fields)`: `id = row.inputId()`, `poi_id = row.info().getPoiId()`. Everything else is unchanged.
- GET keeps limit 1, offset 0: one input id gives at most one element. Its 404 rule and message do not change.

```java
    /** lang của id cũ lấy từ map. Map trống lang thì vi. */
    private static String effectiveLang(PracticalInfoRow row, String requestLang) {
        return row.fromLegacy() ? blankToDefault(row.legacyLang()) : requestLang;
    }
```

The map lang is compared exactly (D-LANG-FORMAT): no trim, lowercase or subtag stripping.

## Design: HTTP contract

- `PoiPracticalInfoResponse`: second component `@JsonProperty("poi_id") String poiId`.
- `PracticalInfoQuery.Field`: `POI_ID("poi_id")` directly after `ID`; `FIELD_REGEX` starts `^(id|poi_id|name|`. `fieldRegexMatchesEnumKeys` enforces equal order. `SORT_REGEX` does not change: no `poi_id` sort key was requested.
- `PracticalInfoProjection`: `case POI_ID -> dto.poiId()`.
- `PoiController.searchPracticalInfo`: `@Size(max = 19)`.
- A legacy input ignores query `lang` and `Accept-Language` for the four multi_lang fields. `name` stays `srv_poi_info.poi_name`.
- Breaking change: a client that stored `data.id` as the new POI id must read `data.poi_id`. Passing an echoed legacy id to the other endpoints still works because they resolve it.
- A client that sends `poi_id` in `required_fields` to the old build gets 422, so clients switch after the deploy.

## Design: mapping documents

`tests/test_srv_poi_api_mapping_required.py` requires the `required_fields` list to equal the `data.*` rows of `practical_info.md` in order, and every cited `apps.` column to exist in the DDL. Cells must not contain `|`.

- `practical_info.md`: the `data.id` source becomes `path poi_id`; add `data.poi_id` from `apps.srv_poi_info.poi_id` directly after it. State the lang rule for legacy input in the overview and the `lang` parameter, citing `apps.srv_poi_legacy_id_map.lang`. Rewrite the `poi_id` parameter text. Add `poi_id` to the sample response.
- `practical_info_list.md`: add `poi_id` second in `required_fields` and in the value table; `id` becomes the input id. Rewrite the overview, `ids`, `poi_name`, `data`, `sort_field`, `sort_order`, `lang` and `description` text to I1-I7. The `poi_name` text "mỗi `poi_id` một lần" is no longer true. Add `poi_id` only to the sample without `required_fields`; projected samples stay unchanged.
- Do not present the edited samples as fresh DEV captures. Note that this task added `poi_id` with the value of the recorded id.
- Service `AGENTS.md` Resolution bullet: one rule text `HIT_RULE`; `RESOLVE_SQL` uses `HIT_CTE`; the practical-info page uses `HIT_LANG_CTE`.

## Transaction and commit boundaries

Read-only transaction per request, as today. The page, lang and cover statements run at the database's default isolation, so a concurrent load can give them different snapshots. That window already exists and is not widened. The API commits nothing.

## Idempotency

Requests are pure reads. Duplicate ids count once. Equal data gives equal pages because the order is total.

## Concurrency

Not applicable: no writes, locks or shared mutable state. Concurrent data loads are covered under transaction boundaries.

## Retry and recovery

Clients can retry any request. There is no server-side retry. A missing `lang` column is not retryable; recover as described under rollback.

## Partial failure

- Missing `lang` column: practical info with `ids` (including every GET) returns 500. Name-only POST and all other endpoints still work (I9).
- Column present but unloaded: every legacy input silently returns `vi`. This is the most dangerous bad rollout, hence the per-database preflight and the WARN below.
- Map lang with no multi_lang row: `vi` per field, then null.
- Unresolved, deleted or source-filtered input: the element is dropped; GET returns 404.
- Invalid stored JSON: existing per-field rule. The warning may repeat for elements that share a POI.

## Observability

When lang fields are selected and the page has legacy rows with blank `legacyLang`, log one WARN: `practical_info_legacy_lang_missing count={}`. DEV data gives zero such rows (P2), so any occurrence means an unloaded or drifted copy. Never log input ids, names or text in this message.

## Security

Authentication, body limit, 500-id cap and 128-character cap do not change. The echoed `id` is a bound parameter returned through JSON serialization; it is never concatenated into SQL. ORDER BY comes only from constants. No new personal-data field is exposed. The only controller edit is the size cap, so no `common/web`, config, yml, pom or Docker file changes and `app-security-reviewer` is not routed.

## Rollout

1. Code reviewed and the maven lane PASS with Docker running.
2. Per target database other than the DEV already probed, the user runs P1-P3. If columns are missing, the data side runs the `ALTER` in the DDL header and loads by column name. Do not run it where P1 already shows the columns: it has no `IF NOT EXISTS` and fails. Agents run no DDL on DEV or production.
3. Stop if any `OK` row has blank `lang` or P3 shows `only_normalized_match` above 0; that reopens D-NULL-LANG or D-LANG-FORMAT.
4. Tell API clients about `id` and `poi_id`.
5. Deploy the service and run the smoke checks in `runtime-runbook.md` (user-run docker compose).

Schema and data come before code. The old service ignores the extra columns, so this order is safe.

## Rollback and forward recovery

- Code: redeploy the previous image. No schema rollback is needed, and `data.id` returns to the new POI id. Clients that already read `poi_id` must tolerate its absence and drop it from `required_fields`.
- Schema: keep the additive nullable columns. Do not drop them.
- Forward recovery for unloaded or wrong `lang`: reload the map copy from gold. No service redeploy is needed. The gold writer is insert-only, so a wrong gold value needs a separate data task.

## Implementation plan

1. Repository types and SQL, with the service, DTO, projection, query enum and controller cap in the same change. The slice and record constructor changes break all call sites, so there is no compiling intermediate state.
2. Repository, service, controller, projection and integration tests.
3. Mapping documents and service `AGENTS.md`.
4. Verification, targeted review, runbook.

## Verification

Existing tests that must change because they assert the old contract or types:

- `LegacyAndPracticalInfoIntegrationTest`: `insertMap` gains a four-argument overload with lang; the three-argument form passes `vi`, matching the DEV data shape. `everyPoiEndpointReturnsSameDataForLegacyAndNewId` compares both practical-info responses with `id` removed and asserts `id = OLD_ID`, `poi_id = NEW_ID` for GET and POST; assertions for other endpoints stay equal. `postDedupesLegacyAndNewIdsOfSamePoi` becomes `postReturnsOneElementPerInputIdOfSamePoi` (2 elements, total 2). `newIdWinsWhenLegacyRowEqualsExistingPoiId` also asserts `poi_id = shared`.
- `PoiRepositoryIntegrationTest`: every extractor on `rows()`, including `idsOf`, reads `row.info()`. `practicalInfoPageResolvesLegacyDedupesAndExcludesDeleted` expects (poi, input) pairs (A, A), (A, legacy-a), (C, C) and total 3. The ORDER BY pattern becomes `ORDER BY (i\.[a-z_]+ (ASC|DESC) NULLS LAST, )?i\.poi_id ASC, input_id ASC LIMIT :limit OFFSET :offset$`. `idPredicatesUsePrimaryKeyIndexesWhenSeqScanDisabled` also asserts, on the count plan, that the node `on srv_poi_info i` is followed by `Index Cond` or `Recheck Cond`.
- `PoiServiceTest`: four non-empty slices and the projection slice wrap `PracticalInfoRow(poi, poiId, false, null)` (present call sites at lines 108, 449, 473, 579 and 599).
- `PoiControllerIntegrationTest` (two call sites) and `PracticalInfoProjectionTest.sample`: add the new constructor argument second.

New tests:

| Class | Test | Proves |
|---|---|---|
| LegacyAndPracticalInfoIntegrationTest | `postTwoLegacyIdsOfSamePoiUseTheirOwnLang` | I1, I2, I4 on all four fields, for `lang=vi` and `lang=en` requests |
| same | `postLegacyAndNewIdUseMapLangAndRequestLang` | I4 |
| same | `postLegacyWithoutLangRowFallsBackToVi` | per-field fallback |
| same | `postNameOnlyReturnsIdEqualToPoiId` | I3 |
| same | `postIdsAndNameDoNotRepeatPoiResolvedFromLegacy` | I3 with legacy input, plus a name-only row using request lang |
| same | `postPagesOverElementsOfOnePoi` | I6, I7: size 1, pages 0, 1 and past the end |
| same | `postSortIdDescBreaksTiesByInputIdAscending` | I7 |
| same | `postDuplicateInputIdCountsOnce` | I1 |
| same | `postDropsDeletedAndSourceFilteredLegacyTargets` | I1 |
| same | `getLegacyIdEchoesPathIdAndUsesMapLang` | GET contract |
| same | `postRequiredFieldsPoiIdUsesOneStatement` | I8 |
| PoiRepositoryIntegrationTest | `resolveSqlDoesNotReadLang` | I9: no `\blang\b` in `RESOLVE_SQL` |
| same | `practicalInfoPageReturnsLegacyFlagWhenLangIsNull` | flag independent of null lang |
| PoiServiceTest | `legacyRowWithBlankLangUsesVi` | defensive branch of D-NULL-LANG; request lang `en` must not be used |
| PoiControllerIntegrationTest | `postPracticalInfoAcceptsAllNineteenRequiredFields` | size cap |
| PracticalInfoProjectionTest | `poiIdIsSelectedAfterId` | projection |

Commands: `cd services/data-serving-service && mvnw.cmd -q -B test` (JDK 26, Docker running), `python -m pytest tests/test_srv_poi_serving_contract.py tests/test_srv_poi_api_mapping_required.py`, then `python scripts/vv.py verify 20261201-practical-info-echo-input-id`. A test skipped because Docker is down is not a PASS.
