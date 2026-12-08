"""Joints where one panel edge lies on another panel face.

Outer-box edges already meet at the box corners, so those stay on the YAML
edge contactors. An edge that lands in the middle of a face, or an internal
panel edge that lands on an outer edge, is joined here.

The structural mesh inserts the intersection across the receiving face and
welds the edge nodes onto that line. The thermal rectangles are split along
the same line so an edge contactor has an edge to meet. The two halves of a
split panel are tied with a large conductance so the split does not add a
joint resistance. The real joint uses the panel edge conductance.
"""

from __future__ import annotations

from dataclasses import dataclass

from .spec import BusSpec, ComponentSpec, PanelSpec

STUDENT_NODE_LIMIT = 32000
CONTINUITY_W_PER_M_K = 1.0e6
_TD_SUBMODEL_LIMIT = 32
_PLANE_M = 1.0e-6
_PARAM = 1.0e-5
# Thermal Desktop labels, not a u-then-v sequence. Marker 1 is Along Y at
# X=0 and 4 is Along Y at Xmax. Marker 8 is Along X at Y=0 and 2 is Along X
# at Ymax. Marker 10 sets both Y edges, so the outer-box contactors never
# separate 2 from 8.
_EDGE_BIT = {"u0": 1, "v0": 8, "u1": 4, "v1": 2}
_EDGES = ("u0", "u1", "v0", "v1")


@dataclass(frozen=True)
class FaceJoint:
    """One panel edge lying on another panel's face."""

    stem: str
    stem_edge: str
    receiver: str
    axis: str
    param: float
    span: tuple[float, float]
    start_param: float
    end_param: float
    interior: bool


@dataclass(frozen=True)
class ThermalSurface:
    name: str
    panel: str
    origin: tuple[float, float, float]
    x_dir: tuple[float, float, float]
    y_dir: tuple[float, float, float]
    size_x_m: float
    size_y_m: float
    size_x_symbol: str | None
    size_y_symbol: str | None
    u0: float
    u1: float
    v0: float
    v1: float
    top_optical: str
    bot_optical: str


@dataclass(frozen=True)
class ThermalContactor:
    source: str
    targets: tuple[str, ...]
    from_marker: int
    cond_submodel: str
    conductance_w_per_k: float
    conductance_symbol: str | None


@dataclass(frozen=True)
class ThermalPlan:
    surfaces: tuple[ThermalSurface, ...]
    contactors: tuple[ThermalContactor, ...]


def find_joints(spec: BusSpec) -> tuple[FaceJoint, ...]:
    """Edges that lie on another panel. A crossing through both interiors is rejected."""
    _reject_shared_planes(spec.panels)
    _reject_crossings(spec.panels)
    joints: list[FaceJoint] = []
    for stem in spec.panels:
        for edge in _EDGES:
            joints.extend(_edge_joint(stem, edge, spec.panels))
    return tuple(joints)


def structural_parameters(spec: BusSpec) -> dict[str, tuple[list[float], list[float]]]:
    """Parameter samples for each panel, including joint lines.

    A joint edge copies the receiving panel's nodes so every edge node is
    shared. ``structural_divisions_internal`` is used only on an internal
    panel direction that no joint fixes.
    """
    if spec.structural_divisions < 2 or spec.structural_divisions_internal < 2:
        raise ValueError("divisions must be at least 2")
    panels = {panel.name: panel for panel in spec.panels}
    joints = find_joints(spec)
    cuts_u, cuts_v = _cut_parameters(joints)
    lists = {
        panel.name: _base_lists(spec, panel, cuts_u.get(panel.name, set()), cuts_v.get(panel.name, set()))
        for panel in spec.panels
    }
    for _ in range(len(spec.panels) + 2):
        updated = {
            panel.name: _impose(
                panel,
                joints,
                lists,
                cuts_u.get(panel.name, set()),
                cuts_v.get(panel.name, set()),
                spec,
            )
            for panel in spec.panels
        }
        if all(_same(updated[name], lists[name]) for name in lists):
            return updated
        lists = updated
    names = ", ".join(panels)
    raise ValueError(f"joint mesh did not settle: {names}")


