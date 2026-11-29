"""SAP2000 v26 OAPI Automation Engine (Windows COM via comtypes)."""
from __future__ import annotations

import glob
import math
import os
import re
import traceback
import winreg
from typing import Any

import comtypes
import comtypes.client


UNITS_MAP: dict[str, int] = {
    "lb_in_F": 1,
    "lb_ft_F": 2,
    "kip_in_F": 3,
    "kip_ft_F": 4,
    "kN_mm_C": 5,
    "kN_m_C": 6,
    "kgf_mm_C": 7,
    "kgf_m_C": 8,
    "N_mm_C": 9,
    "N_m_C": 10,
    "Ton_mm_C": 11,
    "Ton_m_C": 12,
    "kN_cm_C": 13,
    "kgf_cm_C": 14,
    "N_cm_C": 15,
    "Ton_cm_C": 16,
}
UNITS_REV: dict[int, str] = {v: k for k, v in UNITS_MAP.items()}

MAT_TYPE_MAP: dict[str, int] = {
    "steel": 1,
    "concrete": 2,
    "nodesign": 3,
    "aluminum": 4,
    "coldformed": 5,
    "rebar": 6,
    "tendon": 7,
}

LOAD_PATTERN_MAP: dict[str, int] = {
    "dead": 1,
    "superdead": 2,
    "live": 3,
    "reducelive": 4,
    "quake": 5,
    "wind": 6,
    "snow": 7,
    "other": 8,
    "temperature": 10,
}

# Standard Vietnamese TCVN 5574:2018 & Steel presets (in kN, m, C)
MATERIAL_PRESETS_KN_M: dict[str, dict[str, Any]] = {
    "B15": {"mat_type": "concrete", "E": 24e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 8500.0},
    "B20": {"mat_type": "concrete", "E": 27.5e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 11500.0},
    "B25": {"mat_type": "concrete", "E": 30e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 14500.0},
    "B30": {"mat_type": "concrete", "E": 32.5e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 17000.0},
    "B35": {"mat_type": "concrete", "E": 34.5e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 19500.0},
    "B40": {"mat_type": "concrete", "E": 36e6, "u": 0.2, "a": 1e-5, "weight": 25.0, "fc": 22000.0},
    "CB240-T": {"mat_type": "rebar", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 240000.0, "fu": 370000.0},
    "CB300-V": {"mat_type": "rebar", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 300000.0, "fu": 450000.0},
    "CB400-V": {"mat_type": "rebar", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 400000.0, "fu": 570000.0},
    "CB500-V": {"mat_type": "rebar", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 500000.0, "fu": 600000.0},
    "CT34": {"mat_type": "steel", "E": 206e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 220000.0, "fu": 340000.0},
    "SS400": {"mat_type": "steel", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 245000.0, "fu": 400000.0},
    "Q235": {"mat_type": "steel", "E": 206e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 235000.0, "fu": 375000.0},
    "Q345": {"mat_type": "steel", "E": 206e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 345000.0, "fu": 470000.0},
    "A36": {"mat_type": "steel", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 250000.0, "fu": 400000.0},
    "A992": {"mat_type": "steel", "E": 200e6, "u": 0.3, "a": 1.17e-5, "weight": 78.5, "fy": 345000.0, "fu": 450000.0},
}


def _version_sort_key(path: str) -> tuple[int, str]:
    m = re.search(r"SAP2000\s*(\d+)", path, re.IGNORECASE)
    return (int(m.group(1)) if m else 0, path)


def _find_sap2000_installs() -> list[str]:
    """Discover all installed SAP2000 executables (v16..v27+, 64-bit & 32-bit, Registry & common dirs)."""
    found: set[str] = set()

    env_path = os.environ.get("SAP2000_PATH")
    if env_path and os.path.exists(env_path):
        found.add(os.path.abspath(env_path))

    # 1. Scan Program Files & Program Files (x86) on common drives
    roots = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        r"D:\Program Files",
        r"D:\Program Files (x86)",
    ]
    for root in roots:
        if not root:
            continue
        for pat in (
            os.path.join(root, "Computers and Structures", "SAP2000*", "SAP2000.exe"),
            os.path.join(root, "Computers and Structures", "SAP2000*", "Sap2000.exe"),
        ):
            for p in glob.glob(pat):
                if os.path.isfile(p):
                    found.add(os.path.abspath(p))

    # 2. Check Windows Registry (App Paths & CSI Uninstall entries)
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\SAP2000.exe") as k:
                val, _ = winreg.QueryValueEx(k, "")
                if val and os.path.isfile(val):
                    found.add(os.path.abspath(val))
        except OSError:
            pass

    return sorted(found, key=_version_sort_key, reverse=True)


def _find_sap2000_exe() -> str | None:
    installs = _find_sap2000_installs()
    return installs[0] if installs else None


def _ret_code(res: Any) -> int:
    if isinstance(res, (tuple, list)):
        return int(res[-1])
    return int(res)


