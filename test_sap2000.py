"""End-to-end verification script for SAP2000 v26 OAPI Automation Engine."""
import json
import os
import sys

from sap2000_engine import SAP2000Engine


def main() -> None:
    engine = SAP2000Engine()
    print("1. Connecting to SAP2000 26...")
    conn = engine.connect(attach=True, visible=True, units="kN_m_C")
    print("Connected:", json.dumps(conn, indent=2, ensure_ascii=False))

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output_test")
    os.makedirs(out_dir, exist_ok=True)
    sdb_path = os.path.join(out_dir, "demo_2d_frame.sdb")
    xlsx_path = os.path.join(out_dir, "demo_2d_frame_results.xlsx")

    # Build a 1-bay, 1-story reinforced concrete portal frame (6m span, 4m height)
    spec = {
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
        "restraints": [
            {"at_z": 0.0, "dof": "fixed"},
        ],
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

    print("2. Building portal frame from spec...")
    build_res = engine.build_from_spec(spec)
    print("Built:", json.dumps(build_res["created"], indent=2, ensure_ascii=False))
    if build_res["errors"]:
        print("Build errors:", build_res["errors"])

    print("3. Running analysis...")
    an_res = engine.run_analysis(save_path=sdb_path)
    print("Analysis:", json.dumps(an_res, indent=2, ensure_ascii=False))

    print("4. Exporting results to Excel...")
    ex_res = engine.export_results_excel(xlsx_path, cases_or_combos=["ULS_1", "DEAD", "LIVE"])
    print("Exported:", json.dumps(ex_res, indent=2, ensure_ascii=False))

    print("5. Fetching ULS_1 summary results...")
    res = engine.get_results(result_types=["joint_displ", "joint_react", "frame_force"], cases_or_combos=["ULS_1"], max_rows_per_table=10)
    print("Joint Displ (first 4):", json.dumps(res["tables"]["joint_displ"]["rows"][:4], indent=2))
    print("Joint React (first 4):", json.dumps(res["tables"]["joint_react"]["rows"][:4], indent=2))
    print("SUCCESS!")


if __name__ == "__main__":
    main()