def plan_thermal(spec: BusSpec) -> ThermalPlan:
    """Rectangles and edge contactors, including splits along interior joints."""
    panels = {panel.name: panel for panel in spec.panels}
    joints = find_joints(spec)
    surfaces = _surfaces(spec, joints)
    by_panel: dict[str, tuple[ThermalSurface, ...]] = {}
    for surface in surfaces:
        by_panel.setdefault(surface.panel, ())
        by_panel[surface.panel] = (*by_panel[surface.panel], surface)
    contactors = (
        *_listed_contactors(spec, by_panel),
        *_continuity_contactors(surfaces),
        *_joint_contactors(spec, joints, by_panel),
    )
    names = [item.cond_submodel for item in contactors]
    if len(names) != len(set(names)):
        raise ValueError(f"contactor submodels are repeated: {names}")
    for name in [surface.name for surface in surfaces] + names:
        if len(name) > _TD_SUBMODEL_LIMIT:
            raise ValueError(
                f"Thermal Desktop submodel {name} is {len(name)} characters; "
                f"the limit is {_TD_SUBMODEL_LIMIT}"
            )
    return ThermalPlan(surfaces, contactors)


def component_mount_surfaces(
    panel: PanelSpec,
    component: ComponentSpec,
    surfaces: tuple[ThermalSurface, ...],
) -> tuple[ThermalSurface, ...]:
    """Pieces of the mount panel that the component footprint actually covers.

    A face contactor aimed at a split piece the box does not touch makes a
    zero-contact conductor. The footprint is the brick face nearest the panel.
    """
    u0, u1, v0, v1 = _component_footprint_uv(panel, component)
    if u0 < -_PARAM or v0 < -_PARAM or u1 > 1.0 + _PARAM or v1 > 1.0 + _PARAM:
        raise ValueError(f"{component.name} footprint leaves {panel.name}")
    found = tuple(
        surface
        for surface in surfaces
        if surface.panel == panel.name
        and u1 > surface.u0 + _PARAM
        and u0 < surface.u1 - _PARAM
        and v1 > surface.v0 + _PARAM
        and v0 < surface.v1 - _PARAM
    )
    if not found:
        raise ValueError(f"{component.name} footprint misses every piece of {panel.name}")
    return found


def _component_footprint_uv(
    panel: PanelSpec, component: ComponentSpec
) -> tuple[float, float, float, float]:
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    normal = _cross(x_dir, y_dir)
    origin = panel.origin.as_tuple()
    box = component.origin.as_tuple()
    size = component.size.as_tuple()
    corners: list[tuple[float, float, float]] = []
    signed: list[float] = []
    for dx in (0.0, size[0]):
        for dy in (0.0, size[1]):
            for dz in (0.0, size[2]):
                point = (box[0] + dx, box[1] + dy, box[2] + dz)
                delta = tuple(point[index] - origin[index] for index in range(3))
                corners.append(point)
                signed.append(_dot(delta, normal))
    limit = max(signed) - 1.0e-6
    face = [point for point, value in zip(corners, signed, strict=True) if value >= limit]
    params = [_panel_uv(panel, point) for point in face]
    return (
        min(item[0] for item in params),
        max(item[0] for item in params),
        min(item[1] for item in params),
        max(item[1] for item in params),
    )


def panel_point(panel: PanelSpec, u: float, v: float) -> tuple[float, float, float]:
    origin = panel.origin.as_tuple()
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    return (
        origin[0] + u * panel.size_x_m * x_dir[0] + v * panel.size_y_m * y_dir[0],
        origin[1] + u * panel.size_x_m * x_dir[1] + v * panel.size_y_m * y_dir[1],
        origin[2] + u * panel.size_x_m * x_dir[2] + v * panel.size_y_m * y_dir[2],
    )


def panel_divisions(spec: BusSpec, panel: PanelSpec) -> int:
    if panel.internal:
        return spec.structural_divisions_internal
    return spec.structural_divisions


