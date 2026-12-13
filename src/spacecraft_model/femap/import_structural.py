"""Import the generated Nastran shell into a new Femap model.

The hand-built ``research_model.modfem`` stays open and is not saved.
A separate Femap session receives the deck.

    python -m src.spacecraft_model import-structural
"""

from __future__ import annotations

import argparse
import subprocess
import time
from pathlib import Path

from src.femap_deformation.femap_com import (
    FAP_NX_NASTRAN,
    FAT_STATIC,
    FE_OK,
    FT_NODE,
    FemapComError,
    require_ok,
)

from ..geometry import build_mesh
from ..spec import BusSpec, load_spec
from .build_structural import build_structural

# Names taken from the hand model extract. The plate there is split into
# PY+MX+PZ+MZ, MY, and PX, all 10 mm A5052. This deck uses one property.
HAND_MATERIAL_TITLE = "Aluminum 5052 Annealed Wrought"
HAND_PROPERTY_TITLE = "A5052_10mm"
HAND_CONSTRAINT_TITLE = "3-2-1-fix-mini-close-STT"
GENERATED_MODFEM_NAME = "research_model_generated.modfem"
FT_ELEM = 8
_HAND_MODFEM = "research_model.modfem"
_HAND_DIR = "\\research_model\\"


def generated_modfem(spec: BusSpec) -> Path:
    return spec.structural_dir / GENERATED_MODFEM_NAME


def is_hand_femap_model(model_name: str) -> bool:
    """True for the hand-built modfem, including when Femap shows only the file name."""
    text = str(model_name or "").replace("/", "\\").casefold()
    if "research_model_generated" in text:
        return False
    if text.endswith(_HAND_DIR.casefold() + _HAND_MODFEM):
        return True
    return bool(text) and text.endswith(_HAND_MODFEM) and _HAND_DIR.casefold() not in text and "generated" not in text


def import_structural(
    spec: BusSpec,
    *,
    output_mode: str = "reuse",
    model_id: str | None = None,
) -> dict[str, object]:
    summary = build_structural(spec, output_mode=output_mode, model_id=model_id)
    mesh = build_mesh(spec)
    destination = generated_modfem(spec).resolve()
    _refuse_destination(destination)
    app, previous = _open_session(destination)
    model_name = str(getattr(app, "ModelName", "") or "")
    if is_hand_femap_model(model_name):
        raise FemapComError(
            f"Refusing to import into the hand-built Femap model: {model_name}"
        )
    if _entity_count(app, FT_NODE) != 0:
        raise FemapComError(
            f"The new Femap session already has nodes ({model_name or 'untitled'}). "
            "Import was not started."
        )

    spec.structural_dir.mkdir(parents=True, exist_ok=True)
    _skip_dialogs(app)
    app.feFileCurrentDirectory(str(spec.structural_dir))
    require_ok(
        app.feFileReadNastran(FAP_NX_NASTRAN, str(spec.structural_bdf)),
        f"feFileReadNastran({spec.structural_bdf})",
    )
    _require_mesh(app, mesh)
    summary["rbe3"] = _require_rbe3(app, mesh)
    _align_with_hand_model(app, spec)
    summary["readback"] = _readback(app)
    try:
        app.feViewRegenerate(0)
    except Exception:
        pass
    destination = _save_as(app, destination, spec.structural_divisions, previous)
    saved = str(getattr(app, "ModelName", "") or "")
    if is_hand_femap_model(saved) or destination.name.casefold() not in saved.casefold():
        raise FemapComError(f"Femap did not save the generated model: {saved}")
    summary["modfem"] = str(destination)
    summary["femap_model"] = saved
    summary["notes"] = [
        "Imported into a new Femap session. research_model.modfem was not saved.",
        "Temperatures use node_map.csv. DataMapper is not written.",
    ]
    return summary


def _refuse_destination(path: Path) -> None:
    if is_hand_femap_model(str(path)):
        raise FemapComError(f"Refusing to save over the hand-built model: {path}")


def _open_session(destination: Path):
    """Use the Femap that already has the generated file, otherwise start another.

    Saving fails when a second session tries to overwrite a modfem that is open.
    The hand-built model is never the session that receives the deck.
    """
    try:
        from win32com.client import DispatchEx, GetActiveObject
    except ImportError as exc:
        raise FemapComError(
            "pywin32 is required for Femap automation. Install with: pip install pywin32"
        ) from exc
    try:
        active = GetActiveObject("femap.model")
    except Exception:
        active = None
    if active is not None:
        name = str(getattr(active, "ModelName", "") or "")
        if is_hand_femap_model(name):
            active = None
        elif "research_model_generated" in name.casefold():
            _skip_dialogs(active)
            _file_new(active)
            return active, Path(name)
        elif _entity_count(active, FT_NODE) == 0:
            return active, None
    return DispatchEx("femap.model"), None


