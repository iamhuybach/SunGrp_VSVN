# Proposal — 20261204-amenity-place-type-design-lock

## Phạm vi

Task gốc: `20261204-amenity-place-type-design-lock`, dừng ở tài liệu theo D-02. Proposal này đề xuất giải pháp đầu-cuối cho master data amenity, place type và policy: PostgreSQL của Web Portal → `lh_vv_bronze` → `lh_vv_silver` → thay `ref_dictionary_amenities` và `ref_dictionary_place_type` → mọi consumer.

- D-03 đến D-33 là đầu vào đã khóa; proposal không nhắc lại và không mở lại.
- Mọi dòng, cột, bảng, cạnh ctrl không được nêu trong tài liệu này giữ nguyên như lần quyết định gần nhất.
- Proposal không thiết kế cột (thuộc `--kind model`) và không thiết kế invariant, chủ sở hữu state, ranh giới commit, thứ tự, idempotency, retry, recovery (thuộc Architect). Những chỗ author input yêu cầu mô tả hành vi rerun hoặc `updated_at` đến trễ chỉ nêu ở mức hành vi mong muốn và phương án.
- Tên mới đều gắn `[PROPOSED]` và đều là câu hỏi cho người dùng, chưa phải quyết định.
- Proposal chỉ dựa trên các file được nêu trong author input. Nội dung cell notebook, `CTRL_TABLES_CONTEXT.md` và `01_DATA_MODEL.md` không được đọc; mọi chi tiết về chúng lấy từ `problem-analysis.md`.

## Căn cứ

Proposal trả lời các mục sau của `problem-analysis.md`:

- `## Hiện trạng` → `### H1. Hai bảng từ điển hiện hành` (H1.3–H1.6).
- `## Hiện trạng` → `### H2. Luồng đọc và ghi hai bảng từ điển` (H2.1–H2.11).
- `## Khoảng trống hoặc nguyên nhân` (G1, G2, G4, G5, G6, G7, G12).
- `## Đối tượng bị ảnh hưởng`.

Căn cứ khác: `decision.md` §Quyết định hiện hành (D-03 đến D-33); `evidence/results/raw_amenity_place_type_forms.md` §Facts (F-01 đến F-09); `amenity_design.md` §1–§5, §9; `policy_design.md` §1–§7, §11; `02_NAMING_CONVENTION.md` §1; `AGENTS.md` §7.

## Giải pháp đề xuất

### 1. Ranh giới bảng

| Lớp | Bảng | Grain | Khóa (mức proposal) | Căn cứ |
|---|---|---|---|---|
| Portal PostgreSQL | `amenity` (gồm cả place type) | một giá trị × một `lang` | (`amenity_id`, `lang`); `amenity_hash` duy nhất theo dòng | D-03, D-28 |
| Portal PostgreSQL | `amenity_map_source` | một giá trị raw của một nguồn, một `map_type` | `amenity_map_id`; khóa nghiệp vụ chờ Q10 và Q14 | D-04, D-12, D-25 |
| Portal PostgreSQL | bảng policy gộp, tên chờ Q13 | một `policy_code` × một `lang` | chờ Q13 | D-13, D-15, D-24, D-31 |
| `lh_vv_bronze.dbo` | ba bảng raw, mỗi bảng ứng với một bảng portal, tên chờ Q2 | một dòng portal trong một lần nạp | không có khóa; raw chỉ append | D-06, D-07 |
| `lh_vv_silver.dbo` (L1) | ba bảng chép 1:1, tên chờ Q4 | giống bảng portal, trạng thái hiện tại | giống khóa bảng portal | D-16 |
| `lh_vv_silver.dbo` (thay từ điển) | hai bảng tra cứu đã join `amenity` với `amenity_map_source`, hình thức chờ Q5 | một giá trị raw của một nguồn | (`source`, `map_type`, `amenity_map_value`), chờ Q10 và Q14 | D-04, D-10, D-16, D-25 |
| `lh_vv_gold.dbo` | `gld_srv_poi_policy` | ngoài phạm vi | ngoài phạm vi | D-26 |

Fabric không sinh khóa master (D-08). Mọi khóa ở bronze và silver lấy nguyên từ portal.

### 2. Công cụ nạp: Copy Data Activity so với Copy Job

Các ô ghi "cần xác nhận" là hành vi của Fabric chưa được kiểm tra trên tenant của dự án; không được coi là sự thật cho tới khi kiểm tra.