def _edge_joint(stem: PanelSpec, edge: str, panels: tuple[PanelSpec, ...]) -> list[FaceJoint]:
    start_uv, end_uv = _edge_uv(edge)
    start = panel_point(stem, *start_uv)
    end = panel_point(stem, *end_uv)
    found: list[FaceJoint] = []
    for receiver in panels:
        if receiver.name == stem.name:
            continue
        start_hit = _panel_uv(receiver, start)
        end_hit = _panel_uv(receiver, end)
        if start_hit[2] > _PLANE_M or end_hit[2] > _PLANE_M:
            continue
        if not (_inside(start_hit[0], start_hit[1]) and _inside(end_hit[0], end_hit[1])):
            raise ValueError(f"{stem.name} {edge} meets {receiver.name} but does not lie on its face")
        du = abs(start_hit[0] - end_hit[0])
        dv = abs(start_hit[1] - end_hit[1])
        if du > _PARAM and dv > _PARAM:
            raise ValueError(
                f"{stem.name} {edge} lies on {receiver.name} but is not parallel to that panel's u or v"
            )
        if du <= _PARAM and dv <= _PARAM:
            continue
        if du <= _PARAM:
            axis = "u"
            param = 0.5 * (start_hit[0] + end_hit[0])
            start_param = start_hit[1]
            end_param = end_hit[1]
        else:
            axis = "v"
            param = 0.5 * (start_hit[1] + end_hit[1])
            start_param = start_hit[0]
            end_param = end_hit[0]
        found.append(
            FaceJoint(
                stem.name,
                edge,
                receiver.name,
                axis,
                param,
                (min(start_param, end_param), max(start_param, end_param)),
                start_param,
                end_param,
                _PARAM < param < 1.0 - _PARAM,
            )
        )
    if len(found) > 1:
        names = ", ".join(joint.receiver for joint in found)
        raise ValueError(f"{stem.name} {edge} lies on more than one panel: {names}")
    return found


def _cut_parameters(
    joints: tuple[FaceJoint, ...],
) -> tuple[dict[str, set[float]], dict[str, set[float]]]:
    cuts_u: dict[str, set[float]] = {}
    cuts_v: dict[str, set[float]] = {}
    for joint in joints:
        cuts_u.setdefault(joint.receiver, set())
        cuts_v.setdefault(joint.receiver, set())
        span = set(joint.span)
        if joint.axis == "u":
            cuts_v[joint.receiver].update(span)
            if joint.interior:
                cuts_u[joint.receiver].add(joint.param)
        else:
            cuts_u[joint.receiver].update(span)
            if joint.interior:
                cuts_v[joint.receiver].add(joint.param)
    return cuts_u, cuts_v


def _base_lists(
    spec: BusSpec,
    panel: PanelSpec,
    cuts_u: set[float],
    cuts_v: set[float],
) -> tuple[list[float], list[float]]:
    count = panel_divisions(spec, panel)
    return _uniq([*_uniform(count), *cuts_u]), _uniq([*_uniform(count), *cuts_v])


def _impose(
    panel: PanelSpec,
    joints: tuple[FaceJoint, ...],
    lists: dict[str, tuple[list[float], list[float]]],
    cuts_u: set[float],
    cuts_v: set[float],
    spec: BusSpec,
) -> tuple[list[float], list[float]]:
    sources_u: list[list[float]] = []
    sources_v: list[list[float]] = []
    for joint in joints:
        if joint.stem != panel.name:
            continue
        mapped = _mapped_samples(joint, lists)
        if joint.stem_edge in ("v0", "v1"):
            sources_u.append(mapped)
        else:
            sources_v.append(mapped)
    fallback_u, fallback_v = _base_lists(spec, panel, cuts_u, cuts_v)
    return (
        _uniq([*_choose(sources_u, fallback_u), *cuts_u]),
        _uniq([*_choose(sources_v, fallback_v), *cuts_v]),
    )


def _mapped_samples(
    joint: FaceJoint,
    lists: dict[str, tuple[list[float], list[float]]],
) -> list[float]:
    receiver_u, receiver_v = lists[joint.receiver]
    varying = receiver_v if joint.axis == "u" else receiver_u
    lo, hi = joint.span
    samples = [value for value in varying if lo - _PARAM <= value <= hi + _PARAM]
    span = joint.end_param - joint.start_param
    if abs(span) <= _PARAM:
        raise ValueError(f"{joint.stem} {joint.stem_edge} has no length on {joint.receiver}")
    return _uniq([(value - joint.start_param) / span for value in samples])


def _choose(sources: list[list[float]], fallback: list[float]) -> list[float]:
    if not sources:
        return fallback
    merged: list[float] = []
    for source in sources:
        merged.extend(source)
    return _uniq(merged)


