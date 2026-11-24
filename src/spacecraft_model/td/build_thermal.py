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
from ..spec import BusSpec, ComponentSpec, OpticalSpec, PanelSpec, SymbolSpec, load_spec


def build_thermal(spec: BusSpec) -> dict[str, object]:
    spec.thermal_dwg.parent.mkdir(parents=True, exist_ok=True)
    td, opentd = _connect_new(spec.thermal_dwg)
    created: dict[str, Any] = {}
    try:
        _reject_hand_model(td)
        print(f"  connected drawing: {td.GetCurrentDwgPathname()}", flush=True)
        for symbol in spec.symbols:
            _symbol(td, symbol)
        material_name = _thermo(td, spec)
        optical_names = {optical.name: _optical(td, optical) for optical in spec.optics}
        for layer in spec.layers:
            _layer(td, layer)
        print(f"  panels: {len(spec.panels)}", flush=True)
        for panel in spec.panels:
            print(f"  rectangle {panel.name}", flush=True)
            _submodel(td, panel.name)
            created[panel.name] = _rectangle(td, opentd, spec, panel, material_name, optical_names)
        for component in spec.components:
            print(f"  component {component.name}", flush=True)
            _submodel(td, component.name)
            created[component.name] = _component_solid(td, opentd, component)
        for source, targets in spec.edge_contactors:
            _contactor(
                td,
                opentd,
                from_items=[created[source]],
                to_items=[created[name] for name in targets],
                value=spec.edge_conductance_w_per_k,
                expression=spec.edge_conductance_symbol,
                layer=spec.shell_layer,
            )
        for component in spec.components:
            _contactor(
                td,
                opentd,
                from_items=[created[component.name]],
                to_items=[created[component.panel]],
                value=component.conductance_w_per_k,
                expression=component.conductance_symbol,
                layer=spec.component_link_layer,
                absolute=True,
            )
            _heat_load(td, opentd, spec, component, created[component.name])
        td.SaveAs(str(spec.thermal_dwg))
    finally:
        disconnect = getattr(td, "Disconnect", None)
        if callable(disconnect):
            disconnect()
    return {
        "dwg": str(spec.thermal_dwg),
        "n_panels": len(spec.panels),
        "n_components": len(spec.components),
        "notes": [
            "Radiation settings are not created. Add the analysis group in TD before a Case 04 run.",
            "Component solids, layers, and the 1 mm contact tolerance are copied from the hand-built DWG.",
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
    panel: PanelSpec,
    material_name: str,
    optical_names: dict[str, str],
) -> Any:
    rect = td.CreateRectangle()
    _assign_dimension(rect, "XMax", panel.size_x_m, panel.size_x_symbol)
    _assign_dimension(rect, "YMax", panel.size_y_m, panel.size_y_symbol)
    _place(opentd, rect, panel.origin.as_tuple(), panel.x_dir.as_tuple(), panel.y_dir.as_tuple())
    rect.TopStartSubmodel = opentd.SubmodelNameData(panel.name)
    rect.BotStartSubmodel = opentd.SubmodelNameData(panel.name)
    rect.TopStartId = 1
    rect.BotStartId = 1
    rect.TopMaterial = material_name
    rect.BotMaterial = "DEFAULT"
    rect.TopOpticalProp = optical_names[panel.outside_optical]
    rect.BotOpticalProp = optical_names[spec.inside_optical]
    _assign_dimension(rect, "TopThickness", spec.thickness_m, None)
    for name in ("BreakdownU", "BreakdownV"):
        breakdown = getattr(rect, name)
        breakdown.Num = spec.divisions
        setattr(rect, name, breakdown)
    rect.Layer = spec.shell_layer
    _commit(rect)
    return rect


def _component_solid(td: Any, opentd: Any, component: ComponentSpec) -> Any:
    brick = td.CreateSolidBrick()
    _assign_dimension(brick, "XMax", component.size.x, None)
    _assign_dimension(brick, "YMax", component.size.y, None)
    _assign_dimension(brick, "ZMax", component.size.z, None)
    _place(opentd, brick, component.origin.as_tuple(), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    brick.StartSubmodel = opentd.SubmodelNameData(component.name)
    brick.StartId = 1
    brick.Layer = component.layer
    for name in ("BreakdownU", "BreakdownV", "BreakdownW"):
        breakdown = getattr(brick, name)
        breakdown.Num = 1
        setattr(brick, name, breakdown)
    _commit(brick)
    return brick


def _contactor(
    td: Any,
    opentd: Any,
    *,
    from_items: list[Any],
    to_items: list[Any],
    value: float,
    expression: str,
    layer: str,
    absolute: bool = False,
) -> None:
    source = opentd.Connection(from_items[0])
    if len(to_items) == 1:
        item = td.CreateContactor(source, opentd.Connection(to_items[0]))
    else:
        item = td.CreateContactor(source, _connections(opentd, to_items))
    item.Layer = layer
    _set_enum(
        item,
        "InputValueType",
        "ABSOLUTE_ADJUST_FOR_UNCONNECTED" if absolute else "PER_AREA_OR_LENGTH",
    )
    _assign_dimension(item, "Tol", 0.001, None)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    args = parser.parse_args(argv)
    summary = build_thermal(load_spec(args.spec))
    print(f"Thermal DWG ({summary['n_panels']} panels) -> {summary['dwg']}")
    return 0
