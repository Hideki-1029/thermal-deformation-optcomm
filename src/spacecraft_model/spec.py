"""Load the generated-satellite spec and keep outputs off the hand-built models."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from .paths import DEFAULT_FEMAP_DIR, DEFAULT_FEMAP_MODEL, DEFAULT_SPEC, DEFAULT_TD_DWG
from .placement import (
    assert_closed_box,
    assert_orthonormal,
    attachment_points,
    axis_index,
    contact_marker,
    global_size,
    los_reference,
    origin_from_mount,
    outward_normal,
    support_points,
)


@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)


@dataclass(frozen=True)
class PanelSpec:
    name: str
    origin: Vec3
    x_dir: Vec3
    y_dir: Vec3
    size_x_m: float
    size_y_m: float
    size_x_symbol: str
    size_y_symbol: str
    outside_optical: str
    internal: bool = False


@dataclass(frozen=True)
class LayerSpec:
    name: str
    color: int
    frozen: bool
    off: bool


@dataclass(frozen=True)
class ThermoMaterialSpec:
    name: str
    conductivity_w_per_m_k: float
    density_kg_per_m3: float
    specific_heat_j_per_kg_k: float


@dataclass(frozen=True)
class ComponentSpec:
    name: str
    panel: str
    xyz: Vec3
    origin: Vec3
    size: Vec3
    layer: str
    heat_w: float
    conductance_w_per_k: float
    conductance_symbol: str
    los: bool
    from_marker: int
    ray_trace: bool
    thermo_material: str
    optical: str
    mount_uv: tuple[float, float]
    axis_x: tuple[float, float, float]
    axis_y: tuple[float, float, float]
    boresight: tuple[float, float, float]


@dataclass(frozen=True)
class EdgeContactorSpec:
    source: str
    targets: tuple[str, ...]
    cond_submodel: str
    from_marker: int


@dataclass(frozen=True)
class RigidSpec:
    """RBE3 spider from the hand model. The reference node is the LOS node."""

    name: str
    panel: str
    reference: Vec3
    reference_dof: tuple[int, ...]
    dependent_dof: tuple[int, ...]
    weight: float
    mass_kg: float
    nodes: tuple[Vec3, ...]


@dataclass(frozen=True)
class ConstraintSpec:
    panel: str
    xyz: Vec3
    dof: tuple[int, ...]


@dataclass(frozen=True)
class SymbolSpec:
    name: str
    value: str
    group: str


@dataclass(frozen=True)
class OpticalSpec:
    name: str
    alpha: float
    epsilon: float
    alpha_symbol: str
    epsilon_symbol: str


@dataclass(frozen=True)
class BusSpec:
    name: str
    case_model: str
    source: Path
    thermal_dwg: Path
    structural_dir: Path
    divisions: int
    structural_divisions: int
    structural_divisions_internal: int
    node_positions: str
    thickness_m: float
    initial_temp_c: float
    inside_optical: str
    shell_layer: str
    component_link_layer: str
    analysis_group: str
    analysis_sides: str
    # Empty leaves component solids out of the radiation group. OUTSIDE puts
    # every solid on analysis_group, which is the cavity setting.
    component_analysis_sides: str
    layers: tuple[LayerSpec, ...]
    edge_conductance_symbol: str
    edge_conductance_w_per_k: float
    contactor_tol_m: float
    contact_divisions: int
    face_gap_m: float
    material_name: str
    conductivity_w_per_m_k: float
    density_kg_per_m3: float
    specific_heat_j_per_kg_k: float
    elastic_modulus_pa: float
    poisson_ratio: float
    thermal_expansion_1_per_c: float
    structural_density_kg_per_m3: float
    reference_temperature_c: float
    optics: tuple[OpticalSpec, ...]
    component_materials: tuple[ThermoMaterialSpec, ...]
    panels: tuple[PanelSpec, ...]
    edge_contactors: tuple[EdgeContactorSpec, ...]
    components: tuple[ComponentSpec, ...]
    rigids: tuple[RigidSpec, ...]
    constraints: tuple[ConstraintSpec, ...]
    symbols: tuple[SymbolSpec, ...]

    @property
    def structural_bdf(self) -> Path:
        return self.structural_dir / f"{self.name}.bdf"


def load_spec(path: Path | None = None) -> BusSpec:
    source = Path(path) if path is not None else DEFAULT_SPEC
    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    spec = _parse(raw, source)
    assert_outputs_are_new(spec)
    return spec


def assert_outputs_are_new(spec: BusSpec) -> None:
    """Refuse paths that would overwrite the hand-built DWG or modfem."""
    thermal = spec.thermal_dwg.resolve()
    structural = spec.structural_dir.resolve()
    hand_dwg = DEFAULT_TD_DWG.resolve()
    hand_model = DEFAULT_FEMAP_MODEL.resolve()
    hand_dir = DEFAULT_FEMAP_DIR.resolve()
    if thermal == hand_dwg or hand_dwg.parent == thermal.parent and thermal.name == hand_dwg.name:
        raise ValueError(f"thermal output is the hand-built DWG: {thermal}")
    if hand_dwg.parent.resolve() == thermal.parent:
        raise ValueError(f"thermal output is inside the hand-built TD folder: {thermal}")
    if structural == hand_dir or hand_dir in structural.parents:
        raise ValueError(f"structural output is inside the hand-built Femap folder: {structural}")
    if spec.structural_bdf.resolve() == hand_model:
        raise ValueError(f"structural output is the hand-built model: {hand_model}")


def _parse(raw: dict[str, Any], source: Path) -> BusSpec:
    shell = raw["shell"]
    thermal = raw["thermal"]
    material = raw["material"]
    outputs = raw["outputs"]
    panels = _panels(raw["panels"])
    components = _components(raw["components"], panels, float(thermal["face_gap_m"]))
    rigids = _assemble_rigids(
        raw.get("rigids") or [],
        components,
        panels,
        float(shell["thickness_m"]),
        check=True,
    )
    constraints = _assemble_constraints(raw.get("constraints"), components, panels, check=True)
    spec = BusSpec(
        name=str(raw["name"]),
        case_model=str(raw.get("case_model") or raw["name"]),
        source=source,
        thermal_dwg=Path(outputs["thermal_dwg"]),
        structural_dir=Path(outputs["structural_dir"]),
        divisions=int(shell["divisions"]),
        structural_divisions=int(shell.get("structural_divisions", shell["divisions"])),
        structural_divisions_internal=int(
            shell.get(
                "structural_divisions_internal",
                shell.get("structural_divisions", shell["divisions"]),
            )
        ),
        node_positions=str(shell["node_positions"]),
        thickness_m=float(shell["thickness_m"]),
        initial_temp_c=float(thermal["initial_temp_c"]),
        inside_optical=str(thermal["inside_optical"]),
        shell_layer=str(thermal["shell_layer"]),
        component_link_layer=str(thermal["component_link_layer"]),
        analysis_group=str(thermal["analysis_group"]),
        analysis_sides=str(thermal["analysis_sides"]),
        component_analysis_sides=str(thermal.get("component_analysis_sides") or ""),
        layers=tuple(_layer(entry) for entry in raw["layers"]),
        edge_conductance_symbol=str(thermal["edge_conductance_symbol"]),
        edge_conductance_w_per_k=float(thermal["edge_conductance_w_per_k"]),
        contactor_tol_m=float(thermal["contactor_tol_m"]),
        contact_divisions=int(thermal["contact_divisions"]),
        face_gap_m=float(thermal["face_gap_m"]),
        material_name=str(material["name"]),
        conductivity_w_per_m_k=float(material["conductivity_w_per_m_k"]),
        density_kg_per_m3=float(material["density_kg_per_m3"]),
        specific_heat_j_per_kg_k=float(material["specific_heat_j_per_kg_k"]),
        elastic_modulus_pa=float(material["elastic_modulus_pa"]),
        poisson_ratio=float(material["poisson_ratio"]),
        thermal_expansion_1_per_c=float(material["thermal_expansion_1_per_c"]),
        structural_density_kg_per_m3=float(material["structural_density_kg_per_m3"]),
        reference_temperature_c=float(material["reference_temperature_c"]),
        optics=tuple(_optical(name, entry) for name, entry in raw["optics"].items()),
        component_materials=tuple(
            _thermo_material(name, entry) for name, entry in raw["component_materials"].items()
        ),
        panels=panels,
        edge_contactors=tuple(_edge_contactor(entry) for entry in raw["edge_contactors"]),
        components=components,
        rigids=rigids,
        constraints=constraints,
        symbols=tuple(
            SymbolSpec(str(entry["name"]), str(entry["value"]), str(entry["group"]))
            for entry in raw["symbols"]
        ),
    )
    _check_component_properties(spec)
    _check_component_symbols(spec)
    _check_component_clearance(spec)
    return spec


def _panels(entries: list[dict[str, Any]]) -> tuple[PanelSpec, ...]:
    panels = tuple(_panel(entry) for entry in entries)
    _check_panel_geometry(panels)
    return panels


def _components(
    entries: list[dict[str, Any]], panels: tuple[PanelSpec, ...], face_gap_m: float
) -> tuple[ComponentSpec, ...]:
    found = {panel.name: panel for panel in panels}
    return tuple(_component(entry, found[str(entry["panel"])], face_gap_m) for entry in entries)


def _check_panel_geometry(panels: tuple[PanelSpec, ...]) -> None:
    names = [panel.name for panel in panels]
    if len(names) != len(set(names)):
        raise ValueError(f"panel names are repeated: {names}")
    for panel in panels:
        assert_orthonormal(panel.x_dir.as_tuple(), panel.y_dir.as_tuple(), panel.name)
    outer_names = ("PANEL_MX", "PANEL_PX", "PANEL_MY", "PANEL_PY", "PANEL_MZ", "PANEL_PZ")
    outer = [panel for panel in panels if panel.name in outer_names]
    if len(outer) != len(outer_names):
        missing = [name for name in outer_names if name not in names]
        raise ValueError(f"outer panels are missing: {missing}")
    assert_closed_box(
        tuple(
            (
                panel.name,
                panel.origin.as_tuple(),
                panel.x_dir.as_tuple(),
                panel.y_dir.as_tuple(),
                panel.size_x_m,
                panel.size_y_m,
            )
            for panel in outer
        )
    )


def _check_component_symbols(spec: BusSpec) -> None:
    """``heat_w`` and ``conductance_w_per_k`` must match the TD symbols."""
    values = {item.name: item.value for item in spec.symbols}
    edge = values.get(spec.edge_conductance_symbol)
    if edge is None or not _close_number(float(edge), spec.edge_conductance_w_per_k):
        raise ValueError(
            f"{spec.edge_conductance_symbol} must equal {spec.edge_conductance_w_per_k}"
        )
    for component in spec.components:
        heat_name = f"INT_HEAT_{component.name}"
        cond_name = f"COND_{component.name}_PANEL_ABS"
        if component.conductance_symbol != cond_name:
            raise ValueError(f"{component.name} conductance symbol must be {cond_name}")
        heat = values.get(heat_name)
        cond = values.get(cond_name)
        if heat is None or not _close_number(float(heat), component.heat_w):
            raise ValueError(f"{heat_name} must equal heat_w {component.heat_w}")
        if cond is None or not _close_number(float(cond), component.conductance_w_per_k):
            raise ValueError(f"{cond_name} must equal conductance_w_per_k {component.conductance_w_per_k}")
        for label in (component.name, f"COND_{component.name}_PANEL", heat_name, cond_name):
            if len(label) > 32:
                raise ValueError(f"{label} is {len(label)} characters; Thermal Desktop allows 32")


def _close_number(actual: float, expected: float) -> bool:
    return abs(actual - expected) <= 1.0e-6 * max(1.0, abs(expected))


def _check_component_clearance(spec: BusSpec) -> None:
    """Reject boxes that intersect each other or pass through another panel."""
    for index, left in enumerate(spec.components):
        for right in spec.components[index + 1 :]:
            if _boxes_overlap(left, right):
                raise ValueError(f"{left.name} intersects {right.name}")
        for panel in spec.panels:
            if panel.name == left.panel:
                continue
            if _box_crosses_panel(left, panel):
                raise ValueError(f"{left.name} crosses {panel.name}")


def _boxes_overlap(left: ComponentSpec, right: ComponentSpec) -> bool:
    left_lo = left.origin.as_tuple()
    left_hi = tuple(left_lo[index] + left.size.as_tuple()[index] for index in range(3))
    right_lo = right.origin.as_tuple()
    right_hi = tuple(right_lo[index] + right.size.as_tuple()[index] for index in range(3))
    return all(
        left_hi[index] > right_lo[index] + 1.0e-6 and right_hi[index] > left_lo[index] + 1.0e-6
        for index in range(3)
    )


def _box_crosses_panel(component: ComponentSpec, panel: PanelSpec) -> bool:
    normal = _cross(panel.x_dir.as_tuple(), panel.y_dir.as_tuple())
    axis = axis_index(normal)
    origin = panel.origin.as_tuple()
    end = tuple(
        origin[index]
        + panel.size_x_m * panel.x_dir.as_tuple()[index]
        + panel.size_y_m * panel.y_dir.as_tuple()[index]
        for index in range(3)
    )
    box_lo = component.origin.as_tuple()
    box_hi = tuple(box_lo[index] + component.size.as_tuple()[index] for index in range(3))
    plane = origin[axis]
    if not (box_lo[axis] + 1.0e-5 < plane < box_hi[axis] - 1.0e-5):
        return False
    for index in range(3):
        if index == axis:
            continue
        panel_lo = min(origin[index], end[index])
        panel_hi = max(origin[index], end[index])
        if box_hi[index] <= panel_lo + 1.0e-6 or box_lo[index] >= panel_hi - 1.0e-6:
            return False
    return True


def _check_component_properties(spec: BusSpec) -> None:
    materials = {item.name for item in spec.component_materials}
    optics = {item.name for item in spec.optics}
    for component in spec.components:
        if component.thermo_material not in materials:
            raise ValueError(f"{component.name} thermo material is not defined: {component.thermo_material}")
        if component.optical not in optics:
            raise ValueError(f"{component.name} optical property is not defined: {component.optical}")


def _thermo_material(name: str, entry: dict[str, Any]) -> ThermoMaterialSpec:
    return ThermoMaterialSpec(
        name=str(name),
        conductivity_w_per_m_k=float(entry["conductivity_w_per_m_k"]),
        density_kg_per_m3=float(entry["density_kg_per_m3"]),
        specific_heat_j_per_kg_k=float(entry["specific_heat_j_per_kg_k"]),
    )


def _optical(name: str, entry: dict[str, Any]) -> OpticalSpec:
    return OpticalSpec(
        name=str(name),
        alpha=float(entry["alpha"]),
        epsilon=float(entry["epsilon"]),
        alpha_symbol=str(entry.get("alpha_symbol") or ""),
        epsilon_symbol=str(entry.get("epsilon_symbol") or ""),
    )


def _panel(entry: dict[str, Any]) -> PanelSpec:
    return PanelSpec(
        name=str(entry["name"]),
        origin=_vec(entry["origin_m"]),
        x_dir=_vec(entry["x_dir"]),
        y_dir=_vec(entry["y_dir"]),
        size_x_m=float(entry["size_x_m"]),
        size_y_m=float(entry["size_y_m"]),
        size_x_symbol=str(entry["size_x_symbol"]),
        size_y_symbol=str(entry["size_y_symbol"]),
        outside_optical=str(entry["outside_optical"]),
        internal=bool(entry.get("internal", False)),
    )


def _layer(entry: dict[str, Any]) -> LayerSpec:
    return LayerSpec(
        name=str(entry["name"]),
        color=int(entry["color"]),
        frozen=bool(entry["frozen"]),
        off=bool(entry["is_off"]),
    )


def _component(entry: dict[str, Any], panel: PanelSpec, face_gap_m: float) -> ComponentSpec:
    name = str(entry["name"])
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    if "size_uvn_m" in entry:
        along_u, along_v, thickness = (float(item) for item in entry["size_uvn_m"])
        size = Vec3(*global_size(x_dir, y_dir, along_u, along_v, thickness))
    elif "size_m" in entry:
        size = _vec(entry["size_m"])
    else:
        raise ValueError(f"{name} needs size_m or size_uvn_m")
    if "mount_uv_m" not in entry:
        raise ValueError(f"{name} needs mount_uv_m so the face gap can place it")
    uv = (float(entry["mount_uv_m"][0]), float(entry["mount_uv_m"][1]))
    placed = origin_from_mount(
        panel.origin.as_tuple(),
        x_dir,
        y_dir,
        size.as_tuple(),
        uv,
        face_gap_m,
    )
    origin = Vec3(*placed)
    if "origin_m" in entry and not _close_vec(origin, _vec(entry["origin_m"])):
        raise ValueError(f"{name} origin_m does not match mount_uv_m and face_gap_m")
    center = Vec3(
        origin.x + size.x / 2.0,
        origin.y + size.y / 2.0,
        origin.z + size.z / 2.0,
    )
    if "xyz_m" in entry and not _close_vec(center, _vec(entry["xyz_m"])):
        raise ValueError(f"{name} xyz_m is not the center of the placed solid")
    boresight = outward_normal(x_dir, y_dir)
    marker = contact_marker(x_dir, y_dir)
    if "from_marker" in entry and int(entry["from_marker"]) != marker:
        raise ValueError(
            f"{name} from_marker is {entry['from_marker']}; the {panel.name} face uses {marker}"
        )
    return ComponentSpec(
        name=name,
        panel=str(entry["panel"]),
        xyz=center,
        origin=origin,
        size=size,
        layer=str(entry["layer"]),
        heat_w=float(entry["heat_w"]),
        conductance_w_per_k=float(entry["conductance_w_per_k"]),
        conductance_symbol=str(entry["conductance_symbol"]),
        los=bool(entry.get("los", False)),
        from_marker=marker,
        ray_trace=bool(entry["ray_trace"]),
        thermo_material=str(entry["thermo_material"]),
        optical=str(entry["optical"]),
        mount_uv=uv,
        axis_x=x_dir,
        axis_y=y_dir,
        boresight=boresight,
    )


def _close_vec(actual: Vec3, expected: Vec3) -> bool:
    return all(
        abs(left - right) <= 1.0e-6
        for left, right in zip(actual.as_tuple(), expected.as_tuple(), strict=True)
    )


def _constraint(entry: dict[str, Any]) -> ConstraintSpec:
    return ConstraintSpec(
        panel=str(entry["panel"]),
        xyz=_vec(entry["xyz_m"]),
        dof=_dof(entry["dof"], "constraint"),
    )


_DEFAULT_MASS_KG = {"LCT": 5.0, "STT": 2.0}
_DEFAULT_REFERENCE_DOF = (1, 2, 3, 4, 5, 6)
_DEFAULT_DEPENDENT_DOF = (1, 2, 3)


def remount(spec: BusSpec) -> BusSpec:
    """Rebuild contact markers, RBE3, supports, and LOS from the component mounts."""
    panels = {panel.name: panel for panel in spec.panels}
    components = tuple(
        _reposition(component, panels[component.panel], spec.face_gap_m) for component in spec.components
    )
    return replace(
        spec,
        components=components,
        rigids=_assemble_rigids(spec.rigids, components, spec.panels, spec.thickness_m, check=False),
        constraints=_assemble_constraints(None, components, spec.panels, check=False),
    )


def _reposition(component: ComponentSpec, panel: PanelSpec, face_gap_m: float) -> ComponentSpec:
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    placed = origin_from_mount(
        panel.origin.as_tuple(),
        x_dir,
        y_dir,
        component.size.as_tuple(),
        component.mount_uv,
        face_gap_m,
    )
    origin = Vec3(*placed)
    center = Vec3(
        origin.x + component.size.x / 2.0,
        origin.y + component.size.y / 2.0,
        origin.z + component.size.z / 2.0,
    )
    boresight = outward_normal(x_dir, y_dir)
    return replace(
        component,
        panel=panel.name,
        origin=origin,
        xyz=center,
        from_marker=contact_marker(x_dir, y_dir),
        axis_x=x_dir,
        axis_y=y_dir,
        boresight=boresight,
    )


def _assemble_rigids(
    entries: list[Any],
    components: tuple[ComponentSpec, ...],
    panels: tuple[PanelSpec, ...],
    shell_thickness: float,
    *,
    check: bool,
) -> tuple[RigidSpec, ...]:
    by_name = {_entry_name(entry): entry for entry in entries}
    found = {panel.name: panel for panel in panels}
    rigids: list[RigidSpec] = []
    for component in components:
        if not component.los:
            continue
        panel = found[component.panel]
        reference = Vec3(
            *los_reference(
                panel.origin.as_tuple(),
                panel.x_dir.as_tuple(),
                panel.y_dir.as_tuple(),
                component.origin.as_tuple(),
                component.size.as_tuple(),
                shell_thickness,
            )
        )
        nodes = tuple(
            Vec3(*point)
            for point in attachment_points(
                panel.origin.as_tuple(),
                panel.x_dir.as_tuple(),
                panel.y_dir.as_tuple(),
                component.mount_uv,
                component.name,
            )
        )
        entry = by_name.get(component.name)
        if check and entry is not None:
            _check_rigid_entry(entry, component, reference, nodes)
        rigids.append(
            RigidSpec(
                name=component.name,
                panel=component.panel,
                reference=reference,
                reference_dof=_entry_dof(entry, "reference_dof", _DEFAULT_REFERENCE_DOF),
                dependent_dof=_entry_dof(entry, "dependent_dof", _DEFAULT_DEPENDENT_DOF),
                weight=_entry_float(entry, "weight", 1.0),
                mass_kg=_entry_mass(entry, component.name),
                nodes=nodes,
            )
        )
    return tuple(rigids)


def _assemble_constraints(
    entries: list[dict[str, Any]] | None,
    components: tuple[ComponentSpec, ...],
    panels: tuple[PanelSpec, ...],
    *,
    check: bool,
) -> tuple[ConstraintSpec, ...]:
    stt = next((component for component in components if component.name == "STT"), None)
    if stt is None:
        raise ValueError("STT mount is required to place the 3-2-1 supports")
    found = {panel.name: panel for panel in panels}
    panel = found[stt.panel]
    derived = tuple(
        ConstraintSpec(stt.panel, Vec3(*point), dof)
        for point, dof in support_points(
            panel.origin.as_tuple(),
            panel.x_dir.as_tuple(),
            panel.y_dir.as_tuple(),
            stt.mount_uv,
        )
    )
    if not check or entries is None:
        return derived
    parsed = tuple(_constraint(entry) for entry in entries)
    if len(parsed) != len(derived):
        raise ValueError("constraints do not match the three supports generated from the STT mount")
    for got, expected in zip(parsed, derived, strict=True):
        if got.panel != expected.panel or got.dof != expected.dof or not _close_vec(got.xyz, expected.xyz):
            raise ValueError(
                "a constraint coordinate does not match the STT mount; "
                "delete the constraint list and let the mount generate it"
            )
    return derived


def _check_rigid_entry(
    entry: Any,
    component: ComponentSpec,
    reference: Vec3,
    nodes: tuple[Vec3, ...],
) -> None:
    panel_name = _entry_optional(entry, "panel")
    if panel_name is not None and str(panel_name) != component.panel:
        raise ValueError(f"{component.name} rigid panel is {panel_name}; the mount is on {component.panel}")
    recorded = _entry_optional(entry, "reference_m")
    if recorded is not None and not _close_vec(reference, _vec(list(recorded))):
        raise ValueError(f"{component.name} reference_m does not match the mount")
    recorded_nodes = _entry_optional(entry, "nodes_m")
    if recorded_nodes is None:
        return
    parsed = tuple(_vec(list(item)) for item in recorded_nodes)
    if len(parsed) != len(nodes) or any(
        not _close_vec(got, expected) for got, expected in zip(parsed, nodes, strict=True)
    ):
        raise ValueError(
            f"{component.name} nodes_m do not match the mount; delete them and let the mount generate the RBE3"
        )


def _entry_name(entry: Any) -> str:
    if isinstance(entry, dict):
        return str(entry["name"])
    return str(entry.name)


def _entry_optional(entry: Any, key: str) -> Any:
    if isinstance(entry, dict):
        return entry.get(key)
    if key == "panel":
        return entry.panel
    if key == "reference_m":
        return entry.reference.as_tuple()
    if key == "nodes_m":
        return [node.as_tuple() for node in entry.nodes]
    return getattr(entry, key)


def _entry_mass(entry: Any, name: str) -> float:
    if entry is None:
        try:
            return _DEFAULT_MASS_KG[name]
        except KeyError as exc:
            raise ValueError(f"{name} needs mass_kg") from exc
    if isinstance(entry, dict):
        if "mass_kg" not in entry:
            return _entry_mass(None, name)
        return float(entry["mass_kg"])
    return float(entry.mass_kg)


def _entry_float(entry: Any, key: str, default: float) -> float:
    if entry is None:
        return default
    if isinstance(entry, dict):
        return float(entry[key]) if key in entry else default
    return float(getattr(entry, key))


def _entry_dof(entry: Any, key: str, default: tuple[int, ...]) -> tuple[int, ...]:
    if entry is None:
        return default
    if isinstance(entry, dict):
        if key not in entry:
            return default
        return _dof(entry[key], key)
    return tuple(getattr(entry, key))


def _dof(values: list[int], label: str) -> tuple[int, ...]:
    dof = tuple(int(item) for item in values)
    if not dof or any(item < 1 or item > 6 for item in dof):
        raise ValueError(f"{label} dof must be Nastran components 1..6: {values}")
    return dof


def _edge_contactor(entry: dict[str, Any]) -> EdgeContactorSpec:
    return EdgeContactorSpec(
        source=str(entry["from"]),
        targets=tuple(str(name) for name in entry["to"]),
        cond_submodel=str(entry["cond_submodel"]),
        from_marker=int(entry["from_marker"]),
    )


def _vec(values: list[float]) -> Vec3:
    x, y, z = (float(item) for item in values)
    return Vec3(x, y, z)


def component_panel_gap_m(panel: PanelSpec, component: ComponentSpec) -> float:
    """Distance from the component box to the panel plane.

    The panel normal is the cross product of its axes and points outward.
    The value is positive when the box sits on the inward side. A negative
    value means the box crosses the panel.
    """
    normal = _cross(panel.x_dir.as_tuple(), panel.y_dir.as_tuple())
    origin = panel.origin.as_tuple()
    box = component.origin.as_tuple()
    size = component.size.as_tuple()
    signed: list[float] = []
    for dx in (0.0, size[0]):
        for dy in (0.0, size[1]):
            for dz in (0.0, size[2]):
                point = (box[0] + dx - origin[0], box[1] + dy - origin[1], box[2] + dz - origin[2])
                signed.append(_dot(point, normal))
    return -max(signed)


def _cross(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