def _surfaces(spec: BusSpec, joints: tuple[FaceJoint, ...]) -> tuple[ThermalSurface, ...]:
    cuts_u: dict[str, set[float]] = {}
    cuts_v: dict[str, set[float]] = {}
    for joint in joints:
        if not joint.interior:
            continue
        cuts_u.setdefault(joint.receiver, set())
        cuts_v.setdefault(joint.receiver, set())
        if joint.axis == "u":
            cuts_u[joint.receiver].add(joint.param)
        else:
            cuts_v[joint.receiver].add(joint.param)
    surfaces: list[ThermalSurface] = []
    for panel in spec.panels:
        u_bounds = _uniq([0.0, *cuts_u.get(panel.name, ()), 1.0])
        v_bounds = _uniq([0.0, *cuts_v.get(panel.name, ()), 1.0])
        top, bottom = _optics(spec, panel)
        full = len(u_bounds) == 2 and len(v_bounds) == 2
        for iv, (v0, v1) in enumerate(zip(v_bounds, v_bounds[1:])):
            for iu, (u0, u1) in enumerate(zip(u_bounds, u_bounds[1:])):
                surfaces.append(
                    _surface(
                        panel,
                        u0,
                        u1,
                        v0,
                        v1,
                        panel.name if full else f"{panel.name}__{iu}_{iv}",
                        top,
                        bottom,
                        full,
                    )
                )
    return tuple(surfaces)


def _optics(spec: BusSpec, panel: PanelSpec) -> tuple[str, str]:
    if panel.internal:
        return spec.inside_optical, spec.inside_optical
    return panel.outside_optical, spec.inside_optical


def _surface(
    panel: PanelSpec,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    name: str,
    top: str,
    bottom: str,
    full: bool,
) -> ThermalSurface:
    return ThermalSurface(
        name,
        panel.name,
        panel_point(panel, u0, v0),
        panel.x_dir.as_tuple(),
        panel.y_dir.as_tuple(),
        (u1 - u0) * panel.size_x_m,
        (v1 - v0) * panel.size_y_m,
        panel.size_x_symbol if full else None,
        panel.size_y_symbol if full else None,
        u0,
        u1,
        v0,
        v1,
        top,
        bottom,
    )


def _listed_contactors(
    spec: BusSpec,
    by_panel: dict[str, tuple[ThermalSurface, ...]],
) -> list[ThermalContactor]:
    found: list[ThermalContactor] = []
    for edge in spec.edge_contactors:
        targets = tuple(surface.name for name in edge.targets for surface in by_panel[name])
        pieces = [
            (surface, _original_marker(surface, edge.from_marker))
            for surface in by_panel[edge.source]
        ]
        pieces = [(surface, marker) for surface, marker in pieces if marker]
        if not pieces:
            raise ValueError(f"{edge.source} lost the edges selected by marker {edge.from_marker}")
        for index, (surface, marker) in enumerate(pieces):
            found.append(
                ThermalContactor(
                    surface.name,
                    targets,
                    marker,
                    edge.cond_submodel if index == 0 else f"{edge.cond_submodel}_{index}",
                    spec.edge_conductance_w_per_k,
                    spec.edge_conductance_symbol,
                )
            )
    return found


def _tag(panel: str) -> str:
    return panel.removeprefix("PANEL_") or panel


def _piece_tag(surface: ThermalSurface) -> str:
    prefix = f"{surface.panel}__"
    if not surface.name.startswith(prefix):
        return "0_0"
    return surface.name[len(prefix) :]


def _continuity_contactors(surfaces: tuple[ThermalSurface, ...]) -> list[ThermalContactor]:
    by_panel: dict[str, list[ThermalSurface]] = {}
    for surface in surfaces:
        by_panel.setdefault(surface.panel, []).append(surface)
    found: list[ThermalContactor] = []
    for panel, pieces in by_panel.items():
        for left in pieces:
            for right in pieces:
                pair = _continuity_pair(left, right)
                if pair is None:
                    continue
                source, marker = pair
                target = right.name if source is left else left.name
                found.append(
                    ThermalContactor(
                        source.name,
                        (target,),
                        marker,
                        f"TIE_{_tag(panel)}_{_piece_tag(source)}_{_piece_tag(right if source is left else left)}".upper(),
                        CONTINUITY_W_PER_M_K,
                        None,
                    )
                )
    return found


