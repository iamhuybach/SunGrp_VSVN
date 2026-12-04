# Author input — model

User comments, verbatim:

"Thiết kế phần model trước đi, tôi sẽ gửi data sau khi xong hết phần model."

"Giữ phương án copy data vì Master Data amenity không cần chạy realtime hay nrt. Chạy hàng ngày copy data là đủ."

"Không cần phân tích phần data cũ. Tôi sẽ cung cấp lại để có phần data đúng."

Closed ledger rows: `D-COPY`, `D-OLD-DATA`. `D-PROPOSAL` is not fully accepted. Its CDC path is superseded by `D-COPY`. Keep the unrejected structural choice: one consolidated portal master, and keep `ref_dictionary_amenities` and `ref_dictionary_place_type` with their current keys. Portal owns the partner vocabulary. The data platform owns `google` rows, `category_group`, the estimate columns, and `service_flags`.

Design the model now. Do not wait for values, and do not read the 11 JSON files, `evidence/probes/`, or `evidence/results/`. A missing value domain goes under `## Conflicts and questions`. It does not remove an entity, grain, key, or column.

Integration is a daily full Copy Data Activity from Web Portal PostgreSQL into bronze, then a silver transform. Do not model CDC, Debezium, `partner_raw_data`, or `json_path`. Do not invent a copy connection, schedule expression, or column type the cited files do not show. Where the type is unknown, write `unknown` and one question.

`amenity_raw` is not a portal column. Keep that name on `ref_dictionary_amenities`, `slv_poi_amenity`, `gld_srv_poi_amenity`, and `apps.srv_poi_amenity`. Portal ids are stable and assigned by the portal. The stored payload string is the business key.

Read:

- .ai/tasks/20261202-portal-master-amenity-place-type/proposal.md ## Giải pháp đề xuất, ## Dòng thay đổi, ## ctrl_cfg_schema_registry
- .ai/tasks/20261202-portal-master-amenity-place-type/problem-analysis.md ## Hiện trạng A and B, for current dictionary columns and keys only
- docs/context/02_NAMING_CONVENTION.md §2 and §2.1
- docs/context/01_DATA_MODEL.md §6.1
- AGENTS.md §7

Out of scope: portal UI, policy tables, source edits, architecture, other `.ai/tasks/`, `notebooks_lgc/`, `docs/context/3p-google/*.txt`. Files over 20 KB: `python scripts/vv.py toc` then `show`. This model is not accepted by the user.
