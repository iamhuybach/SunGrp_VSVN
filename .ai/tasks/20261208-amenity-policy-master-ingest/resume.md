# Resume — 20261208-amenity-policy-master-ingest

Main: Claude Code, `claude-opus-5-5`, effort `medium`, theo exception EX-MAIN (người dùng duyệt 2026-12-09, Grok 4.7 hết quota; D-103).

## Status

`waiting_runtime` (owner user), mọi gate pass: evidence, architecture, local_verification, specialist_review, risk_gate, runtime. Review round 2 (cap đạt). Open findings: none. T1 (cutover bước 1–4) xong (D-106).

## Done this session

- GATE-001..005 fixed; STATE-001 accepted-risk; SPARK-001 fixed; P2-ROUND1 backlog.
- Patch trigger `updated_at` chạy trên portal DEV (OBS-R02).
- Runtime trên Fabric DEV: S6 nạp master (OBS-S6), V6 (OBS-V6), S7 DRY_RUN 2436 (OBS-S7), S8 cạnh và cổng ENR (OBS-S8, D-104, D-105), S9 đối chiếu được duyệt (OBS-S9). Lịch ENR đã bật lại.
- `gates.runtime` = pass (người dùng duyệt). Closeout, commit theo yêu cầu; không push.

## Next action

- Người dùng merge, rồi chạy `python scripts/vv.py transition 20261208-amenity-policy-master-ingest ready_to_merge`.
- T2 `amenity-consumer-cutover` có thể bắt đầu: hai consumer đọc `slv_ref_dictionary_amenities`, bật hai cạnh đang inactive, DRY_RUN consumer thật, đo place type partner.

## Backlog

- STATE-001: `ALTER ROLE <portal_be_role> SET transaction_timeout = '5min'` khi chốt role Portal BE, rồi probe lại.
- P2-ROUND1: hai P2 review round 1 không có nội dung.
- D-87: map trên portal cho cờ google và google type chưa map; ưu tiên 13 type ở S9 h5' (`gym` 56 POI).
- D-32: 9 nhãn partner tự do không có trong enum.
- Task riêng: cổng ENR đọc `ctrl_log_run` trễ qua SQL endpoint; tên pipeline cố định cho GLD_30M và quy ước.

## Read next

- `decision.md` → D-106, OBS-S8, OBS-S9.
- `evidence/results/r04_step4_compare.md` → Tổng hợp tác động.

## Waiting on

- Người dùng: merge và transition `ready_to_merge`.
