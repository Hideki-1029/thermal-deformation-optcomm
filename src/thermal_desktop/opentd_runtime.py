"""Load OpenTD via pythonnet and connect to Thermal Desktop."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


DEFAULT_DWG = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model"
    r"\research_thermal_model.dwg"
)

_GAC_MSIL = Path(r"C:\Windows\Microsoft.NET\assembly\GAC_MSIL")
_ANSYS_CRTECH = Path(r"C:\Program Files\ANSYS Inc")
_VERSIONED_NAME_RE = re.compile(r"^OpenTDv(\d+)$", re.IGNORECASE)


def _assembly_sort_key(stem: str) -> tuple[int, int]:
    """Prefer unversioned OpenTD, then highest OpenTDvNNN."""
    if stem.casefold() == "opentd":
        return (2, 0)
    match = _VERSIONED_NAME_RE.match(stem)
    if match:
        return (1, int(match.group(1)))
    return (0, 0)


def _candidate_dlls() -> list[Path]:
    found: list[Path] = []

    if _GAC_MSIL.is_dir():
        for child in _GAC_MSIL.iterdir():
            if not child.is_dir():
                continue
            stem = child.name
            if stem.casefold() == "opentd" or _VERSIONED_NAME_RE.match(stem):
                found.extend(child.rglob(f"{stem}.dll"))

    if _ANSYS_CRTECH.is_dir():
        for pattern in ("OpenTD.dll", "OpenTDv*.dll"):
            found.extend(_ANSYS_CRTECH.rglob(pattern))

    uniq: dict[str, Path] = {}
    for path in found:
        if path.is_file():
            uniq[str(path.resolve()).casefold()] = path.resolve()
    return list(uniq.values())


def find_opentd_dll(explicit: str | Path | None = None) -> Path:
    """Locate OpenTD.dll / OpenTDvNNN.dll (env OPENTD_DLL, explicit, GAC, installs)."""
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path.resolve()
        raise FileNotFoundError(f"OpenTD DLL not found: {path}")

    env = os.environ.get("OPENTD_DLL")
    if env:
        path = Path(env)
        if path.is_file():
            return path.resolve()
        raise FileNotFoundError(f"OPENTD_DLL is set but not a file: {path}")

    candidates = _candidate_dlls()
    if not candidates:
        raise FileNotFoundError(
            "OpenTD DLL not found. Install Thermal Desktop / OpenTD, or set "
            "OPENTD_DLL to the full path of OpenTD.dll or OpenTDv241.dll."
        )

    candidates.sort(key=lambda p: _assembly_sort_key(p.stem), reverse=True)
    return candidates[0]


def load_opentd(dll_path: str | Path | None = None) -> Any:
    """Import the OpenTD .NET assembly and return its Python module."""
    try:
        import clr  # type: ignore  # pythonnet
    except ImportError as exc:
        raise ImportError(
            "pythonnet is required for OpenTD. Install with: pip install pythonnet"
        ) from exc

    dll = find_opentd_dll(dll_path)
    dll_dir = str(dll.parent)
    if dll_dir not in sys.path:
        sys.path.append(dll_dir)

    assembly_name = dll.stem
    try:
        clr.AddReference(assembly_name)
    except Exception:
        clr.AddReference(str(dll))

    return __import__(assembly_name)


def to_rooted_pathname(OpenTD: Any, path: str | Path) -> Any:
    """Wrap a path as OpenTD ``Utility.RootedPathname`` when available."""
    text = str(Path(path).resolve())
    try:
        return OpenTD.Utility.RootedPathname(text)
    except AttributeError:
        return text


class ThermalDesktopConnectionError(RuntimeError):
    """The open AutoCAD session is not the drawing this run should use."""


def autocad_process_running() -> bool:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq acad.exe", "/NH"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return False
    return "acad.exe" in out.casefold()


def open_td_server_command(assembly_stem: str) -> str:
    """AutoCAD command that starts the OpenTD listener in the current drawing."""
    match = _VERSIONED_NAME_RE.match(assembly_stem)
    if not match:
        raise ValueError(
            f"OpenTD assembly {assembly_stem} has no version for RCOPENTDV###DWG"
        )
    return f"RCOPENTDV{match.group(1)}DWG"


def same_drawing(left: Path, right: Path) -> bool:
    return str(Path(left).resolve()).casefold() == str(Path(right).resolve()).casefold()


def choose_td_connection(
    *,
    target: Path,
    open_drawings: list[Path],
    acad_running: bool,
    attach_only: bool,
    start_new: bool,
) -> str:
    """Decide how to reach ``target`` without attaching to another drawing.

    ``attach`` uses the AutoCAD that already has this DWG. ``start_file`` opens
    it when AutoCAD is not running. ``start_new`` is only for an explicit new
    session, and only when nothing is open. A different open drawing is refused
    so a second Thermal Desktop is not started on top of it.
    """
    if attach_only and start_new:
        raise ValueError("Cannot combine attach_only and start_new")
    matches = [path for path in open_drawings if same_drawing(path, target)]
    others = [path for path in open_drawings if not same_drawing(path, target)]
    if start_new:
        if acad_running or open_drawings:
            raise ThermalDesktopConnectionError(
                "AutoCAD is already open. Close it before starting another Thermal Desktop."
            )
        return "start_new"
    if matches:
        return "attach"
    if others or acad_running:
        listed = ", ".join(str(path) for path in others) or "(drawing path unknown)"
        raise ThermalDesktopConnectionError(
            f"Thermal Desktop is open on {listed}. Close that drawing before running {target}."
        )
    return "start_file"


def connect_thermal_desktop(
    *,
    dwg_path: str | Path | None = None,
    dll_path: str | Path | None = None,
    attach_only: bool = False,
    start_new: bool = False,
) -> tuple[Any, Any]:
    """
    Connect to Thermal Desktop and return ``(td, OpenTD_module)``.

    If this DWG is already open, attach to it. A stopped OpenTD listener is
    restarted in that drawing. If AutoCAD is not running, open this DWG.
    A different open drawing is left alone.
    """
    OpenTD = load_opentd(dll_path)
    dwg = Path(dwg_path) if dwg_path else DEFAULT_DWG
    if not dwg.is_file():
        raise FileNotFoundError(f"TD drawing not found: {dwg}")

    running = autocad_process_running()
    open_drawings = _open_drawing_paths() if running else []
    if running:
        _require_visible_drawings(open_drawings)
    action = choose_td_connection(
        target=dwg,
        open_drawings=open_drawings,
        acad_running=running,
        attach_only=attach_only,
        start_new=start_new,
    )
    if action == "attach":
        _activate_drawing(dwg)
        td = _attach_or_wake(OpenTD, dwg, dll_path)
    elif action == "start_new":
        td = _connect_type(OpenTD, dwg, OpenTD.TdConnectConfig.Types.START_NEW_TD, "START_NEW_TD")
    else:
        td = _connect_type(OpenTD, dwg, OpenTD.TdConnectConfig.Types.AUTO, "AUTO")
    _require_current_drawing(td, dwg)
    return td, OpenTD


def _connect_type(OpenTD: Any, dwg: Path, connect_type: Any, mode: str) -> Any:
    td = OpenTD.ThermalDesktop()
    td.ConnectConfig.DwgPathname = to_rooted_pathname(OpenTD, dwg)
    td.ConnectConfig.Type = connect_type
    print(f"  OpenTD connect mode: {mode}", flush=True)
    print("  Connect() … (Ctrl+C may not interrupt native OpenTD waits)", flush=True)
    td.Connect()
    return td


def _attach_or_wake(OpenTD: Any, dwg: Path, dll_path: str | Path | None) -> Any:
    try:
        return _connect_type(OpenTD, dwg, OpenTD.TdConnectConfig.Types.ATTACH_TO_TD, "ATTACH_TO_TD")
    except Exception as exc:
        if not _server_not_listening(exc):
            raise
        command = open_td_server_command(find_opentd_dll(dll_path).stem)
        print(
            f"  OpenTD server is not listening; sending {command} to {dwg.name}",
            flush=True,
        )
        _send_drawing_command(dwg, command)
        last: Exception = exc
        for _attempt in range(15):
            time.sleep(1)
            try:
                return _connect_type(
                    OpenTD, dwg, OpenTD.TdConnectConfig.Types.ATTACH_TO_TD, "ATTACH_TO_TD"
                )
            except Exception as retry_exc:
                last = retry_exc
                if not _server_not_listening(retry_exc):
                    raise
        raise last


def _server_not_listening(exc: BaseException) -> bool:
    text = str(exc).casefold()
    return "could not connect" in text and "endpoint" in text


def _require_current_drawing(td: Any, dwg: Path) -> None:
    getter = getattr(td, "GetCurrentDwgPathname", None)
    if getter is None:
        return
    current = str(getter() or "")
    if not current:
        return
    if not same_drawing(Path(current), dwg):
        raise ThermalDesktopConnectionError(
            f"Connected Thermal Desktop drawing is {current}, expected {dwg}."
        )


def _autocad_application() -> Any:
    try:
        import win32com.client
    except ImportError as exc:
        raise ThermalDesktopConnectionError(
            "pywin32 is required to reach an open AutoCAD drawing."
        ) from exc
    try:
        return win32com.client.GetActiveObject("AutoCAD.Application")
    except Exception as exc:
        raise ThermalDesktopConnectionError(
            "AutoCAD is running, but its application object is not available."
        ) from exc


def _documents(app: Any) -> list[Any]:
    documents = app.Documents
    count = int(documents.Count)
    return [documents.Item(index) for index in range(count)]


def _open_drawing_paths() -> list[Path]:
    paths: list[Path] = []
    for document in _documents(_autocad_application()):
        full = str(getattr(document, "FullName", "") or "")
        if full:
            paths.append(Path(full))
    return paths


def _autocad_window_filenames() -> list[str]:
    import win32gui

    names: list[str] = []

    def visit(hwnd: int, _unused: object) -> None:
        title = win32gui.GetWindowText(hwnd)
        if "autocad" not in title.casefold():
            return
        start = title.rfind("[")
        end = title.rfind("]")
        if start < 0 or end <= start:
            return
        name = title[start + 1 : end].strip()
        if name.casefold().endswith(".dwg"):
            names.append(name)

    win32gui.EnumWindows(visit, None)
    return names


def _require_visible_drawings(open_drawings: list[Path]) -> None:
    known = {path.name.casefold() for path in open_drawings}
    hidden = [name for name in _autocad_window_filenames() if name.casefold() not in known]
    if hidden:
        listed = ", ".join(hidden)
        raise ThermalDesktopConnectionError(
            "An AutoCAD window is open on "
            f"{listed}, but that drawing is not in the AutoCAD instance this client can control. "
            "Close the extra AutoCAD before running."
        )


def _activate_drawing(dwg: Path) -> None:
    for document in _documents(_autocad_application()):
        full = str(getattr(document, "FullName", "") or "")
        if full and same_drawing(Path(full), dwg):
            document.Activate()
            return
    raise ThermalDesktopConnectionError(f"AutoCAD does not have {dwg} open.")


def _send_drawing_command(dwg: Path, command: str) -> None:
    app = _autocad_application()
    document = None
    for item in _documents(app):
        full = str(getattr(item, "FullName", "") or "")
        if full and same_drawing(Path(full), dwg):
            document = item
            break
    if document is None:
        raise ThermalDesktopConnectionError(f"AutoCAD does not have {dwg} open.")
    document.Activate()
    _wait_quiescent(app)
    document.SendCommand(f"{command} ")
    _wait_quiescent(app, require_busy=True)


def _wait_quiescent(app: Any, timeout_s: float = 30.0, *, require_busy: bool = False) -> None:
    state = app.GetAcadState()
    deadline = time.time() + timeout_s
    started = time.time()
    saw_busy = False
    while time.time() < deadline:
        quiet = bool(state.IsQuiescent)
        if not quiet:
            saw_busy = True
        elif saw_busy or not require_busy:
            return
        elif time.time() - started > 2.0:
            return
        time.sleep(0.3)
    if not bool(state.IsQuiescent):
        raise ThermalDesktopConnectionError("AutoCAD was still running a command.")
