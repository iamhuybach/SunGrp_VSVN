# Hướng dẫn kiểm chứng runtime

Trạng thái: `CHỜ CHẠY`

Nguồn thiết kế: `architecture.md` §8 (thứ tự), §9 (commit, idempotency, lỗi giữa chừng), §12 (rollout), §13 (rollback), §16 (R1-R11), Appendix D/E. Quyết định: D-04, D-07 (AD-9 option A), D-08 (S2).

## Phạm vi và môi trường

- Môi trường: Fabric DEV trước; lặp lại nguyên runbook cho từng môi trường sau (§12).
- Phase A (Fabric): `amcutpy` → `NB_SETUP_GLD_INIT_DDL` → ENR_15M → GLD_30M/GLD_1H → legacy. Không đụng `apps` (I-8).
- Phase B (`apps`, PostgreSQL): chỉ trong cửa sổ phát hành T3 (D-04), sau S5.
- Bước 8: gỡ hai từ điển cũ bằng `amdictdroppy`, chỉ sau S6.

Bảng bị đổi:

| Bảng | Thay đổi | Sao lưu |
|---|---|---|
| `lh_vv_silver.dbo.slv_poi_entity_non_enrich` | DROP + CREATE (bỏ 7 cột, thêm `business_category_code`) | `…_bak_20261210` (amcutpy) |
| `lh_vv_silver.dbo.slv_poi_amenity` | DROP + CREATE (khoá mới) | `…_bak_20261210` (amcutpy) |
| `lh_vv_gold.enr.gld_enr_poi_info` | DROP + CREATE (bỏ 7 cột + `service_flag`, thêm `business_category_code`) | `…_bak_20261210` (amcutpy) |
| `lh_vv_gold.dbo.gld_srv_poi_amenity` | DROP + CREATE (khoá mới, giữ `load_origin`) | `…_bak_20261210` (amcutpy) |
| `lh_vv_gold.dbo.gld_init_srv_poi_amenity` | DROP (amcutpy), CREATE (`NB_SETUP_GLD_INIT_DDL`) | `…_bak_20261210` (amcutpy) |
| `lh_vv_gold.dbo.gld_srv_poi_info` | ADD COLUMN `business_category_code` | `…_bak_20261210` (amcutpy) |
| `lh_vv_gold.dbo.gld_init_srv_poi_info` | ADD COLUMN `business_category_code` | `…_bak_20261210` (amcutpy) |
| `lh_vv_silver.dbo.ref_dictionary_amenities`, `ref_dictionary_place_type` | DROP (bước 8) | `…_bak_20261210` (amdictdroppy) |
| `apps.srv_poi_amenity` (PG) | DROP + CREATE (Phase B) | `apps.srv_poi_amenity_bak_20261210` |
| `apps.srv_poi_info` (PG) | ADD COLUMN `business_category_code text` (Phase B) | không cần (cột mới, rollback = DROP COLUMN) |
| `lh_vv_ctrl.dbo.ctrl_mng_pipeline_config` | cạnh 63/66/78 → 0, 130/131 → 1 (một UPDATE) | ảnh chụp trong `r01_amcut.json` (`before.edges`) |
| `lh_vv_ctrl.dbo.ctrl_mng_watermark` | xoá `wm_e__` của 4 bảng đích | ảnh chụp trong `r01_amcut.json` (`before.wm_e`) |

## Điều kiện tiên quyết

1. S1: notebook đã qua review (verdict review của task), đã deploy lên DEV đúng commit được duyệt.
2. S2 (D-08): người dùng xác nhận cửa sổ thời gian. Tạm dừng **cả hai** activity Copy Job `srv_poi_amenity` và `srv_poi_info` từ trước `amcutpy` tới hết Phase B. Tạm dừng pipeline master: người dùng chốt (khuyến nghị dừng để R1 đọc từ điển ổn định).
3. Đã có kết quả P01-P04 (`evidence/results/`). P05 chạy trước S4a (xem bước 8).
4. Bản T3 chưa cần sẵn sàng cho Phase A; Phase B cần P02 (A), (C) và B-1..B-3 (§5.10).
5. Không ai chạy tay notebook ENR/GLD trong cửa sổ.

## Baseline trước khi chạy

Chạy `evidence/probes/r00_baseline.py` trong một cell PySpark (DEV), lưu toàn bộ output vào `evidence/results/r00_baseline.txt`. Truy vấn dưới đây chỉ để tham chiếu:

```sql
-- B1. Schema runtime để rollback: chạy evidence/probes/r00_baseline.py (cột, kiểu, NOT NULL, partition, TBLPROPERTIES).
-- Fabric không hỗ trợ SHOW CREATE TABLE cho bảng Delta (DELTA_OPERATION_NOT_ALLOWED).

-- B2. Số dòng (tổng, live).
SELECT 'entity' t, count(*) n, count_if(deleted_at IS NULL) live FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
UNION ALL SELECT 'amenity', count(*), count_if(deleted_at IS NULL) FROM lh_vv_silver.dbo.slv_poi_amenity
UNION ALL SELECT 'enr_info', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.enr.gld_enr_poi_info
UNION ALL SELECT 'srv_amenity', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_amenity
UNION ALL SELECT 'init_amenity', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_init_srv_poi_amenity
UNION ALL SELECT 'srv_info', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_srv_poi_info
UNION ALL SELECT 'init_info', count(*), count_if(deleted_at IS NULL) FROM lh_vv_gold.dbo.gld_init_srv_poi_info;

-- B3. Phiên bản Delta hiện tại (để đối chiếu R1 với lần đo S9).
DESCRIBE HISTORY lh_vv_silver.dbo.slv_ref_dictionary_amenities LIMIT 1;
DESCRIBE HISTORY lh_vv_silver.dbo.slv_3p_poi LIMIT 1;
```