class SAP2000Engine:
    """Manages a persistent COM session compatible with all SAP2000 versions (v16–v26+)."""

    LEGACY_PROGIDS = (
        "CSI.SAP2000.API.SapObject",
        "SAP2000v18.SapObject",
        "SAP2000v17.SapObject",
        "SAP2000v16.SapObject",
        "SAP2000v15.SapObject",
        "SAP2000.SapObject",
    )

    def __init__(self) -> None:
        self.sap_object: Any = None
        self.sap_model: Any = None
        self._com_initialized = False

    def _ensure_com(self) -> None:
        if not self._com_initialized:
            comtypes.CoInitialize()
            self._com_initialized = True

    def _get_helper(self) -> Any | None:
        self._ensure_com()
        try:
            helper = comtypes.client.CreateObject("SAP2000v1.Helper")
            return helper.QueryInterface(comtypes.gen.SAP2000v1.cHelper)
        except Exception:
            return None

    def _start_app(self, sap_obj: Any, unit_enum: int, visible: bool) -> None:
        """Call ApplicationStart safely across both modern (v19+) and legacy (v16-v18) OAPI signatures."""
        try:
            ret = sap_obj.ApplicationStart(unit_enum, visible)
            if _ret_code(ret) == 0:
                return
        except Exception:
            pass
        # Fallback for older SAP2000 versions where ApplicationStart takes 0 arguments
        ret = sap_obj.ApplicationStart()
        if _ret_code(ret) != 0:
            raise RuntimeError(f"SAP2000 ApplicationStart failed with code {ret}")
        try:
            if not visible:
                sap_obj.Hide()
        except Exception:
            pass

    def connect(
        self,
        attach: bool = True,
        visible: bool = True,
        units: str = "kN_m_C",
        program_path: str | None = None,
    ) -> dict[str, Any]:
        """Attach to ANY running SAP2000 instance or launch the installed version (v16–v26+)."""
        self._ensure_com()
        helper = self._get_helper()
        attached = False
        unit_enum = UNITS_MAP.get(units, 6)

        # 1. Try attaching to an already-running SAP2000 instance
        if attach:
            if helper is not None:
                for prog_id in self.LEGACY_PROGIDS:
                    try:
                        obj = helper.GetObject(prog_id)
                        if obj is not None:
                            self.sap_object = obj
                            self.sap_model = obj.SapModel
                            attached = True
                            break
                    except Exception:
                        continue
            if not attached:
                for prog_id in self.LEGACY_PROGIDS:
                    try:
                        obj = comtypes.client.GetActiveObject(prog_id)
                        if obj is not None:
                            self.sap_object = obj
                            self.sap_model = obj.SapModel
                            attached = True
                            break
                    except Exception:
                        continue

        # 2. Otherwise launch SAP2000 (supports specific path, auto-detected latest, or ProgID fallback)
        if not attached:
            exe_path = program_path or _find_sap2000_exe()
            created = False
            if helper is not None:
                if exe_path and os.path.exists(exe_path):
                    try:
                        self.sap_object = helper.CreateObject(exe_path)
                        created = self.sap_object is not None
                    except Exception:
                        created = False
                if not created:
                    for prog_id in self.LEGACY_PROGIDS:
                        try:
                            self.sap_object = helper.CreateObjectProgID(prog_id)
                            if self.sap_object is not None:
                                created = True
                                break
                        except Exception:
                            continue
            if not created:
                for prog_id in self.LEGACY_PROGIDS:
                    try:
                        self.sap_object = comtypes.client.CreateObject(prog_id)
                        if self.sap_object is not None:
                            created = True
                            break
                    except Exception:
                        continue
            if not created or self.sap_object is None:
                raise RuntimeError(
                    "Không tìm thấy SAP2000 trên máy. Hãy cài đặt SAP2000 hoặc đặt biến môi trường SAP2000_PATH."
                )

            self._start_app(self.sap_object, unit_enum, visible)
            self.sap_model = self.sap_object.SapModel

        ver_info = self.sap_model.GetVersion()
        cur_units = self.sap_model.GetPresentUnits()
        model_file = self.sap_model.GetModelFilename(True)
        return {
            "status": "connected",
            "mode": "attached" if attached else "launched",
            "version": ver_info[0] if isinstance(ver_info, (tuple, list)) else str(ver_info),
            "installed_versions": _find_sap2000_installs(),
            "units": UNITS_REV.get(int(cur_units), str(cur_units)),
            "model_file": model_file,
        }

    def ensure_connected(self) -> Any:
        if self.sap_model is None:
            self.connect(attach=True, visible=True)
        else:
            try:
                _ = self.sap_model.GetPresentUnits()
            except Exception:
                self.connect(attach=True, visible=True)
        return self.sap_model

    # ------------------------------------------------------------------
    # Model Lifecycle & Inspection
    # ------------------------------------------------------------------
    def new_model(
        self,
        units: str = "kN_m_C",
        template: str = "blank",
        template_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        sm = self.ensure_connected()
        unit_enum = UNITS_MAP.get(units, 6)
        ret = sm.InitializeNewModel(unit_enum)
        if _ret_code(ret) != 0:
            raise RuntimeError(f"InitializeNewModel failed: {ret}")

        p = template_params or {}
        tpl = template.lower()
        if tpl == "blank":
            ret2 = sm.File.NewBlank()
        elif tpl == "2d_frame":
            ret2 = sm.File.New2DFrame(
                int(p.get("frame_type", 0)),
                int(p.get("num_stories", 2)),
                float(p.get("story_height", 3.6)),
                int(p.get("num_bays", 3)),
                float(p.get("bay_width", 6.0)),
                bool(p.get("restraint", True)),
                str(p.get("beam_sec", "Default")),
                str(p.get("col_sec", "Default")),
                str(p.get("brace_sec", "Default")),
            )
        elif tpl == "3d_frame":
            ret2 = sm.File.New3DFrame(
                int(p.get("frame_type", 0)),
                int(p.get("num_stories", 2)),
                float(p.get("story_height", 3.6)),
                int(p.get("num_bays_x", 2)),
                float(p.get("bay_width_x", 6.0)),
                int(p.get("num_bays_y", 2)),
                float(p.get("bay_width_y", 6.0)),
                bool(p.get("restraint", True)),
                str(p.get("beam_sec", "Default")),
                str(p.get("col_sec", "Default")),
                str(p.get("area_sec", "Default")),
            )
        elif tpl == "beam":
            ret2 = sm.File.NewBeam(
                int(p.get("num_spans", 3)),
                float(p.get("span_length", 6.0)),
                bool(p.get("restraint", True)),
                str(p.get("beam_sec", "Default")),
            )
        else:
            ret2 = sm.File.NewBlank()

        if _ret_code(ret2) != 0:
            raise RuntimeError(f"Template creation ({tpl}) failed: {ret2}")

        sm.View.RefreshView(0, False)
        return {"status": "created", "template": tpl, "units": units}

    def open_model(self, file_path: str, save_as_copy: str | None = None) -> dict[str, Any]:
        sm = self.ensure_connected()
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"SAP2000 model not found: {abs_path}")
        ret = sm.File.OpenFile(abs_path)
        if _ret_code(ret) != 0:
            raise RuntimeError(f"OpenFile failed ({ret}): {abs_path}")

        active_path = abs_path
        if save_as_copy:
            copy_abs = os.path.abspath(save_as_copy)
            os.makedirs(os.path.dirname(copy_abs), exist_ok=True)
            ret_s = sm.File.Save(copy_abs)
            if _ret_code(ret_s) != 0:
                raise RuntimeError(f"Save copy failed ({ret_s}): {copy_abs}")
            active_path = copy_abs

        sm.View.RefreshView(0, False)
        return {"status": "opened", "file": active_path, "info": self.get_model_info()}

    def save_model(self, file_path: str | None = None) -> dict[str, Any]:
        sm = self.ensure_connected()
        if file_path:
            abs_path = os.path.abspath(file_path)
            os.makedirs(os.path.dirname(abs_path), exist_ok=True)
            ret = sm.File.Save(abs_path)
        else:
            ret = sm.File.Save()
            abs_path = sm.GetModelFilename(True)
        if _ret_code(ret) != 0:
            raise RuntimeError(f"Save failed ({ret}): {abs_path}")
        return {"status": "saved", "file": abs_path}

    def unlock_model(self) -> dict[str, Any]:
        sm = self.ensure_connected()
        ret = sm.SetModelIsLocked(False)
        return {"status": "unlocked", "ret": _ret_code(ret)}

    def set_units(self, units: str) -> dict[str, Any]:
        sm = self.ensure_connected()
        if units not in UNITS_MAP:
            raise ValueError(f"Unknown units '{units}'. Valid: {list(UNITS_MAP.keys())}")
        ret = sm.SetPresentUnits(UNITS_MAP[units])
        return {"status": "ok", "units": units, "ret": _ret_code(ret)}

    def get_model_info(self) -> dict[str, Any]:
        sm = self.ensure_connected()
        cur_units = UNITS_REV.get(int(sm.GetPresentUnits()), str(sm.GetPresentUnits()))

        def _names(call_res: Any) -> list[str]:
            if isinstance(call_res, (tuple, list)) and len(call_res) >= 2 and call_res[1]:
                return list(call_res[1])
            return []

        materials = _names(sm.PropMaterial.GetNameList())
        frame_secs = _names(sm.PropFrame.GetNameList())
        area_secs = _names(sm.PropArea.GetNameList())
        load_patterns = _names(sm.LoadPatterns.GetNameList())
        load_cases = _names(sm.LoadCases.GetNameList())
        load_combos = _names(sm.RespCombo.GetNameList())

        n_pts = sm.PointObj.Count()
        n_frames = sm.FrameObj.Count()
        n_areas = sm.AreaObj.Count()

        return {
            "file": sm.GetModelFilename(True),
            "units": cur_units,
            "is_locked": bool(sm.GetModelIsLocked()),
            "counts": {
                "joints": int(n_pts),
                "frames": int(n_frames),
                "areas": int(n_areas),
            },
            "materials": materials,
            "frame_sections": frame_secs,
            "area_sections": area_secs,
            "load_patterns": load_patterns,
            "load_cases": load_cases,
            "load_combos": load_combos,
        }

    # ------------------------------------------------------------------
    # Definitions: Materials, Frame Sections, Area Sections
    # ------------------------------------------------------------------
    def define_material(
        self,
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
    ) -> dict[str, Any]:
        sm = self.ensure_connected()
        cfg: dict[str, Any] = {}
        preset_key = preset or (name if name in MATERIAL_PRESETS_KN_M else None)
        if preset_key and preset_key in MATERIAL_PRESETS_KN_M:
            cfg.update(MATERIAL_PRESETS_KN_M[preset_key])
            # Presets are defined in kN_m_C; ensure units or warn
            cur_u = int(sm.GetPresentUnits())
            if cur_u != 6:
                sm.SetPresentUnits(6)
                restore_u = cur_u
            else:
                restore_u = None
        else:
            restore_u = None

        mt_str = (mat_type or cfg.get("mat_type", "concrete")).lower()
        mt_enum = MAT_TYPE_MAP.get(mt_str, 2)

        ret1 = sm.PropMaterial.SetMaterial(name, mt_enum)
        e_val = float(E if E is not None else cfg.get("E", 30e6 if mt_enum == 2 else 200e6))
        u_val = float(u if u is not None else cfg.get("u", 0.2 if mt_enum == 2 else 0.3))
        a_val = float(a if a is not None else cfg.get("a", 1e-5 if mt_enum == 2 else 1.17e-5))
        ret2 = sm.PropMaterial.SetMPIsotropic(name, e_val, u_val, a_val)

        w_val = float(weight if weight is not None else cfg.get("weight", 25.0 if mt_enum == 2 else 78.5))
        ret3 = sm.PropMaterial.SetWeightAndMass(name, 1, w_val)

        if mt_enum == 2 and (fc is not None or "fc" in cfg):
            fc_val = float(fc if fc is not None else cfg["fc"])
            try:
                sm.PropMaterial.SetOConcrete_1(name, fc_val, False, 0.0, 1, 2, 0.0022, 0.0052, -0.1)
            except Exception:
                try:
                    sm.PropMaterial.SetOConcrete(name, fc_val, False, 0.0, 1, 2, 0.0022, 0.0052, -0.1)
                except Exception:
                    pass
        elif mt_enum == 1 and (fy is not None or "fy" in cfg):
            fy_val = float(fy if fy is not None else cfg["fy"])
            fu_val = float(fu if fu is not None else cfg.get("fu", fy_val * 1.4))
            try:
                sm.PropMaterial.SetOSteel_1(name, fy_val, fu_val, fy_val * 1.1, fu_val * 1.1, 1, 2, 0.015, 0.11, 0.17, -0.1)
            except Exception:
                try:
                    sm.PropMaterial.SetOSteel(name, fy_val, fu_val, fy_val * 1.1, fu_val * 1.1, 1, 2, 0.015, 0.11, 0.17, -0.1)
                except Exception:
                    pass
        elif mt_enum == 6 and (fy is not None or "fy" in cfg):
            fy_val = float(fy if fy is not None else cfg["fy"])
            fu_val = float(fu if fu is not None else cfg.get("fu", fy_val * 1.35))
            try:
                sm.PropMaterial.SetORebar_1(name, fy_val, fu_val, fy_val * 1.1, fu_val * 1.1, 1, 2, 0.01, 0.09, 0.0, False)
            except Exception:
                try:
                    sm.PropMaterial.SetORebar(name, fy_val, fu_val, fy_val * 1.1, fu_val * 1.1, 1, 2, 0.01, 0.09, False)
                except Exception:
                    pass

        if restore_u is not None:
            sm.SetPresentUnits(restore_u)

        return {
            "status": "defined",
            "name": name,
            "mat_type": mt_str,
            "E": e_val,
            "weight": w_val,
            "ret": [_ret_code(ret1), _ret_code(ret2), _ret_code(ret3)],
        }

    def define_frame_section(
        self,
        name: str,
        shape: str,
        material: str,
        dims: dict[str, float],
        rebar: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Define frame section: rectangle, circle, i_section, box/tube, pipe, channel, angle."""
        sm = self.ensure_connected()
        sh = shape.lower()
        if sh in ("rect", "rectangle", "rectangular"):
            # t3 = depth (height), t2 = width
            t3 = float(dims.get("t3", dims.get("h", dims.get("depth", 0.4))))
            t2 = float(dims.get("t2", dims.get("b", dims.get("width", 0.25))))
            ret = sm.PropFrame.SetRectangle(name, material, t3, t2)
        elif sh in ("circle", "circular"):
            d = float(dims.get("t3", dims.get("d", dims.get("diameter", 0.4))))
            ret = sm.PropFrame.SetCircle(name, material, d)
        elif sh in ("i", "i_section", "wide_flange", "wf", "h"):
            t3 = float(dims.get("t3", dims.get("h", 0.4)))
            t2 = float(dims.get("t2", dims.get("b", 0.2)))
            tf = float(dims.get("tf", 0.012))
            tw = float(dims.get("tw", 0.008))
            t2b = float(dims.get("t2b", t2))
            tfb = float(dims.get("tfb", tf))
            ret = sm.PropFrame.SetISection(name, material, t3, t2, tf, tw, t2b, tfb)
        elif sh in ("tube", "box", "hollow_rect"):
            t3 = float(dims.get("t3", dims.get("h", 0.2)))
            t2 = float(dims.get("t2", dims.get("b", 0.2)))
            tf = float(dims.get("tf", dims.get("t", 0.008)))
            tw = float(dims.get("tw", tf))
            ret = sm.PropFrame.SetTube(name, material, t3, t2, tf, tw)
        elif sh in ("pipe", "hollow_circle"):
            d = float(dims.get("t3", dims.get("d", 0.2)))
            tw = float(dims.get("tw", dims.get("t", 0.008)))
            ret = sm.PropFrame.SetPipe(name, material, d, tw)
        elif sh in ("channel", "c", "u"):
            t3 = float(dims.get("t3", dims.get("h", 0.2)))
            t2 = float(dims.get("t2", dims.get("b", 0.08)))
            tf = float(dims.get("tf", 0.01))
            tw = float(dims.get("tw", 0.006))
            ret = sm.PropFrame.SetChannel(name, material, t3, t2, tf, tw)
        elif sh in ("angle", "l"):
            t3 = float(dims.get("t3", dims.get("h", 0.1)))
            t2 = float(dims.get("t2", dims.get("b", 0.1)))
            tf = float(dims.get("tf", dims.get("t", 0.01)))
            tw = float(dims.get("tw", tf))
            ret = sm.PropFrame.SetAngle(name, material, t3, t2, tf, tw)
        else:
            raise ValueError(f"Unsupported frame section shape: {shape}")

        if rebar:
            rtype = rebar.get("type", "beam").lower()
            mat_long = str(rebar.get("mat_long", "CB400-V"))
            mat_conf = str(rebar.get("mat_conf", "CB240-T"))
            cover = float(rebar.get("cover", 0.03))
            if rtype == "beam":
                sm.PropFrame.SetRebarBeam(
                    name, mat_long, mat_conf,
                    float(rebar.get("cover_top", cover)),
                    float(rebar.get("cover_bot", cover)),
                    float(rebar.get("top_left", 0.0)),
                    float(rebar.get("top_right", 0.0)),
                    float(rebar.get("bot_left", 0.0)),
                    float(rebar.get("bot_right", 0.0)),
                )
            elif rtype == "column":
                sm.PropFrame.SetRebarColumn(
                    name, mat_long, mat_conf,
                    int(rebar.get("pattern", 1)),   # 1=Rect, 2=Circular
                    int(rebar.get("confine", 1)),   # 1=Ties, 2=Spiral
                    cover,
                    int(rebar.get("num_c_bars", 0)),
                    int(rebar.get("num_3_bars", 3)),
                    int(rebar.get("num_2_bars", 3)),
                    str(rebar.get("bar_size", "#6")),
                    str(rebar.get("tie_size", "#3")),
                    float(rebar.get("tie_spacing", 0.15)),
                    int(rebar.get("num_2_ties", 2)),
                    int(rebar.get("num_3_ties", 2)),
                    bool(rebar.get("to_be_designed", True)),
                )

        return {"status": "defined", "name": name, "shape": sh, "material": material, "ret": _ret_code(ret)}

    def define_area_section(
        self,
        name: str,
        material: str,
        thickness: float,
        shell_type: int = 1,
        bending_thickness: float | None = None,
    ) -> dict[str, Any]:
        """Define shell area section. shell_type: 1=Shell-Thin, 2=Shell-Thick, 3=Plate-Thin, 4=Plate-Thick, 5=Membrane."""
        sm = self.ensure_connected()
        b_thk = float(bending_thickness if bending_thickness is not None else thickness)
        try:
            ret = sm.PropArea.SetShell_1(name, int(shell_type), False, material, 0.0, float(thickness), b_thk)
        except Exception:
            ret = sm.PropArea.SetShell(name, int(shell_type), material, 0.0, float(thickness), b_thk)
        return {"status": "defined", "name": name, "thickness": thickness, "ret": _ret_code(ret)}

    # ------------------------------------------------------------------
    # Declarative Full Model Builder
    # ------------------------------------------------------------------
    def build_from_spec(self, spec: dict[str, Any]) -> dict[str, Any]:
        """Build a complete SAP2000 model from a declarative JSON specification."""
        sm = self.ensure_connected()
        log: dict[str, Any] = {"errors": [], "created": {}}

        units = spec.get("units", "kN_m_C")
        if spec.get("new_model", True):
            self.new_model(units=units, template="blank")
        else:
            self.set_units(units)

        # 1. Materials
        mats_created = []
        for m in spec.get("materials", []):
            try:
                res = self.define_material(**m)
                mats_created.append(res["name"])
            except Exception as e:
                log["errors"].append(f"material {m.get('name')}: {e}")
        log["created"]["materials"] = mats_created

        # 2. Frame Sections
        fsecs_created = []
        for fs in spec.get("frame_sections", []):
            try:
                res = self.define_frame_section(**fs)
                fsecs_created.append(res["name"])
            except Exception as e:
                log["errors"].append(f"frame_section {fs.get('name')}: {e}")
        log["created"]["frame_sections"] = fsecs_created

        # 3. Area Sections
        asecs_created = []
        for asec in spec.get("area_sections", []):
            try:
                res = self.define_area_section(**asec)
                asecs_created.append(res["name"])
            except Exception as e:
                log["errors"].append(f"area_section {asec.get('name')}: {e}")
        log["created"]["area_sections"] = asecs_created

        # 4. Joints (explicit)
        joint_map: dict[str, str] = {}
        for j in spec.get("joints", []):
            uname = str(j.get("name", ""))
            res = sm.PointObj.AddCartesian(
                float(j["x"]), float(j["y"]), float(j["z"]), "", uname
            )
            actual_name = res[0] if isinstance(res, (tuple, list)) else uname
            joint_map[uname or actual_name] = actual_name
        log["created"]["joints"] = len(joint_map)

        # 5. Frames (by coordinates or by point names)
        frames_created = []
        for fr in spec.get("frames", []):
            uname = str(fr.get("name", ""))
            sec = str(fr.get("section", "Default"))
            if "p1" in fr and "p2" in fr:
                p1 = joint_map.get(str(fr["p1"]), str(fr["p1"]))
                p2 = joint_map.get(str(fr["p2"]), str(fr["p2"]))
                res = sm.FrameObj.AddByPoint(p1, p2, "", sec, uname)
            else:
                res = sm.FrameObj.AddByCoord(
                    float(fr["x1"]), float(fr["y1"]), float(fr["z1"]),
                    float(fr["x2"]), float(fr["y2"]), float(fr["z2"]),
                    "", sec, uname,
                )
            fname = res[0] if isinstance(res, (tuple, list)) else uname
            frames_created.append(fname)
            if "releases" in fr:
                rel = fr["releases"]
                ii = [bool(x) for x in rel.get("ii", [False]*6)]
                jj = [bool(x) for x in rel.get("jj", [False]*6)]
                start_v = [float(x) for x in rel.get("start_val", [0.0]*6)]
                end_v = [float(x) for x in rel.get("end_val", [0.0]*6)]
                sm.FrameObj.SetReleases(fname, ii, jj, start_v, end_v)
            if "local_angle" in fr:
                sm.FrameObj.SetLocalAxes(fname, float(fr["local_angle"]))
        log["created"]["frames"] = len(frames_created)

        # 6. Areas (by coordinates or point list)
        areas_created = []
        for ar in spec.get("areas", []):
            uname = str(ar.get("name", ""))
            sec = str(ar.get("section", "Default"))
            if "points" in ar:
                pts = [joint_map.get(str(p), str(p)) for p in ar["points"]]
                res = sm.AreaObj.AddByPoint(len(pts), pts, "", sec, uname)
                aname = res[1] if isinstance(res, (tuple, list)) and len(res) >= 3 else uname
            else:
                coords = ar["coords"]  # list of [x, y, z]
                xs = [float(c[0]) for c in coords]
                ys = [float(c[1]) for c in coords]
                zs = [float(c[2]) for c in coords]
                res = sm.AreaObj.AddByCoord(len(coords), xs, ys, zs, "", sec, uname)
                aname = res[3] if isinstance(res, (tuple, list)) and len(res) >= 5 else uname
            areas_created.append(aname)
            if "mesh" in ar:
                m = ar["mesh"]
                sm.AreaObj.SetAutoMesh(
                    aname,
                    int(m.get("mesh_type", 1)),
                    int(m.get("n1", 4)),
                    int(m.get("n2", 4)),
                    float(m.get("max_size1", 0.0)),
                    float(m.get("max_size2", 0.0)),
                )
        log["created"]["areas"] = len(areas_created)

        # 7. Restraints & Springs
        restraints_cnt = 0
        for r in spec.get("restraints", []):
            dof = self._parse_restraint(r.get("dof", "fixed"))
            if "joint" in r:
                jname = joint_map.get(str(r["joint"]), str(r["joint"]))
                sm.PointObj.SetRestraint(jname, dof)
                restraints_cnt += 1
            elif "at_z" in r:
                target_z = float(r["at_z"])
                tol = float(r.get("tol", 1e-3))
                all_pts = sm.PointObj.GetNameList()
                pt_names = list(all_pts[1]) if isinstance(all_pts, (tuple, list)) and all_pts[1] else []
                for pn in pt_names:
                    coords = sm.PointObj.GetCoordCartesian(pn)
                    if abs(float(coords[2]) - target_z) <= tol:
                        sm.PointObj.SetRestraint(pn, dof)
                        restraints_cnt += 1
            elif "coord" in r:
                cx, cy, cz = [float(v) for v in r["coord"]]
                tol = float(r.get("tol", 1e-3))
                all_pts = sm.PointObj.GetNameList()
                pt_names = list(all_pts[1]) if isinstance(all_pts, (tuple, list)) and all_pts[1] else []
                for pn in pt_names:
                    coords = sm.PointObj.GetCoordCartesian(pn)
                    if (
                        abs(float(coords[0]) - cx) <= tol
                        and abs(float(coords[1]) - cy) <= tol
                        and abs(float(coords[2]) - cz) <= tol
                    ):
                        sm.PointObj.SetRestraint(pn, dof)
                        restraints_cnt += 1
        log["created"]["restraints"] = restraints_cnt

        for sp in spec.get("springs", []):
            jname = joint_map.get(str(sp["joint"]), str(sp["joint"]))
            k = [float(v) for v in sp["k"]]  # [U1, U2, U3, R1, R2, R3]
            sm.PointObj.SetSpring(jname, k)

        # 8. Load Patterns
        lp_created = []
        for lp in spec.get("load_patterns", []):
            lp_name = str(lp["name"])
            lp_type = LOAD_PATTERN_MAP.get(str(lp.get("type", "dead")).lower(), 8)
            sw = float(lp.get("self_weight", 1.0 if lp_type == 1 else 0.0))
            add_case = bool(lp.get("add_case", True))
            sm.LoadPatterns.Add(lp_name, lp_type, sw, add_case)
            lp_created.append(lp_name)
        log["created"]["load_patterns"] = lp_created

        # 9. Point Loads
        pl_cnt = 0
        for pl in spec.get("point_loads", []):
            jname = joint_map.get(str(pl["joint"]), str(pl["joint"]))
            vals = [float(v) for v in pl["values"]]  # [F1, F2, F3, M1, M2, M3]
            sm.PointObj.SetLoadForce(
                jname,
                str(pl["load_pattern"]),
                vals,
                bool(pl.get("replace", False)),
                str(pl.get("csys", "Global")),
            )
            pl_cnt += 1
        log["created"]["point_loads"] = pl_cnt

        # 10. Frame Distributed Loads
        fdl_cnt = 0
        for fl in spec.get("frame_distributed_loads", []):
            sm.FrameObj.SetLoadDistributed(
                str(fl["frame"]),
                str(fl["load_pattern"]),
                int(fl.get("load_type", 1)),   # 1=Force, 2=Moment
                int(fl.get("direction", 10)),  # 10=Gravity, 4=Global X, 5=Global Y, 6=Global Z
                float(fl.get("dist1", 0.0)),
                float(fl.get("dist2", 1.0)),
                float(fl["val1"]),
                float(fl.get("val2", fl["val1"])),
                str(fl.get("csys", "Global")),
                bool(fl.get("rel_dist", True)),
                bool(fl.get("replace", False)),
            )
            fdl_cnt += 1
        log["created"]["frame_distributed_loads"] = fdl_cnt

        # 11. Frame Point Loads
        fpl_cnt = 0
        for fpl in spec.get("frame_point_loads", []):
            sm.FrameObj.SetLoadPoint(
                str(fpl["frame"]),
                str(fpl["load_pattern"]),
                int(fpl.get("load_type", 1)),
                int(fpl.get("direction", 10)),
                float(fpl["dist"]),
                float(fpl["val"]),
                str(fpl.get("csys", "Global")),
                bool(fpl.get("rel_dist", True)),
                bool(fpl.get("replace", False)),
            )
            fpl_cnt += 1
        log["created"]["frame_point_loads"] = fpl_cnt

        # 12. Area Uniform Loads
        aul_cnt = 0
        for al in spec.get("area_uniform_loads", []):
            sm.AreaObj.SetLoadUniform(
                str(al["area"]),
                str(al["load_pattern"]),
                float(al["val"]),
                int(al.get("direction", 10)),  # 10=Gravity, 6=Global Z
                bool(al.get("replace", False)),
                str(al.get("csys", "Global")),
            )
            aul_cnt += 1
        log["created"]["area_uniform_loads"] = aul_cnt

        # 13. Load Combinations
        combos_created = []
        for cb in spec.get("load_combos", []):
            cname = str(cb["name"])
            ctype = int(cb.get("combo_type", 0))  # 0=Linear Add, 1=Envelope, 2=ABS Add, 3=SRSS
            sm.RespCombo.Add(cname, ctype)
            for item in cb.get("cases", []):
                # item_type: 0=LoadCase, 1=LoadCombo
                sm.RespCombo.SetCaseList(
                    cname,
                    int(item.get("item_type", 0)),
                    str(item["name"]),
                    float(item["scale"]),
                )
            combos_created.append(cname)
        log["created"]["load_combos"] = combos_created

        sm.View.RefreshView(0, False)

        if spec.get("save_path"):
            self.save_model(spec["save_path"])
            log["saved_to"] = os.path.abspath(spec["save_path"])

        log["model_info"] = self.get_model_info()
        return log

    @staticmethod
    def _parse_restraint(dof: Any) -> list[bool]:
        if isinstance(dof, list) and len(dof) == 6:
            return [bool(x) for x in dof]
        key = str(dof).lower()
        presets = {
            "fixed": [True, True, True, True, True, True],
            "pin": [True, True, True, False, False, False],
            "pinned": [True, True, True, False, False, False],
            "roller": [False, False, True, False, False, False],
            "roller_z": [False, False, True, False, False, False],
            "free": [False, False, False, False, False, False],
        }
        return presets.get(key, [True, True, True, True, True, True])

    # ------------------------------------------------------------------
    # Template Modification (for existing .sdb files)
    # ------------------------------------------------------------------
    def modify_template(self, updates: dict[str, Any]) -> dict[str, Any]:
        """Update an already-open .sdb template: materials, sections, loads, combos, or save."""
        sm = self.ensure_connected()
        if sm.GetModelIsLocked():
            sm.SetModelIsLocked(False)

        if "units" in updates:
            self.set_units(updates["units"])

        summary: dict[str, Any] = {"updated": {}, "errors": []}

        # Update materials
        mats = []
        for m in updates.get("materials", []):
            try:
                self.define_material(**m)
                mats.append(m["name"])
            except Exception as e:
                summary["errors"].append(f"material {m.get('name')}: {e}")
        summary["updated"]["materials"] = mats

        # Update frame sections
        fsecs = []
        for fs in updates.get("frame_sections", []):
            try:
                self.define_frame_section(**fs)
                fsecs.append(fs["name"])
            except Exception as e:
                summary["errors"].append(f"frame_section {fs.get('name')}: {e}")
        summary["updated"]["frame_sections"] = fsecs

        # Update area sections
        asecs = []
        for asec in updates.get("area_sections", []):
            try:
                self.define_area_section(**asec)
                asecs.append(asec["name"])
            except Exception as e:
                summary["errors"].append(f"area_section {asec.get('name')}: {e}")
        summary["updated"]["area_sections"] = asecs

        # Update point loads
        for pl in updates.get("point_loads", []):
            sm.PointObj.SetLoadForce(
                str(pl["joint"]),
                str(pl["load_pattern"]),
                [float(v) for v in pl["values"]],
                bool(pl.get("replace", True)),
                str(pl.get("csys", "Global")),
            )

        # Update frame distributed loads
        for fl in updates.get("frame_distributed_loads", []):
            sm.FrameObj.SetLoadDistributed(
                str(fl["frame"]),
                str(fl["load_pattern"]),
                int(fl.get("load_type", 1)),
                int(fl.get("direction", 10)),
                float(fl.get("dist1", 0.0)),
                float(fl.get("dist2", 1.0)),
                float(fl["val1"]),
                float(fl.get("val2", fl["val1"])),
                str(fl.get("csys", "Global")),
                bool(fl.get("rel_dist", True)),
                bool(fl.get("replace", True)),
            )

        # Update area uniform loads
        for al in updates.get("area_uniform_loads", []):
            sm.AreaObj.SetLoadUniform(
                str(al["area"]),
                str(al["load_pattern"]),
                float(al["val"]),
                int(al.get("direction", 10)),
                bool(al.get("replace", True)),
                str(al.get("csys", "Global")),
            )

        # Update load combos
        for cb in updates.get("load_combos", []):
            cname = str(cb["name"])
            sm.RespCombo.Delete(cname)
            sm.RespCombo.Add(cname, int(cb.get("combo_type", 0)))
            for item in cb.get("cases", []):
                sm.RespCombo.SetCaseList(
                    cname, int(item.get("item_type", 0)), str(item["name"]), float(item["scale"])
                )

        sm.View.RefreshView(0, False)
        if updates.get("save_path"):
            self.save_model(updates["save_path"])
            summary["saved_to"] = os.path.abspath(updates["save_path"])

        return summary

    # ------------------------------------------------------------------
    # Analysis & Design
    # ------------------------------------------------------------------
    def run_analysis(self, save_path: str | None = None, run_cases: list[str] | None = None) -> dict[str, Any]:
        sm = self.ensure_connected()
        if save_path:
            self.save_model(save_path)
        else:
            cur_file = sm.GetModelFilename(True)
            if not cur_file:
                raise RuntimeError("Model must be saved to a .sdb file before running analysis. Provide save_path.")
            self.save_model(cur_file)

        if run_cases is not None:
            all_cases = sm.LoadCases.GetNameList()
            case_names = list(all_cases[1]) if isinstance(all_cases, (tuple, list)) and all_cases[1] else []
            for c in case_names:
                sm.Analyze.SetRunCaseFlag(c, c in run_cases)

        ret = sm.Analyze.RunAnalysis()
        return {
            "status": "analyzed" if _ret_code(ret) == 0 else "failed",
            "ret": _ret_code(ret),
            "file": sm.GetModelFilename(True),
        }

    def run_design(self, design_type: str = "steel", code: str | None = None, combos: list[str] | None = None) -> dict[str, Any]:
        sm = self.ensure_connected()
        dt = design_type.lower()
        if dt == "steel":
            if code:
                sm.DesignSteel.SetCode(code)
            if combos:
                for c in combos:
                    sm.DesignSteel.SetComboStrength(c, True)
            ret = sm.DesignSteel.StartDesign()
            res = sm.DesignSteel.GetSummaryResults("", 0, [], [], [], [], [], [], [], 2)  # 2=All
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            if n > 0:
                names, ratios, ratio_types, locs, combo_names, err_sum, warn_sum = (
                    res[1], res[2], res[3], res[4], res[5], res[6], res[7]
                )
                for i in range(n):
                    rows.append({
                        "frame": names[i],
                        "ratio": round(float(ratios[i]), 4),
                        "ratio_type": int(ratio_types[i]),
                        "location": round(float(locs[i]), 4),
                        "combo": combo_names[i],
                        "error": err_sum[i],
                        "warning": warn_sum[i],
                    })
            return {"status": "designed", "design_type": "steel", "ret": _ret_code(ret), "count": n, "results": rows}

        elif dt == "concrete":
            if code:
                sm.DesignConcrete.SetCode(code)
            if combos:
                for c in combos:
                    sm.DesignConcrete.SetComboStrength(c, True)
            ret = sm.DesignConcrete.StartDesign()
            # Collect beam & column summaries for all frames
            all_f = sm.FrameObj.GetNameList()
            fnames = list(all_f[1]) if isinstance(all_f, (tuple, list)) and all_f[1] else []
            beams, cols = [], []
            for fn in fnames:
                b_res = sm.DesignConcrete.GetSummaryResultsBeam(fn, 0, [], [], [], [], [], [], [], [], [], [], [], [], [], 0)
                if isinstance(b_res, (tuple, list)) and int(b_res[0]) > 0:
                    nb = int(b_res[0])
                    beams.append({
                        "frame": fn,
                        "stations": nb,
                        "max_top_area": round(max(float(x) for x in b_res[4]), 6),
                        "max_bot_area": round(max(float(x) for x in b_res[6]), 6),
                        "max_v_major": round(max(float(x) for x in b_res[8]), 6),
                    })
                c_res = sm.DesignConcrete.GetSummaryResultsColumn(fn, 0, [], [], [], [], [], [], [], [], [], [], [], 0)
                if isinstance(c_res, (tuple, list)) and int(c_res[0]) > 0:
                    cols.append({
                        "frame": fn,
                        "max_pmm_area": round(max(float(x) for x in c_res[5]), 6),
                        "max_pmm_ratio": round(max(float(x) for x in c_res[6]), 4),
                    })
            return {
                "status": "designed",
                "design_type": "concrete",
                "ret": _ret_code(ret),
                "beams": beams,
                "columns": cols,
            }
        else:
            raise ValueError(f"Unsupported design_type '{design_type}'. Use 'steel' or 'concrete'.")

    # ------------------------------------------------------------------
    # Results Extraction & Excel Export
    # ------------------------------------------------------------------
    def _setup_result_cases(self, cases_or_combos: list[str] | None) -> list[str]:
        sm = self.ensure_connected()
        sm.Results.Setup.DeselectAllCasesAndCombosForOutput()
        selected = []
        if not cases_or_combos:
            # Select all load cases and combos
            lc = sm.LoadCases.GetNameList()
            for name in (list(lc[1]) if isinstance(lc, (tuple, list)) and lc[1] else []):
                sm.Results.Setup.SetCaseSelectedForOutput(name, True)
                selected.append(name)
            cb = sm.RespCombo.GetNameList()
            for name in (list(cb[1]) if isinstance(cb, (tuple, list)) and cb[1] else []):
                sm.Results.Setup.SetComboSelectedForOutput(name, True)
                selected.append(name)
        else:
            lc = sm.LoadCases.GetNameList()
            lc_set = set(lc[1]) if isinstance(lc, (tuple, list)) and lc[1] else set()
            cb = sm.RespCombo.GetNameList()
            cb_set = set(cb[1]) if isinstance(cb, (tuple, list)) and cb[1] else set()
            for name in cases_or_combos:
                if name in lc_set:
                    sm.Results.Setup.SetCaseSelectedForOutput(name, True)
                    selected.append(name)
                if name in cb_set:
                    sm.Results.Setup.SetComboSelectedForOutput(name, True)
                    selected.append(name)
        return selected

    def get_results(
        self,
        result_types: list[str] | None = None,
        cases_or_combos: list[str] | None = None,
        max_rows_per_table: int = 200,
    ) -> dict[str, Any]:
        sm = self.ensure_connected()
        selected = self._setup_result_cases(cases_or_combos)
        types = [t.lower() for t in (result_types or ["joint_displ", "joint_react", "frame_force"])]
        out: dict[str, Any] = {
            "units": UNITS_REV.get(int(sm.GetPresentUnits()), str(sm.GetPresentUnits())),
            "selected_cases_combos": selected,
            "tables": {},
        }

        if "joint_displ" in types:
            res = sm.Results.JointDispl("ALL", 2)
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            for i in range(min(n, max_rows_per_table)):
                rows.append({
                    "joint": res[1][i], "case": res[3][i], "step_type": res[4][i],
                    "U1": round(float(res[6][i]), 6), "U2": round(float(res[7][i]), 6), "U3": round(float(res[8][i]), 6),
                    "R1": round(float(res[9][i]), 6), "R2": round(float(res[10][i]), 6), "R3": round(float(res[11][i]), 6),
                })
            out["tables"]["joint_displ"] = {"total": n, "rows": rows}

        if "joint_react" in types:
            res = sm.Results.JointReact("ALL", 2)
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            for i in range(min(n, max_rows_per_table)):
                rows.append({
                    "joint": res[1][i], "case": res[3][i], "step_type": res[4][i],
                    "F1": round(float(res[6][i]), 4), "F2": round(float(res[7][i]), 4), "F3": round(float(res[8][i]), 4),
                    "M1": round(float(res[9][i]), 4), "M2": round(float(res[10][i]), 4), "M3": round(float(res[11][i]), 4),
                })
            out["tables"]["joint_react"] = {"total": n, "rows": rows}

        if "frame_force" in types:
            res = sm.Results.FrameForce("ALL", 2)
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            for i in range(min(n, max_rows_per_table)):
                rows.append({
                    "frame": res[1][i], "station": round(float(res[2][i]), 4),
                    "case": res[5][i], "step_type": res[6][i],
                    "P": round(float(res[8][i]), 4), "V2": round(float(res[9][i]), 4), "V3": round(float(res[10][i]), 4),
                    "T": round(float(res[11][i]), 4), "M2": round(float(res[12][i]), 4), "M3": round(float(res[13][i]), 4),
                })
            out["tables"]["frame_force"] = {"total": n, "rows": rows}

        if "area_force" in types:
            res = sm.Results.AreaForceShell("ALL", 2)
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            for i in range(min(n, max_rows_per_table)):
                rows.append({
                    "area": res[1][i], "point": res[3][i], "case": res[4][i],
                    "F11": round(float(res[7][i]), 4), "F22": round(float(res[8][i]), 4), "F12": round(float(res[9][i]), 4),
                    "M11": round(float(res[14][i]), 4), "M22": round(float(res[15][i]), 4), "M12": round(float(res[16][i]), 4),
                })
            out["tables"]["area_force"] = {"total": n, "rows": rows}

        if "modal" in types:
            res = sm.Results.ModalPeriod()
            n = int(res[0]) if isinstance(res, (tuple, list)) else 0
            rows = []
            for i in range(min(n, max_rows_per_table)):
                rows.append({
                    "case": res[1][i], "mode": int(res[3][i]),
                    "period_s": round(float(res[4][i]), 6),
                    "freq_hz": round(float(res[5][i]), 4),
                })
            out["tables"]["modal"] = {"total": n, "rows": rows}

        return out

    def export_results_excel(
        self,
        excel_path: str,
        result_types: list[str] | None = None,
        cases_or_combos: list[str] | None = None,
    ) -> dict[str, Any]:
        import openpyxl
        from openpyxl.styles import Font, PatternFill

        data = self.get_results(
            result_types=result_types or ["joint_displ", "joint_react", "frame_force", "area_force", "modal"],
            cases_or_combos=cases_or_combos,
            max_rows_per_table=100000,
        )
        abs_out = os.path.abspath(excel_path)
        os.makedirs(os.path.dirname(abs_out), exist_ok=True)

        wb = openpyxl.Workbook()
        # Summary sheet
        ws_sum = wb.active
        ws_sum.title = "Summary"
        info = self.get_model_info()
        ws_sum.append(["SAP2000 Automation Results Report"])
        ws_sum["A1"].font = Font(bold=True, size=14)
        ws_sum.append(["Model File", info["file"]])
        ws_sum.append(["Units", info["units"]])
        ws_sum.append(["Joints", info["counts"]["joints"]])
        ws_sum.append(["Frames", info["counts"]["frames"]])
        ws_sum.append(["Areas", info["counts"]["areas"]])
        ws_sum.append(["Selected Cases/Combos", ", ".join(data["selected_cases_combos"])])

        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        sheets_written = {}
        for tname, tdata in data["tables"].items():
            rows = tdata["rows"]
            if not rows:
                continue
            ws = wb.create_sheet(title=tname[:31])
            cols = list(rows[0].keys())
            ws.append(cols)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            for r in rows:
                ws.append([r[c] for c in cols])
            sheets_written[tname] = len(rows)

        wb.save(abs_out)
        return {
            "status": "exported",
            "excel_path": abs_out,
            "units": data["units"],
            "sheets": sheets_written,
        }

    # ------------------------------------------------------------------
    # Custom Python OAPI Script Execution (Full Escape Hatch)
    # ------------------------------------------------------------------
    def run_script(self, code: str) -> dict[str, Any]:
        """Execute custom Python code with SapModel, SapObject, and engine pre-bound."""
        sm = self.ensure_connected()
        ns: dict[str, Any] = {
            "SapObject": self.sap_object,
            "SapModel": sm,
            "engine": self,
            "math": math,
            "UNITS_MAP": UNITS_MAP,
            "result": None,
        }
        try:
            exec(code, ns, ns)
            sm.View.RefreshView(0, False)
            return {"status": "ok", "result": ns.get("result")}
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "traceback": traceback.format_exc(),
            }