| Tiêu chí | Copy Data Activity trong Data Pipeline | Copy Job |
|---|---|---|
| Incremental theo `updated_at` (D-07, D-27) | Không có sẵn. Pipeline tự dựng: đọc watermark cũ, lấy mốc mới, Copy với điều kiện `updated_at`, ghi watermark sau khi thành công | Có sẵn: chọn cột incremental cho từng bảng, job tự theo dõi mốc |
| Chủ và nơi lưu watermark | Nền tảng giữ, đặt ở bảng ctrl (`ctrl_mng_watermark` có tên trong `02_NAMING_CONVENTION.md` §1; có dùng được cho mục đích này hay không do Architect xét theo `CTRL_TABLES_CONTEXT.md`). Đọc, sửa, reset bằng cách sửa dòng ctrl | Copy Job giữ nội bộ. Không nằm trong `lh_vv_ctrl`; reset bằng thao tác trên job. Khả năng đọc hoặc đặt lại mốc từ bên ngoài: cần xác nhận |
| Lịch và khớp với `PL_VV_TRANS_SLV_TO_ENR_15M` | Là activity trong pipeline, nên bước chép 1:1 và bước nạp từ điển chạy nối tiếp trong cùng một lần chạy. Thứ tự với pipeline 15 phút do Architect quyết | Có lịch riêng, tách khỏi pipeline. Muốn nối tiếp phải gọi Copy Job từ pipeline (cần xác nhận activity này dùng được trên tenant) hoặc chấp nhận hai lịch độc lập |
| Lỗi và chạy lại | Lỗi theo activity, retry theo cấu hình activity. Watermark chỉ tiến khi bước ghi watermark chạy, nên chạy lại đọc lại đúng khoảng cũ | Job tự chạy lại từ mốc đã lưu. Hành vi khi lỗi giữa chừng với đích append (ghi trùng hay không): cần xác nhận |
| Schema drift | Mapping cột khai báo tường minh. Portal thêm cột thì cột đó không sang Fabric cho tới khi sửa mapping; portal bỏ hoặc đổi tên cột thì activity lỗi | Mapping theo bảng trong job. Hành vi khi nguồn thêm hoặc bỏ cột: cần xác nhận |
| Chia sẻ capacity F16 | Dùng CU của capacity khi chạy; cùng capacity với Eventstream, Copy Job đang có và SQL analytics endpoint (`AGENTS.md` §7) | Tương tự. `AGENTS.md` §7 đã ghi Copy Job là một bên dùng chung F16 |
| Giám sát | Lịch sử chạy pipeline; ghi được vào `ctrl_log_run` và `ctrl_log_table_run` như các pipeline khác | Màn hình riêng của Copy Job và Monitor hub. Không tự ghi vào `ctrl_log_*` |
| Triển khai qua môi trường | Pipeline nằm trong Git và deployment pipeline như các pipeline hiện có; connection PostgreSQL phải gắn lại theo môi trường | Là item riêng. Mức hỗ trợ Git và deployment pipeline cho Copy Job trên tenant: cần xác nhận; connection cũng phải gắn lại |

Đề xuất: Copy Data Activity trong một Data Pipeline riêng cho master data. Lý do: (a) đúng công cụ mặc định của D-06; (b) watermark nằm ở bảng ctrl mà nền tảng đã có, nhìn thấy và reset được, cùng cách vận hành với phần còn lại; (c) bước nạp bronze, bước chép 1:1 và bước nạp từ điển nằm trong một lần chạy, một nơi giám sát; (d) lợi ích chính của Copy Job là incremental có sẵn, trong khi phần tự dựng ở Copy Data Activity chỉ gồm vài bước và master amenity nhỏ (D-21). Lựa chọn cuối là Q1.

### 3. Tên bảng bronze

`02_NAMING_CONVENTION.md` §1 chỉ có hai tên raw đã chốt và ghi rõ không suy ra thêm quy tắc. Vì vậy không có tên nào "theo rule hiện tại" một cách đầy đủ; phần đi được theo rule chỉ là: `snake_case`, chỉ `[a-z0-9_]`, bắt đầu bằng chữ, schema `dbo`, không tạo schema mới, và tên theo nguồn.

Đề xuất `[PROPOSED]`, theo dạng của `brz_3rd_crawler_poi_stream` (tiền tố `brz_` + mã nguồn + đối tượng), giữ đúng tên bảng nguồn như cách `slv_pn_<bảng Postgres>` đang làm:

- `brz_portal_amenity`
- `brz_portal_amenity_map_source`
- `brz_portal_<tên bảng policy>` (tên bảng policy chờ Q13)

Cả dạng tên `brz_<nguồn>_<bảng nguồn>` lẫn mã nguồn `portal` đều là quy tắc mới: Q2.

### 4. Luồng incremental bronze → silver

Mô tả hành vi mong muốn; thiết kế chi tiết thuộc Architect.

1. Cột watermark: `updated_at` của từng bảng portal (D-07, D-27). Mỗi bảng một mốc riêng.
2. Bronze: mỗi lần chạy, Copy Data Activity đọc các dòng có `updated_at` sau mốc và append vào bảng bronze tương ứng, không sửa dòng cũ (đúng nghĩa raw ở `02_NAMING_CONVENTION.md` §1). Bronze vì vậy chứa nhiều phiên bản của cùng một dòng portal.
3. Tầng chép 1:1 của D-16: proposal hiểu là một bảng silver L1 cho mỗi bảng portal, giữ trạng thái hiện tại của từng dòng portal, cùng cột và cùng khóa với bảng portal, không có xử lý nghiệp vụ. Nó nằm ở `lh_vv_silver.dbo` vì `02_NAMING_CONVENTION.md` §1 đặt extract L1 theo nguồn ở silver. D-16 dùng chữ "Copy Data" cho tầng này; cách hiểu và công cụ thực hiện là Q3, tiền tố là Q4.
4. Dòng ngừng dùng: portal không xóa cứng (D-27) và có `is_active` (D-03). Dòng `is_active = false` đi qua bronze và tầng 1:1 như mọi dòng đổi khác, giữ nguyên giá trị. Chỉ bước nạp bảng tra cứu mới loại dòng không active, giống cách hai notebook hiện lọc `is_active = true` (H2.1, H2.3). Số phận cột `deleted_at` của bản nháp (`amenity_design.md` §3) và hành vi với dòng đã ghi ở hạ nguồn là Q11.
5. Chạy lại: bronze có thể nhận trùng dòng khi chạy lại cùng khoảng; tầng 1:1 lấy phiên bản mới nhất theo khóa portal nên kết quả không đổi. Cách phân xử hai phiên bản cùng khóa cùng `updated_at` do Architect quyết.
6. `updated_at` đến trễ hoặc lệch thứ tự: một dòng được commit sau khi mốc đã vượt qua `updated_at` của nó sẽ bị bỏ sót nếu chỉ đọc "sau mốc". Hai phương án bù: đọc lùi một khoảng chồng lấn mỗi lần chạy, và đối soát toàn bộ theo định kỳ. Có cần hay không phụ thuộc cách portal gán `updated_at` (fact ở Q12) và lựa chọn ở Q9.
7. Lần nạp đầu: script D-23 chèn dữ liệu vào portal một lần (D-09). Sau đó lần chạy đầu của pipeline Fabric không có mốc nên đọc toàn bộ; không cần đường nạp riêng trên Fabric.
8. Nếu chọn full load thay cho incremental (nhánh còn lại của D-16): mỗi lần chạy bronze nhận toàn bộ bảng; silver so từng dòng theo khóa portal với trạng thái hiện có và chỉ ghi dòng mới hoặc dòng có nội dung khác. `amenity_hash` là băm khóa nghiệp vụ (D-03), không phải băm nội dung, nên không dùng được để phát hiện đổi nhãn; phải so các cột ngoài khóa. Khóa có ở silver mà vắng trong lần nạp là dấu hiệu xóa cứng, trái D-27, cần báo lỗi chứ không tự xóa.

