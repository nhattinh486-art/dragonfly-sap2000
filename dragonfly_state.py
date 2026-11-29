"""CLI helper to update the live Dragonfly side-pane board state."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

WORKSPACE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(WORKSPACE, ".dragonfly_state.json")


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _load() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "job_name": "Dragonfly SAP2000",
        "status": "running",
        "started_at": _now(),
        "finished_at": None,
        "agents": {
            "coordinator": {"status": "done", "task": "Điều phối Dragonfly", "detail": ""},
            "sap-input-analyst": {"status": "idle", "task": "Chờ phân tích đầu vào", "detail": ""},
            "sap-data-engineer": {"status": "idle", "task": "Chờ chuẩn hóa số liệu", "detail": ""},
            "sap-modeler": {"status": "idle", "task": "Chờ dựng hình SAP2000", "detail": ""},
            "sap-load-engineer": {"status": "idle", "task": "Chờ gán tải & tổ hợp", "detail": ""},
            "sap-analyzer-designer": {"status": "idle", "task": "Chờ phân tích & xuất Excel", "detail": ""},
            "sap-qa-verifier": {"status": "idle", "task": "Chờ thẩm tra độc lập", "detail": ""},
        },
        "feed": [],
    }


def _save(state: dict) -> None:
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: dragonfly_state.py [start|agent|msg|finish|reset] ...")
        sys.exit(1)

    cmd = sys.argv[1].lower()
    if cmd == "reset":
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        return

    if cmd == "start":
        job = sys.argv[2] if len(sys.argv) > 2 else "Phiên tự động hóa SAP2000"
        state = {
            "job_name": job,
            "status": "running",
            "started_at": _now(),
            "finished_at": None,
            "agents": {
                "coordinator": {"status": "done", "task": f"Điều phối: {job}", "detail": "Đã kích hoạt qua /dragonfly."},
                "sap-input-analyst": {"status": "idle", "task": "Chờ phân tích đầu vào", "detail": ""},
                "sap-data-engineer": {"status": "idle", "task": "Chờ chuẩn hóa số liệu", "detail": ""},
                "sap-modeler": {"status": "idle", "task": "Chờ dựng hình SAP2000", "detail": ""},
                "sap-load-engineer": {"status": "idle", "task": "Chờ gán tải & tổ hợp", "detail": ""},
                "sap-analyzer-designer": {"status": "idle", "task": "Chờ phân tích & xuất Excel", "detail": ""},
                "sap-qa-verifier": {"status": "idle", "task": "Chờ thẩm tra độc lập", "detail": ""},
            },
            "feed": [{"time": _now(), "from": "coordinator", "to": "all", "text": f"Khởi chạy /dragonfly: {job}"}],
        }
        _save(state)
        return

    state = _load()
    if cmd == "agent" and len(sys.argv) >= 4:
        aid = sys.argv[2]
        st = sys.argv[3]
        task = sys.argv[4] if len(sys.argv) > 4 else state["agents"].get(aid, {}).get("task", "")
        detail = sys.argv[5] if len(sys.argv) > 5 else state["agents"].get(aid, {}).get("detail", "")
        state["agents"][aid] = {"status": st, "task": task, "detail": detail}
        _save(state)
    elif cmd == "msg" and len(sys.argv) >= 5:
        state["feed"].append({"time": _now(), "from": sys.argv[2], "to": sys.argv[3], "text": sys.argv[4]})
        _save(state)
    elif cmd == "finish":
        summary = sys.argv[2] if len(sys.argv) > 2 else "Hoàn tất toàn bộ 6 giai đoạn SAP2000."
        state["status"] = "done"
        state["finished_at"] = _now()
        state["feed"].append({"time": _now(), "from": "coordinator", "to": "user", "text": summary})
        _save(state)


if __name__ == "__main__":
    main()