def _file_new(app) -> None:
    import pythoncom

    ole = app._oleobj_
    dispid = ole.GetIDsOfNames("feFileNew")
    rc = ole.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
    require_ok(rc, "feFileNew")


def _skip_dialogs(app) -> None:
    app.DialogAutoSkip = 1
    app.DialogAutoSkipMsg = 1


def _entity_count(app, entity_type: int) -> int:
    entity_set = app.feSet
    require_ok(entity_set.AddAll(entity_type), f"AddAll({entity_type})")
    count = entity_set.Count
    if callable(count):
        count = count()
    return int(count)


def _require_rbe3(app, mesh) -> list[dict[str, object]]:
    """Fail the import when Femap reads the weight or the DOF code as a node."""
    import pythoncom

    elem = app.feElem
    ole = elem._oleobj_
    dispid = ole.GetIDsOfNames("GetNodeList")
    ret_type = (pythoncom.VT_I4, 0)
    arg_types = (
        (pythoncom.VT_I4, 0),
        (pythoncom.VT_BYREF | pythoncom.VT_I4, 0),
        (pythoncom.VT_BYREF | pythoncom.VT_VARIANT, 0),
        (pythoncom.VT_BYREF | pythoncom.VT_VARIANT, 0),
        (pythoncom.VT_BYREF | pythoncom.VT_VARIANT, 0),
        (pythoncom.VT_BYREF | pythoncom.VT_VARIANT, 0),
    )
    found: list[dict[str, object]] = []
    for spider in mesh.spiders:
        require_ok(elem.Get(spider.eid), f"feElem.Get({spider.eid})")
        result = ole.InvokeTypes(
            dispid, 0, pythoncom.DISPATCH_METHOD, ret_type, arg_types, 0
        )
        nodes = [int(item) for item in result[2]]
        weights = [float(item) for item in result[4]]
        dofs = [int(item) for item in result[5]]
        expected_dof = []
        for _nid in spider.dependents:
            flags = [1 if item in spider.dependent_dof else 0 for item in range(1, 7)]
            expected_dof.extend(flags)
        if (
            int(elem.Node(0)) != spider.reference
            or nodes != list(spider.dependents)
            or weights != [float(spider.weight)] * len(spider.dependents)
            or dofs != expected_dof
        ):
            raise FemapComError(
                f"{spider.name} RBE3 {spider.eid} imported as "
                f"ref {int(elem.Node(0))} nodes {nodes} weights {weights} dofs {dofs}"
            )
        found.append(
            {
                "name": spider.name,
                "element": spider.eid,
                "reference": spider.reference,
                "nodes": nodes,
                "weights": weights,
                "dofs": dofs,
            }
        )
    return found


def _require_mesh(app, mesh) -> None:
    n_nodes = _entity_count(app, FT_NODE)
    n_elems = _entity_count(app, FT_ELEM)
    expected_elems = len(mesh.quads) + len(mesh.spiders) + len(mesh.masses)
    if n_nodes != len(mesh.structural_nodes) or n_elems != expected_elems:
        raise FemapComError(
            "Imported counts do not match the deck: "
            f"nodes {n_nodes} (expected {len(mesh.structural_nodes)}), "
            f"elements {n_elems} (expected {expected_elems})"
        )


def _align_with_hand_model(app, spec: BusSpec) -> None:
    _rename_first(app, "feMatl", HAND_MATERIAL_TITLE)
    _set_material_numbers(app, spec)
    _rename_first(app, "feProp", HAND_PROPERTY_TITLE)
    _rename_constraint_set(app)
    _ensure_static_analysis(app)


def _ensure_static_analysis(app) -> None:
    """Keep the static Nastran set the deck already requests.

    SPC = 1 in the deck is the constraint set. This Femap build does not
    expose AnalysisMgr.SetBCSet on a newly imported model.
    """
    analysis = app.feAnalysisMgr
    if analysis.Exist(1) != FE_OK:
        analysis.InitAnalysisMgr(FAP_NX_NASTRAN, FAT_STATIC, True)
    else:
        require_ok(analysis.Get(1), "AnalysisMgr.Get(1)")
    analysis.title = "thermal_def"
    require_ok(analysis.Put(1), "AnalysisMgr.Put(1)")


def _rename_first(app, object_name: str, title: str) -> None:
    obj = getattr(app, object_name)
    require_ok(obj.Get(1), f"{object_name}.Get(1)")
    obj.title = title
    require_ok(obj.Put(1), f"{object_name}.Put(1)")


