## Manifest

Model: `gpt-5.6-sol` · reasoning: `medium`

Reviewers: `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer` · risk gate: completed

## Gate verdict

`FIX_REQUIRED`

## P0/P1 findings

- `GATE-001` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:389` — Repair không kiểm tra gold-flow lock, nên gold pipeline có thể đọc hỗn hợp snapshot trong chuỗi CRTAS. Fix: fail closed khi gold-flow lock khác `NULL`, rồi kiểm tra lại sau khi lấy partner lock và trước write đầu tiên.
- `GATE-002` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:247` — Nhánh `DONE` chạy trước kiểm tra history và pinned-content equality, nên có thể chấp nhận foreign commit sai dữ liệu. Fix: trước `DONE`, xác minh repair-chain ownership, key uniqueness và `exceptAll` hai chiều với pinned expected frame.
- `GATE-003` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:389` — `acquire_lock()` nằm ngoài `try/finally`, nên lỗi ownership read sau UPDATE có thể để lại lock mắc kẹt. Fix: đưa acquisition vào cleanup scope và release theo chính `exec_id`.
- `GATE-004` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:169` — `SELECT * ... collect()` materialize toàn bộ bảng trên driver, có nguy cơ OOM khi plan hoặc post-check. Fix: dùng distributed full-row decoding action nhưng chỉ trả kết quả giới hạn về driver.
- `GATE-005` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:299` — `coalesce(1)` ép mọi CRTAS thành single-partition write, gây bottleneck hoặc OOM trên F16. Fix: giữ source parallelism hoặc chọn partition count có giới hạn dựa trên evidence.
- `GATE-006` · P1 · `notebooks/NB_SETUP_PN_PRODUCT_TS.ipynb:376` — Registry gate chỉ kiểm tra tổng 18 dòng, nên một key thiếu và một key trùng vẫn có thể pass. Fix: so sánh chính xác multiset chín bảng × hai cột và từ chối duplicate/missing key.

P2: 3 · P3: 1

Probe: không cần; sáu P1 được xác lập trực tiếp từ implementation.