Trên PostgreSQL DEV (chỉ đếm): `SELECT count(*), count(*) FILTER (WHERE deleted_at IS NOT NULL) FROM apps.srv_poi_amenity;` và tương tự cho `apps.srv_poi_info`.

## Các bước thực hiện

1. **Dừng lịch** của `PL_VV_TRANS_SLV_TO_ENR_15M`, `PL_VV_TRANS_SLV_TO_GLD_30M`, `PL_VV_TRANS_SLV_TO_GLD_1H`. Tạm dừng Copy Job (cả `srv_poi_amenity` và `srv_poi_info`, D-08). Tạm dừng pipeline master nếu đã chốt ở S2.
2. **Chờ khoá**: cả ba dòng `wm_flow__<pl>` có `lock_exec_id IS NULL`.
   ```sql
   SELECT watermark_id, status, lock_exec_id, lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
   WHERE watermark_id IN ('wm_flow__PL_VV_TRANS_SLV_TO_ENR_15M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_30M','wm_flow__PL_VV_TRANS_SLV_TO_GLD_1H');
   ```
3. **Deploy notebook** của commit đã duyệt (S1).
4. **Chạy cell `amcutpy`** trong `NB_CREATE_DDL` (chỉ cell này và cell markdown `amcutmd`). Lưu toàn bộ output (`before` và `after` JSON) vào `evidence/results/r01_amcut.json`.
   - `Dừng trước khi ghi: …`: chưa ghi gì; sửa nguyên nhân rồi chạy lại.
   - Lỗi giữa chừng: khoá đã nhả; **không** bật flow; chạy lại `amcutpy` (state machine OLD/NEW/MISSING, PRE/POST, §9.5).
   - Kỳ vọng `after`: cạnh POST (63/66/78 = 0, 130/131 = 1), `wm_e` = 0 dòng cho 4 tiền tố, 4 bảng NEW, `gld_init_srv_poi_amenity` MISSING, hai bảng info có `business_category_code` (bảng init chỉ được thiếu khi `init_absent = true`), mọi backup có manifest `vv.bak.*` khớp.
   - Backup (D-10, GATE-001): mỗi `<fq>_bak_20261210` chụp `VERSION AS OF v` và mang TBLPROPERTIES `vv.bak.src_fq`, `vv.bak.src_version`, `vv.bak.schema_hash`, `vv.bak.rows`, `vv.bak.attempt`. Cell dừng trước khi ghi nếu backup thiếu manifest (CTAS xong nhưng chưa kịp ghi thuộc tính) hoặc là backup cũ (bảng nguồn còn dạng cũ nhưng version khác `vv.bak.src_version`). Xử lý: xem `SHOW TBLPROPERTIES <fq>_bak_20261210` và `DESCRIBE HISTORY <fq>`; **chỉ khi bảng nguồn còn dạng cũ** (state OLD trong `before`) mới được người dùng duyệt `DROP TABLE <fq>_bak_20261210`, rồi chạy lại `amcutpy`. Bảng nguồn đã MISSING thì **không** xoá backup: đó là bản duy nhất, dùng RB-A.
   - Bảng info/init (GATE-003): `gld_srv_poi_info` thiếu thì cell dừng. `gld_init_srv_poi_info` và `gld_init_srv_poi_amenity` chỉ được cùng vắng (và không có backup) — khi đó `init_absent = true` và bước 5 tạo cả hai. Vắng một trong hai thì cell dừng.
5. **Chạy `NB_SETUP_GLD_INIT_DDL` với `p_apply=true`**: tạo lại `gld_init_srv_poi_amenity` theo khoá mới. Lưu exit JSON vào `r01_amcut.json` (mục `gld_init_ddl`).
6. **ENR_15M chạy tay** (Run pipeline `PL_VV_TRANS_SLV_TO_ENR_15M`; không có tham số ép chạy và cũng không cần: `amcutpy` đã xoá `wm_e` nên cạnh vào entity/amenity/ENR bẩn `NEW_EDGE`/`TABLE_RECREATED`. Nên chạy `NB_00_ORCHES_SLV_TO_ENR` `p_mode=PLAN` trước để xem cạnh bẩn) tới khi SUCCESS (DAG: từ điển → entity → {amenity, ENR}). Hộp thời gian 2 giờ; quá hạn thì rollback RB-A.
   - Lỗi QG entity (gg_type/partner trùng, nhiều path): entity rỗng, node con NOT_RUN → sửa map trên portal (forward) hoặc RB-A.
   - Lỗi `value_cols_conflict` ở amenity: sửa portal rồi chạy lại ENR.
   - Ghi chú V5: nếu node từ điển lỗi, ghi nhận entity và amenity **không có dòng** trong exec đó.
