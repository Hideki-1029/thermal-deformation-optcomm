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


@dataclass(frozen=True)
class BusSpec:
    name: str
    source: Path
    thermal_dwg: Path
    structural_dir: Path
    divisions: int
    thickness_m: float
    initial_temp_c: float
    inside_optical: str
    shell_layer: str
    component_link_layer: str
    layers: tuple[LayerSpec, ...]
    edge_conductance_symbol: str
    edge_conductance_w_per_k: float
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
    panels: tuple[PanelSpec, ...]
    edge_contactors: tuple[tuple[str, tuple[str, ...]], ...]
    components: tuple[ComponentSpec, ...]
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
    return BusSpec(
        name=str(raw["name"]),
        source=source,
        thermal_dwg=Path(outputs["thermal_dwg"]),
        structural_dir=Path(outputs["structural_dir"]),
        divisions=int(shell["divisions"]),
        thickness_m=float(shell["thickness_m"]),
        initial_temp_c=float(thermal["initial_temp_c"]),
        inside_optical=str(thermal["inside_optical"]),
        shell_layer=str(thermal["shell_layer"]),
        component_link_layer=str(thermal["component_link_layer"]),
        layers=tuple(_layer(entry) for entry in raw["layers"]),
        edge_conductance_symbol=str(thermal["edge_conductance_symbol"]),
        edge_conductance_w_per_k=float(thermal["edge_conductance_w_per_k"]),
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
        panels=tuple(_panel(entry) for entry in raw["panels"]),
        edge_contactors=tuple(
            (str(entry["from"]), tuple(str(name) for name in entry["to"]))
            for entry in raw["edge_contactors"]
        ),
        components=tuple(_component(entry) for entry in raw["components"]),
        constraints=tuple(_constraint(entry) for entry in raw["constraints"]),
        symbols=tuple(
            SymbolSpec(str(entry["name"]), str(entry["value"]), str(entry["group"]))
            for entry in raw["symbols"]
        ),
    )


def _optical(name: str, entry: dict[str, Any]) -> OpticalSpec:
    return OpticalSpec(
        name=str(name),
        alpha=float(entry["alpha"]),
        epsilon=float(entry["epsilon"]),
        alpha_symbol=str(entry.get("alpha_symbol") or ""),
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
    )


def _constraint(entry: dict[str, Any]) -> ConstraintSpec:
    dof = tuple(int(item) for item in entry["dof"])
    if not dof or any(item < 1 or item > 6 for item in dof):
        raise ValueError(f"constraint dof must be Nastran components 1..6: {entry}")
    return ConstraintSpec(panel=str(entry["panel"]), xyz=_vec(entry["xyz_m"]), dof=dof)


def _vec(values: list[float]) -> Vec3:
    x, y, z = (float(item) for item in values)
    return Vec3(x, y, z)
