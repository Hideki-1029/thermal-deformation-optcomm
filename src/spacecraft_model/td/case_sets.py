"""Case Sets and their Orbit objects for a generated drawing.

Orbit definitions stay in ``cases/orbit_catalog.xlsx``. ``add_orbits`` writes
one Thermal Desktop Orbit for every ``orbit_case`` used by the selected case
rows, and ``add_case_sets`` writes the Case Sets that point at those names.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from src.spacecraft_model.paths import REPO_ROOT
from src.spacecraft_model.run_context import select_case_rows
from src.spacecraft_model.spec import BusSpec
from src.thermal_desktop.create_td_cases import (
    _matrix_optional_float,
    _set_string_list,
    apply_duration_s,
    apply_output_interval_s,
    build_symbol_overrides_from_row,
    load_optical_catalog,
    load_orbit_period_map,
    resolve_case_timing,
)

DEFAULT_RADIATION_TASK = REPO_ROOT / "cases" / "radiation_task.yaml"
DEFAULT_CASE_MATRIX = REPO_ROOT / "cases" / "case_matrix.xlsx"
DEFAULT_ORBIT_CATALOG = REPO_ROOT / "cases" / "orbit_catalog.xlsx"
DEFAULT_OPTICAL_YAML = REPO_ROOT / "cases" / "thermal_optical_properties.yaml"


@dataclass(frozen=True)
class RadiationTaskSpec:
    type_name: str
    method: str
    analysis_group: str
    use_case_orbit: bool
    radk_id: int
    heatrate_id: int
    cell_subdivisions: int
    use_oct_cells: bool


@dataclass(frozen=True)
class RadiationSpec:
    case_group: str
    steady_state: bool
    transient: bool
    calculate_radiation: bool
    tasks: tuple[RadiationTaskSpec, ...]


def load_radiation_spec(path: Path | None = None) -> RadiationSpec:
    source = path or DEFAULT_RADIATION_TASK
    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    tasks = tuple(
        RadiationTaskSpec(
            type_name=str(entry["type"]),
            method=str(entry["method"]),
            analysis_group=str(entry["analysis_group"]),
            use_case_orbit=bool(entry["use_case_orbit"]),
            radk_id=int(entry["radk_id"]),
            heatrate_id=int(entry["heatrate_id"]),
            cell_subdivisions=int(entry["cell_subdivisions"]),
            use_oct_cells=bool(entry["use_oct_cells"]),
        )
        for entry in raw["tasks"]
    )
    return RadiationSpec(
        case_group=str(raw["case_group"]),
        steady_state=bool(raw["steady_state"]),
        transient=bool(raw["transient"]),
        calculate_radiation=bool(raw["calculate_radiation"]),
        tasks=tasks,
    )


def case_orbit_rows(
    case_matrix: Path = DEFAULT_CASE_MATRIX,
    orbit_catalog: Path = DEFAULT_ORBIT_CATALOG,
    *,
    model_id: str | None = None,
    model_ids: list[str] | None = None,
) -> list[Any]:
    """Catalog rows for the orbits named by the selected case-matrix rows."""
    import pandas as pd

    frame = pd.read_excel(case_matrix, sheet_name="case_matrix")
    if model_id is not None or model_ids:
        ids = list(model_ids or [])
        if model_id and model_id not in ids:
            ids.insert(0, model_id)
        frame = select_case_rows(frame, *ids)
    names: list[str] = []
    seen: set[str] = set()
    if "orbit_case" in frame.columns:
        for value in frame["orbit_case"]:
            if pd.isna(value):
                continue
            name = str(value).strip()
            if not name or name.casefold() == "nan" or name in seen:
                continue
            seen.add(name)
            names.append(name)
    catalog = pd.read_excel(orbit_catalog, sheet_name="orbit_catalog")
    by_name = {
        str(row["td_orbit_name"]).strip(): row
        for _, row in catalog.iterrows()
        if str(row.get("td_orbit_name", "")).strip()
    }
    missing = [name for name in names if name not in by_name]
    if missing:
        raise ValueError(f"case matrix orbits missing from orbit_catalog: {missing}")
    return [by_name[name] for name in names]


def add_orbits(td: Any, opentd: Any, rows: list[Any]) -> int:
    """Create the Orbit objects a generated drawing's Case Sets refer to."""
    from src.thermal_desktop.create_td_orbits import create_or_update_orbit

    for row in rows:
        create_or_update_orbit(td, opentd, row)
    return len(rows)