7. **Chạy R1-R7**, lưu `evidence/results/r02_enr_checks.txt`. **DỪNG S3**: người dùng duyệt R1 (so với h5), R2 (partner, lần đo đầu, phần nợ "Duyệt" của S9), R3 (POI mất amenity).
8. **GLD_30M rồi GLD_1H** chạy tay, không cần ép (cạnh vào `gld_srv_poi_info` bẩn vì entity tạo lại; cạnh vào `gld_srv_poi_amenity` mất `wm_e`); pin lấy từ lần ENR mới. Chạy R8, R9 bằng `evidence/probes/r03_gold_checks.py`, lưu `r03_gold_checks.txt`.
9. **P05 rồi DỪNG S4a (AD-9)**: chạy `evidence/probes/p05_legacy_sector_codes.sql`, lưu `evidence/results/p05_legacy_sector_codes.txt`.
   - `other` là ngành fallback được nhận (D-11: `sector_in_dict = 2`, `sector_fallback_n`, mã = `'other'`). Nếu (1b) `sector_not_in_dict_n > 0` (ngành khác `other`): **dừng**, Main hỏi lại người dùng (D-07). Không chạy RUN legacy.
   - Trước bước 10: deploy notebook legacy (D-11, D-12); người dùng đã sửa nguồn dev `tour & activities` (9.1).
   - Nếu = 0: người dùng duyệt tỉ lệ matched/fallback/ambiguous ở (2).
10. **Legacy (D-12)** (lịch GLD_30M và GLD_1H vẫn dừng). Một notebook `NB_SETUP_LEGACY_GOLD_POI`, tham số `p_scope`; mỗi luồng: `p_mode=PLAN` → Main xem summary → `p_mode=RUN` với `p_pin_json` = nguyên object `pins` của PLAN (`{"<workspace>": {"<bảng>": version}, "slv_ref_dictionary_amenities": version}`). RUN dừng trước khi lấy khoá nếu thiếu bất kỳ pin nào (GATE-202); từ điển đọc tại pin. Lưu mọi summary JSON vào `r04_legacy.json`.
    - 10.0 Deploy `NB_SETUP_LEGACY_GOLD_POI` bản D-12 (có `p_scope`, `PRD_WS`, `map_sync_sql`). Xoá item `NB_SETUP_GLD_INIT_LEGACY_POI` trên Fabric (không còn dùng).
    - 10.0b Chạy `evidence/probes/p06_media_claimed_deleted.sql` (SQL endpoint `lh_vv_gold`), lưu `evidence/results/p06_media_claimed_deleted.txt`. Kỳ vọng 0 ở cả hai bảng; khác 0: dừng, Main hỏi người dùng (GATE-201). Chỉ có nghĩa trước RUN D-12 đầu tiên của mỗi đích (sau đó dòng LEGACY_INIT xoá mềm là hợp lệ).
    - 10.1 `p_scope="gld_init"`, `p_target_ws="sgr_visitvn_dev"`: nguồn gold cũ dev, đích `gld_init_*`. Không lấy khoá ctrl.
    - 10.2 `p_scope="gld"`, `p_target_ws="sgr_visitvn_dev"`: nguồn `sgr_visitvn_prd_batch` rồi `sgr_visitvn_dev`, đích `gld_poi_legacy_id_map` và `gld_srv_*`, giữ khoá `PL_VV_TRANS_SLV_TO_GLD_30M`. Khi lên prod: `p_target_ws="sgr_visitvn_prd_batch"`, nguồn chỉ prd.
    - Main kiểm ở PLAN: `source_stats` (`lose_by_legacy_n` = số POI cũ trùng, `lose_by_new_n` kỳ vọng 0 theo r04a S2b); `map.lost_n` (xoá cứng), `map.field_drift_n` (ghi lại); `soft_delete_n` từng bảng (xoá mềm); `category_code` (`ambiguous_n` 0, `sector_not_in_dict` []); mọi `dup_key_n` 0. `media.soft_delete_n` khác 0 thì Main giải thích trước RUN (dòng media đã claim rời nguồn legacy); sau RUN chạy lại node gold media hoặc xác nhận đã khôi phục (vòng 4).
    - Nguồn prd (`poi_master` prd) chưa sửa `tour & activities` như 9.1: nếu PLAN 10.2 báo `sector_not_in_dict` có giá trị này, người dùng sửa nguồn prd như 9.1 rồi PLAN lại.
    - Ở RUN, notebook tự dừng nếu `category_code.ambiguous_n > 0` hoặc `sector_not_in_dict` khác rỗng (không tính `other`, D-11), và luôn dừng nếu số dòng info đổi sau khi gắn mã.
    - RUN lỗi giữa chừng: các stage trước đã commit; chạy lại RUN với cùng `p_pin_json` (MERGE theo khoá, dòng không đổi không ghi, xoá mềm/hồi sinh tất định theo nguồn đã pin).
    - Rollback một bảng: `RESTORE TABLE <bảng> TO VERSION AS OF <v_pre>` lấy `v_pre` trong summary RUN của stage đó (map, info, multi_lang, review, media, amenity). Xoá cứng ở map và xoá mềm ở năm bảng đều quay lại được bằng cách này. PostgreSQL: map xoá cứng không truyền qua Copy Job (D-12); xoá mềm truyền qua Copy Job.
