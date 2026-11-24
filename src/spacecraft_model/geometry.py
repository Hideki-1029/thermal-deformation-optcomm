"""Panel mesh shared by the thermal faces and the structural shell.

Thermal faces keep their own edge nodes. The structural shell welds nodes
that land on the same point, so the box is one shell. A coordinate map
connects the two.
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
class RigidArm:
    eid: int
    master: int
    slave: int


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
    arms: tuple[RigidArm, ...]
    supports: tuple[Support, ...]
    los_panel_nodes: dict[str, int]
    node_map: tuple[dict[str, object], ...]


def build_mesh(spec: BusSpec) -> ModelMesh:
    if spec.divisions < 2:
        raise ValueError("divisions must be at least 2")
    panels = {panel.name: panel for panel in spec.panels}
    thermal: list[ThermalNode] = []
    panel_points: dict[str, list[tuple[float, float, float]]] = {}
    for panel in spec.panels:
        points = _panel_points(panel, spec.divisions)
        panel_points[panel.name] = points
        for index, xyz in enumerate(points, start=1):
            thermal.append(ThermalNode(panel.name, index, xyz, "panel"))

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
    n = spec.divisions
    for panel in spec.panels:
        points = panel_points[panel.name]
        ids = [nid_for(xyz) for xyz in points]
        for iv in range(n - 1):
            for iu in range(n - 1):
                a = ids[iv * n + iu]
                b = ids[iv * n + iu + 1]
                c = ids[(iv + 1) * n + iu + 1]
                d = ids[(iv + 1) * n + iu]
                quads.append(Quad(len(quads) + 1, (a, b, c, d)))

    panel_structural = {
        name: [nid_for(xyz) for xyz in points] for name, points in panel_points.items()
    }
    arms: list[RigidArm] = []
    los: dict[str, int] = {}
    next_eid = len(quads) + 1
    for component in spec.components:
        if component.panel not in panels:
            raise ValueError(f"{component.name} panel {component.panel} is not defined")
        xyz = component.xyz.as_tuple()
        thermal.append(ThermalNode(component.name, 1, xyz, "component"))
        slave = nid_for(xyz)
        master = _nearest(
            panel_points[component.panel],
            panel_structural[component.panel],
            xyz,
        )
        arms.append(RigidArm(next_eid, master, slave))
        next_eid += 1
        if component.los:
            los[component.name] = master

    supports: list[Support] = []
    used: set[int] = set()
    for constraint in spec.constraints:
        if constraint.panel not in panel_points:
            raise ValueError(f"constraint panel {constraint.panel} is not defined")
        chosen = _nearest_unused(
            panel_points[constraint.panel],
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
            "structural_id": nid_for(node.xyz),
            "role": node.role,
        }
        for node in thermal
    )
    return ModelMesh(
        thermal_nodes=tuple(thermal),
        structural_nodes=tuple(structural),
        quads=tuple(quads),
        arms=tuple(arms),
        supports=tuple(supports),
        los_panel_nodes=los,
        node_map=node_map,
    )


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