### 5. Thay hai bảng từ điển

Phương án:

- A. Giữ hai tên `ref_dictionary_amenities` và `ref_dictionary_place_type`, đổi cấu trúc, nạp từ tầng 1:1. Khớp câu chữ của D-16 ("hai bảng từ điển được nạp lại từ master theo lịch"). Cạnh ctrl và `SPEC.inputs["dict"]` giữ tên. Điểm trừ: tiền tố `ref_` đang được định nghĩa là "sửa tay" (H1.4), nên định nghĩa đó phải sửa.
- B. Bảng mới tên mới, gỡ hai bảng cũ. Tên đúng nghĩa hơn; phải đổi mọi cạnh, `SPEC.inputs`, DDL và bảy file test (H2.9).
- C. View mang tên cũ trên bảng mới. Notebook Spark có đọc được view của lakehouse hay không: cần xác nhận; thêm một lớp phải vận hành.
- D. Không có bảng tra cứu; notebook đọc thẳng hai bảng 1:1 và tự join. Ít bảng hơn; phép join `amenity` với `amenity_map_source` (D-04) lặp ở mỗi consumer, trái nguyên tắc rule dùng chung nằm ở silver (`AGENTS.md` §7).

Đề xuất A, chờ Q5. Cấu trúc ở mức proposal:

- Hai bảng tra cứu là kết quả join `amenity` với `amenity_map_source` theo `amenity_code` (D-04), chỉ giữ dòng active, chỉ mang mã (`amenity_code`, `business_sector`, mã nhóm) và không mang nhãn. Một dòng cho một giá trị raw của một nguồn.
- `ref_dictionary_place_type`: các dòng map mà `amenity_code` đích là place type; `map_type` = `enum` cho partner và `gg_type` cho google (D-25). Cách nhận biết dòng `amenity` nào là place type là Q7.
- `ref_dictionary_amenities`: các dòng map còn lại. Partner dùng `map_type` = `enum`. Google dùng key lá (D-04; F-01, F-02 cho thấy tên key lá hiện không trùng giữa các nhóm); `map_type` của key lá chưa có tên trong D-04 (Q8).
- Đa ngôn ngữ (D-10): nhãn không nằm thành cột theo ngôn ngữ trong bảng tra cứu. Nhãn đọc từ bảng 1:1 của `amenity` theo `amenity_code` và `lang`; thêm ngôn ngữ là thêm dòng, không đổi schema. Hệ quả cho các cột nhãn ở hạ nguồn là Q6.
- `sgm` tiếp tục được đổi thành `google` trước khi tra (H1.5, D-12).
- Chuẩn hóa chuỗi khi so giá trị raw với `amenity_map_value` là Q10.

### 6. Consumer phải sửa

Tên cell lấy từ `problem-analysis.md` H2. Cột "Hành vi thay thế" ghi theo phương án A.

