"""Load the generated-satellite spec and keep outputs off the hand-built models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .paths import DEFAULT_FEMAP_DIR, DEFAULT_FEMAP_MODEL, DEFAULT_SPEC, DEFAULT_TD_DWG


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
    source: Path
    thermal_dwg: Path
    structural_dir: Path
    divisions: int
    structural_divisions: int
    node_positions: str
    thickness_m: float
    initial_temp_c: float
    inside_optical: str
    shell_layer: str
    component_link_layer: str
    analysis_group: str
    analysis_sides: str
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
    spec = BusSpec(
        name=str(raw["name"]),
        source=source,
        thermal_dwg=Path(outputs["thermal_dwg"]),
        structural_dir=Path(outputs["structural_dir"]),
        divisions=int(shell["divisions"]),
        structural_divisions=int(shell.get("structural_divisions", shell["divisions"])),
        node_positions=str(shell["node_positions"]),
        thickness_m=float(shell["thickness_m"]),
        initial_temp_c=float(thermal["initial_temp_c"]),
        inside_optical=str(thermal["inside_optical"]),
        shell_layer=str(thermal["shell_layer"]),
        component_link_layer=str(thermal["component_link_layer"]),
        analysis_group=str(thermal["analysis_group"]),
        analysis_sides=str(thermal["analysis_sides"]),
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
        panels=tuple(_panel(entry) for entry in raw["panels"]),
        edge_contactors=tuple(_edge_contactor(entry) for entry in raw["edge_contactors"]),
        components=tuple(_component(entry) for entry in raw["components"]),
        rigids=tuple(_rigid(entry) for entry in raw.get("rigids", ())),
        constraints=tuple(_constraint(entry) for entry in raw["constraints"]),
        symbols=tuple(
            SymbolSpec(str(entry["name"]), str(entry["value"]), str(entry["group"]))
            for entry in raw["symbols"]
        ),
    )
    _check_component_properties(spec)
    return spec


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
    )


def _layer(entry: dict[str, Any]) -> LayerSpec:
    return LayerSpec(
        name=str(entry["name"]),
        color=int(entry["color"]),
        frozen=bool(entry["frozen"]),
        off=bool(entry["is_off"]),
    )


def _component(entry: dict[str, Any]) -> ComponentSpec:
    return ComponentSpec(
        name=str(entry["name"]),
        panel=str(entry["panel"]),
        xyz=_vec(entry["xyz_m"]),
        origin=_vec(entry["origin_m"]),
        size=_vec(entry["size_m"]),
        layer=str(entry["layer"]),
        heat_w=float(entry["heat_w"]),
        conductance_w_per_k=float(entry["conductance_w_per_k"]),
        conductance_symbol=str(entry["conductance_symbol"]),
        los=bool(entry.get("los", False)),
        from_marker=int(entry["from_marker"]),
        ray_trace=bool(entry["ray_trace"]),
        thermo_material=str(entry["thermo_material"]),
        optical=str(entry["optical"]),
    )


def _rigid(entry: dict[str, Any]) -> RigidSpec:
    reference_dof = _dof(entry["reference_dof"], "rigid reference")
    dependent_dof = _dof(entry["dependent_dof"], "rigid dependent")
    nodes = tuple(_vec(item) for item in entry["nodes_m"])
    if len(nodes) < 2:
        raise ValueError(f"{entry['name']} spider needs at least two panel nodes")
    return RigidSpec(
        name=str(entry["name"]),
        panel=str(entry["panel"]),
        reference=_vec(entry["reference_m"]),
        reference_dof=reference_dof,
        dependent_dof=dependent_dof,
        weight=float(entry["weight"]),
        mass_kg=float(entry["mass_kg"]),
        nodes=nodes,
    )


def _constraint(entry: dict[str, Any]) -> ConstraintSpec:
    return ConstraintSpec(
        panel=str(entry["panel"]),
        xyz=_vec(entry["xyz_m"]),
        dof=_dof(entry["dof"], "constraint"),
    )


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