11. **R10**, lưu vào `r04_legacy.json` (mục `r10`). Thêm (2026-12-11): chạy lại RUN 10.2 cùng pin (idempotency, mọi stage `NOT_COMMITTED`); `media_heal` = dòng media LEGACY_INIT đã xoá mềm mà khoá còn sống ở `slv_poi_media_info` (kỳ vọng 0; khác 0 thì chạy `NB_00_ORCHES_SLV_TO_GLD` với `p_force_nodes=gld_srv_poi_media_gallery` rồi đo lại). **DỪNG S4**: người dùng duyệt R8-R10.
> **D-14 (2026-12-11):** bước 12 và 13 chuyển sang task D-13 (đổi hợp đồng cột nhãn/mã), để PostgreSQL chỉ migrate một lần sang schema cuối cùng, cùng T3. Task này **không** chạy bước 12, 13; lịch pipeline và Copy Job giữ dừng tới khi task D-13 xong runtime. Nội dung hai bước dưới đây giữ để tham chiếu.

12. **Bật lại lịch**: theo D-08, lịch pipeline và Copy Job giữ dừng tới khi xong các task amenity (task này và T3); bước này dời tới sau Phase B. Trong thời gian đó chỉ chạy tay.
13. **DỪNG S5**: T3 sẵn sàng (P02 A, C; B-1..B-3). **Phase B** trên PostgreSQL DEV:
    1. Copy Job đang dừng.
    2. `CREATE TABLE apps.srv_poi_amenity_bak_20261210 AS TABLE apps.srv_poi_amenity;` và so số dòng với bảng gốc.
    3. Một transaction: gỡ đối tượng phụ thuộc (danh sách P02 C), `DROP TABLE apps.srv_poi_amenity`, chạy khối CREATE trong `sql/postgres/gld_srv_serve.pg.sql`, tạo lại đối tượng phụ thuộc, `ALTER TABLE apps.srv_poi_info ADD COLUMN business_category_code text;`, `COMMIT`. Lỗi thì transaction rollback, `apps` không đổi; thử lại.
    4. T3 đổi mapping và khoá Copy Job. Deploy API (T3).
    5. Bật Copy Job, chạy một chu kỳ, chạy R11, lưu `r05_phase_b.txt`.
14. **DỪNG S6**: người dùng duyệt gỡ từ điển cũ. Chạy cell `amdictdroppy` trong `NB_CREATE_DDL`, lưu output vào `r06_amdictdrop.json`. Cell tự dừng nếu cạnh chưa POST, còn cạnh active đọc tên cũ, hoặc (D-10, GATE-005) một consumer chưa có lần SUCCESS nào bắt đầu sau thời điểm tạo bảng mới (version sớm nhất còn trong `DESCRIBE HISTORY`, đọc dạng DataFrame — GATE-101), hoặc **bất kỳ** lần SUCCESS nào sau thời điểm đó có `src_versions_json` thiếu `slv_ref_dictionary_amenities` hay còn tên cũ. Backup từ điển cũng mang manifest như bước 4.

### Gỡ khoá thủ công (GATE-002)

`amcutpy`/`amdictdroppy` giữ khoá với `lock_exec_id` bắt đầu bằng `amcut-` hoặc `amdictdrop-`; nhả từng khoá trong `finally` và báo lỗi nếu còn khoá. Khi kernel chết hoặc bị huỷ, khoá tự hết hạn sau 90 phút: lần chạy lại của cell (hoặc flow) lấy lại khoá quá hạn theo cùng quy tắc `acquire_flow_lock`. Cần gỡ sớm hơn: xác nhận không còn session nào chạy cell (Monitoring hub), rồi:

```sql
SELECT watermark_id, lock_exec_id, lock_at FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE substr(lock_exec_id, 1, 6) = 'amcut-' OR substr(lock_exec_id, 1, 11) = 'amdictdrop-';
UPDATE lh_vv_ctrl.dbo.ctrl_mng_watermark SET lock_exec_id = NULL, lock_at = NULL, updated_at = current_timestamp()
WHERE lock_exec_id = '<giá trị đọc ở trên>';
```

Không gỡ khoá của flow (`lock_exec_id` không có hai tiền tố trên). Gỡ xong, chạy lại cell (idempotent) trước khi bật bất kỳ flow nào.

## Kiểm tra kết quả

Chạy R1-R7 bằng `evidence/probes/r02_enr_checks.py` (một cell PySpark, DEV); SQL dưới đây để tham chiếu. Chỉ lưu số đếm; mẫu tối đa 50 khoá, không có dữ liệu cá nhân.