| # | Đường dẫn | Cell | Thay đổi | Hành vi thay thế |
|---|---|---|---|---|
| C1 | `notebooks/NB_SLV_POI_ENTITY_NON_ENRICH.ipynb` (H2.1) | `b1entitybuild`: `SPEC.inputs["dict"]`, `build`, `_google`, `_partner` | Bỏ đọc `category_group` và năm cột ước tính (D-14, D-30). Bỏ `ConfigError` về thiếu `category_group` và về năm cột ước tính; bỏ `QualityGateError` về dòng active thiếu `category_group`. Bỏ bước suy `category_group` của partner (D-20). Khóa tra đổi sang giá trị map | Tra `primary_type` rồi từng phần tử `types_json` với dòng `gg_type`; tra `main_category` partner với dòng `enum`. Giữ `QualityGateError` khi giá trị map trùng. Không khớp vẫn về `other` như hiện hành. Bỏ cột `category_group` khỏi bảng đích |
| C2 | `notebooks/NB_SLV_POI_AMENITY.ipynb` (H2.3) | `d1amenmatch`: `FLAG_MATCH`, `TYPE_MATCH`, `JSON_MATCH` | Ba tập ghim không còn là điều kiện bắt buộc bằng nhau với từ điển (G7) | Tập cần khớp lấy từ bảng tra cứu theo `map_type`. Số phận từng tập là Q8 |
| C3 | cùng notebook | `d1amenbuild`: `SPEC.inputs["dict"]`, `build`, `resolve_condition`, `_partner_rows` | Bỏ `service_flags` (D-14) và `ConfigError` về kiểu `service_flags`, `amenity_en`. Bỏ `QualityGateError` "tập google phải bằng tập ghim". Điều kiện khớp không còn suy từ chuỗi `amenity_raw` | Google: khớp key lá theo dòng map. Partner: khớp theo dòng `enum`. Giữ `QualityGateError` khi một giá trị raw khớp nhiều dòng. Dòng không khớp: Q15. Các dòng `other` của D-29, D-33 không còn trong từ điển |
| C4 | `notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb` (H2.4) | `gilconst` (`DICT_FQ`), `gilmain` | Join đang dùng `amenity_raw`, `amenity_en`, `amenity_vi`, `service_flags` | Sửa theo cấu trúc mới rồi chạy lại (D-19). Cách khớp token legacy là Q16 |
| C5 | `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (H2.4) | `lgpconst`, `lgpmain` | Như C4 | Như C4 |
| C6 | `notebooks/NB_SETUP_INITIAL_DDL.ipynb` (H2.2, H2.5, H2.6) | `init_tables`, `init_seed_place_type`, `init_seed_amenity`, `init_seed_write`, `init_seed_ctrl` | DDL hai bảng đổi; seed ghi cứng và `MERGE` insert-only bị gỡ; cạnh ctrl đổi | DDL cho bảng bronze, bảng 1:1 và hai bảng tra cứu; không còn seed nội dung từ điển trong notebook |
| C7 | `notebooks/NB_CREATE_DDL.ipynb` (H2.2, H2.5, H2.8) | `NODE_EDGES`; cell kiểm tra ba cạnh `STD`; cell patch `category_group`; cell năm cột ước tính; cell `service_flags` | Các patch thêm cột đã bỏ không còn đúng | Patch chuyển cấu trúc cũ sang mới; cập nhật `NODE_EDGES` |
| C8 | `notebooks/NB_SETUP_POI_ENTITY.ipynb`, `notebooks/NB_SETUP_POI_AMENITY.ipynb` (H2.2, H2.5, H2.7) | `CREATE TABLE IF NOT EXISTS`, `MERGE` seed, ghi cạnh | Như C6 | Như C6 |
| C9 | `ctrl_mng_pipeline_config` (H2.2, H2.5) | hai cạnh `RECOMPUTE` trên `PL_VV_TRANS_SLV_TO_ENR_15M` | Phương án A: hai cạnh giữ tên nguồn. Thêm cạnh hoặc cấu hình cho bronze → 1:1 → bảng tra cứu | Hình thức cạnh mới và pipeline chứa chúng do Architect quyết theo `CTRL_TABLES_CONTEXT.md` |
| C10 | `tests/test_poi_entity_contract.py`, `tests/test_poi_amenity_contract.py`, `tests/test_initial_ddl_contract.py`, `tests/test_enr_poi_contract.py`, `tests/test_poi_media_amenity_contract.py`, `tests/test_legacy_gold_poi_init_contract.py`, `tests/test_gld_init_legacy_poi_sandbox_contract.py` (H2.9) | các assert về DDL, seed, cạnh, `"dict"` | Hợp đồng cũ bị ghim | Viết lại theo DDL, cạnh và guard mới |
| C11 | `lh_vv_silver.dbo.slv_poi_amenity` → `lh_vv_gold.dbo.gld_srv_poi_amenity` (`OUT_COLS`) → `apps.srv_poi_amenity` (H2.10) | bản 1-1 | Nhận thay đổi cột từ C3: `service_flags`, các cột nhãn, giá trị `amenity` | Theo Q6 và Q17. DDL PostgreSQL ở `sql/postgres/gld_srv_serve.pg.sql` đổi theo gold (`AGENTS.md` §7) |
| C12 | `lh_vv_gold.enr.gld_enr_poi_info` (H2.11) | notebook ghi bảng này | Nhận thay đổi cột từ `slv_poi_entity_non_enrich` (D-30) và `slv_poi_amenity` | Cột nào bị ảnh hưởng: fact chưa có, xem Q17 |
| C13 | API `GET /api/v1/pois/{poi_id}/amenities` | — | Có thay đổi (D-17) | Output ngoài phạm vi task |
| C14 | `docs/context/01_DATA_MODEL.md` §6, §6.1; `03_OPERATOR_GUIDE.md` (bảng grain, §2.9, §2.10); `mapping_gld_srv_poi_amenity.md`; `mapping_legacy_gold_to_gld_srv.md` §4; `CTRL_TABLES_CONTEXT.md`; `02_NAMING_CONVENTION.md` §1 | — | Mô tả seed, sửa tay, DROP rồi init lại, khóa cũ | Cập nhật ở task implement; trong task này chỉ sửa hai file nháp (D-02) |

### 7. Policy

- Portal: một bảng policy gộp mã và nhãn, mỗi dòng một `policy_code` × một `lang`, theo cùng cách với `amenity` (D-13); field có enum thật theo D-31, field không có enum theo D-24; các cột và khối đã bỏ theo D-15. Tên bảng và tên cột khóa chưa có trong quyết định: Q13.
- Đường sang Fabric: cùng pipeline, cùng công cụ, cùng luồng bronze → tầng 1:1 như amenity. Dừng ở tầng 1:1; không có bảng tra cứu và không có `amenity_map_source` cho policy, vì chưa có luồng Fabric nào đọc policy (H4.8).
- `gld_srv_poi_policy` chỉ là consumer tương lai của bảng 1:1 policy (D-26); không thiết kế ở đây.
- Phương án khác: chưa nạp policy sang Fabric cho tới khi có task `gld_srv_poi_policy`. Đề xuất vẫn nạp tới tầng 1:1 ngay, vì dùng chung pipeline và task sau không phải mở lại đường nạp. Lựa chọn nằm trong Q13.

### 8. Rủi ro và rollback

Rủi ro:

- R1. Phụ thuộc mới vào kết nối Fabric → PostgreSQL portal. Khi kết nối hỏng, bảng tra cứu giữ trạng thái cũ; luồng 15 phút vẫn chạy với từ điển cũ.
- R2. Dòng bị bỏ sót vì `updated_at` đến trễ (mục 4, điểm 6).
- R3. Người nhập portal tạo map trùng hoặc map tới `amenity_code` không tồn tại. Hiện hành lỗi này dừng node bằng `QualityGateError`; với dữ liệu do người dùng nhập, một dòng sai có thể dừng cả node `slv_poi_amenity` hoặc `slv_poi_entity_non_enrich`. Nơi chặn (portal, bước nạp bảng tra cứu, hay node) do Architect quyết.
- R4. Giá trị `amenity` và `business_sector` ở hạ nguồn đổi (D-18, D-28), nên khóa của `slv_poi_amenity` và `gld_srv_poi_amenity` (`problem-analysis.md` câu 31) đổi giá trị trong lần cutover.
- R5. Phạm vi partner chưa profile (F-09): thiết kế map cho các field ngoài `main_category` và `specialty_tags` chưa có bằng chứng (Q18).
- R6. Các ô "cần xác nhận" ở mục 2 chưa được kiểm tra trên tenant.

Rollback (phác thảo, cho task implement): giữ hai bảng từ điển cũ và notebook seed cho tới khi bản mới được đối chiếu (Q19); quay lại bằng cách trả `SPEC.inputs` và cạnh ctrl về bảng cũ rồi để luồng `RECOMPUTE` tính lại. Với task tài liệu này (D-02), rollback là hoàn tác thay đổi của hai file thiết kế.

## Dòng thay đổi

"Hành động cũ" lấy từ `problem-analysis.md` H1, H2. "Hành động mới" ghi theo phương án đề xuất và còn phụ thuộc câu hỏi được nêu.

| Bảng | Cột | Hành động cũ (đã land) | Hành động mới |
|---|---|---|---|
| `ref_dictionary_place_type` | toàn bảng | Seed ghi cứng, `MERGE` insert-only (H1.3) | Nạp từ tầng 1:1 theo lịch (D-16); hình thức theo Q5 |
| `ref_dictionary_place_type` | `source_name`, `place_type` | Khóa tra raw (H1.1) | Thay bằng giá trị map của `amenity_map_source` (D-04, D-25); tên cột do `--kind model` |
| `ref_dictionary_place_type` | `business_category`, `business_category_vi` | Nhãn dạng cột (H1.1) | Không còn là cột theo ngôn ngữ; nhãn theo dòng `lang` (D-10), chờ Q6 |
| `ref_dictionary_place_type` | `category_group` | Bắt buộc, có guard (H2.1) | Bỏ (D-30) |
| `ref_dictionary_place_type` | `range_low_min`, `range_high_min`, `avg_range_min`, `candidate_best_time_code`, `canonical_candidate` | Bắt buộc, có guard kiểu (H2.1) | Bỏ (D-14) |
| `ref_dictionary_amenities` | toàn bảng | Seed ghi cứng, `MERGE` insert-only (H1.3) | Nạp từ tầng 1:1 theo lịch (D-16); hình thức theo Q5 |
| `ref_dictionary_amenities` | `source_name`, `amenity_raw` | Khóa tra raw; điều kiện khớp suy từ chuỗi (H2.3) | Thay bằng giá trị map (D-04); google lưu key lá, chờ Q8 |
| `ref_dictionary_amenities` | `amenity`, `amenity_group` | Giá trị chuẩn (H1.2) | Thay bằng `amenity_code` (D-28) và mã nhóm của `amenity`; tên cột do `--kind model` |
| `ref_dictionary_amenities` | `amenity_en`, `amenity_vi` | Nhãn dạng cột (H1.2) | Không còn là cột theo ngôn ngữ (D-10), chờ Q6 |
| `ref_dictionary_amenities` | `service_flags` | Đọc và kiểm kiểu (H2.3) | Bỏ (D-14) |
| `ref_dictionary_amenities` | các dòng `business_sector = other` | Có trong seed | Không còn (D-29, D-33) |
| `slv_poi_entity_non_enrich` | `category_group` | Ghi từ từ điển, partner suy qua dòng google (H2.1) | Bỏ cột (D-30); bỏ bước suy (D-20) |
| `slv_poi_entity_non_enrich` | cột nhận từ năm cột ước tính (nếu có) | Chưa xác định trong các file được đọc | Chờ Q17 |
| `slv_poi_amenity` | `service_flags` | Ghi từ từ điển (H2.3) | Chờ Q17; đề xuất bỏ |
| `slv_poi_amenity` | `amenity`, `amenity_group`, `amenity_raw` | Ghi từ từ điển; nằm trong khóa bảng | Giá trị theo master mới (D-28); khóa do `--kind model` rà |
| `slv_poi_amenity` | `amenity_en`, `amenity_vi` | Ghi từ từ điển (H2.3) | Chờ Q6 |
| `gld_srv_poi_amenity`, `apps.srv_poi_amenity` | các cột 1-1 từ `slv_poi_amenity` | Bản 1-1 (H2.10) | Đổi theo `slv_poi_amenity` |
| `gld_enr_poi_info` | cột nhận từ hai bảng silver trên | Đọc trong cùng pipeline (H2.11) | Chờ Q17 |
| `gld_init_srv_poi_amenity` và bản init legacy của `gld_srv_poi_amenity` | toàn bảng | Chạy tay với từ điển cũ (H2.4) | Chạy lại theo amenity mới (D-19) |
| `ctrl_mng_pipeline_config` | hai cạnh từ điển `RECOMPUTE` | Nguồn là hai bảng seed (H2.2, H2.5) | Giữ tên nguồn nếu chọn phương án A; thêm cấu hình cho luồng nạp master (Architect) |

## ctrl_cfg_schema_registry

Không áp dụng. Các file được nêu trong author input không cho thấy dòng nào của `ctrl_cfg_schema_registry` gắn với hai bảng từ điển, và proposal không đề xuất `json_path` nào. Luồng nạp master có cần dòng registry hay không là Q20.

## Ràng buộc cho Architect

1. D-03 đến D-33 không đổi. Fabric không sinh khóa master (D-08); không dùng tiền tố `slv_pn_` cho master portal (D-05).
2. Bronze, silver, gold là ba lakehouse riêng; gold không đọc gold; phép join `amenity` với `amenity_map_source` nằm ở silver (`AGENTS.md` §7, D-04).
3. Bronze là raw chỉ append, không sửa (`02_NAMING_CONVENTION.md` §1).
4. Tầng 1:1 không có xử lý nghiệp vụ (D-16).
5. Portal không xóa cứng và luôn cập nhật `updated_at` (D-27); thiết kế không dựa vào tín hiệu xóa cứng.
6. Thêm hoặc sửa amenity, place type, map ở portal không được đòi hỏi sửa notebook hay DROP bảng trong Fabric (mục tiêu nghiệp vụ; G1, G7).
7. Capacity F16 dùng chung; `PL_VV_TRANS_SLV_TO_ENR_15M` chạy 15 phút một lần; SLA nguồn → phục vụ 30–60 phút (`AGENTS.md` §7).
8. Ngữ nghĩa bảng ctrl theo `CTRL_TABLES_CONTEXT.md`; thay đổi `ctrl_*` ngoài tài liệu đó cần bằng chứng và hành động của người dùng (`AGENTS.md` §7).
9. API chỉ đọc `apps.srv_poi_*`; DDL gold và `pk` của NodeSpec là hợp đồng (`AGENTS.md` §7). Output API ngoài phạm vi (D-17).
10. Architect còn phải quyết: chủ và nơi lưu watermark; thứ tự giữa pipeline master và pipeline 15 phút; ranh giới commit giữa bronze, tầng 1:1 và bảng tra cứu; xử lý `updated_at` trễ và phiên bản cùng mốc; nơi chặn dữ liệu map sai (R3); thứ tự cutover và điều kiện rollback.
11. `--kind model` còn phải quyết: cột và kiểu của ba bảng portal, ba bảng bronze, ba bảng 1:1 và hai bảng tra cứu; khóa nghiệp vụ của `amenity_map_source`; cột kỹ thuật của từng tầng; khóa mới của `slv_poi_amenity`.

## Câu hỏi

Mọi điểm chưa biết đều là câu hỏi cho người dùng, đánh số Q1 đến Q20 ở mục `## Câu hỏi cho người dùng` ngay dưới. Không có câu hỏi nào khác.

