"""Thermal faces and the structural shell.

Thermal divisions and structural divisions are separate. The shell welds
nodes that land on the same point. Panel thermal nodes map to the nearest
structural node on that face. LCT and STT use an RBE3 spider to a LOS node.
"""

from __future__ import annotations

from dataclasses import dataclass

from .spec import BusSpec, PanelSpec, Vec3


@dataclass(frozen=True)
class ThermalNode:
    submodel: str
    local_id: int
    xyz: tuple[float, float, float]
    role: str


@dataclass(frozen=True)
class StructuralNode:
    nid: int
    xyz: tuple[float, float, float]


@dataclass(frozen=True)
class Quad:
    eid: int
    nodes: tuple[int, int, int, int]


@dataclass(frozen=True)
class Spider:
    eid: int
    name: str
    reference: int
    dependents: tuple[int, ...]
    reference_dof: tuple[int, ...]
    dependent_dof: tuple[int, ...]
    weight: float


@dataclass(frozen=True)
class PointMass:
    eid: int
    nid: int
    kg: float


@dataclass(frozen=True)
class Support:
    nid: int
    dof: tuple[int, ...]
    xyz: tuple[float, float, float]


@dataclass(frozen=True)
class ModelMesh:
    thermal_nodes: tuple[ThermalNode, ...]
    structural_nodes: tuple[StructuralNode, ...]
    quads: tuple[Quad, ...]
    spiders: tuple[Spider, ...]
    masses: tuple[PointMass, ...]
    supports: tuple[Support, ...]
    los_nodes: dict[str, int]
    node_map: tuple[dict[str, object], ...]


def build_mesh(spec: BusSpec) -> ModelMesh:
    if spec.divisions < 2 or spec.structural_divisions < 2:
        raise ValueError("divisions must be at least 2")
    panels = {panel.name: panel for panel in spec.panels}
    thermal: list[ThermalNode] = []
    for panel in spec.panels:
        points = _panel_points(panel, spec.divisions)
        for index, xyz in enumerate(points, start=1):
            thermal.append(ThermalNode(panel.name, index, xyz, "panel"))

    struct_points = {
        panel.name: _panel_points(panel, spec.structural_divisions) for panel in spec.panels
    }
    merged: dict[tuple[float, float, float], int] = {}
    structural: list[StructuralNode] = []

    def nid_for(xyz: tuple[float, float, float]) -> int:
        key = _key(xyz)
        found = merged.get(key)
        if found is not None:
            return found
        nid = len(structural) + 1
        merged[key] = nid
        structural.append(StructuralNode(nid, xyz))
        return nid

    quads: list[Quad] = []
    n = spec.structural_divisions
    for panel in spec.panels:
        points = struct_points[panel.name]
        ids = [nid_for(xyz) for xyz in points]
        for iv in range(n - 1):
            for iu in range(n - 1):
                a = ids[iv * n + iu]
                b = ids[iv * n + iu + 1]
                c = ids[(iv + 1) * n + iu + 1]
                d = ids[(iv + 1) * n + iu]
                quads.append(Quad(len(quads) + 1, (a, b, c, d)))

    panel_structural = {
        name: [nid_for(xyz) for xyz in points] for name, points in struct_points.items()
    }
    for component in spec.components:
        if component.panel not in panels:
            raise ValueError(f"{component.name} panel {component.panel} is not defined")
        thermal.append(ThermalNode(component.name, 1, component.xyz.as_tuple(), "component"))

    spiders: list[Spider] = []
    masses: list[PointMass] = []
    los: dict[str, int] = {}
    next_eid = len(quads) + 1
    for rigid in spec.rigids:
        if rigid.panel not in struct_points:
            raise ValueError(f"{rigid.name} panel {rigid.panel} is not defined")
        dependents: list[int] = []
        for node in rigid.nodes:
            chosen = _nearest(
                struct_points[rigid.panel],
                panel_structural[rigid.panel],
                node.as_tuple(),
            )
            if chosen in dependents:
                raise ValueError(f"{rigid.name} spider nodes landed on the same structural node")
            dependents.append(chosen)
        reference = nid_for(rigid.reference.as_tuple())
        spiders.append(
            Spider(
                next_eid,
                rigid.name,
                reference,
                tuple(dependents),
                rigid.reference_dof,
                rigid.dependent_dof,
                rigid.weight,
            )
        )
        next_eid += 1
        masses.append(PointMass(next_eid, reference, rigid.mass_kg))
        next_eid += 1
        los[rigid.name] = reference
    component_panels = {component.name: component.panel for component in spec.components}

    supports: list[Support] = []
    used: set[int] = set()
    for constraint in spec.constraints:
        if constraint.panel not in struct_points:
            raise ValueError(f"constraint panel {constraint.panel} is not defined")
        chosen = _nearest_unused(
            struct_points[constraint.panel],
            panel_structural[constraint.panel],
            constraint.xyz.as_tuple(),
            used,
        )
        used.add(chosen)
        supports.append(Support(chosen, constraint.dof, _xyz_of(structural, chosen)))

    node_map = tuple(
        {
            "thermal_submodel": node.submodel,
            "thermal_id": node.local_id,
            "x_m": node.xyz[0],
            "y_m": node.xyz[1],
            "z_m": node.xyz[2],
            "structural_id": _mapped_structural_id(
                node, los, component_panels, struct_points, panel_structural
            ),
            "role": node.role,
        }
        for node in thermal
    )
    return ModelMesh(
        thermal_nodes=tuple(thermal),
        structural_nodes=tuple(structural),
        quads=tuple(quads),
        spiders=tuple(spiders),
        masses=tuple(masses),
        supports=tuple(supports),
        los_nodes=los,
        node_map=node_map,
    )


