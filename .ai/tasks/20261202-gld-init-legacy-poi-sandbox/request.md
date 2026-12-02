# Request

## User outcome

Create two hand-run notebooks so partner and third-party (Google) flows can be tested apart from the operating gold tables. The INIT notebook creates six new `gld_init_*` tables in `lh_vv_gold.dbo`. The map notebook writes only those tables. Silver tables the map only reads stay the current silver tables.

Verbatim user request:

```
Tôi cần tạo nhanh notebook INIT và Setup map Legacy POI phục vụ việc test tách riêng 2 luồng partner và 3rd-party (google). Hãy tạo những bảng mới tên gld_init_... Bảng silver mà map đọc thì không tạo; lấy từ silver hiện tại.

Cách làm đã chốt:
- Hai notebook chạy tay, cùng kiểu NB_SETUP_INITIAL_DDL và NB_SETUP_LEGACY_GOLD_POI.
- Notebook INIT tạo bảng mới và seed tối thiểu để bảng dùng được. Mặc định chỉ in (p_apply = false).
- Notebook Setup map Legacy POI giữ logic map của NB_SETUP_LEGACY_GOLD_POI. Nguồn gold cũ vẫn là sgr_visitvn_prd_batch.lh_vv_gold.dbo. Đích ghi là bảng gld_init_*, không ghi gld_srv_poi_* hay gld_poi_legacy_id_map.
- Sáu bảng ghi, schema, grain và khóa giữ nguyên bảng gốc, chỉ đổi tiền tố gld_ thành gld_init_:
  gld_init_poi_legacy_id_map, gld_init_srv_poi_info, gld_init_srv_poi_multi_lang, gld_init_srv_poi_review, gld_init_srv_poi_amenity, gld_init_srv_poi_media_gallery.
- Không tạo slv_init_* cho bảng silver mà map chỉ đọc. ref_dictionary_amenities đọc nguyên lh_vv_silver hiện tại.
- Chỉ đặt tên slv_init_* khi architecture chứng minh có bảng silver mới được ghi. Không nhân bản silver nguồn.
- Không thêm cột nghiệp vụ. Không trỏ pipeline định kỳ sang bảng init. Không sửa dữ liệu bảng slv_* và gld_* đang vận hành.
- Đổi bảng nên bật signal data_model_change. Viết handoffs/author-input.md và chạy python scripts/vv.py run-author <task-id> --kind model trước architecture.
```

## Scope

### In scope

- One new hand-run INIT notebook, same style as `NB_SETUP_INITIAL_DDL`: create the six `gld_init_*` tables and the minimum seed those tables need. Default is print only (`p_apply = false`).
- One new hand-run map notebook, same style as `NB_SETUP_LEGACY_GOLD_POI`: keep that notebook's map logic. Old-gold source stays `sgr_visitvn_prd_batch.lh_vv_gold.dbo`. Writes go to the six `gld_init_*` tables.
- Schema, grain, and keys of each new table match the original table. Only the `gld_` prefix becomes `gld_init_`.
- `ref_dictionary_amenities` is read from the current `lh_vv_silver`.
- `runtime-runbook.md` for the Fabric DEV run the user performs.

### Out of scope

- New `slv_init_*` tables that only copy a silver source the map reads.
- New business columns.
- Renaming or retargeting `gld_srv_poi_*`, `gld_poi_legacy_id_map`, or pipeline JSON.
- Writing operating `slv_*` or `gld_*` data.
- Pointing a scheduled pipeline at the init tables.
- Agent execution of the notebooks on Fabric DEV.

## Acceptance criteria

- Hai notebook mới nằm trong notebooks/. INIT tạo đúng sáu bảng gld_init_* ở lh_vv_gold.dbo.
- Map ghi sáu bảng đó và đọc ref_dictionary_amenities ở silver hiện tại.
- Không có bảng slv_init_* chỉ để copy nguồn đọc.
- Pipeline JSON và bảng đích cũ không đổi tên, không đổi đích ghi.
- Có runtime-runbook.md. Agent không chạy notebook trên Fabric DEV.

## Constraints

- Domain: DDL/registry.
- Do not invent columns. Copy them from the repository DDL named in the context list.
- `docs/context/02_NAMING_CONVENTION.md` §2.1 says a new DDL request updates both `NB_SETUP_INITIAL_DDL` and `NB_CREATE_DDL`. The locked approach uses a new INIT notebook. If the implementation deviates from §2.1, record the choice in `decision.md` before editing code.
- Signal `data_model_change` is set. `handoffs/author-input.md` and `python scripts/vv.py run-author <task-id> --kind model` run before architecture.
- Context: `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (toc, then the destination-constant cell and the write cell); `docs/context/mapping_legacy_gold_to_gld_srv.md`; `docs/context/02_NAMING_CONVENTION.md` §2 and §2.1; `notebooks/NB_SETUP_INITIAL_DDL.ipynb` and `notebooks/NB_CREATE_DDL.ipynb` (grep each original table name, DDL only).

## Classification rationale

- Complexity: medium. New gold tables keep the original grain and keys, and both notebooks must be safe to run again. §2.1 DDL placement is a design tradeoff.
- Risk: medium. With apply/run enabled, the notebooks write new tables in the shared gold lakehouse. They do not modify operating `slv_*` or `gld_*` rows, and rollback is dropping the new tables.
- Architecture: required. The six tables have grain, keys, and a write owner. The §2.1 placement is a material tradeoff. Signal `data_model_change` requires `model-design.md` before the Architect.
- Evidence: not required at triage. Column lists and match keys are in the named notebooks. Open a probe only if the Architect returns `EVIDENCE_REQUIRED`.
- Runtime proof: required. The user runs the two notebooks on Fabric DEV from `runtime-runbook.md`. The agent does not.
- Reviewer routing: `sql-data-reviewer` (DDL and MERGE match keys) and `spark-runtime-reviewer` (Fabric notebook contract, Delta writes, `p_apply`). No pipeline reviewer: pipeline JSON stays unchanged. Risk gate is not required at medium risk.