## Câu hỏi cho người dùng

Mỗi câu gồm: câu hỏi, mô tả, ví dụ, đề xuất.

**Q1. Công cụ nạp: Copy Data Activity hay Copy Job?**
- Mô tả: so sánh ở mục 2. Khác biệt chính là nơi giữ watermark (bảng ctrl của nền tảng hay nội bộ Copy Job) và việc nạp có nằm trong cùng pipeline với các bước sau hay không.
- Ví dụ: cần nạp lại từ một mốc cũ. Với Copy Data Activity, sửa dòng watermark ở ctrl rồi chạy lại. Với Copy Job, thao tác reset trên job.
- Đề xuất: Copy Data Activity trong một pipeline riêng. Trước khi chốt, kiểm tra trên tenant các ô "cần xác nhận" của mục 2.

**Q2. Tên bảng bronze và quy tắc đặt tên raw nạp bằng Copy.**
- Mô tả: `02_NAMING_CONVENTION.md` §1 không có quy tắc cho loại raw này. Cần chốt dạng tên và mã nguồn.
- Ví dụ: `brz_portal_amenity`, `brz_portal_amenity_map_source`; phương án khác theo dạng `partner_raw_data` là `portal_raw_amenity`.
- Đề xuất: dạng `brz_<nguồn>_<bảng nguồn>` với mã nguồn `portal`, ghi vào §1 với nhãn `[PROPOSED]` cho tới khi người dùng chốt.

