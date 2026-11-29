---
name: sap2000-automation
description: >-
  Automate SAP2000 v26 structural modeling, template modification, analysis,
  steel/concrete design checks, and Excel result extraction from uploaded
  tutorial videos, drawings (PDF/images), existing .sdb templates, and
  calculation sheets (Excel/CSV/Word) using the Dragonfly 6-agent team.
---

# Dragonfly — SAP2000 Multi-Agent Automation Workflow

This skill orchestrates the **Dragonfly** team of **6 specialized AI Agents** connected to **SAP2000 v26** via the standalone `sap2000` MCP server.

## Specialist Agent Roster (Bundled in Dragonfly Plugin)

1. **`sap-input-analyst`** (*Phân tích đầu vào* — Read-only): Reads tutorial videos (`.mp4`/`.mov`), drawings (`.pdf`/`.png`/`.jpg`) via `read_file`, or inspects `.sdb` templates via `sap2000_open_model` / `sap2000_get_model_info`.
2. **`sap-data-engineer`** (*Chuẩn hóa số liệu & tiêu chuẩn* — Read-only): Reads calculation files (`.xlsx`, `.csv`, `.docx`, `.txt`) via `read_calculation_file`; standardizes units (`kN_m_C` / `Ton_m_C`), TCVN/steel materials, sections, load signs, and combinations.
3. **`sap-modeler`** (*Dựng hình học & tiết diện* — SAP2000 Write): Connects to SAP2000 26, creates/copies model (`save_as_copy`), defines materials & sections, builds joints/frames/areas/restraints/springs/releases/mesh, and saves `.sdb`.
4. **`sap-load-engineer`** (*Gán tải trọng & tổ hợp* — SAP2000 Write): Defines Load Patterns, assigns point/frame/area/wind/quake loads, creates Load Combinations (ULS, SLS, Envelope), and saves `.sdb`.
5. **`sap-analyzer-designer`** (*Phân tích, Thiết kế & Xuất Excel* — SAP2000 Write): Runs `sap2000_run_analysis`, runs `sap2000_run_design` (Steel/Concrete), extracts summary results via `sap2000_get_results`, and exports formatted multi-sheet Excel via `sap2000_export_results_excel`.
6. **`sap-qa-verifier`** (*Thẩm tra độc lập* — Read-only): Audits equilibrium (`∑F` reactions vs total loads), checks max deflections/drifts, checks design ratios (`<= 1.0`), and flags anomalies.

## Execution Order (CRITICAL: Avoid SAP2000 COM Conflicts)

Because SAP2000 v26 uses a single COM GUI session:
- **Phase 1 (Parallel)**: Invoke `sap-input-analyst` and `sap-data-engineer` **in parallel**.
- **Phase 2 (Sequential on SAP2000)**:
  1. `sap-modeler` -> builds geometry, materials, sections, supports -> saves `.sdb`.
  2. `sap-load-engineer` -> assigns all loads & combinations -> saves `.sdb`.
  3. `sap-analyzer-designer` -> runs analysis, design checks, and exports `.xlsx`.
- **Phase 3 (Independent QA)**: Invoke `sap-qa-verifier` to audit results; if issues are found, route back to `sap-modeler` or `sap-load-engineer` to fix and re-run.

## Sign Conventions & Presets
- **Global Z** is upward; **Gravity** (`direction=10`) is downward (`-Z`) for positive values.
- **Point loads** `[F1, F2, F3, M1, M2, M3]`: downward vertical load is **negative F3**.
- Always save outputs to a new `.sdb` and `.xlsx` (never overwrite an original `.sdb` template).
