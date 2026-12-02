"""Read the open Thermal Desktop model through OpenTD.

Run with the DWG already open. This only reads. It does not call
``DataMapper.Update()`` or ``Update()`` on entities.

    python -m src.spacecraft_model extract-td --attach-only
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from src.thermal_desktop.opentd_runtime import connect_thermal_desktop

from ..paths import DEFAULT_EXTRACT_DIR, DEFAULT_TD_DWG
from ..run_context import run_manifest, write_manifest
from ..serialize import as_data, write_csv, write_json
from ..spec import load_spec
from .readback import check_thermal_contents, read_thermal_snapshot


def extract_td(td: Any, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    nodes = _rows(_call(td, "GetNodes", False, errors), _node_row, errors)
    conductors = _rows(_call(td, "GetConductors", False, errors), _conductor_row, errors)
    contactors = _rows(_call(td, "GetContactors", False, errors), _contactor_row, errors)
    heat_loads = _rows(_call(td, "GetHeatLoads", False, errors), _heat_load_row, errors)
    heaters = _rows(_call(td, "GetHeaters", False, errors), _heater_row, errors)
    symbols = _rows(_call(td, "GetSymbols", None, errors), _symbol_row, errors)
    thermo = _rows(_call(td, "GetThermoPropss", False, errors), _thermo_row, errors)
    optical = _rows(_call(td, "GetOpticalPropss", False, errors), _optical_row, errors)
    rectangles = [_rectangle(item) for item in _call(td, "GetRectangles", False, errors)]
    polygons = [_named(item) for item in _call(td, "GetPolygons", False, errors)]

    write_csv(output_dir / "td_nodes.csv", nodes)
    write_csv(output_dir / "td_conductors.csv", conductors)
    write_csv(output_dir / "td_contactors.csv", contactors)
    write_csv(output_dir / "td_heat_loads.csv", heat_loads)
    write_csv(output_dir / "td_heaters.csv", heaters)
    write_csv(output_dir / "td_symbols.csv", symbols)
    write_csv(output_dir / "td_thermo_props.csv", thermo)
    write_csv(output_dir / "td_optical_props.csv", optical)
    write_json(output_dir / "td_rectangles.json", rectangles)
    write_json(output_dir / "td_polygons.json", polygons)

    summary = {
        "dwg": str(getattr(getattr(td, "ConnectConfig", None), "DwgPathname", "")),
        "n_nodes": len(nodes),
        "n_conductors": len(conductors),
        "n_contactors": len(contactors),
        "n_heat_loads": len(heat_loads),
        "n_heaters": len(heaters),
        "n_symbols": len(symbols),
        "n_thermo_props": len(thermo),
        "n_optical_props": len(optical),
        "n_rectangles": len(rectangles),
        "n_polygons": len(polygons),
        "errors": errors,
        "notes": [
            "Numeric fields with units are GetValueSI() values when OpenTD provides them.",
            "Lengths are GetValueSI(). On this model they came back in meters; the mapper file is in mm.",
            "searchXREFS is false: external references are not included.",
        ],
    }
    write_json(output_dir / "td_summary.json", summary)
    return summary


def _call(td: Any, name: str, search_xrefs: bool | None, errors: list[str]) -> list[Any]:
    method = getattr(td, name, None)
    if method is None:
        errors.append(f"{name} is not on this OpenTD build")
        return []
    try:
        result = method() if search_xrefs is None else method(search_xrefs)
        return list(result or [])
    except Exception as exc:
        errors.append(f"{name} failed: {exc}")
        return []


def _rows(items: list[Any], convert, errors: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in items:
        try:
            rows.append(convert(item))
        except Exception as exc:
            errors.append(f"{type(item).__name__} row failed: {exc}")
    return rows


def _node_row(node: Any) -> dict[str, Any]:
    origin = as_data(getattr(node, "Origin", None))
    x = y = z = None
    if isinstance(origin, list) and len(origin) >= 3:
        x, y, z = origin[:3]
    return {
        "submodel": as_data(getattr(node, "Submodel", None)),
        "id": as_data(getattr(node, "Id", None)),
        "handle": as_data(getattr(node, "Handle", None)),
        "node_type": _text(getattr(node, "NodeType", None)),
        "x": x,
        "y": y,
        "z": z,
        "initial_temp": as_data(getattr(node, "InitialTemp", None)),
        "initial_temp_exp": _text(getattr(node, "InitialTempExp", None)),
        "thermo_material": _text(getattr(node, "ThermoMaterial", None)),
        "comment": _text(getattr(node, "Comment", None)),
    }


def _conductor_row(item: Any) -> dict[str, Any]:
    return {
        "submodel": as_data(getattr(item, "Submodel", None)),
        "id": as_data(getattr(item, "Id", None)),
        "name": _text(getattr(item, "Name", None)),
        "handle": as_data(getattr(item, "Handle", None)),
        "from_node": as_data(getattr(item, "From", None)),
        "to_node": as_data(getattr(item, "To", None)),
        "value": as_data(getattr(item, "Value", None)),
        "value_exp": _text(getattr(item, "ValueExp", None)),
        "is_radiation": as_data(getattr(item, "IsRadiation", None)),
        "is_per_area": as_data(getattr(item, "IsPerArea", None)),
        "thermo_material": _text(getattr(item, "ThermoMaterial", None)),
        "enabled_exp": _text(getattr(item, "EnabledExp", None)),
    }


def _contactor_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "handle": as_data(getattr(item, "Handle", None)),
        "from_surface": as_data(getattr(item, "From", None)),
        "to_surface": as_data(getattr(item, "To", None)),
        "use_face": as_data(getattr(item, "UseFace", None)),
        "tol": as_data(getattr(item, "Tol", None)),
        "cond_submodel": as_data(getattr(item, "CondSubmodel", None)),
        "input_value_type": _text(getattr(item, "InputValueType", None)),
        "contact_divisions": as_data(getattr(item, "ContactDivisions", None)),
        "contact_cond": as_data(getattr(item, "ContactCond", None)),
        "contact_cond_exp": _text(getattr(item, "ContactCondExp", None)),
        "enabled": _text(getattr(item, "EnabledExp", None)),
        "is_radiation": as_data(getattr(item, "IsRadiation", None)),
        "comment": _text(getattr(item, "Comment", None)),
    }


def _heat_load_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "handle": as_data(getattr(item, "Handle", None)),
        "submodel": as_data(getattr(item, "Submodel", None)),
        "type": _text(getattr(item, "Type", None)),
        "applied_type": _text(getattr(item, "AppliedType", None)),
        "value": as_data(getattr(item, "Value", None)),
        "value_exp": _text(getattr(item, "ValueExp", None)),
        "enabled_exp": _text(getattr(item, "EnabledExp", None)),
    }


def _heater_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "handle": as_data(getattr(item, "Handle", None)),
        "submodel": as_data(getattr(item, "Submodel", None)),
        "value": as_data(getattr(item, "Value", None)),
        "value_exp": _text(getattr(item, "ValueExp", None)),
        "on_temp": as_data(getattr(item, "OnTemp", None)),
        "off_temp": as_data(getattr(item, "OffTemp", None)),
        "on_temp_exp": _text(getattr(item, "OnTempExp", None)),
        "off_temp_exp": _text(getattr(item, "OffTempExp", None)),
    }


def _symbol_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "value": _text(getattr(item, "Value", None)),
        "group": _text(getattr(item, "Group", None)),
        "description": _text(getattr(item, "Description", None)),
        "type": _text(getattr(item, "Type", None)),
        "output": as_data(getattr(item, "Output", None)),
    }


def _thermo_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "comment": _text(getattr(item, "Comment", None)),
        "kx": as_data(getattr(item, "Kx", None)),
        "ky": as_data(getattr(item, "Ky", None)),
        "kz": as_data(getattr(item, "Kz", None)),
        "density": as_data(getattr(item, "Density", None)),
        "specific_heat": as_data(getattr(item, "SpecificHeat", None)),
        "anisotropic": as_data(getattr(item, "Anisotropic", None)),
    }


def _optical_row(item: Any) -> dict[str, Any]:
    return {
        "name": _text(getattr(item, "Name", None)),
        "comment": _text(getattr(item, "Comment", None)),
        "alpha": as_data(getattr(item, "Alph", None)),
        "epsilon": as_data(getattr(item, "Emis", None)),
        "alpha_exp": _text(getattr(item, "alphExp", None)),
        "epsilon_exp": _text(getattr(item, "emisExp", None)),
        "solar_specularity": as_data(getattr(item, "Solspc", None)),
        "ir_specularity": as_data(getattr(item, "Irspc", None)),
    }


def _rectangle(item: Any) -> dict[str, Any]:
    return {
        "handle": as_data(getattr(item, "Handle", None)),
        "comment": _text(getattr(item, "Comment", None)),
        "x_max": as_data(getattr(item, "XMax", None)),
        "y_max": as_data(getattr(item, "YMax", None)),
        "x_max_exp": _text(getattr(item, "XMaxExp", None)),
        "y_max_exp": _text(getattr(item, "YMaxExp", None)),
        "top_submodel": as_data(getattr(item, "TopStartSubmodel", None)),
        "bot_submodel": as_data(getattr(item, "BotStartSubmodel", None)),
        "top_start_id": as_data(getattr(item, "TopStartId", None)),
        "bot_start_id": as_data(getattr(item, "BotStartId", None)),
        "node_positions": _text(getattr(item, "NodePositions", None)),
        "breakdown_u": _breakdown(getattr(item, "BreakdownU", None)),
        "breakdown_v": _breakdown(getattr(item, "BreakdownV", None)),
        "top_optical": _text(getattr(item, "TopOpticalProp", None)),
        "bot_optical": _text(getattr(item, "BotOpticalProp", None)),
        "top_material": _text(getattr(item, "TopMaterial", None)),
        "bot_material": _text(getattr(item, "BotMaterial", None)),
        "top_thickness": as_data(getattr(item, "TopThickness", None)),
        "bot_thickness": as_data(getattr(item, "BotThickness", None)),
        "analysis_groups": as_data(getattr(item, "AnalysisGroups", None)),
        "top_node_names": as_data(getattr(item, "TopNodeNames", None)),
        "bot_node_names": as_data(getattr(item, "BotNodeNames", None)),
        "use_top_mli": as_data(getattr(item, "UseTopMLI", None)),
        "use_bot_mli": as_data(getattr(item, "UseBotMLI", None)),
    }


def _breakdown(value: Any) -> Any:
    if value is None or not hasattr(value, "Num"):
        return as_data(value)
    return {
        "num": as_data(getattr(value, "Num", None)),
        "num_exp": _text(getattr(value, "NumExp", None)),
        "spacing_type": _text(getattr(value, "SpacingType", None)),
        "spacing": as_data(getattr(value, "Spacing", None)),
        "boundaries": as_data(getattr(value, "Boundaries", None)),
    }


def _named(item: Any) -> dict[str, Any]:
    return {
        "handle": as_data(getattr(item, "Handle", None)),
        "comment": _text(getattr(item, "Comment", None)),
        "name": _text(getattr(item, "Name", None)),
    }


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    try:
        return str(value)
    except Exception:
        return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--dwg", type=Path, default=None)
    parser.add_argument("--attach-only", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    spec = load_spec(args.spec) if args.spec or args.model_id else None
    model_id = args.model_id or (spec.name if spec is not None else None)
    dwg = args.dwg or (spec.thermal_dwg if spec is not None else DEFAULT_TD_DWG)
    output_dir = args.output_dir or (
        DEFAULT_EXTRACT_DIR / model_id / "td" if model_id else DEFAULT_EXTRACT_DIR / "td"
    )
    td, _opentd = connect_thermal_desktop(dwg_path=dwg, attach_only=args.attach_only)
    try:
        summary = extract_td(td, output_dir)
        if spec is not None:
            errors = check_thermal_contents(spec, read_thermal_snapshot(td))
            summary["readback_errors"] = errors
            if errors:
                raise RuntimeError("thermal readback failed:\n" + "\n".join(errors))
            write_manifest(
                output_dir,
                run_manifest(
                    model_id=model_id or spec.name,
                    spec_path=spec.source,
                    case_id=None,
                    inputs={"dwg": str(dwg), "spec": str(spec.source)},
                    outputs={"extract": str(output_dir)},
                ),
            )
    finally:
        disconnect = getattr(td, "Disconnect", None)
        if callable(disconnect):
            try:
                disconnect()
            except Exception:
                pass
    print(
        "TD extract: "
        f"nodes={summary['n_nodes']} conductors={summary['n_conductors']} "
        f"rectangles={summary['n_rectangles']} -> {output_dir}",
        flush=True,
    )
    if summary["errors"]:
        print(f"  warnings: {len(summary['errors'])} (see td_summary.json)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
