# Probe B-1: đọc định nghĩa Copy Job trên Fabric DEV (chỉ đọc).
# Môi trường: Fabric DEV, workspace sgr_visitvn_dev. Chạy trong một notebook PySpark tạm (không lưu vào repo).
# Điều kiện: người chạy có quyền đọc item Copy Job trong workspace. Không cần dừng/bật Copy Job.
# Quyết định cần giải: B-1 của D-13 (D-15: Copy Job phải map theo tên cột, nếu không thì DỪNG).
# Kết quả: dán toàn bộ output vào .ai/tasks/20261213-serving-api-copy-job/evidence/results/b1_copy_job.json
# Bảo mật: script che mọi khoá liên quan tới kết nối/credential (connection, server, host, database, password,
#   secret, token, key, uri, url, endpoint, account, user). Kiểm lại output trước khi lưu: không được có
#   connection string, host, tên tài khoản cá nhân hay secret. Thấy thì thay bằng "<redacted>".
import base64
import json
import re

import sempy.fabric as fabric

WORKSPACE = "sgr_visitvn_dev"
TABLES = ("srv_poi_info", "srv_poi_multi_lang", "srv_poi_amenity")
REDACT = re.compile(r"(connection|server|host|database|password|secret|token|credential|(^|_)key$|keyvault|uri$|url$|"
                    r"endpoint|account|user|tenant|principal)", re.I)

ws_id = fabric.resolve_workspace_id(WORKSPACE)
client = fabric.FabricRestClient()


def redact(node):
    if isinstance(node, dict):
        return {k: ("<redacted>" if REDACT.search(k) and not isinstance(v, (dict, list)) else redact(v))
                for k, v in node.items()}
    if isinstance(node, list):
        return [redact(v) for v in node]
    return node


items = client.get(f"v1/workspaces/{ws_id}/items?type=CopyJob").json().get("value", [])
out = {"workspace": WORKSPACE, "copy_jobs": []}
for it in items:
    job = {"displayName": it.get("displayName"), "id": it.get("id"), "parts": {}}
    resp = client.post(f"v1/workspaces/{ws_id}/items/{it['id']}/getDefinition")
    if resp.status_code == 202:  # long-running: lấy kết quả qua Location
        job["note"] = "getDefinition trả 202; chạy lại ô này sau vài giây hoặc lấy định nghĩa qua UI (checklist mục 3)"
        out["copy_jobs"].append(job)
        continue
    for part in resp.json().get("definition", {}).get("parts", []):
        raw = base64.b64decode(part["payload"]).decode("utf-8")
        try:
            body = redact(json.loads(raw))
        except ValueError:
            body = "<non-json part, not printed>"
        job["parts"][part["path"]] = body
    text = json.dumps(job["parts"], ensure_ascii=False)
    job["mentions"] = {t: (t in text) for t in TABLES}
    out["copy_jobs"].append(job)

print(json.dumps(out, ensure_ascii=False, indent=2))