```sql
-- R1. Google place type: backup so với entity mới (dòng live).
WITH o AS (SELECT poi_id, language_code, business_category FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich_bak_20261210
           WHERE deleted_at IS NULL AND source_name <> 'partner'),
     n AS (SELECT poi_id, language_code, business_sector, business_category_code FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
           WHERE deleted_at IS NULL AND source_name <> 'partner')
SELECT CASE WHEN o.business_category = 'other' THEN 'old_other' ELSE 'old_real' END AS old_side,
       CASE WHEN n.business_category_code <=> n.business_sector THEN 'fallback' ELSE 'match' END AS new_side,
       count(*) AS n
FROM o JOIN n USING (poi_id, language_code)
GROUP BY 1, 2 ORDER BY 1, 2;
-- Kỳ vọng khi version slv_3p_poi và từ điển = lần S9: old_other→match = 534, old_real→fallback = 97; khác thì báo chênh kèm version (B3).

-- R2. Partner place type (lần đo đầu): đọc qg_json của node entity trong exec ENR vừa chạy.
SELECT exec_id, trg_tbl, qg_json FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl = 'slv_poi_entity_non_enrich' ORDER BY started_at DESC LIMIT 1;
-- Lấy partner_place_matched, partner_place_fallback, partner_sector_null, partner_vehicle_types_multi,
-- partner_key_outside_sector, partner_place_status; top 50 primary_type không khớp:
SELECT business_sector, primary_type, count(*) n FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich
WHERE deleted_at IS NULL AND source_name = 'partner' AND business_category_code <=> business_sector
GROUP BY 1, 2 ORDER BY n DESC LIMIT 50;

-- R3. POI mất toàn bộ amenity so với backup, phân loại nguyên nhân.
WITH lost AS (
  SELECT DISTINCT poi_id FROM lh_vv_silver.dbo.slv_poi_amenity_bak_20261210 WHERE deleted_at IS NULL
  EXCEPT SELECT DISTINCT poi_id FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL),
     e AS (SELECT poi_id, max(source_name) src, max(business_sector) sector,
                  max(CAST(business_category_code <=> business_sector AS INT)) fb
           FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL GROUP BY poi_id)
SELECT coalesce(e.src, 'no_entity') src,
       CASE WHEN e.sector = 'other' OR e.fb = 1 THEN 'sector_other_or_fallback(D-92/D-87)'
            WHEN e.src = 'partner' THEN 'partner_free_labels(D-32)'
            WHEN e.src IS NOT NULL THEN 'google_unmapped_keys(D-87)'
            ELSE 'unexplained' END AS reason,
       count(*) n
FROM lost l LEFT JOIN e USING (poi_id) GROUP BY 1, 2 ORDER BY n DESC;
-- 'unexplained' = 0 hoặc người dùng duyệt. Nhóm fallback (97 POI R1) là tác động mới, cần duyệt ở S3.

-- R4. Số dòng mỗi (poi_id, enum_group_code, enum_code) = số lang của giá trị đó trong từ điển. Kỳ vọng 0.
WITH d AS (SELECT business_sector_code, enum_group_code, enum_code, count(DISTINCT lang) lang_n
           FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities WHERE deleted_at IS NULL AND NOT is_category
           GROUP BY 1, 2, 3),
     a AS (SELECT poi_id, business_sector, enum_group_code, enum_code, count(*) n
           FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL GROUP BY 1, 2, 3, 4)
SELECT count(*) AS mismatch_n FROM a LEFT JOIN d
  ON d.business_sector_code = a.business_sector AND d.enum_group_code = a.enum_group_code AND d.enum_code = a.enum_code
WHERE d.lang_n IS NULL OR d.lang_n <> a.n;

-- R5. Không có dòng amenity là mã danh mục (is_category = true). Kỳ vọng 0.
SELECT count(*) AS category_rows FROM lh_vv_silver.dbo.slv_poi_amenity a
WHERE a.deleted_at IS NULL AND EXISTS (
  SELECT 1 FROM lh_vv_silver.dbo.slv_ref_dictionary_amenities d
  WHERE d.deleted_at IS NULL AND d.is_category AND d.enum_group_code = a.enum_group_code AND d.enum_code = a.enum_code);

-- R6. Ngành amenity = ngành entity. Kỳ vọng 0.
SELECT count(*) AS mismatch_n FROM (SELECT DISTINCT poi_id, business_sector FROM lh_vv_silver.dbo.slv_poi_amenity
                                    WHERE deleted_at IS NULL) a
JOIN (SELECT DISTINCT poi_id, business_sector FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL) e
  USING (poi_id)
WHERE NOT (a.business_sector <=> e.business_sector);

-- R7. ENR = entity (số dòng và business_category_code 1-1).
SELECT (SELECT count(*) FROM lh_vv_gold.enr.gld_enr_poi_info WHERE deleted_at IS NULL) AS enr_n,
       (SELECT count(*) FROM lh_vv_silver.dbo.slv_poi_entity_non_enrich WHERE deleted_at IS NULL) AS entity_n,
       (SELECT count(*) FROM lh_vv_gold.enr.gld_enr_poi_info r
          JOIN lh_vv_silver.dbo.slv_poi_entity_non_enrich e USING (poi_id, language_code)
         WHERE r.deleted_at IS NULL AND e.deleted_at IS NULL
           AND NOT (r.business_category_code <=> e.business_category_code)) AS code_mismatch_n;

-- R8. gld_srv_poi_info dòng node khớp entity về business_category / business_category_code. Kỳ vọng 0.
SELECT count(*) AS mismatch_n FROM lh_vv_gold.dbo.gld_srv_poi_info g
JOIN lh_vv_silver.dbo.slv_poi_entity_non_enrich e ON e.poi_id = g.poi_id AND e.deleted_at IS NULL
WHERE g.load_origin IS NULL AND g.deleted_at IS NULL
  AND NOT (g.business_category <=> e.business_category AND g.business_category_code <=> e.business_category_code);
-- Nếu entity có nhiều dòng mỗi poi_id (theo language_code), lọc entity theo ngôn ngữ mà NB_GLD_SRV_POI_INFO dùng.
-- Dòng legacy theo AD-9: xem R10.

-- R9. gld_srv_poi_amenity dòng node EXCEPT slv_poi_amenity live, cả hai chiều. Kỳ vọng 0 và 0.
WITH g AS (SELECT poi_id, business_sector, enum_group_code, enum_code, lang, amenity_group, enum_label
           FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE load_origin IS NULL AND deleted_at IS NULL),
     s AS (SELECT poi_id, business_sector, enum_group_code, enum_code, lang, amenity_group, enum_label
           FROM lh_vv_silver.dbo.slv_poi_amenity WHERE deleted_at IS NULL)
SELECT (SELECT count(*) FROM (SELECT * FROM g EXCEPT SELECT * FROM s)) AS gold_not_silver,
       (SELECT count(*) FROM (SELECT * FROM s EXCEPT SELECT * FROM g)) AS silver_not_gold;

-- R10. Legacy: từ summary r04_legacy.json kiểm dup_key_n = 0 mọi bảng, label_drop_n (báo cáo),
-- info.category_code {matched_n, fallback_n, null_n, ambiguous_n = 0, sector_not_in_dict = [], sector_fallback_n (D-11)}; thêm:
SELECT 'srv' t, count(*) legacy_amenity_n FROM lh_vv_gold.dbo.gld_srv_poi_amenity WHERE load_origin = 'LEGACY_INIT'
UNION ALL SELECT 'init', count(*) FROM lh_vv_gold.dbo.gld_init_srv_poi_amenity WHERE load_origin = 'LEGACY_INIT';
-- Kỳ vọng > 0. Va chạm khoá với dòng node (kỳ vọng 0):
SELECT count(*) AS collision_n FROM lh_vv_gold.dbo.gld_srv_poi_amenity g
JOIN lh_vv_silver.dbo.slv_poi_amenity s
  ON s.poi_id = g.poi_id AND s.enum_group_code = g.enum_group_code AND s.enum_code = g.enum_code AND s.lang = g.lang
 AND s.deleted_at IS NULL
WHERE g.load_origin = 'LEGACY_INIT';
-- Phân bố mã AD-9 (không có poi_id):
SELECT CASE WHEN business_category_code IS NULL THEN 'null'
            WHEN business_category_code <=> business_sector THEN 'fallback' ELSE 'matched' END k, count(*) n
FROM lh_vv_gold.dbo.gld_srv_poi_info WHERE load_origin = 'LEGACY_INIT' GROUP BY 1;
```