def _mapped_structural_id(
    node: ThermalNode,
    los: dict[str, int],
    component_panels: dict[str, str],
    struct_points: dict[str, list[tuple[float, float, float]]],
    panel_structural: dict[str, list[int]],
) -> int:
    if node.role == "component" and node.submodel in los:
        return los[node.submodel]
    panel = component_panels[node.submodel] if node.role == "component" else node.submodel
    return _nearest(struct_points[panel], panel_structural[panel], node.xyz)


def _panel_points(panel: PanelSpec, divisions: int) -> list[tuple[float, float, float]]:
    points: list[tuple[float, float, float]] = []
    last = divisions - 1
    for iv in range(divisions):
        tv = iv / last
        for iu in range(divisions):
            tu = iu / last
            points.append(_place(panel.origin, panel.x_dir, panel.y_dir, panel.size_x_m, panel.size_y_m, tu, tv))
    return points


def _place(
    origin: Vec3,
    x_dir: Vec3,
    y_dir: Vec3,
    size_x: float,
    size_y: float,
    tu: float,
    tv: float,
) -> tuple[float, float, float]:
    return (
        origin.x + tu * size_x * x_dir.x + tv * size_y * y_dir.x,
        origin.y + tu * size_x * x_dir.y + tv * size_y * y_dir.y,
        origin.z + tu * size_x * x_dir.z + tv * size_y * y_dir.z,
    )


def _nearest(
    points: list[tuple[float, float, float]],
    ids: list[int],
    target: tuple[float, float, float],
) -> int:
    best = min(range(len(points)), key=lambda index: _dist2(points[index], target))
    return ids[best]


def _nearest_unused(
    points: list[tuple[float, float, float]],
    ids: list[int],
    target: tuple[float, float, float],
    used: set[int],
) -> int:
    order = sorted(range(len(points)), key=lambda index: _dist2(points[index], target))
    for index in order:
        if ids[index] not in used:
            return ids[index]
    raise ValueError(f"no free structural node near {target}")


def _xyz_of(nodes: list[StructuralNode], nid: int) -> tuple[float, float, float]:
    for node in nodes:
        if node.nid == nid:
            return node.xyz
    raise KeyError(nid)


def _dist2(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def _key(xyz: tuple[float, float, float]) -> tuple[float, float, float]:
    return tuple(round(component, 6) for component in xyz)
