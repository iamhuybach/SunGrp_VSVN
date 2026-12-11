# Review vòng 4 — 20261210-amenity-consumer-cutover

## 1. Model và reviewer
- Lane: EX-REVIEW, `claude-fable-5-2`, effort `medium`, Claude Code (Codex hết quota tới 2026-12-11 01:51). Vòng 4 do người dùng duyệt (`second_extra_round_approved_on`).
- Specialist: `sql-data-reviewer` PASS (GATE-201 resolved), `state-correctness-reviewer` PASS (GATE-202 resolved), `spark-runtime-reviewer` PASS (không hồi quy). `risk-gate` PASS.
- Phạm vi: finding vòng 3 + diff vòng 3 -> 4 của `notebooks/NB_SETUP_LEGACY_GOLD_POI.ipynb` (claim clause media, pin RUN, `DICT` pin từ điển) và test. Repo không đổi trong lúc review.

## 2. Verdict
`PASS`

## 3. P0/P1
Không còn. GATE-201 closed: dòng pipeline đã xoá mềm không khớp nhánh nào, giữ `deleted_at`; Copy Job, PostgreSQL và API tiếp tục ẩn nó. GATE-202 closed: RUN dừng trước khoá và mọi ghi nếu `p_pin_json` thiếu; từ điển đọc một lần tại pin.

## 4. P2/P3
6 (sau gộp trùng): `DICT` lazy — dữ liệu của pin từ điển bị vacuum thì lỗi ở stage info sau MERGE map (fail-closed, cần PLAN mới; đề xuất `DICT.count()` trước khoá); `DICT` không unpersist; p06 chỉ có nghĩa trước RUN D-12 đầu mỗi đích; `gone` có thể xoá mềm dòng media đã claim khi rời nguồn legacy (pipeline tự lành ở MATCHED kế tiếp; PLAN báo `media.soft_delete_n`); còn lại là ghi chú.

## 5. Điều kiện runtime
1. Chạy p06 trước RUN D-12 đầu, lưu kết quả; khác 0 thì dừng, người dùng quyết.
2. RUN dùng nguyên object `pins` của PLAN; chạy lại sau lỗi dùng cùng `p_pin_json`.
3. Main kiểm `media.soft_delete_n` ở mọi PLAN; khác 0 phải giải thích trước RUN.
4. Ghi P2/P3 vào `decision.md` (backlog).
