"""Create a new Thermal Desktop drawing from the generated-bus spec.

Starts a new AutoCAD session with a blank drawing, builds the bus, then
saves it to the output path. It does not attach to a drawing that is
already open, and it refuses the hand-built model path.

    python -m src.spacecraft_model build-thermal
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from src.thermal_desktop.opentd_runtime import load_opentd

from ..paths import DEFAULT_TD_DWG
from ..run_context import REGISTRY_DIR, plan_reference_write, run_manifest, write_manifest
from .readback import check_thermal_contents, read_thermal_snapshot
from ..joints import ThermalSurface, component_mount_surfaces, plan_thermal
from ..spec import (
    BusSpec,
    ComponentSpec,
    OpticalSpec,
    SymbolSpec,
    ThermoMaterialSpec,
    component_panel_gap_m,
    load_spec,
)


def build_thermal(
    spec: BusSpec,
    *,
    output_mode: str = "reuse",
    registry: Path | None = None,
    model_id: str | None = None,
) -> dict[str, object]:
    decision = plan_reference_write(spec.thermal_dwg, output_mode, registry or REGISTRY_DIR)
    if decision == "skip":
        if not spec.thermal_dwg.is_file():
            raise RuntimeError(f"reference thermal drawing is missing: {spec.thermal_dwg}")
        return {
            "reused": True,
            "dwg": str(spec.thermal_dwg),
            "model_id": model_id or spec.name,
            "n_panels": len(spec.panels),
            "n_components": len(spec.components),
        }
    spec.thermal_dwg.parent.mkdir(parents=True, exist_ok=True)
    td, opentd = _connect_new(spec.thermal_dwg)
    created: dict[str, Any] = {}
    try:
        _reject_hand_model(td)
        print(f"  connected drawing: {td.GetCurrentDwgPathname()}", flush=True)
        for symbol in spec.symbols:
            _symbol(td, symbol)
        material_name = _thermo(td, spec)
        component_optics = {component.optical for component in spec.components}
        optical_names = {
            optical.name: _optical(td, optical)
            for optical in spec.optics
            if optical.name not in component_optics
        }
        thermo_names = {
            material.name: _library_thermo(td, material) for material in spec.component_materials
        }
        optical_names.update(
            {
                optical.name: _library_optical(td, optical)
                for optical in spec.optics
                if optical.name in component_optics
            }
        )
        for layer in spec.layers:
            _layer(td, layer)
        _ensure_analysis_group(td, spec.analysis_group)
        plan = plan_thermal(spec)
        print(f"  panels: {len(spec.panels)} surfaces: {len(plan.surfaces)}", flush=True)
        for surface in plan.surfaces:
            print(f"  rectangle {surface.name}", flush=True)
            _submodel(td, surface.name)
            created[surface.name] = _rectangle(
                td, opentd, spec, surface, material_name, optical_names
            )
        for component in spec.components:
            print(f"  component {component.name}", flush=True)
            _submodel(td, component.name)
            created[component.name] = _component_solid(
                td,
                opentd,
                spec,
                component,
                thermo_names[component.thermo_material],
                optical_names[component.optical],
            )
        for contact in plan.contactors:
            _contactor(
                td,
                opentd,
                from_items=[created[contact.source]],
                to_items=[created[name] for name in contact.targets],
                value=contact.conductance_w_per_k,
                expression=contact.conductance_symbol,
                layer=spec.shell_layer,
                cond_submodel=contact.cond_submodel,
                use_face=False,
                tol_m=spec.contactor_tol_m,
                divisions=spec.contact_divisions,
                from_marker=contact.from_marker,
            )
        panels = {panel.name: panel for panel in spec.panels}
        for component in spec.components:
            gap_m = component_panel_gap_m(panels[component.panel], component)
            if gap_m <= 0.0:
                raise ValueError(
                    f"{component.name} crosses {component.panel}; face contact needs a gap"
                )
            panel_faces = [
                created[surface.name]
                for surface in component_mount_surfaces(
                    panels[component.panel], component, plan.surfaces
                )
            ]
            _contactor(
                td,
                opentd,
                from_items=[created[component.name]],
                to_items=panel_faces,
                value=component.conductance_w_per_k,
                expression=component.conductance_symbol,
                layer=spec.component_link_layer,
                absolute=True,
                cond_submodel=f"COND_{component.name}_PANEL",
                use_face=True,
                tol_m=spec.contactor_tol_m,
                divisions=spec.contact_divisions,
                from_marker=component.from_marker,
                ray_trace=component.ray_trace,
            )
            _heat_load(td, opentd, spec, component, created[component.name])
        from .case_sets import add_case_sets, add_orbits, case_orbit_rows, load_radiation_spec

        orbit_model_ids = [spec.case_model]
        if spec.name and spec.name not in orbit_model_ids:
            orbit_model_ids.append(spec.name)
        orbit_rows = case_orbit_rows(model_ids=orbit_model_ids)
        n_orbits = add_orbits(td, opentd, orbit_rows)
        radiation = load_radiation_spec()
        n_cases = add_case_sets(td, opentd, spec, radiation, model_id=spec.case_model)
        _apply_node_initial_temps(td, spec.initial_temp_c)
        _require_readback(td, spec)
        td.SaveAs(str(spec.thermal_dwg))
        write_manifest(
            spec.thermal_dwg.parent,
            run_manifest(
                model_id=model_id or spec.name,
                spec_path=spec.source,
                case_id=None,
                inputs={"spec": str(spec.source)},
                outputs={"thermal_dwg": str(spec.thermal_dwg)},
            ),
        )
    finally:
        disconnect = getattr(td, "Disconnect", None)
        if callable(disconnect):
            disconnect()
    return {
        "dwg": str(spec.thermal_dwg),
        "n_panels": len(spec.panels),
        "n_components": len(spec.components),
        "reused": False,
        "model_id": model_id or spec.name,
        "n_cases": n_cases,
        "n_orbits": n_orbits,
        "notes": [
            "Panels are in analysis group BASE, both sides.",
            "Case Sets come from cases/case_matrix.xlsx and cases/radiation_task.yaml.",
            "Orbit objects for those Case Sets come from cases/orbit_catalog.xlsx.",
            "DataMapper is not written; the generated mesh uses node_map.csv.",
        ],
    }


def _connect_new(dwg: Path) -> tuple[Any, Any]:
    if dwg.resolve() == DEFAULT_TD_DWG.resolve():
        raise ValueError(f"refusing to open the hand-built DWG: {dwg}")
    opentd = load_opentd()
    td = opentd.ThermalDesktop()
    # A path that does not exist yet fails Validate(). Leave DwgPathname blank
    # so START_NEW_TD opens a blank drawing, then SaveAs writes dwg.
    td.ConnectConfig.Type = opentd.TdConnectConfig.Types.START_NEW_TD
    td.ConnectConfig.StartDirectory = str(dwg.parent)
    print(f"  OpenTD START_NEW_TD, then SaveAs {dwg}", flush=True)
    td.Connect()
    return td, opentd


def _reject_hand_model(td: Any) -> None:
    current = str(getattr(td, "GetCurrentDwgPathname", lambda: "")() or "")
    hand = str(DEFAULT_TD_DWG.resolve()).casefold()
    if current and Path(current).resolve().casefold() == Path(hand).casefold():
        raise RuntimeError(f"connected to the hand-built model, aborting: {current}")


def _symbol(td: Any, symbol: SymbolSpec) -> None:
    try:
        item = td.CreateSymbol(symbol.name, symbol.value)
    except Exception as exc:
        if "already exists" not in str(exc):
            raise
        item = td.GetSymbol(symbol.name)
    item.Group = symbol.group
    item.Value = symbol.value
    _commit(item)


def _thermo(td: Any, spec: BusSpec) -> str:
    item, name = _create_named(td.CreateThermoProps, td.GetThermoProps, spec.material_name)
    _assign_dimension(item, "Conductivity", spec.conductivity_w_per_m_k, None)
    _assign_dimension(item, "Density", spec.density_kg_per_m3, None)
    _assign_dimension(item, "SpecificHeat", spec.specific_heat_j_per_kg_k, None)
    _commit(item)
    return name


def _optical(td: Any, optical: OpticalSpec) -> str:
    item, name = _create_named(td.CreateOpticalProps, td.GetOpticalProps, optical.name)
    _assign_number(item, "Alph", optical.alpha)
    _assign_number(item, "Emis", optical.epsilon)
    if optical.alpha_symbol:
        _assign_expression(item, "alphExp", optical.alpha_symbol)
    if optical.epsilon_symbol:
        _assign_expression(item, "emisExp", optical.epsilon_symbol)
    _commit(item)
    return name


def _create_named(create: Any, get: Any, name: str) -> tuple[Any, str]:
    # The stock name may already be in TD's property library. Keep a separate
    # record so the hand-built model's A5052 entry is left alone.
    generated = f"{name}_generated"
    try:
        return create(generated), generated
    except Exception as exc:
        if "already exists" not in str(exc):
            raise
        return get(generated), generated


def _submodel(td: Any, name: str) -> None:
    try:
        td.CreateSubmodel(name)
    except Exception as exc:
        if "already exists" not in str(exc):
            raise


def _library_thermo(td: Any, material: ThermoMaterialSpec) -> str:
    """Return a thermo record with these numbers. Do not Update an existing one."""
    try:
        item = td.GetThermoProps(material.name)
    except Exception:
        _write_thermo(td, material.name, material)
        return material.name
    if _thermo_matches(item, material):
        return material.name
    generated = f"{material.name}_generated"
    try:
        existing = td.GetThermoProps(generated)
    except Exception:
        _write_thermo(td, generated, material)
        return generated
    if not _thermo_matches(existing, material):
        raise ValueError(f"{generated} does not match the hand-model {material.name} values")
    return generated


def _write_thermo(td: Any, name: str, material: ThermoMaterialSpec) -> None:
    item = td.CreateThermoProps(name)
    _assign_dimension(item, "Conductivity", material.conductivity_w_per_m_k, None)
    _assign_dimension(item, "Density", material.density_kg_per_m3, None)
    _assign_dimension(item, "SpecificHeat", material.specific_heat_j_per_kg_k, None)
    _commit(item)


def _thermo_matches(item: Any, material: ThermoMaterialSpec) -> bool:
    return all(
        _close(_value_si(getattr(item, field)), expected)
        for field, expected in (
            ("Conductivity", material.conductivity_w_per_m_k),
            ("Density", material.density_kg_per_m3),
            ("SpecificHeat", material.specific_heat_j_per_kg_k),
        )
    )


def _library_optical(td: Any, optical: OpticalSpec) -> str:
    """Return an optical record with these numbers. Do not Update an existing one."""
    try:
        item = td.GetOpticalProps(optical.name)
    except Exception:
        _write_optical(td, optical.name, optical)
        return optical.name
    if _optical_matches(item, optical):
        return optical.name
    generated = f"{optical.name}_generated"
    try:
        existing = td.GetOpticalProps(generated)
    except Exception:
        _write_optical(td, generated, optical)
        return generated
    if not _optical_matches(existing, optical):
        raise ValueError(f"{generated} does not match the hand-model {optical.name} values")
    return generated


def _write_optical(td: Any, name: str, optical: OpticalSpec) -> None:
    item = td.CreateOpticalProps(name)
    _assign_number(item, "Alph", optical.alpha)
    _assign_number(item, "Emis", optical.epsilon)
    _commit(item)


def _optical_matches(item: Any, optical: OpticalSpec) -> bool:
    return all(
        _close(_value_si(getattr(item, field)), expected)
        for field, expected in (("Alph", optical.alpha), ("Emis", optical.epsilon))
    )


def _set_outside_optical(brick: Any, name: str) -> None:
    from System import String
    from System.Collections.Generic import List

    faces = List[String]()
    for _ in range(6):
        faces.Add(name)
    brick.OutsideOpticalProperties = faces


def _value_si(value: Any) -> float:
    getter = getattr(value, "GetValueSI", None)
    if callable(getter):
        return float(getter())
    return float(value)


def _close(actual: float, expected: float) -> bool:
    return abs(actual - expected) <= 1.0e-3 * max(1.0, abs(expected))


def _commit(item: Any) -> None:
    try:
        item.Update()
    except Exception as exc:
        if "not implemented" not in str(exc).casefold():
            raise


def _rectangle(
    td: Any,
    opentd: Any,
    spec: BusSpec,
    surface: ThermalSurface,
    material_name: str,
    optical_names: dict[str, str],
) -> Any:
    rect = td.CreateRectangle()
    _assign_dimension(rect, "XMax", surface.size_x_m, surface.size_x_symbol)
    _assign_dimension(rect, "YMax", surface.size_y_m, surface.size_y_symbol)
    _place(opentd, rect, surface.origin, surface.x_dir, surface.y_dir)
    rect.TopStartSubmodel = opentd.SubmodelNameData(surface.name)
    rect.BotStartSubmodel = opentd.SubmodelNameData(surface.name)
    rect.TopStartId = 1
    rect.BotStartId = 1
    rect.TopMaterial = material_name
    rect.BotMaterial = material_name
    rect.CondSubmodel = opentd.SubmodelNameData(surface.name)
    rect.TopOpticalProp = optical_names[surface.top_optical]
    rect.BotOpticalProp = optical_names[surface.bot_optical]
    _assign_dimension(rect, "TopThickness", spec.thickness_m, None)
    for name in ("BreakdownU", "BreakdownV"):
        breakdown = getattr(rect, name)
        breakdown.Num = spec.divisions
        setattr(rect, name, breakdown)
    _set_enum(rect, "NodePositions", spec.node_positions)
    rect.Layer = spec.shell_layer
    _set_initial_temp(rect, spec.initial_temp_c)
    _add_analysis_group(opentd, rect, spec.analysis_group, spec.analysis_sides)
    _commit(rect)
    return rect


def _component_solid(
    td: Any,
    opentd: Any,
    spec: BusSpec,
    component: ComponentSpec,
    thermo_material: str,
    optical: str,
) -> Any:
    brick = td.CreateSolidBrick()
    _assign_dimension(brick, "XMax", component.size.x, None)
    _assign_dimension(brick, "YMax", component.size.y, None)
    _assign_dimension(brick, "ZMax", component.size.z, None)
    # Every panel is axis-aligned, so the brick stays on the global axes.
    # Its thickness is the size component along the panel normal, and the
    # contactor marker is that global face.
    _place(opentd, brick, component.origin.as_tuple(), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    brick.StartSubmodel = opentd.SubmodelNameData(component.name)
    brick.StartId = 1
    brick.Layer = component.layer
    brick.ThermoMaterial = thermo_material
    _set_initial_temp(brick, spec.initial_temp_c)
    _set_outside_optical(brick, optical)
    for name in ("BreakdownU", "BreakdownV", "BreakdownW"):
        breakdown = getattr(brick, name)
        breakdown.Num = 1
        setattr(brick, name, breakdown)
    if spec.component_analysis_sides:
        _add_solid_analysis_group(opentd, brick, spec.analysis_group, spec.component_analysis_sides)
    _commit(brick)
    if spec.component_analysis_sides:
        _require_solid_group(brick, component.name, spec.analysis_group, spec.component_analysis_sides)
    return brick


def _require_solid_group(brick: Any, name: str, group: str, sides: str) -> None:
    found = list(brick.AnalysisGroups)
    if len(found) != 1:
        raise RuntimeError(f"{name} has {len(found)} radiation groups; expected {group} {sides}")
    item = found[0]
    got_group = str(getattr(item, "Name", ""))
    got_sides = str(getattr(item, "ActiveSides", ""))
    if got_group != group or got_sides.casefold() != sides.casefold():
        raise RuntimeError(f"{name} radiation group is {got_group} {got_sides}; expected {group} {sides}")
    faces = sorted(int(face) for face in list(getattr(item, "Faces", [])))
    if faces != list(range(6)):
        raise RuntimeError(f"{name} radiation faces are {faces}; expected the six exterior faces")


def _add_solid_analysis_group(opentd: Any, brick: Any, group: str, sides: str) -> None:
    """Put the brick exterior in the radiation group.

    Solids use ``RcFdSolidData.Active``, which has OUTSIDE. The surface enum
    used by panels does not. Faces 0-5 are the six exterior sides.
    """
    from System import Enum, Int32
    from System.Collections.Generic import List

    active = Enum.Parse(opentd.RadCAD.FdSolid.RcFdSolidData.Active, sides)
    faces = List[Int32]()
    for index in range(6):
        faces.Add(Int32(index))
    brick.AnalysisGroups.Add(opentd.RadCAD.FdSolid.AnalysisGroupSolidInfo(group, active, faces))


def _contactor(
    td: Any,
    opentd: Any,
    *,
    from_items: list[Any],
    to_items: list[Any],
    value: float,
    expression: str | None,
    layer: str,
    cond_submodel: str,
    absolute: bool = False,
    use_face: bool = False,
    tol_m: float = 0.001,
    divisions: int = 10,
    from_marker: int = 1,
    ray_trace: bool = False,
) -> None:
    _submodel(td, cond_submodel)
    source = opentd.Connection(from_items[0])
    source.Marker = int(from_marker)
    if len(to_items) == 1:
        item = td.CreateContactor(source, opentd.Connection(to_items[0]))
    else:
        item = td.CreateContactor(source, _connections(opentd, to_items))
    _set_from_marker(item, from_marker)
    item.Layer = layer
    item.CondSubmodel = opentd.SubmodelNameData(cond_submodel)
    item.UseFace = 1 if use_face else 0
    item.UsePointOrRayTraceAlgorithm = 1 if ray_trace else 0
    item.AddToEdgeConductance = 0
    item.ContactDivisions = int(divisions)
    _set_enum(
        item,
        "InputValueType",
        "ABSOLUTE_ADJUST_FOR_UNCONNECTED" if absolute else "PER_AREA_OR_LENGTH",
    )
    _assign_dimension(item, "Tol", tol_m, None)
    _assign_dimension(item, "ContactCond", value, expression)
    _commit(item)


def _heat_load(td: Any, opentd: Any, spec: BusSpec, component: ComponentSpec, solid: Any) -> None:
    item = td.CreateHeatLoad(opentd.Connection(solid))
    item.Submodel = opentd.SubmodelNameData(component.name)
    item.Layer = spec.component_link_layer
    item.ValueExp = _expression(item, "ValueExp", f"IS_COMPO_{component.name}*INT_HEAT_{component.name}")
    _assign_number(item, "Value", 0.0)
    _set_enum(item, "Type", "LOAD")
    _set_enum(item, "AppliedType", "SOLID")
    _commit(item)


def _layer(td: Any, layer: Any) -> None:
    try:
        item = td.CreateLayer(layer.name)
    except Exception as exc:
        if "already exists" not in str(exc):
            raise
        item = td.GetLayerByName(layer.name)
    item.ColorIndex = layer.color
    item.Frozen = layer.frozen
    item.Off = layer.off
    _commit(item)


def _ensure_analysis_group(td: Any, name: str) -> None:
    td.RadiationAnalysisGroupManager.CreateOrUpdate(name, "")


def _add_analysis_group(opentd: Any, entity: Any, group: str, sides: str) -> None:
    from System import Enum

    active = Enum.Parse(opentd.RadCAD.RcEntityData.Active, sides)
    entity.AnalysisGroups.Add(opentd.RadCAD.AnalysisGroupSurfaceInfo(group, active))


def _place(
    opentd: Any,
    entity: Any,
    origin: tuple[float, float, float],
    x_dir: tuple[float, float, float],
    y_dir: tuple[float, float, float],
) -> None:
    # BaseTrans columns are the local X/Y/Z axes and the origin, in meters.
    base = entity.BaseTrans
    base.SetCoordSystem(
        opentd.Point3d(*origin),
        opentd.Vector3d(*x_dir),
        opentd.Vector3d(*y_dir),
        opentd.Vector3d(*_cross(x_dir, y_dir)),
    )
    entity.BaseTrans = base


def _point(opentd: Any, xyz: tuple[float, float, float]) -> Any:
    return opentd.Point3d(float(xyz[0]), float(xyz[1]), float(xyz[2]))


def _cross(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _set_from_marker(item: Any, marker: int) -> None:
    found = item.From
    found[0].Marker = int(marker)
    item.From = found


def _connections(opentd: Any, items: list[Any]) -> Any:
    from System.Collections.Generic import List

    found = List[opentd.Connection]()
    for item in items:
        found.Add(opentd.Connection(item))
    return found


def _assign_number(owner: Any, name: str, value: float) -> None:
    setattr(owner, name, _numbered(getattr(owner, name, None), value))


def _assign_dimension(owner: Any, name: str, value: float, expression: str | None) -> None:
    if expression:
        _assign_expression(owner, f"{name}Exp", expression)
    setattr(owner, name, _numbered(getattr(owner, name), value))


def _numbered(current: Any, value: float) -> Any:
    if current is None or isinstance(current, (int, float, str)):
        return float(value)
    for method in ("SetValueSI", "SetValue"):
        setter = getattr(current, method, None)
        if callable(setter):
            setter(float(value))
            return current
    from System import Activator

    return Activator.CreateInstance(current.GetType(), float(value))


def _assign_expression(owner: Any, name: str, text: str) -> None:
    setattr(owner, name, _expression(owner, name, text))


def _expression(owner: Any, name: str, text: str) -> Any:
    current = getattr(owner, name, None)
    if current is not None and hasattr(current, "Value"):
        current.Value = text
        return current
    return text


def _set_enum(owner: Any, prop: str, name: str) -> None:
    current = getattr(owner, prop, None)
    if current is None:
        return
    try:
        from System import Enum

        parsed = Enum.Parse(current.GetType(), name)
    except Exception:
        return
    setattr(owner, prop, parsed)


def _set_initial_temp(entity: Any, temp_c: float) -> None:
    for name in ("InitialTemp", "TopInitialTemp", "BotInitialTemp"):
        try:
            current = getattr(entity, name)
        except Exception:
            continue
        if current is None:
            continue
        _assign_dimension(entity, name, temp_c, None)


def _apply_node_initial_temps(td: Any, temp_c: float) -> None:
    getter = getattr(td, "GetNodes", None)
    if not callable(getter):
        return
    try:
        nodes = list(getter(False) or [])
    except Exception:
        return
    for node in nodes:
        _set_initial_temp(node, temp_c)
        _commit(node)


def _require_readback(td: Any, spec: BusSpec) -> None:
    """Check the parts Thermal Desktop actually returned.

    A new drawing may not list nodes until it is saved. Empty sections are
    left for ``extract-td --spec``, which reads the saved drawing strictly.
    """
    snapshot = read_thermal_snapshot(td)
    if not any(snapshot.values()):
        print("  thermal readback: drawing has not listed entities yet", flush=True)
        return
    errors = check_thermal_contents(
        spec,
        snapshot,
        require_nodes=bool(snapshot["diffusion_temps_c"]),
    )
    if not snapshot["solids"]:
        errors = [item for item in errors if not item.startswith("missing solid")]
    if not snapshot["heat_expressions"]:
        errors = [item for item in errors if "heat symbol" not in item]
    if not snapshot["contactor_submodels"]:
        errors = [item for item in errors if "contactor" not in item]
    if errors:
        raise RuntimeError("thermal readback failed:\n" + "\n".join(errors))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-mode", choices=("reuse", "overwrite", "new"), default="reuse")
    args = parser.parse_args(argv)
    summary = build_thermal(
        load_spec(args.spec),
        output_mode=args.output_mode,
        model_id=args.model_id,
    )
    print(f"Thermal DWG ({summary['n_panels']} panels) -> {summary['dwg']}")
    return 0
