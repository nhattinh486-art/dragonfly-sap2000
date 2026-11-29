"""SAP2000 Automation MCP Server for Antigravity."""
from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from data_readers import read_calculation_file as _read_calc_file
from sap2000_engine import SAP2000Engine

mcp = MCPServer(
    "sap2000",
    instructions=(
        "SAP2000 v26 Automation MCP Server: connects directly to SAP2000 via Windows COM OAPI. "
        "Supports attaching to a running SAP2000 instance or launching SAP2000 automatically, "
        "building full 2D/3D structural models from declarative JSON specs, modifying existing .sdb "
        "templates, running structural analysis & steel/concrete design checks, extracting internal "
        "forces/displacements/reactions, exporting formatted Excel reports, reading calculation "
        "files (Excel/CSV/Word), and running arbitrary Python OAPI scripts for advanced operations."
    ),
)

_engine = SAP2000Engine()


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)


@mcp.tool()
def sap2000_connect(
    attach: bool = True,
    visible: bool = True,
    units: str = "kN_m_C",
    program_path: str | None = None,
) -> str:
    """Connect to a running SAP2000 26 instance (attach=True) or launch a new instance."""
    return _dumps(_engine.connect(attach=attach, visible=visible, units=units, program_path=program_path))


@mcp.tool()
def sap2000_new_model(
    units: str = "kN_m_C",
    template: str = "blank",
    template_params: dict[str, Any] | None = None,
) -> str:
    """Create a new SAP2000 model. template: 'blank', '2d_frame', '3d_frame', or 'beam'. units: 'kN_m_C', 'Ton_m_C', 'kN_mm_C', etc."""
    return _dumps(_engine.new_model(units=units, template=template, template_params=template_params))


@mcp.tool()
def sap2000_open_model(file_path: str, save_as_copy: str | None = None) -> str:
    """Open an existing SAP2000 (.sdb) template/model. Optionally save_as_copy to preserve the original template."""
    return _dumps(_engine.open_model(file_path=file_path, save_as_copy=save_as_copy))


@mcp.tool()
def sap2000_save_model(file_path: str | None = None) -> str:
    """Save the current SAP2000 model to file_path (.sdb), or overwrite current path if omitted."""
    return _dumps(_engine.save_model(file_path=file_path))


@mcp.tool()
def sap2000_unlock_model() -> str:
    """Unlock the current SAP2000 model for editing after analysis."""
    return _dumps(_engine.unlock_model())


@mcp.tool()
def sap2000_get_model_info() -> str:
    """Inspect the active SAP2000 model: units, lock state, counts (joints/frames/areas), materials, sections, load patterns/cases/combos."""
    return _dumps(_engine.get_model_info())


@mcp.tool()
def sap2000_define_material(
    name: str,
    mat_type: str = "concrete",
    E: float | None = None,
    u: float | None = None,
    a: float | None = None,
    weight: float | None = None,
    fc: float | None = None,
    fy: float | None = None,
    fu: float | None = None,
    preset: str | None = None,
) -> str:
    """Define a material (concrete/steel/rebar/etc.). Supports TCVN & steel presets: B15, B20, B25, B30, B35, B40, CB240-T, CB300-V, CB400-V, CB500-V, CT34, SS400, Q235, Q345, A36, A992."""
    return _dumps(
        _engine.define_material(
            name=name, mat_type=mat_type, E=E, u=u, a=a, weight=weight, fc=fc, fy=fy, fu=fu, preset=preset
        )
    )


@mcp.tool()
def sap2000_define_frame_section(
    name: str,
    shape: str,
    material: str,
    dims: dict[str, float],
    rebar: dict[str, Any] | None = None,
) -> str:
    """Define a frame section. shape: 'rectangle', 'circle', 'i_section', 'tube', 'pipe', 'channel', 'angle'. dims: e.g. {'t3': 0.5, 't2': 0.25}."""
    return _dumps(_engine.define_frame_section(name=name, shape=shape, material=material, dims=dims, rebar=rebar))


@mcp.tool()
def sap2000_define_area_section(
    name: str,
    material: str,
    thickness: float,
    shell_type: int = 1,
    bending_thickness: float | None = None,
) -> str:
    """Define a shell/plate/membrane area section. shell_type: 1=Shell-Thin, 2=Shell-Thick, 3=Plate-Thin, 4=Plate-Thick, 5=Membrane."""
    return _dumps(
        _engine.define_area_section(
            name=name, material=material, thickness=thickness, shell_type=shell_type, bending_thickness=bending_thickness
        )
    )


@mcp.tool()
def sap2000_build_from_spec(spec: dict[str, Any]) -> str:
    """Build a complete SAP2000 model from a single JSON specification containing units, materials, frame_sections, area_sections, joints, frames, areas, restraints, springs, load_patterns, point_loads, frame_distributed_loads, frame_point_loads, area_uniform_loads, load_combos, and optional save_path."""
    return _dumps(_engine.build_from_spec(spec))


@mcp.tool()
def sap2000_modify_template(updates: dict[str, Any]) -> str:
    """Modify an already-opened .sdb template: update materials, frame_sections, area_sections, point_loads, frame_distributed_loads, area_uniform_loads, load_combos, and optionally save_path."""
    return _dumps(_engine.modify_template(updates))


@mcp.tool()
def sap2000_run_analysis(save_path: str | None = None, run_cases: list[str] | None = None) -> str:
    """Save the model and run SAP2000 structural analysis."""
    return _dumps(_engine.run_analysis(save_path=save_path, run_cases=run_cases))


@mcp.tool()
def sap2000_run_design(
    design_type: str = "steel",
    code: str | None = None,
    combos: list[str] | None = None,
) -> str:
    """Run SAP2000 Steel or Concrete design check and return summary ratios / required rebar areas."""
    return _dumps(_engine.run_design(design_type=design_type, code=code, combos=combos))


@mcp.tool()
def sap2000_get_results(
    result_types: list[str] | None = None,
    cases_or_combos: list[str] | None = None,
    max_rows_per_table: int = 200,
) -> str:
    """Extract analysis results. result_types: any of ['joint_displ', 'joint_react', 'frame_force', 'area_force', 'modal']."""
    return _dumps(
        _engine.get_results(
            result_types=result_types,
            cases_or_combos=cases_or_combos,
            max_rows_per_table=max_rows_per_table,
        )
    )


@mcp.tool()
def sap2000_export_results_excel(
    excel_path: str,
    result_types: list[str] | None = None,
    cases_or_combos: list[str] | None = None,
) -> str:
    """Export analysis results (displacements, reactions, frame forces, area forces, modal periods) to a formatted Excel (.xlsx) workbook."""
    return _dumps(
        _engine.export_results_excel(
            excel_path=excel_path,
            result_types=result_types,
            cases_or_combos=cases_or_combos,
        )
    )


@mcp.tool()
def sap2000_run_script(code: str) -> str:
    """Execute custom Python SAP2000 OAPI code with `SapModel`, `SapObject`, and `engine` pre-bound. Assign output to `result` variable."""
    return _dumps(_engine.run_script(code))


@mcp.tool()
def read_calculation_file(path: str, sheet_name: str | None = None, max_rows: int = 500) -> str:
    """Read an engineering calculation file (.xlsx, .csv, .docx, .txt) and return structured tables/text."""
    return _dumps(_read_calc_file(path=path, sheet_name=sheet_name, max_rows=max_rows))


if __name__ == "__main__":
    mcp.run(transport="stdio")