def _continuity_pair(
    left: ThermalSurface, right: ThermalSurface
) -> tuple[ThermalSurface, int] | None:
    if left.panel != right.panel or left.name == right.name:
        return None
    same_v = abs(left.v0 - right.v0) <= _PARAM and abs(left.v1 - right.v1) <= _PARAM
    same_u = abs(left.u0 - right.u0) <= _PARAM and abs(left.u1 - right.u1) <= _PARAM
    if same_v and abs(left.u1 - right.u0) <= _PARAM:
        return left, _EDGE_BIT["u1"]
    if same_u and abs(left.v1 - right.v0) <= _PARAM:
        return left, _EDGE_BIT["v1"]
    return None


def _joint_contactors(
    spec: BusSpec,
    joints: tuple[FaceJoint, ...],
    by_panel: dict[str, tuple[ThermalSurface, ...]],
) -> list[ThermalContactor]:
    panels = {panel.name: panel for panel in spec.panels}
    found: list[ThermalContactor] = []
    for joint in joints:
        if not panels[joint.stem].internal and not panels[joint.receiver].internal:
            continue
        sources = _edge_pieces(by_panel[joint.stem], joint.stem_edge)
        targets = _receiver_pieces(by_panel[joint.receiver], joint)
        if not sources or not targets:
            raise ValueError(f"{joint.stem} {joint.stem_edge} has no thermal edge on {joint.receiver}")
        marker = _EDGE_BIT[joint.stem_edge]
        for index, source in enumerate(sources):
            name = f"J_{_tag(joint.stem)}_{joint.stem_edge}_{_tag(joint.receiver)}".upper()
            if len(sources) > 1:
                name = f"{name}_{index}"
            found.append(
                ThermalContactor(
                    source.name,
                    tuple(piece.name for piece in targets),
                    marker,
                    name,
                    spec.edge_conductance_w_per_k,
                    spec.edge_conductance_symbol,
                )
            )
    return found


def _edge_pieces(pieces: tuple[ThermalSurface, ...], edge: str) -> list[ThermalSurface]:
    if edge == "u0":
        return [piece for piece in pieces if piece.u0 <= _PARAM]
    if edge == "u1":
        return [piece for piece in pieces if piece.u1 >= 1.0 - _PARAM]
    if edge == "v0":
        return [piece for piece in pieces if piece.v0 <= _PARAM]
    return [piece for piece in pieces if piece.v1 >= 1.0 - _PARAM]


def _receiver_pieces(pieces: tuple[ThermalSurface, ...], joint: FaceJoint) -> list[ThermalSurface]:
    if joint.interior and joint.axis == "u":
        return [piece for piece in pieces if abs(piece.u1 - joint.param) <= _PARAM]
    if joint.interior and joint.axis == "v":
        return [piece for piece in pieces if abs(piece.v1 - joint.param) <= _PARAM]
    if joint.axis == "u":
        return _edge_pieces(pieces, "u0" if joint.param <= 0.5 else "u1")
    return _edge_pieces(pieces, "v0" if joint.param <= 0.5 else "v1")


def _original_marker(surface: ThermalSurface, requested: int) -> int:
    marker = 0
    if surface.u0 <= _PARAM and requested & _EDGE_BIT["u0"]:
        marker |= _EDGE_BIT["u0"]
    if surface.v0 <= _PARAM and requested & _EDGE_BIT["v0"]:
        marker |= _EDGE_BIT["v0"]
    if surface.u1 >= 1.0 - _PARAM and requested & _EDGE_BIT["u1"]:
        marker |= _EDGE_BIT["u1"]
    if surface.v1 >= 1.0 - _PARAM and requested & _EDGE_BIT["v1"]:
        marker |= _EDGE_BIT["v1"]
    return marker


def _reject_shared_planes(panels: tuple[PanelSpec, ...]) -> None:
    frames = [_frame(panel) for panel in panels]
    for index, left in enumerate(frames):
        if left is None:
            continue
        for right in frames[index + 1 :]:
            if right is None or left.axis != right.axis or abs(left.value - right.value) > _PLANE_M:
                continue
            if _ranges_overlap(left.ranges, right.ranges):
                raise ValueError(f"{left.name} and {right.name} lie on the same plane")


