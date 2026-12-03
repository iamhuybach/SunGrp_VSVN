# Request

## User outcome

Both legacy-init notebooks keep every source row that today's other conflict branches drop or that stops the notebook, while the existing `vi_key` rule still keeps exactly one old `lang = vi` row when several old `poi_id` values compute to the same new `poi_id`.

## Yêu cầu nghiệp vụ

Sửa cả hai notebook init data model cũ: NB_SETUP_GLD_INIT_LEGACY_POI (luồng task 20261202-gld-init-legacy-poi-sandbox) và NB_SETUP_LEGACY_GOLD_POI (notebook gốc). Chỉ giữ xử lý conflict khi hai hoặc nhiều poi_id cũ, lang = vi, sau công thức poi_id mới ra cùng một giá trị. Quy tắc chọn một dòng trong ca đó giữ nguyên như code hiện tại của từng notebook. Các xử lý conflict khác bỏ hết. Phải lấy đủ data từ các bảng model cũ.

Cách làm đã chốt:

- Cùng một thay đổi cho hai notebook. Đích của NB_SETUP_GLD_INIT_LEGACY_POI vẫn là sáu bảng gld_init_*. Đích của NB_SETUP_LEGACY_GOLD_POI vẫn là các bảng gld_srv_* và gld_poi_legacy_id_map mà notebook đó đang ghi.
- Giữ nguyên khối vi_key: cell gilmain của notebook sandbox, cell lgpmain của notebook gốc. Nhiều poi_id cũ lang = vi ra cùng một poi_id mới thì chọn một dòng, created_at mới hơn đứng trước, created_at null xếp sau, cùng created_at thì legacy_poi_id lớn hơn theo thứ tự chữ. Các poi_id cũ còn lại trong nhóm đó không ghi. Không đổi thứ tự, không đổi cột sắp, không biến ca này thành dừng notebook.
- Bỏ mọi xử lý conflict khác ở cả hai notebook. Khóa không bị loại và notebook không dừng vì payload lệch giữa các lang, vì nhiều giá trị vi, vì destination_ids lệch hoặc sai shape, hay vì single_payload thấy nhiều hơn một payload. Dòng nguồn những ca đó vẫn đi vào bảng đích của đúng notebook.
- Một khoá đích không chứa được nhiều payload khác nhau thì đó là đổi grain hoặc khoá. Bật signal data_model_change, viết handoffs/author-input.md và chạy python scripts/vv.py run-author <task-id> --kind model trước architecture. Không bịa cột.
- Nguồn gold cũ và ref_dictionary_amenities trên silver hiện tại giữ như từng notebook đang đọc.
- docs/context/mapping_legacy_gold_to_gld_srv.md mô tả notebook gốc. Cập nhật đúng các dòng conflict bị bỏ, trước review. Không đổi quy tắc chọn một dòng của ca trùng poi_id mới.

## Scope

### In scope

- `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` cells `gilpure` and `gilmain`
- `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` cells `lgppure` and `lgpmain`
- `docs/context/mapping_legacy_gold_to_gld_srv.md`
- `tests/test_gld_init_legacy_poi_sandbox_contract.py`
- `tests/test_legacy_gold_poi_init_contract.py`
- Grain or key changes required so a destination key can hold the payloads those branches currently drop. DDL files enter scope only when `model-design.md` names them.

### Out of scope

- Artifacts under `.ai/tasks/20261202-gld-init-legacy-poi-sandbox/`
- Changing the `vi_key` order, sort columns, or turning that collision into a notebook stop
- Changing which legacy gold tables or `ref_dictionary_amenities` each notebook reads
- Changing the six `gld_init_*` targets or the `gld_srv_*` / `gld_poi_legacy_id_map` targets
- Inventing columns

## Acceptance criteria

- Ở cả hai notebook, ca nhiều poi_id cũ trùng một poi_id mới vẫn chọn đúng một dòng theo quy tắc hiện tại.
- Không còn nhánh loại khóa hoặc dừng notebook vì conflict payload, conflict lang, destination_ids, hay single_payload.
- Dòng nguồn trước đây bị các nhánh đó bỏ nay có mặt ở bảng đích của đúng notebook.
- tests/test_gld_init_legacy_poi_sandbox_contract.py và tests/test_legacy_gold_poi_init_contract.py khớp hành vi mới.
- Có runtime-runbook.md cho cả hai notebook. Agent không chạy notebook trên Fabric DEV.

## Constraints

- Không bịa cột. Lệch quy tắc vi_key đã chốt thì ghi decision.md trước khi sửa. Task 20261202-gld-init-legacy-poi-sandbox chỉ để biết notebook sandbox; không sửa artifact của task đó.
- Domain: DDL/registry.

## Classification rationale

- Complexity: high. Removing the non-`vi_key` conflict branches leaves more than one payload on destination keys that are a single row today, and both notebooks MERGE those keys idempotently.
- Risk: high. `NB_SETUP_LEGACY_GOLD_POI` writes `gld_srv_*`, which is the gold source for PostgreSQL serving. A grain or key change, or a silent dropped payload, reaches that contract. The sandbox notebook writes only `gld_init_*`.
- Architecture: required. Grain or key ownership, what is committed per table, and the failure behavior of the two init notebooks change. `data_model_change` is set because the keys below cannot store the extra payloads.
- Evidence: not required at triage. The key limit is in the notebook MERGE keys, not in an unknown data distribution. A later `EVIDENCE_REQUIRED` result still routes to a probe.
- Runtime proof: required. The operator runs both notebooks on Fabric DEV from `runtime-runbook.md`. Main does not.
- Reviewer routing: `sql-data-reviewer` (MERGE keys, grain, SQL), `spark-runtime-reviewer` (both notebooks), `state-correctness-reviewer` (multi-table commit and the removed early stop). Risk gate is required because risk is high.

## Keys that cannot hold the extra payloads

Cited from `gilmain` (the same branches exist in `lgpmain`). `write_insert_only` raises when the frame has duplicate primary-key rows.

| Write | Primary key | Branch that drops or stops |
|---|---|---|
| info | `poi_id` | `keep` requires one `_cmp` payload and at most one `_vi` payload; `single_payload` on detail, master, enriched info, rating, and `destination_id` |
| multi_lang | `poi_id`, `lang` | `single_payload` on display fields; name, story, local tips, and review summary become NULL when more than one value exists |
| review | `review_id` | `single_payload` |
| amenity | `poi_id`, `business_sector`, `amenity_group`, `amenity_raw` | `single_payload` groups without `amenity_group`. Distinct `amenity_group` values already fit this key. The same full key with different other payload columns does not. |
| info `destination_id` | one string column | shape outside the accepted classes, or more than one normalized value, stops the notebook on `RUN` |

`vi_key` in `gilmain` / `lgpmain` remains the only collapse: `Window.partitionBy("_new").orderBy(created_at desc_nulls_last, poi_id desc)`, keep `row_number = 1`. Losing old `poi_id` values in that group are not written.