R11 (Phase B, sau một chu kỳ Copy Job): `n` và `deleted_n` của `apps.srv_poi_amenity`, `apps.srv_poi_info` (PostgreSQL) bằng `count(*)` và `count_if(deleted_at IS NOT NULL)` của `gld_srv_poi_amenity`, `gld_srv_poi_info` (gold), trừ các cột chỉ có ở gold mà Copy Job loại (B-1).

## Chạy lại để kiểm tra idempotency

- Chạy lại `amcutpy` sau bước 4: phải in `before` với cạnh POST, 4 bảng NEW, không ghi gì thêm (không tạo backup mới, không DROP). Lưu vào `r01_amcut.json` (mục `rerun`).
- Chạy lại `NB_00_ORCHES_SLV_TO_ENR` với `p_force_nodes=slv_poi_entity_non_enrich` khi đầu vào không đổi: MERGE diff 0 (`ctrl_log_table_run` inserted/updated/deleted = 0) cho entity, amenity, ENR.
- Chạy lại RUN legacy với cùng `p_pin_json`: không thêm dòng LEGACY_INIT mới, `dup_key_n = 0`.
- Chạy lại `amdictdroppy` khi hai bảng đã mất và hai backup còn: không đổi gì.

## Kiểm tra log và watermark

```sql
-- Khoá đã nhả sau amcutpy/amdictdroppy.
SELECT watermark_id, status, lock_exec_id FROM lh_vv_ctrl.dbo.ctrl_mng_watermark WHERE watermark_id LIKE 'wm_flow__%';
-- Cạnh sau cutover.
SELECT id, src_tbl, trg_tbl, is_active FROM lh_vv_ctrl.dbo.ctrl_mng_pipeline_config
WHERE pl_name = 'PL_VV_TRANS_SLV_TO_ENR_15M'
  AND src_tbl IN ('ref_dictionary_amenities','ref_dictionary_place_type','slv_ref_dictionary_amenities','slv_poi_amenity')
ORDER BY id;
-- wm_e__ mới được tạo lại bởi lần ENR/GLD đầu tiên (NEW_EDGE), không còn dòng của nguồn cũ.
SELECT watermark_id, src_tbl, trg_tbl, last_src_version FROM lh_vv_ctrl.dbo.ctrl_mng_watermark
WHERE substr(watermark_id, 1, 6) = 'wm_e__'
  AND trg_tbl IN ('slv_poi_entity_non_enrich','slv_poi_amenity','gld_enr_poi_info','gld_srv_poi_amenity');
-- Consumer đọc từ điển mới.
SELECT trg_tbl, status, src_versions_json FROM lh_vv_ctrl.dbo.ctrl_log_table_run
WHERE trg_tbl IN ('slv_poi_entity_non_enrich','slv_poi_amenity') ORDER BY ended_at DESC LIMIT 4;
```

## Rollback và forward recovery

DDL trước cutover: dựng từ schema runtime trong `r00_baseline.txt` (B1: cột, kiểu, NOT NULL, TBLPROPERTIES). Nếu thiếu, dùng `init_tables` ở commit `04a827c` (`git show 04a827c:notebooks/NB_SETUP_INITIAL_DDL.ipynb`) cộng `load_origin STRING` cho `gld_srv_poi_amenity` và `gld_init_srv_poi_amenity`. Danh sách cột cũ cũng có trong `OLD_NAMES` của `amcutpy`. Khôi phục luôn `INSERT INTO <fq> (<cột>) SELECT <cột> FROM <fq>_bak_20261210` theo **tên cột**.

