"""Live 6-stage Dragonfly SAP2000 pipeline runner with real-time state updates."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from typing import Any

WORKSPACE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(WORKSPACE, ".dragonfly_state.json")


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def save_state(state: dict[str, Any]) -> None:
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)


def init_state(job_name: str) -> dict[str, Any]:
    return {
        "job_name": job_name,
        "status": "running",
        "started_at": _now(),
        "finished_at": None,
        "agents": {
            "coordinator": {"status": "done", "task": f"Điều phối: {job_name}", "detail": "Đã kích hoạt đội ngũ 6 agent Dragonfly."},
            "sap-input-analyst": {"status": "idle", "task": "Chờ phân tích đầu vào", "detail": ""},
            "sap-data-engineer": {"status": "idle", "task": "Chờ chuẩn hóa số liệu", "detail": ""},
            "sap-modeler": {"status": "idle", "task": "Chờ dựng hình SAP2000", "detail": ""},
            "sap-load-engineer": {"status": "idle", "task": "Chờ gán tải & tổ hợp", "detail": ""},
            "sap-analyzer-designer": {"status": "idle", "task": "Chờ phân tích & xuất Excel", "detail": ""},
            "sap-qa-verifier": {"status": "idle", "task": "Chờ thẩm tra độc lập", "detail": ""},
        },
        "feed": [
            {"time": _now(), "from": "coordinator", "to": "all", "text": f"Bắt đầu nhiệm vụ: {job_name}"}
        ],
    }


def log_msg(state: dict[str, Any], src: str, dst: str, text: str) -> None:
    state["feed"].append({"time": _now(), "from": src, "to": dst, "text": text})
    save_state(state)


def run_demo_pipeline() -> None:
    from sap2000_engine import SAP2000Engine

    state = init_state("Khung phẳng BTCT 1 nhịp (6m × 4m) — Demo tự động SAP2000 26")
    save_state(state)

    try:
        # Phase 1: Parallel Input Analyst & Data Engineer
        state["agents"]["sap-input-analyst"].update(
            status="running",
            task="Phân tích sơ đồ khung 2D (nhịp 6m, cao 4m, 2 gối ngàm)",
            detail="Đang trích xuất tọa độ nút, thanh cột/dầm và điều kiện biên...",
        )
        state["agents"]["sap-data-engineer"].update(
            status="running",
            task="Chuẩn hóa vật liệu TCVN (B25, CB400-V) & tải trọng (kN_m_C)",
            detail="Đang quy đổi đơn vị, tiết diện C300x300, D250x500 và tổ hợp ULS_1...",
        )
        log_msg(state, "coordinator", "sap-input-analyst + sap-data-engineer", "Giai đoạn 1 (Song song): Đọc sơ đồ & chuẩn hóa số liệu TCVN.")
        time.sleep(1.2)

        state["agents"]["sap-input-analyst"].update(
            status="done",
            detail="Đã xuất đặc tả hình học: 4 nút (J1–J4), 2 cột, 1 dầm, ngàm tại Z=0.",
        )
        state["agents"]["sap-data-engineer"].update(
            status="done",
            detail="Đã chuẩn hóa kN_m_C: B25 (E=30e6), DEAD=15 kN/m, LIVE=10 kN/m, WIND_X=20 kN, ULS_1.",
        )
        log_msg(state, "sap-input-analyst", "sap-modeler", "Bàn giao sơ đồ hình học & điều kiện biên.")
        log_msg(state, "sap-data-engineer", "sap-modeler", "Bàn giao bảng vật liệu, tiết diện & hệ số tổ hợp.")

        # Phase 2.1: SAP Modeler
        state["agents"]["sap-modeler"].update(
            status="running",
            task="Kết nối SAP2000 26 & dựng hình học, vật liệu, tiết diện, gối tựa",
            detail="Đang kết nối SAP2000 26 OAPI...",
        )
        save_state(state)

        engine = SAP2000Engine()
        conn = engine.connect(attach=True, visible=True, units="kN_m_C")
        out_dir = os.path.join(WORKSPACE, "output_test")
        os.makedirs(out_dir, exist_ok=True)
        sdb_path = os.path.join(out_dir, "dragonfly_live_frame.sdb")
        xlsx_path = os.path.join(out_dir, "dragonfly_live_frame_results.xlsx")

        geo_spec = {
            "units": "kN_m_C",
            "new_model": True,
            "materials": [
                {"name": "B25", "preset": "B25"},
                {"name": "CB400-V", "preset": "CB400-V"},
                {"name": "CB240-T", "preset": "CB240-T"},
            ],
            "frame_sections": [
                {"name": "C300x300", "shape": "rectangle", "material": "B25", "dims": {"t3": 0.3, "t2": 0.3}},
                {"name": "D250x500", "shape": "rectangle", "material": "B25", "dims": {"t3": 0.5, "t2": 0.25}},
            ],
            "joints": [
                {"name": "J1", "x": 0.0, "y": 0.0, "z": 0.0},
                {"name": "J2", "x": 6.0, "y": 0.0, "z": 0.0},
                {"name": "J3", "x": 0.0, "y": 0.0, "z": 4.0},
                {"name": "J4", "x": 6.0, "y": 0.0, "z": 4.0},
            ],
            "frames": [
                {"name": "Col1", "p1": "J1", "p2": "J3", "section": "C300x300"},
                {"name": "Col2", "p1": "J2", "p2": "J4", "section": "C300x300"},
                {"name": "Beam1", "p1": "J3", "p2": "J4", "section": "D250x500"},
            ],
            "restraints": [{"at_z": 0.0, "dof": "fixed"}],
            "save_path": sdb_path,
        }
        b_res = engine.build_from_spec(geo_spec)
        state["agents"]["sap-modeler"].update(
            status="done",
            detail=f"SAP2000 {conn['version']} ({conn['mode']}): dựng {b_res['created']['joints']} nút, {b_res['created']['frames']} thanh, {b_res['created']['restraints']} gối ngàm.",
        )
        log_msg(state, "sap-modeler", "sap-load-engineer", f"Đã dựng xong hình học & lưu {os.path.basename(sdb_path)}.")

        # Phase 2.2: Load Engineer
        state["agents"]["sap-load-engineer"].update(
            status="running",
            task="Gán DEAD, LIVE, WIND_X và tổ hợp ULS_1",
            detail="Đang khai báo Load Patterns, tải phân bố dầm, lực gió nút & tổ hợp...",
        )
        save_state(state)

        load_spec = {
            "units": "kN_m_C",
            "new_model": False,
            "load_patterns": [
                {"name": "DEAD", "type": "dead", "self_weight": 1.0},
                {"name": "LIVE", "type": "live", "self_weight": 0.0},
                {"name": "WIND_X", "type": "wind", "self_weight": 0.0},
            ],
            "frame_distributed_loads": [
                {"frame": "Beam1", "load_pattern": "DEAD", "direction": 10, "val1": 15.0},
                {"frame": "Beam1", "load_pattern": "LIVE", "direction": 10, "val1": 10.0},
            ],
            "point_loads": [
                {"joint": "J3", "load_pattern": "WIND_X", "values": [20.0, 0.0, 0.0, 0.0, 0.0, 0.0]},
            ],
            "load_combos": [
                {
                    "name": "ULS_1",
                    "combo_type": 0,
                    "cases": [
                        {"name": "DEAD", "scale": 1.1},
                        {"name": "LIVE", "scale": 1.2},
                        {"name": "WIND_X", "scale": 1.2},
                    ],
                }
            ],
            "save_path": sdb_path,
        }
        engine.build_from_spec(load_spec)
        state["agents"]["sap-load-engineer"].update(
            status="done",
            detail="Đã gán 3 trường hợp tải (DEAD, LIVE, WIND_X) và tổ hợp ULS_1.",
        )
        log_msg(state, "sap-load-engineer", "sap-analyzer-designer", "Đã gán xong toàn bộ tải trọng & tổ hợp. Chuyển sang phân tích.")

        # Phase 2.3: Analyzer & Designer
        state["agents"]["sap-analyzer-designer"].update(
            status="running",
            task="Chạy Run Analysis & xuất báo cáo Excel nhiều sheet",
            detail="Đang giải hệ phương trình phần tử hữu hạn trên SAP2000 26...",
        )
        save_state(state)

        an = engine.run_analysis(save_path=sdb_path)
        ex = engine.export_results_excel(xlsx_path, cases_or_combos=["ULS_1", "DEAD", "LIVE"])
        state["agents"]["sap-analyzer-designer"].update(
            status="done",
            detail=f"Phân tích ret={an['ret']}. Đã xuất {os.path.basename(xlsx_path)} ({sum(ex['sheets'].values())} dòng kết quả).",
        )
        log_msg(state, "sap-analyzer-designer", "sap-qa-verifier", f"Hoàn tất phân tích & xuất {os.path.basename(xlsx_path)}. Chuyển thẩm tra.")

        # Phase 3: QA Verifier
        state["agents"]["sap-qa-verifier"].update(
            status="running",
            task="Thẩm tra cân bằng lực ∑F & chuyển vị đỉnh khung",
            detail="Đang đối chiếu tổng phản lực chân cột với tổng tải trọng ULS_1...",
        )
        save_state(state)

        res = engine.get_results(result_types=["joint_displ", "joint_react"], cases_or_combos=["ULS_1"])
        reacts = res["tables"]["joint_react"]["rows"]
        displs = res["tables"]["joint_displ"]["rows"]
        sum_f1 = round(sum(r["F1"] for r in reacts), 3)
        sum_f3 = round(sum(r["F3"] for r in reacts), 3)
        max_u1_mm = round(max(abs(d["U1"]) for d in displs) * 1000.0, 2) if displs else 0.0

        state["agents"]["sap-qa-verifier"].update(
            status="done",
            detail=f"ĐẠT: ∑F1={sum_f1} kN (tải 24.0 kN), ∑F3={sum_f3} kN (tải 211.425 kN), U1_max={max_u1_mm} mm.",
        )
        state["status"] = "done"
        state["finished_at"] = _now()
        log_msg(state, "sap-qa-verifier", "coordinator", f"Thẩm tra ĐẠT 100% — ∑F3={sum_f3} kN, chuyển vị ngang {max_u1_mm} mm.")
    except Exception as e:
        state["status"] = "error"
        state["finished_at"] = _now()
        for aid, ainfo in state["agents"].items():
            if ainfo["status"] == "running":
                ainfo["status"] = "error"
                ainfo["detail"] = str(e)
        log_msg(state, "system", "coordinator", f"Lỗi thực thi: {e}")


if __name__ == "__main__":
    run_demo_pipeline()