def _set_material_numbers(app, spec: BusSpec) -> None:
    mat = app.feMatl
    require_ok(mat.Get(1), "feMatl.Get(1)")
    mat.Ex = float(spec.elastic_modulus_pa)
    mat.Ey = float(spec.elastic_modulus_pa)
    mat.Ez = float(spec.elastic_modulus_pa)
    if hasattr(mat, "Nu"):
        mat.Nu = float(spec.poisson_ratio)
    mat.Density = float(spec.structural_density_kg_per_m3)
    mat.RefTemp = float(spec.reference_temperature_c)
    expansion = float(spec.thermal_expansion_1_per_c)
    # Isotropic CTE sits in mval 36 and 39 on the hand material.
    mat.mval(36, expansion)
    mat.mval(39, expansion)
    require_ok(mat.Put(1), "feMatl.Put(1)")
    require_ok(mat.Get(1), "feMatl.Get(1) readback")
    if abs(float(mat.Ex) - spec.elastic_modulus_pa) / spec.elastic_modulus_pa > 1e-6:
        raise FemapComError(f"Material Ex readback is {mat.Ex}")
    if abs(float(mat.RefTemp) - spec.reference_temperature_c) > 1e-4:
        raise FemapComError(f"Material RefTemp readback is {mat.RefTemp}")
    if abs(float(mat.mval(36)) - expansion) / expansion > 1e-6:
        raise FemapComError(f"Material expansion readback is {mat.mval(36)}")


def _rename_constraint_set(app) -> None:
    bc_set = app.feBCSet
    require_ok(bc_set.Get(1), "feBCSet.Get(1)")
    bc_set.title = HAND_CONSTRAINT_TITLE
    require_ok(bc_set.Put(1), "feBCSet.Put(1)")


def _readback(app) -> dict[str, object]:
    mat = app.feMatl
    prop = app.feProp
    bc_set = app.feBCSet
    require_ok(mat.Get(1), "feMatl.Get(1) readback")
    require_ok(prop.Get(1), "feProp.Get(1) readback")
    require_ok(bc_set.Get(1), "feBCSet.Get(1) readback")
    thickness = prop.pval(0) if callable(getattr(prop, "pval", None)) else None
    return {
        "material": str(mat.title),
        "Ex": float(mat.Ex),
        "RefTemp": float(mat.RefTemp),
        "alpha": float(mat.mval(36)),
        "property": str(prop.title),
        "thickness_m": None if thickness is None else float(thickness),
        "constraint": str(bc_set.title),
        "nodes": _entity_count(app, FT_NODE),
        "elements": _entity_count(app, FT_ELEM),
    }


def _save_as(app, path: Path, divisions: int, prefer: Path | None = None) -> Path:
    # useDlg, fName. useDlg is a Boolean; an integer is a type mismatch.
    # Femap keeps an open modfem locked, so a failed overwrite tries a new name.
    # The file that was just closed is tried first. div58 is last so the older mesh stays.
    raw = (
        prefer,
        path,
        path.with_name(f"{path.stem}_rbe3.modfem"),
        path.with_name(f"{path.stem}_rbe3b.modfem"),
        path.with_name(f"{path.stem}_div{divisions}.modfem"),
    )
    candidates: list[Path] = []
    seen: set[str] = set()
    for candidate in raw:
        if candidate is None or is_hand_femap_model(str(candidate)):
            continue
        key = str(Path(candidate).resolve()).casefold()
        if key in seen:
            continue
        seen.add(key)
        candidates.append(Path(candidate))
    errors: list[str] = []
    for candidate in candidates:
        rc = int(app.feFileSaveAs(False, str(candidate)))
        if rc == FE_OK:
            return candidate
        errors.append(f"{candidate.name}={rc}")
    raise FemapComError("feFileSaveAs failed: " + ", ".join(errors))


def model_name_matches_modfem(model_name: str, modfem: Path) -> bool:
    """Match a Femap window title to one modfem file name.

    ``research_model_generated.modfem`` must not match
    ``research_model_generated_rbe3b.modfem``. Femap puts the file name in
    brackets, as in ``[research_model_generated.modfem]``.
    """
    target = modfem.name.casefold()
    text = str(model_name or "").replace("/", "\\").casefold()
    start = text.find(target)
    if start < 0:
        return False
    after = text[start + len(target) : start + len(target) + 1]
    return after in {"", " ", "\\", "-", "]"}


def classify_open_modfem(model_name: str, command_line: str, modfem: Path) -> str:
    """Return ``match``, ``other``, or ``unknown`` for one open Femap model.

    A window title is only the file name, so a path is required. ``ModelName``
    carries that path when Femap was opened on the file. A bare file name is
    accepted only when the process command line contains this exact path.
    """
    text = str(model_name or "").replace("/", "\\")
    if is_hand_femap_model(text) or not model_name_matches_modfem(text, modfem):
        return "other"
    if "\\" in text:
        opened = Path(text)
        if str(opened.resolve()).casefold() == str(Path(modfem).resolve()).casefold():
            return "match"
        return "other"
    line = str(command_line or "").replace("/", "\\").casefold()
    target = str(Path(modfem).resolve()).casefold()
    if target in line:
        return "match"
    if modfem.name.casefold() in line:
        return "other"
    return "unknown"


