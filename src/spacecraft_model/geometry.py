"""Thermal faces and the structural shell.

Thermal divisions and structural divisions are separate. The shell welds
nodes that land on the same point. An internal panel edge that lies on
another face is welded along that whole line. Panel thermal nodes map to
the nearest structural node on that face. LCT and STT use an RBE3 spider
to a LOS node.
"""

from __future__ import annotations

from dataclasses import dataclass

from .joints import STUDENT_NODE_LIMIT, ThermalSurface, panel_point, plan_thermal, structural_parameters
from .spec import BusSpec, PanelSpec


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
    if spec.divisions < 2 or spec.structural_divisions < 2 or spec.structural_divisions_internal < 2:
        raise ValueError("divisions must be at least 2")
    panels = {panel.name: panel for panel in spec.panels}
    plan = plan_thermal(spec)
    parameters = structural_parameters(spec)
    surface_panels = {surface.name: surface.panel for surface in plan.surfaces}
    thermal: list[ThermalNode] = []
    for surface in plan.surfaces:
        points = _surface_points(panels[surface.panel], surface, spec.divisions)
        for index, xyz in enumerate(points, start=1):
            thermal.append(ThermalNode(surface.name, index, xyz, "panel"))

    struct_points = {
        panel.name: _grid_points(panel, *parameters[panel.name]) for panel in spec.panels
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
    for panel in spec.panels:
        points = struct_points[panel.name]
        nu = len(parameters[panel.name][0])
        nv = len(parameters[panel.name][1])
        ids = [nid_for(xyz) for xyz in points]
        for iv in range(nv - 1):
            for iu in range(nu - 1):
                a = ids[iv * nu + iu]
                b = ids[iv * nu + iu + 1]
                c = ids[(iv + 1) * nu + iu + 1]
                d = ids[(iv + 1) * nu + iu]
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
                node, los, component_panels, surface_panels, struct_points, panel_structural
            ),
            "role": node.role,
        }
        for node in thermal
    )
    if len(structural) >= STUDENT_NODE_LIMIT:
        raise ValueError(
            f"structural mesh has {len(structural)} nodes, which reaches the Femap student "
            f"limit of {STUDENT_NODE_LIMIT}. shell.structural_divisions is "
            f"{spec.structural_divisions} and shell.structural_divisions_internal is "
            f"{spec.structural_divisions_internal}."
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
    surface_panels: dict[str, str],
    struct_points: dict[str, list[tuple[float, float, float]]],
    panel_structural: dict[str, list[int]],
) -> int:
    if node.role == "component" and node.submodel in los:
        return los[node.submodel]
    if node.role == "component":
        panel = component_panels[node.submodel]
    else:
        panel = surface_panels[node.submodel]
    return _nearest(struct_points[panel], panel_structural[panel], node.xyz)


def _surface_points(panel: PanelSpec, surface: ThermalSurface, divisions: int) -> list[tuple[float, float, float]]:
    points: list[tuple[float, float, float]] = []
    last = divisions - 1
    u0 = float(surface.u0)
    v0 = float(surface.v0)
    u_span = float(surface.u1) - u0
    v_span = float(surface.v1) - v0
    for iv in range(divisions):
        tv = v0 + (iv / last) * v_span
        for iu in range(divisions):
            tu = u0 + (iu / last) * u_span
            points.append(panel_point(panel, tu, tv))
    return points


def _grid_points(
    panel: PanelSpec,
    u_values: list[float],
    v_values: list[float],
) -> list[tuple[float, float, float]]:
    return [panel_point(panel, tu, tv) for tv in v_values for tu in u_values]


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