def _reject_crossings(panels: tuple[PanelSpec, ...]) -> None:
    frames = [_frame(panel) for panel in panels]
    for index, left in enumerate(frames):
        if left is None:
            continue
        for right in frames[index + 1 :]:
            if right is None or left.axis == right.axis:
                continue
            free = next(axis for axis in range(3) if axis != left.axis and axis != right.axis)
            if not _contains(left.ranges[right.axis], right.value, strict=True):
                continue
            if not _contains(right.ranges[left.axis], left.value, strict=True):
                continue
            start = max(left.ranges[free][0], right.ranges[free][0])
            end = min(left.ranges[free][1], right.ranges[free][1])
            if end - start > _PLANE_M:
                raise ValueError(
                    f"{left.name} and {right.name} cross through both faces. "
                    "Join an edge of one panel to the face of the other."
                )


@dataclass(frozen=True)
class _Frame:
    name: str
    axis: int
    value: float
    ranges: dict[int, tuple[float, float]]


def _frame(panel: PanelSpec) -> _Frame | None:
    normal = _cross(panel.x_dir.as_tuple(), panel.y_dir.as_tuple())
    axis = max(range(3), key=lambda index: abs(normal[index]))
    if abs(abs(normal[axis]) - 1.0) > 1.0e-6:
        return None
    corners = [panel_point(panel, u, v) for u in (0.0, 1.0) for v in (0.0, 1.0)]
    ranges = {
        index: (min(corner[index] for corner in corners), max(corner[index] for corner in corners))
        for index in range(3)
        if index != axis
    }
    return _Frame(panel.name, axis, corners[0][axis], ranges)


def _ranges_overlap(
    left: dict[int, tuple[float, float]], right: dict[int, tuple[float, float]]
) -> bool:
    return all(_overlap(left[axis], right[axis]) for axis in left if axis in right)


def _overlap(left: tuple[float, float], right: tuple[float, float]) -> bool:
    return min(left[1], right[1]) - max(left[0], right[0]) > _PLANE_M


def _contains(interval: tuple[float, float], value: float, *, strict: bool) -> bool:
    if strict:
        return interval[0] + _PLANE_M < value < interval[1] - _PLANE_M
    return interval[0] - _PLANE_M <= value <= interval[1] + _PLANE_M


def _edge_uv(edge: str) -> tuple[tuple[float, float], tuple[float, float]]:
    if edge == "u0":
        return (0.0, 0.0), (0.0, 1.0)
    if edge == "u1":
        return (1.0, 0.0), (1.0, 1.0)
    if edge == "v0":
        return (0.0, 0.0), (1.0, 0.0)
    return (0.0, 1.0), (1.0, 1.0)


def _panel_uv(panel: PanelSpec, xyz: tuple[float, float, float]) -> tuple[float, float, float]:
    origin = panel.origin.as_tuple()
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    delta = tuple(xyz[index] - origin[index] for index in range(3))
    along_x = _dot(delta, x_dir)
    along_y = _dot(delta, y_dir)
    normal = _cross(x_dir, y_dir)
    return along_x / panel.size_x_m, along_y / panel.size_y_m, abs(_dot(delta, normal))


def _inside(u: float, v: float) -> bool:
    return -_PARAM <= u <= 1.0 + _PARAM and -_PARAM <= v <= 1.0 + _PARAM


def _uniform(count: int) -> list[float]:
    last = count - 1
    return [index / last for index in range(count)]


def _uniq(values: list[float] | set[float]) -> list[float]:
    found: list[float] = []
    for value in sorted(float(item) for item in values):
        if not found or abs(value - found[-1]) > _PARAM:
            found.append(value)
    return found


def _same(left: tuple[list[float], list[float]], right: tuple[list[float], list[float]]) -> bool:
    return _same_list(left[0], right[0]) and _same_list(left[1], right[1])


def _same_list(left: list[float], right: list[float]) -> bool:
    return len(left) == len(right) and all(abs(a - b) <= _PARAM for a, b in zip(left, right, strict=True))


def _dot(left: tuple[float, float, float], right: tuple[float, float, float]) -> float:
    return left[0] * right[0] + left[1] * right[1] + left[2] * right[2]


def _cross(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )
