# Author input

## User decision, verbatim

Team Data (người dùng) sở hữu thiết kế, DDL và dữ liệu khởi tạo của ba bảng portal PostgreSQL amenity, amenity_map_source, policy. Team Portal quản lý và xử lý dữ liệu sau khi seed (FE/BE sửa dòng); đổi schema phải qua team Data. Quyết định này thay câu "Portal DDL belongs to the Portal team" trong architecture.md, cột chủ sở hữu ở amenity_design.md §1 và phần D-83 nói team Portal quyết cách tính hash.

## Parameters, verbatim; do not collapse

- Schema portal: `<public | tên khác>` (D-99)
- Hash: `<generated (GENERATED ALWAYS AS … STORED) | explicit (seed ghi; Portal BE tự tính khi sửa)>` (D-100)
- updated_at: `<trigger BEFORE UPDATE gán now() | Portal BE gán>` (D-101)

## What this decision replaces

- Owner of portal `amenity`, `amenity_map_source`, and `policy` design, DDL, and seed data: Team Data. After seed, Portal FE/BE edits rows. A schema change goes through Team Data.
- `amenity_design.md` §1 owner column, now "Portal", for those three tables.
- `policy_design.md` §1: no owner column today; state the same owner split.
- Only the D-83 sentence that the Portal team decides generated versus backend hash. Keep the D-03 / D-72 formula and the D-75 `text` type. Do not edit the design-lock ledger.

## Add to the model

Keep the existing Fabric entities, keys, columns, lineage, OBS-COPY-1, and AD-1..AD-5. Add portal entities `amenity`, `amenity_map_source`, `policy`: PK (`amenity_id`, `lang`), (`enum_map_id`), (`policy_id`, `lang`); UNIQUE `amenity_hash`, `policy_hash`, and the D-66 key; UUID default on IDs; `is_active` default true; `created_at` / `updated_at` `timestamptz` UTC; NOT NULL as in §3 and §4; index for Copy queries on `updated_at`. Read-only Fabric role: SELECT only on these three tables; no password and no invented role name. Provisional DDL path `sql/postgres/portal_master_ddl.pg.sql` (Architect confirms the path; not `sql/postgres/gld_srv_serve.pg.sql`). Where D-99, D-100, or D-101 is still two options, put each in `## Conflicts and questions` and do not pick.

## Read

- `docs/context/master-data-amentity/amenity_design.md` §1, §3, §4, §13
- `docs/context/master-data-amentity/policy_design.md` §1, §3
- `.ai/tasks/20261208-amenity-policy-master-ingest/model-design.md` `## Keys`, `## Columns`
- `.ai/tasks/20261208-amenity-policy-master-ingest/decision.md` `## Quyết định hiện hành`
- `.ai/tasks/20261208-amenity-policy-master-ingest/architecture.md` §5.6, §6

## Constraints

- No `proposal.md`. Do not change design-lock rows D-01..D-97.
- Do not write DDL or seed SQL. Counts stay 1,008 / 812 / 504.
- Fabric column types stay OBS-COPY-1. Copy columns stay nullable.