### Theo từng bảng

| Bảng | Sao lưu | Rollback | Forward recovery |
|---|---|---|---|
| `slv_poi_entity_non_enrich` | `amcutpy` CTAS, kiểm số dòng | RB-A bước 5 | Sửa map portal hoặc notebook, deploy, `NB_00_ORCHES_SLV_TO_ENR` `p_force_nodes=slv_poi_entity_non_enrich` (RECOMPUTE dựng lại) |
| `slv_poi_amenity` | như trên | RB-A bước 5 | như trên |
| `enr.gld_enr_poi_info` | như trên | RB-A bước 5 | như trên |
| `gld_srv_poi_amenity` | như trên | RB-A bước 5 (gồm `load_origin` và dòng LEGACY_INIT) | `NB_00_ORCHES_SLV_TO_GLD` `p_pl_name=PL_VV_TRANS_SLV_TO_GLD_1H` `p_force_nodes=gld_srv_poi_amenity`; legacy gold RUN lại với cùng `p_pin_json` |
| `gld_init_srv_poi_amenity` | như trên | RB-A bước 7 | `NB_SETUP_GLD_INIT_DDL p_apply=true` rồi legacy init RUN lại |
| `gld_srv_poi_info` (ADD COLUMN) | như trên | `UPDATE … SET business_category_code = NULL` (giữ cột; DROP COLUMN cần column mapping). Build cũ bỏ qua cột (WARN) | `NB_00_ORCHES_SLV_TO_GLD` `p_pl_name=PL_VV_TRANS_SLV_TO_GLD_30M` `p_force_nodes=gld_srv_poi_info`; legacy gold RUN lại |
| `gld_init_srv_poi_info` (ADD COLUMN) | như trên | như trên | legacy init RUN lại |
| `ref_dictionary_amenities`, `ref_dictionary_place_type` | `amdictdroppy` CTAS | RB-C | Chạy lại `amdictdroppy` (chỉ khi đã duyệt S6) |
| `apps.srv_poi_amenity` | `apps.srv_poi_amenity_bak_20261210` | RB-B | Thử lại transaction Phase B; Copy Job dừng tới khi xong |
| `apps.srv_poi_info` (ADD COLUMN) | không cần | RB-B: `ALTER TABLE apps.srv_poi_info DROP COLUMN business_category_code` | Thử lại transaction Phase B |
| Cạnh và `wm_e__` | ảnh chụp `r01_amcut.json` | RB-A bước 3-4 | Chạy lại `amcutpy` |

### RB-A (sau Phase A, trước Phase B)

1. Dừng lịch ba pipeline. Copy Job vẫn dừng.
2. Deploy lại notebook của commit `04a827c`.
3. Một UPDATE trên `lh_vv_ctrl.dbo.ctrl_mng_pipeline_config` (pl `PL_VV_TRANS_SLV_TO_ENR_15M`): cạnh `ref_dictionary_amenities→slv_poi_amenity`, `ref_dictionary_place_type→slv_poi_entity_non_enrich`, `slv_poi_amenity→gld_enr_poi_info` = 1; `slv_ref_dictionary_amenities→slv_poi_entity_non_enrich`, `slv_ref_dictionary_amenities→slv_poi_amenity` = 0. Đối chiếu với `before.edges` trong `r01_amcut.json`.
4. `DELETE FROM lh_vv_ctrl.dbo.ctrl_mng_watermark WHERE substr(watermark_id, 1, len) = 'wm_e__<trg>__'` cho 4 bảng `slv_poi_entity_non_enrich`, `slv_poi_amenity`, `gld_enr_poi_info`, `gld_srv_poi_amenity` (giống `WM_PREFIX_SQL` của `amcutpy`).
5. Với từng bảng tạo lại (entity, `slv_poi_amenity`, `enr.gld_enr_poi_info`, `gld_srv_poi_amenity`): `DROP TABLE`, `CREATE TABLE` theo DDL cũ, `INSERT INTO … SELECT <cột theo tên> FROM <fq>_bak_20261210`. So số dòng với backup.
6. `UPDATE lh_vv_gold.dbo.gld_srv_poi_info SET business_category_code = NULL;` và tương tự `gld_init_srv_poi_info`.
7. `gld_init_srv_poi_amenity`: DROP (nếu đã tạo lại), CREATE DDL cũ, INSERT từ backup.
8. ENR_15M (nếu cạnh không bẩn: `NB_00_ORCHES_SLV_TO_ENR` `p_force_nodes=slv_poi_entity_non_enrich`), rồi GLD_30M, GLD_1H. Kỳ vọng diff 0 so với backup.
9. Bật lại lịch; bật lại Copy Job.

### RB-B (sau Phase B, trước bước 8)

RB-A, cộng trên PostgreSQL trong **một transaction**: gỡ phụ thuộc, `DROP TABLE apps.srv_poi_amenity`, tạo DDL cũ (`sql/postgres/gld_srv_serve.pg.sql` ở `04a827c`), `INSERT … SELECT` từ `apps.srv_poi_amenity_bak_20261210`, tạo lại phụ thuộc, `ALTER TABLE apps.srv_poi_info DROP COLUMN business_category_code`, `COMMIT`. T3 khôi phục API và Copy Job cũ.

