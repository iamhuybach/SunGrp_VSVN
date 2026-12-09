## Model và reviewer manifest

Model `gpt-5.6-sol`, reasoning `medium`: khớp. Đã chạy độc lập `state-correctness-reviewer`, `spark-runtime-reviewer`, `sql-data-reviewer`, `fabric-pipeline-reviewer`; `risk-gate` đã hoàn tất.

## Gate verdict

`EVIDENCE_REQUIRED`

## P0/P1

| ID | Severity | File:line | Failure | Fix |
|---|---|---|---|---|
| STATE-001 | P1 | `sql/portal/patch_pm_updated_at_trigger.pg.sql:40` | `now()` lấy thời điểm bắt đầu transaction, nên transaction dài hơn cửa sổ CDC 10 phút có thể commit muộn với `updated_at` cũ và bị bỏ sót vô hạn. | Chứng minh timeout transaction của Portal BE khác `0` và dưới 10 phút, hoặc dùng CDC theo commit order/cưỡng chế giới hạn transaction; chỉ đổi sang `clock_timestamp()` chưa đủ. |
| SPARK-001 | P1 | `notebooks/NB_SLV_REF_DICTIONARY_AMENITIES.ipynb:61`; `tests/test_pm_master_ingest_contract.py:421` | Diff được cung cấp không chứa thay đổi notebook và chưa có kết quả test, nên chưa thể xác nhận tie-break `_h DESC` thực sự đóng GATE-004. | Cung cấp unified diff notebook so với bản trước fix, kết quả targeted pytest đạt, và xác nhận đúng revision đó đã deploy lên Fabric. |

P2/P3: `0/0`.

Probe: chạy bằng Portal BE connection truy vấn `transaction_timeout` và `idle_in_transaction_session_timeout`, thực hiện rollback timing probe; đồng thời cung cấp notebook diff và kết quả `pytest tests/test_pm_master_ingest_contract.py::test_dict_dedup_tie_break_deterministic -q` đạt.