def connect_named_modfem(modfem: Path):
    """Attach to the Femap window for this file, opening it when none is running.

    A different model that uses the same file name is left alone. The run does
    not start a second Femap in that case, because the window title cannot tell
    the two apart.
    """
    modfem = Path(modfem).resolve()
    if not modfem.is_file():
        raise FemapComError(f"Femap model file not found: {modfem}")
    chosen = _matching_femap_session(modfem)
    if chosen is None:
        print(f"  starting Femap on {modfem}", flush=True)
        _launch_femap(modfem)
        deadline = time.time() + 120
        while time.time() < deadline:
            chosen = _matching_femap_session(modfem)
            if chosen is not None:
                break
            time.sleep(1)
    if chosen is None:
        raise FemapComError(f"Femap did not open {modfem}.")
    app, name = chosen
    return app, name


def _matching_femap_session(modfem: Path):
    sessions = _femap_sessions(modfem)
    matches = [session for session in sessions if session[2] == "match"]
    if matches:
        _app, name, _kind = matches[0]
        return matches[0][0], name
    blocked = [session for session in sessions if session[2] in {"other", "unknown"}]
    if blocked:
        listed = ", ".join(session[1] or modfem.name for session in blocked)
        raise FemapComError(
            f"Femap is open on {listed}. Close that model before running {modfem}."
        )
    return None


def _femap_sessions(modfem: Path) -> list[tuple[object, str, str]]:
    import ctypes
    from ctypes import wintypes

    import pythoncom
    import win32gui
    import win32process
    from win32com.client import Dispatch

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", ctypes.c_ulong),
            ("Data2", ctypes.c_ushort),
            ("Data3", ctypes.c_ushort),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    iid = _GUID()
    iid.Data1 = 0x00020400
    iid.Data2 = 0
    iid.Data3 = 0
    iid.Data4[:] = (0xC0, 0, 0, 0, 0, 0, 0, 0x46)
    oleacc = ctypes.windll.oleacc
    oleacc.AccessibleObjectFromWindow.argtypes = [
        wintypes.HWND,
        wintypes.DWORD,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    oleacc.AccessibleObjectFromWindow.restype = ctypes.c_long
    command_lines = _process_command_lines("femap.exe")
    found: list[tuple[object, str, str]] = []

    def visit(hwnd: int, _unused: object) -> None:
        title = win32gui.GetWindowText(hwnd)
        if not model_name_matches_modfem(title, modfem):
            return
        _thread, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid <= 0:
            return
        pointer = ctypes.c_void_p()
        hr = oleacc.AccessibleObjectFromWindow(
            hwnd, 0xFFFFFFF0, ctypes.byref(iid), ctypes.byref(pointer)
        )
        if hr != 0 or not pointer.value:
            found.append((None, title, "unknown"))
            return
        app = Dispatch(pythoncom.ObjectFromAddress(pointer.value, pythoncom.IID_IDispatch))
        name = str(getattr(app, "ModelName", "") or "")
        kind = classify_open_modfem(name or title, command_lines.get(pid, ""), modfem)
        found.append((app, name or title, kind))

    win32gui.EnumWindows(visit, None)
    return found


def _process_command_lines(image: str) -> dict[int, str]:
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='"
        + image
        + "'\" | ForEach-Object { $_.ProcessId.ToString() + [char]9 + [string]$_.CommandLine }"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", script],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return {}
    lines: dict[int, str] = {}
    for row in out.splitlines():
        pid_text, separator, command = row.partition("\t")
        if not separator:
            continue
        try:
            lines[int(pid_text)] = command
        except ValueError:
            continue
    return lines


def _femap_executable() -> Path:
    root = Path(r"C:\Program Files\Siemens")
    found = sorted(path for path in root.glob("Femap*/femap.exe") if path.is_file())
    if not found:
        raise FemapComError(f"femap.exe was not found under {root}.")
    return found[-1]


def _launch_femap(modfem: Path) -> None:
    subprocess.Popen([str(_femap_executable()), str(modfem)], cwd=str(modfem.parent))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-mode", choices=("reuse", "overwrite", "new"), default="reuse")
    args = parser.parse_args(argv)
    summary = import_structural(
        load_spec(args.spec),
        output_mode=args.output_mode,
        model_id=args.model_id,
    )
    print(
        f"Femap model ({summary['n_structural_nodes']} nodes, "
        f"{summary['n_quads']} quads) -> {summary['modfem']}",
        flush=True,
    )
    print(summary["readback"], flush=True)
    print(summary["rbe3"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