### RB-C (sau bước 8)

Trước tiên tạo lại hai từ điển cũ bằng DDL `04a827c` (hoặc B1) và `INSERT … SELECT` từ `ref_dictionary_amenities_bak_20261210`, `ref_dictionary_place_type_bak_20261210`. Sau đó RB-B hoặc RB-A.

### Quy tắc chung

- Forward recovery: sửa map portal hoặc code node/legacy, deploy, chạy lại có ép. Không sửa tay dòng dữ liệu.
- Giữ mọi bảng `_bak_20261210` tới bản phát hành T3 cộng thời gian người dùng chọn. Xoá backup cần người dùng duyệt. Backup `gld_srv_poi_info` có điện thoại/email doanh nghiệp: không export, giữ cùng quyền truy cập.

## Kết quả người dùng ghi nhận

| Mục | File | Kết quả | Người duyệt / ngày |
|---|---|---|---|
| Baseline | `evidence/results/r00_baseline.txt` | PASS (Fabric): B1-B3, không có `_bak_20261210`, 3 khoá trống, cạnh PRE, `is_category` [false, true]. Thiếu số đếm PostgreSQL (bổ sung trước Phase B). | Người dùng chạy 2026-12-10 |
| `amcutpy` + `NB_SETUP_GLD_INIT_DDL` | `evidence/results/r01_amcut.json` | `amcutpy` PASS (attempt `amcut-a7cbedeb…`): cạnh POST, wm_e của 4 target đã xoá, 4 bảng NEW rỗng, `gld_init_srv_poi_amenity` MISSING (chờ bước 5), 2 bảng info thêm cột, 7 backup khớp version/số dòng/schema hash với r00. `NB_SETUP_GLD_INIT_DDL` (`p_target_ws=sgr_visitvn_dev`) PASS: PLAN rồi APPLY, `created` = [`gld_init_srv_poi_amenity`], `blocked` rỗng, drift amenity/info rỗng. | Người dùng chạy 2026-12-10 |
| R1-R7 (S3) | `evidence/results/r02_enr_checks.txt` | Exec `981d5d3f…`. R1 khớp S9 (534/97); R2 partner 518 = matched 93 + fallback 326 + sector_null 99, ngoài ngành 30, 11 dòng sector rỗng `''` (phân rã ở `r02b_partner_place.txt`: dữ liệu partner/portal, không lỗi code); R3 5 POI, `unexplained` 0; R4-R7 = 0, ENR = entity 23283. Duyệt S3. | Người dùng 2026-12-10 |
| R8-R9 | `evidence/results/r03_gold_checks.txt` | PASS. GLD_30M exec `9c72b3ed…` (info updated 22261, multi_lang không đổi), GLD_1H exec `813f9ba6…` (amenity inserted 195327). R8 = 0; R9 = 0/0; info node thiếu mã 99 (= 99 partner không có business_services). | Người dùng chạy 2026-12-10 |
| P05 (S4a) | `evidence/results/p05_legacy_sector_codes.txt` | Duyệt S4a (sau D-11: `sector_not_in_dict_n` 0 ở `gld_srv_poi_info`; ambiguous 0) | Người dùng 2026-12-10 |
| Legacy + R10 (S4) | `evidence/results/r04_legacy.json` (dòng 3: `r10`, `c01_cleanup`, `d12_run_summary`); `p07_d12_stale_breakdown.txt` | PASS, chờ duyệt S4. RUN 10.1 `gil-03fc1988…`, RUN 10.2 `lgp-1b6316bd…` (xoá mềm review 140225, media 42228 theo p07; map xoá cứng 3). R10: amenity LEGACY_INIT srv 166584, init 94002; `collision_n` 0; AD-9 LEGACY_INIT info matched 24535 / fallback 13320 / null 1 (tổng 37856 = 37776 r03 + 80 mới). Chạy lại RUN 10.2 cùng pin `lgp-4e824aab…`: mọi stage NOT_COMMITTED, 0 ghi. `media_heal_n` 0. Item Fabric cũ đã vắng (`c01` ALREADY_ABSENT). Duyệt S4. | Người dùng 2026-12-11 |
| Phase B + R11 (S5) | `../20261211-d13-label-code-contract/evidence/results/r05_phase_b.txt` | **ĐẠT** tại task D-13 (`20261211-d13-label-code-contract`, D-14): R11-D13 khớp 100% số dòng/nhãn/MD5 cả 3 bảng, API-001 đóng; T3 B-3 (`539c8af`, `BUILD #20261214.1`) deployed DEV; Copy Job `CJ_SYNC_DATA_TO_SERVING_DB` Succeeded cả 6 bảng (gồm `apps.enr_poi_info`) | Người dùng 2026-12-14 |
| `amdictdroppy` (S6) | `../20261211-d13-label-code-contract/evidence/results/r06_amdictdrop.json` | **ĐẠT** tại task D-13 (D-15 cutover / D-28 D-13): GATE-005 đạt (`entity` 2/0, `amenity` 4/0); backup `_bak_20261210` + `DROP` `ref_dictionary_amenities` (175) & `ref_dictionary_place_type` (387); chạy lại idempotent; khoá nhả sạch | Người dùng 2026-12-14 |