def add_case_sets(
    td: Any,
    opentd: Any,
    spec: BusSpec,
    radiation: RadiationSpec,
    *,
    case_matrix: Path = DEFAULT_CASE_MATRIX,
    orbit_catalog: Path = DEFAULT_ORBIT_CATALOG,
    optical_yaml: Path = DEFAULT_OPTICAL_YAML,
    model_id: str | None = None,
) -> int:
    import pandas as pd

    frame = pd.read_excel(case_matrix, sheet_name="case_matrix")
    if model_id is not None:
        ids = [model_id]
        if spec.name and spec.name not in ids:
            ids.append(spec.name)
        frame = select_case_rows(frame, *ids)
    optical = load_optical_catalog(optical_yaml)
    periods = load_orbit_period_map(orbit_catalog)
    written = 0
    for _, row in frame.iterrows():
        case_id = str(row.get("case_id", "")).strip()
        if not case_id or case_id.casefold() == "nan":
            continue
        orbit_name = ""
        if "orbit_case" in row.index and pd.notna(row["orbit_case"]):
            orbit_name = str(row["orbit_case"]).strip()
        overrides, comments = build_symbol_overrides_from_row(row, optical=optical)
        _, duration_s, output_s = resolve_case_timing(
            orbit_name=orbit_name or None,
            orbit_periods=periods,
            matrix_duration_s=_matrix_optional_float(row, "duration_s"),
            matrix_sample_interval_s=_matrix_optional_float(row, "sample_interval_s"),
        )
        print(f"  case {case_id}", flush=True)
        _create_case(
            td,
            opentd,
            spec,
            radiation,
            case_id=case_id,
            orbit_name=orbit_name,
            overrides=overrides,
            comments=comments,
            duration_s=duration_s,
            output_s=output_s,
        )
        written += 1
    return written


def _create_case(
    td: Any,
    opentd: Any,
    spec: BusSpec,
    radiation: RadiationSpec,
    *,
    case_id: str,
    orbit_name: str,
    overrides: dict[str, str],
    comments: dict[str, str],
    duration_s: float | None,
    output_s: float | None,
) -> None:
    case = td.CreateCaseSet(case_id, radiation.case_group, case_id)
    case.SteadyState = 1 if radiation.steady_state else 0
    case.Transient = 1 if radiation.transient else 0
    case.CalculateRadiation = 1 if radiation.calculate_radiation else 0
    case.UseUserDirectory = 1
    case.UserDirectory = radiation.case_group
    for task_spec in radiation.tasks:
        task = opentd.RadiationTaskData()
        _assign_enum(task, "TypeCalc", task_spec.type_name)
        _assign_enum(task, "MethodCalc", task_spec.method)
        task.AnalGroup = task_spec.analysis_group
        task.OrbitName = orbit_name if task_spec.use_case_orbit else ""
        task.RkAID = task_spec.radk_id
        task.HrAID = task_spec.heatrate_id
        task.CellSubdivisions = task_spec.cell_subdivisions
        task.UseOctCells = 1 if task_spec.use_oct_cells else 0
        case.RadiationTasks.Add(task)
    values = {item.name: item.value for item in spec.symbols}
    values.update(overrides)
    names = list(values)
    _set_string_list(case.SymbolNames, names)
    _set_string_list(case.SymbolValues, [values[name] for name in names])
    _set_string_list(case.SymbolComments, [comments.get(name, "") for name in names])
    if duration_s is not None:
        apply_duration_s(case, opentd, duration_s)
    if output_s is not None:
        apply_output_interval_s(case, opentd, output_s)
    case.Update()


def _assign_enum(owner: Any, prop: str, name: str) -> None:
    from System import Enum

    current = getattr(owner, prop)
    setattr(owner, prop, Enum.Parse(current.GetType(), name))