**Q3. Tầng chép 1:1 của D-16 là gì và thực hiện bằng công cụ nào?**
- Mô tả: D-16 ghi "thêm một tầng Copy Data chép 1:1". Proposal hiểu đó là bảng silver L1 giữ trạng thái hiện tại của từng dòng portal. Có hai cách thực hiện: một Copy Data Activity thứ hai từ bronze sang silver, hoặc một notebook ghi theo khóa.
- Ví dụ: một dòng `amenity` được sửa nhãn hai lần; bronze có ba phiên bản, tầng 1:1 chỉ có phiên bản mới nhất.
- Đề xuất: bảng silver L1 trạng thái hiện tại; công cụ để Architect chọn sau khi xác nhận Copy Data Activity ghi kiểu upsert được vào bảng lakehouse trên tenant. Người dùng xác nhận cách hiểu "trạng thái hiện tại, không lịch sử".

**Q4. Tiền tố của ba bảng silver L1 chép từ portal.**
- Mô tả: D-05 cấm `slv_pn_`. `02_NAMING_CONVENTION.md` §1 đặt tiền tố L1 theo nguồn và đã có `slv_pm_` `[PROPOSED]` cho POI management. Chưa có mã nguồn cho database master của portal.
- Ví dụ: `slv_pt_amenity`, `slv_pt_amenity_map_source`.
- Đề xuất: `slv_pt_<bảng portal>` `[PROPOSED]`. Nếu database master chính là database POI management thì dùng `slv_pm_`; người dùng xác nhận.

**Q5. Hai bảng từ điển: giữ tên, thay bằng view, hay thay bằng bảng mới?**
- Mô tả: bốn phương án A–D ở mục 5. Bản nháp im lặng (G12).
- Ví dụ: với A, `SPEC.inputs["dict"]` vẫn là `ref_dictionary_amenities` nhưng cột đã đổi; với B, mọi cạnh và test đổi tên.
- Đề xuất: A, đồng thời sửa định nghĩa `ref_` ở `02_NAMING_CONVENTION.md` §1 để không còn nghĩa "sửa tay" cho hai bảng này.

