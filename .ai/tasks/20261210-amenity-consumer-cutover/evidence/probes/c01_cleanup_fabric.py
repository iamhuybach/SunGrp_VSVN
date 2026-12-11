# c01 (dọn, runbook 10.0): xoá item Fabric NB_SETUP_GLD_INIT_LEGACY_POI (đã gộp vào NB_SETUP_LEGACY_GOLD_POI, D-12;
# file repo đã xoá). Chạy trong notebook PySpark ở workspace sgr_visitvn_dev. Không đụng bảng nào.
# Chạy lại khi item đã mất: không đổi gì. Dán dòng "C01_RESULT" cho Main.
# Rollback: item cũ lấy lại từ Git, commit 04a827c (notebooks/NB_SETUP_GLD_INIT_LEGACY_POI.ipynb), import lại vào workspace.
import json

OLD_ITEM = "NB_SETUP_GLD_INIT_LEGACY_POI"
KEEP_ITEM = "NB_SETUP_LEGACY_GOLD_POI"
out = {}


def exists(name):
    try:
        notebookutils.notebook.get(name)
        return True
    except Exception:
        return False


out["keep_exists"] = exists(KEEP_ITEM)
out["old_exists_before"] = exists(OLD_ITEM)
if not out["keep_exists"]:
    out["status"] = "STOP: không thấy NB_SETUP_LEGACY_GOLD_POI, không xoá item cũ"
elif out["old_exists_before"]:
    notebookutils.notebook.delete(OLD_ITEM)
    out["old_exists_after"] = exists(OLD_ITEM)
    out["status"] = "FAIL" if out["old_exists_after"] else "DELETED"
else:
    out["status"] = "ALREADY_ABSENT"
print("C01_RESULT " + json.dumps(out, ensure_ascii=False))
