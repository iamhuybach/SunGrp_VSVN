# Codex review handoff: 20261204-amenity-place-type-design-lock, round 2

You are the VSVN Review Coordinator. Use the project agents in `.codex/agents/`.

Confirm the active model is `gpt-5.6-sol` with `medium` reasoning. Stop and report a model mismatch instead of silently substituting.

Read `architecture.md` when it exists, the open items in `decision.md`, and the implementation diff. Do not read the rest of the repository, past reviews, or evidence files unless one finding depends on a named path.

For round 1, invoke every reviewer named in `review_plan.required_reviewers` independently. Spawn each project custom agent without a full-history fork and without another specialist's findings. For round 2, use the generated round-1 carry-over at the end of this prompt: pass each specialist only the round-1 P0/P1 findings it owns, their dispositions, and the diff of the files listed as changed since round 1 (`git diff -- <path>`, or the file itself when untracked). Invoke `risk-gate` after the specialist results when task state requires it. Risk-gate reads those findings and the diff, not the whole repository.

Specialists are read-only. Do not edit repository files.

Return one short consolidated Markdown report:

1. Model and reviewer manifest.
2. Gate verdict: `PASS`, `FIX_REQUIRED`, `EVIDENCE_REQUIRED`, or `USER_DECISION`.
3. Deduplicated P0/P1 findings: ID, severity, `file:line`, one-sentence failure, one-sentence fix.
4. P2/P3 as a count.
5. One probe line when evidence is missing.

Do not promote style issues to P0/P1. Do not write a repository tour.

## Round 1 carry-over

`vv.py` generated this block. Use it instead of opening past review files. Re-check each round-1 P0/P1 against its disposition, then review only the changed files below for regressions caused by the fixes.

### Round 1 P0/P1 findings

- The coordinator checked every line quoted for SQL-001 and SQL-002 against the current working-tree text; all quotes match.
| ID | Sev | file:line | Failure | Fix |
|---|---|---|---|---|
| SQL-001 | P1 | `docs/context/master-data-amentity/amenity_design.md:308` (also `:287`, `:336`, `:344`) | The D-92 fallback reads the sector label by (`business_sector_code`, `lang = 'en'`) "in the two dictionaries", but that pair is not a key of either dictionary (grain is one active map row × `lang`, `:25`, `:231`–`:232`), the label is repeated on every value row (`:115`), and the portal changes one row per update (`:113`), so a sector-label edit leaves two labels for one sector for a while; a literal join then fans out and trips the duplicate-key `QualityGateError` of `slv_poi_entity_non_enrich` (`:311`), or an arbitrary pick changes between reruns. | In §8 and §9, state one deterministic single-valued rule: reduce to one row per (`business_sector_code`, `lang`) with a fixed precedence between the two dictionaries and a fixed tie-break (for example `min(business_sector)`), and add a dictionary-node metric for sectors with more than one distinct label per `lang`. |
- SQL-001: the label inconsistency is a scenario derived from D-46 and from `:605` (the `en` label "Accomodation" is left for the portal to fix), not observed data. A dedupe rule is needed even when labels agree, because the lookup returns one row per map row.
- The coordinator checked every line quoted for SQL-001 and SQL-002 against the current working-tree text; all quotes match.
| SQL-002 | P1 | `docs/context/master-data-amentity/amenity_design.md:403` (with `:192`, `:194`) | V2 says a failure to keep UTC "only affects growth", but `lower` is `MAX(updated_at)` of L1 minus 10 minutes and is the portal filter `updated_at >= lower`; if L1 holds a shifted time, or `lower` is passed as a zone-less literal, `lower` can sit hours after the true maximum, the Copy reads 0 rows on every run, and later portal edits never reach bronze or L1 until someone runs `p_full_reload = true`. | In §6 steps 1 and 3, require `lower` to be passed as a `timestamptz` literal with an explicit UTC offset; reword V2: losing microseconds affects only the guard and growth, a UTC shift breaks the watermark filter and must pass before the first incremental run, with pass criterion `MAX(updated_at)` from the endpoint equal to the portal `max(updated_at)` in UTC. |
- SQL-002: `architecture.md` §17 V2 has the same "only growth is affected" wording, so the design file follows the architecture here. Whether Copy or the SQL endpoint shifts the zone is unknown and stays deferred to V2 in the implementation task; the finding is the wrong stated consequence and the unspecified literal format. If Main fixes the design file, the difference from `architecture.md` §17 belongs under `decision.md` → `Sai lệch so với kiến trúc`.

### Dispositions in decision.md

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|
| SQL-001 | P1 | `fixed` | Người dùng chọn gộp hai bảng từ điển (D-96) và quy tắc nhãn ngành `min(business_sector)` theo (`business_sector_code`, `lang`) trên bảng gộp, có metric nhãn khác nhau (D-97), 2026-12-08. Đã áp dụng: `run-author --kind model` (EX-AUTHOR, 255 s), Architect round 2 PASS (EX-ARCH, 187 s), Main sửa `amenity_design.md` §1, §6, §7 (một bảng từ điển, `is_category`), §8 (điều kiện `is_category`, quy tắc `min(business_sector)`), §9, §10 (`sector_label_conflicts`), §11, §13 theo Main brief B1–B20. | |
| SQL-002 | P1 | `fixed` | Người dùng chọn `fixed` (2026-12-08). `amenity_design.md` §6 bước 1, 3: `lower` truyền vào query portal là literal `timestamptz` đủ microsecond, có offset UTC tường minh. §11 V2: tách hệ quả mất microsecond (guard, dung lượng) và lệch UTC (watermark đọc 0 dòng mãi); V2 phải pass trước lần incremental đầu, tiêu chí `MAX(updated_at)` endpoint = `max(updated_at)` portal theo UTC. `architecture.md` round 2 §6.1, §17 V2 nay cùng nội dung. | |

### Files changed since round 1

- docs/context/master-data-amentity/amenity_design.md | modified