**Q6. Nhãn theo ngôn ngữ ở `slv_poi_amenity` và hạ nguồn.**
- Mô tả: hiện có cột `amenity_en`, `amenity_vi` đi tới `gld_srv_poi_amenity` và `apps.srv_poi_amenity`. D-10 yêu cầu tối ưu cho số ngôn ngữ tăng. Ba hướng: giữ hai cột và thêm cột khi có ngôn ngữ mới; `slv_poi_amenity` chỉ mang mã, nhãn nằm ở một bảng theo `lang`; hoặc `slv_poi_amenity` thêm `lang` vào grain.
- Ví dụ: thêm một ngôn ngữ thứ tư. Hướng một phải đổi DDL ba bảng; hướng hai chỉ thêm dòng nhãn.
- Đề xuất: hướng hai (chỉ mang mã). Cách API lấy nhãn thuộc task API (D-17).

**Q7. Dòng `amenity` nào là place type?**
- Mô tả: D-03 gộp place type vào `amenity`; D-25 map bằng `enum` và `gg_type`. Chưa có quy tắc cho biết dòng nào là place type, và ngành nào không có field phân loại thì `gg_type` map vào đâu.
- Ví dụ: quy tắc theo `amenity_group_code` (nhóm `main_category` của ngành), hoặc một cột đánh dấu riêng trên `amenity`.
- Đề xuất: danh sách `amenity_group_code` là place type cho từng ngành, do người dùng nêu; `--kind model` ghi vào thiết kế. Không suy từ dữ liệu.

**Q8. `map_type` cho google và số phận ba tập ghim.**
- Mô tả: D-04 chỉ nêu `enum`, `gg_type`. Chưa có tên `map_type` cho key lá của `source_flags_json`, chưa nói điều kiện khớp có luôn là "key lá bằng `true`" hay không, và chưa nói `gg_type` có dùng để sinh amenity (nghĩa của `TYPE_MATCH`) hay chỉ để phân loại place type. Nội dung `JSON_MATCH` không có trong các file được đọc.
- Ví dụ: một dòng map `source = google`, `map_type` là tên cần chốt, `amenity_map_value` là key lá nêu ở D-04.
- Đề xuất: người dùng đặt tên `map_type` cho key lá và xác nhận điều kiện "bằng `true`"; `--kind model` đọc cell `d1amenmatch` để liệt kê từng phần tử của ba tập và đưa từng loại về một `map_type`. Loại nào không biểu diễn được bằng map thì hỏi lại.

**Q9. Có đối soát toàn bộ định kỳ bên cạnh incremental không?**
- Mô tả: mục 4, điểm 6. Incremental có thể bỏ sót dòng đến trễ.
- Ví dụ: một giao dịch portal gán `updated_at` lúc bắt đầu nhưng commit sau khi Fabric đã đọc qua mốc đó.
- Đề xuất: có, thêm một lần nạp toàn bộ theo chu kỳ thưa; chu kỳ do người dùng chọn sau khi có fact ở Q12.

**Q10. Chuẩn hóa chuỗi khi so giá trị raw với `amenity_map_value`.**
- Mô tả: hiện hành mỗi nhánh một kiểu: google place type so `lower(trim())`, partner place type so đúng chữ, partner amenity so `trim()` (H2.1, H2.3). Cần chốt portal lưu nguyên văn hay đã chuẩn hóa, và Fabric chuẩn hóa thế nào.
- Ví dụ: giá trị partner có khoảng trắng sau dấu `/` như ghi ở F-06; nếu portal lưu khác một khoảng trắng thì không khớp.
- Đề xuất: portal lưu nguyên văn enum của JSON (D-04); Fabric giữ kiểu chuẩn hóa hiện hành của từng nhánh.

**Q11. `deleted_at` và hành vi khi một dòng thành `is_active = false`.**
- Mô tả: bản nháp có `deleted_at` (`amenity_design.md` §3); D-03 thêm `is_active`; D-27 không xóa cứng. Cần chốt có giữ cả hai cột không, và dòng đã ghi ở `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity` xử lý thế nào (`problem-analysis.md` câu 30).
- Ví dụ: portal tắt một amenity; ở lần tính lại kế tiếp các dòng POI của amenity đó biến mất, hoặc ở lại.
- Đề xuất: chỉ dùng `is_active` làm tín hiệu ngừng dùng; dòng hạ nguồn biến mất ở lần `RECOMPUTE` kế tiếp, không cần DROP bảng. Cơ chế xóa lan tới gold và `apps` do Architect quyết.

**Q12. Fact về database portal (cần đội portal trả lời, không đoán).**
- Mô tả: cần ba fact: (a) `updated_at` được gán lúc nào trong giao dịch và theo múi giờ nào; (b) sửa nhãn một `lang` thì `updated_at` đổi ở dòng `lang` đó hay ở mọi dòng cùng `amenity_id`; (c) đường mạng từ Fabric tới PostgreSQL master (có cần gateway không).
- Ví dụ: nếu (a) là lúc bắt đầu giao dịch thì cần khoảng chồng lấn ở Q9.
- Đề xuất: hỏi đội portal và ghi câu trả lời thành quyết định trước phase Architect.

**Q13. Bảng policy gộp: tên, khóa, và có nạp sang Fabric ngay không?**
- Mô tả: D-13 gộp bốn bảng nháp theo cách của `amenity` nhưng không nêu tên bảng, tên cột ID, tên cột băm. D-31 nêu `group_policy_code`, `policy_code`.
- Ví dụ: bảng `policy`, khóa (`policy_id`, `lang`), cột băm `policy_hash` tính theo cùng kiểu với `amenity_hash`.
- Đề xuất: đúng như ví dụ; nạp sang Fabric tới tầng 1:1 ngay trong cùng pipeline, dừng ở đó cho tới task `gld_srv_poi_policy`.

