# Quyết định

## Quyết định hiện hành

| ID | Chủ đề | Quyết định hiện hành | Nguồn (mục) | Ngày |
|---|---|---|---|---|
| D-EX-ARCH | Model architect | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: architect lane of this task. `models.architect.expected` và `models.architect.effort` giữ mặc định. | Yêu cầu người dùng, EX-ARCH | 2026-12-02 |
| D-EX-AUTHOR | Model author | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: author lane for analysis, model, and runbook of this task. `models.author.expected` và `models.author.effort` giữ mặc định. | Yêu cầu người dùng, EX-AUTHOR | 2026-12-02 |
| D-EX-PROPOSAL | Model proposal | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: proposal lane of this task. `models.author_proposal.expected` và `models.author_proposal.effort` giữ mặc định. | Yêu cầu người dùng, EX-PROPOSAL | 2026-12-02 |
| D-EX-MAIN | Model Main implement | `claude-opus-5-5`, effort `high`, runtime `claude-code`. Phạm vi: implementation and remediation of this task; Grok 4.7 does not write source. Phiên kế hoạch này ghi `models.main.actual: grok-4.7` và không sửa notebook, DDL, pipeline, SQL, schema. | Yêu cầu người dùng, EX-MAIN | 2026-12-02 |
| D-EX-REVIEW | Model review | `claude-fable-5-2`, effort `medium`, runtime `claude-code-extension`. Phạm vi: review lane of this task. `models.review.expected` và `models.review.effort` giữ mặc định. Khi tới review, nếu `run-gate` không chạy được model và effort này trên runtime đã ghi thì dừng; không đổi sang `gpt-5.6-sol` và không sửa `scripts/`. | Yêu cầu người dùng, EX-REVIEW | 2026-12-02 |
| D-DRAFT | Hướng nháp master data | Chưa chấp nhận. Bản nháp tại `docs/context/master-data-amentity/` chỉ là đầu vào để Author và Architect tranh luận, gồm tách hay gom bảng, phạm vi policy, tên `amenity_raw`, và Copy Data Activity. | Yêu cầu người dùng | 2026-12-02 |
| D-PROPOSAL | Phương án C | Chưa chấp nhận toàn bộ. Phần CDC trong `proposal.md` bị `D-COPY` thay. Phần gom bảng trên Portal và giữ hai bảng `ref_dictionary_*` vẫn chờ. | proposal.md ## Giải pháp đề xuất; D-COPY | 2026-12-02 |
| D-MODEL | Model design | Đã thiết kế lại theo `D-COPY` trong `model-design.md`. Chưa chấp nhận nội dung. Data đúng gửi sau, không chặn model này. | model-design.md ## Scope; D-COPY | 2026-12-02 |
| D-ARCH | Kiến trúc | Chưa PASS. Vòng architect = 1. Phiên này chỉ thiết kế model. Vòng 2 chưa gọi. | architecture.md; D-MODEL | 2026-12-02 |
| D-COPY | Đường tích hợp | Giữ Copy Data Activity. Master data amenity không chạy realtime hay NRT. Chạy hàng ngày copy data là đủ. | Người dùng, 2026-12-02 | 2026-12-02 |
| D-OLD-DATA | Data cũ | Không phân tích data cũ. Người dùng sẽ cung cấp lại để có phần data đúng. P1, P2, P3, P5 không chạy. P4 không dùng làm căn cứ thiết kế. | Người dùng, 2026-12-02 | 2026-12-02 |
| D-CANCEL | Hủy task | Người dùng hủy task này ngày 2026-12-04. Không có quyết định thiết kế nào được chấp nhận. Không implement. | Người dùng, 2026-12-04 | 2026-12-04 |

Sửa dòng tại chỗ khi quyết định đổi. Chi tiết ghi thêm ở `## Lịch sử quyết định`.

## Giả định còn lại

- Không có.

## Sai lệch so với kiến trúc

- Không có.

## Xử lý findings

| Finding ID | Severity | Quyết định | Lý do / bằng chứng | Backlog |
|---|---|---|---|---|

Giá trị quyết định hợp lệ: `fixed`, `accepted-risk`, `rejected-false-positive`, `backlog`.

## Quyết định của người dùng

- 2026-12-02: chấp nhận năm exception model trong `task-state.yaml` (`EX-ARCH`, `EX-AUTHOR`, `EX-PROPOSAL`, `EX-MAIN`, `EX-REVIEW`).
- Chưa chấp nhận hướng thiết kế nháp, toàn bộ proposal, hay model.
- 2026-12-02, nguyên văn: "Không cần phân tích phần data cũ. Tôi sẽ cung cấp lại để có phần data đúng".
- 2026-12-02, nguyên văn: "Giữ phương án copy data vì Master Data amenity không cần chạy realtime hay nrt. Chạy hàng ngày copy data là đủ".
- 2026-12-02, nguyên văn: "Thiết kế phần model trước đi, tôi sẽ gửi data sau khi xong hết phần model".
- 2026-12-04: hủy task. Không chấp nhận proposal hay model.

## Lịch sử quyết định

- 2026-12-02: ghi nguyên văn các khối exception người dùng đã duyệt.
- 2026-12-02: `proposal.md` và `model-design.md` đã có. `D-PROPOSAL` và `D-MODEL` ở trạng thái chờ, chưa phải quyết định đã chấp nhận.
- 2026-12-02: Architect `EVIDENCE_REQUIRED`. P4 local: 5 enum key trùng giữa các sector (`facilities_and_services`, `no_show_penalty`, `prohibited_items`); 0 cặp chỉ khác khoảng trắng. Không suy ra rule khớp của N6/N7 từ kết quả này.
- 2026-12-02: người dùng chốt `D-COPY` và `D-OLD-DATA`. P1, P2, P3, P5 không chạy. Vòng architect thứ 2 chưa gọi.
- 2026-12-04: người dùng hủy task. Trạng thái chuyển sang `blocked`. Không implement.

```text
id: EX-ARCH
kind: model_override
role: architect
model: claude-fable-5-2
effort: medium
runtime: claude-code-extension
approved_by: user
approved_on: '2026-12-02'
scope: architect lane of this task

id: EX-AUTHOR
kind: model_override
role: author
model: claude-fable-5-2
effort: medium
runtime: claude-code-extension
approved_by: user
approved_on: '2026-12-02'
scope: author lane for analysis, model, and runbook of this task

id: EX-PROPOSAL
kind: model_override
role: author_proposal
model: claude-fable-5-2
effort: medium
runtime: claude-code-extension
approved_by: user
approved_on: '2026-12-02'
scope: proposal lane of this task

id: EX-MAIN
kind: model_override
role: main
model: claude-opus-5-5
effort: high
runtime: claude-code
approved_by: user
approved_on: '2026-12-02'
scope: implementation and remediation of this task; Grok 4.7 does not write source

id: EX-REVIEW
kind: model_override
role: review
model: claude-fable-5-2
effort: medium
runtime: claude-code-extension
approved_by: user
approved_on: '2026-12-02'
scope: review lane of this task
```