**Q14. Tra map partner có lọc theo `business_sector` của POI không?**
- Mô tả: nhánh partner hiện không lọc theo ngành (H2.3). `amenity_code` mới chứa ngành (D-28), nên cùng một chữ enum ở hai ngành là hai mã. F-08 cho thấy POI `event` mang giá trị của `f_n_b`; F-05 cho thấy 98 POI có `business_sector` NULL.
- Ví dụ: POI ngành `event` mang một `specialty_tags` thuộc `f_n_b`: nếu lọc theo ngành thì không khớp; nếu không lọc thì khớp mã của `f_n_b`.
- Đề xuất: lọc theo ngành của POI; POI ngành NULL coi như không khớp. Fact cần trước khi chốt: trong 11 file JSON có chữ enum nào xuất hiện ở hai ngành không (đếm trên JSON, là kiểm tra tài liệu, do `--kind model` làm).

**Q15. Giá trị raw không có dòng map.**
- Mô tả: hiện hành nhãn partner không khớp vẫn ghi vào `slv_poi_amenity` với các cột nhãn NULL (H2.3). D-32 bỏ 7 giá trị khỏi master và không map.
- Ví dụ: POI mang một trong 7 giá trị của D-32: ghi một dòng không có mã, hoặc không ghi dòng nào.
- Đề xuất: không ghi dòng không có `amenity_code`; đếm số giá trị không khớp ở log để người vận hành biết cần thêm map.

**Q16. Hai notebook init legacy khớp token theo gì?**
- Mô tả: hiện khớp token với `amenity_raw` hoặc `amenity_en` hoặc `amenity_vi` (H2.4). Với cấu trúc mới, nhãn nằm theo dòng `lang`.
- Ví dụ: token legacy là một nhãn tiếng Việt: chỉ khớp được nếu notebook còn so với nhãn `lang = vi`.
- Đề xuất: khớp với `amenity_map_value` và với nhãn `en`, `vi` đọc từ bảng 1:1 của `amenity`, giữ đúng ba cách khớp hiện hành.

**Q17. Các cột đã bỏ ở từ điển (D-14) có bỏ luôn ở hạ nguồn không?**
- Mô tả: D-30 đã nói rõ cho `category_group`. D-14 chỉ nói về từ điển. Chưa có fact: `slv_poi_entity_non_enrich` và `gld_enr_poi_info` đang ghi cột nào lấy từ năm cột ước tính và `category_group`; `service_flags` đang có ở `slv_poi_amenity`, `gld_srv_poi_amenity`, `apps.srv_poi_amenity`.
- Ví dụ: nếu `gld_enr_poi_info` đang đọc một cột ước tính từ `slv_poi_entity_non_enrich` thì bỏ cột ở silver làm notebook gold lỗi.
- Đề xuất: bỏ xuyên suốt chuỗi. Probe trước khi chốt: grep sáu tên cột của D-14 và `category_group` trong `notebooks/`, `sql/`, `tests/`, `services/` và liệt kê nơi dùng.

**Q18. Phạm vi field partner được map trong lần implement đầu.**
- Mô tả: luồng hiện hành chỉ đọc `main_category` và `specialty_tags`; master có nhiều field hơn (D-21). F-09: các field partner khác chưa được profile.
- Ví dụ: mở rộng sang `general_amenities` cần biết giá trị thật trong dữ liệu có là enum JSON không.
- Đề xuất: lần đầu giữ hai field hiện hành. Mở rộng sau khi chạy probe liệt kê giá trị phân biệt của từng field trong `amentities` của `slv_pn_business_service_i18ns` (`locale = vi`) và so với enum JSON.

**Q19. Nguồn dữ liệu ban đầu cho map google và cách cutover.**
- Mô tả: script D-23 chỉ đọc 11 file JSON, nên chỉ sinh được `amenity` và map `partner`. Các dòng `google` (key lá và `gg_type`) hiện chỉ có trong seed của hai bảng từ điển; D-11, D-29, D-33 đã xử lý riêng ngành `other`. Chưa có quyết định: các dòng google của những ngành còn lại được chuyển vào `amenity_map_source` bằng cách nào, và mỗi dòng trỏ tới `amenity_code` nào. Cùng lúc cần chốt cutover một lần hay chạy song song.
- Ví dụ: một dòng `gg_type` hiện trỏ tới một `business_category` của seed; trong master mới nó phải trỏ tới một `amenity_code` có sẵn từ JSON, hoặc portal phải tạo dòng `amenity` mới cho nó.
- Đề xuất: một bảng đối chiếu do người dùng duyệt (dòng google hiện hành → `amenity_code` đích), nạp một lần cùng script D-23; chạy song song bảng cũ và mới, đối chiếu kết quả `slv_poi_entity_non_enrich` và `slv_poi_amenity`, rồi mới chuyển consumer.

**Q20. Luồng nạp master có cần dòng trong `ctrl_cfg_schema_registry` và cạnh mới trong `ctrl_mng_pipeline_config` không?**
- Mô tả: các file được đọc không cho thấy vai trò của `ctrl_cfg_schema_registry` với bảng nạp bằng Copy. Proposal không tự đặt `json_path` hay dòng registry.
- Ví dụ: nếu mapping cột của Copy Data Activity phải lấy từ registry thì cần thêm dòng cho từng cột của ba bảng portal.
- Đề xuất: mapping cột khai báo trong pipeline, không thêm dòng registry; Architect xác nhận theo `CTRL_TABLES_CONTEXT.md`. Nếu người dùng muốn mapping nằm ở registry, nêu rõ để `--kind model` liệt kê dòng.
