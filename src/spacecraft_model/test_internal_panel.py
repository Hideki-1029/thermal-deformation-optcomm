"""Internal panel joints. No Thermal Desktop or Femap session."""

from dataclasses import replace
from pathlib import Path

import pytest

from src.spacecraft_model.femap.map_temperatures import map_structural_temperatures
from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.joints import (
    STUDENT_NODE_LIMIT,
    component_mount_surfaces,
    plan_thermal,
    structural_parameters,
)
from src.spacecraft_model.joints import _panel_uv
from src.spacecraft_model.spec import PanelSpec, Vec3, load_spec

_SPEC_DIR = Path(__file__).resolve().parents[2] / "inputs" / "spacecraft_models"


def _panel(
    name: str,
    origin: tuple[float, float, float],
    x_dir: tuple[float, float, float],
    y_dir: tuple[float, float, float],
    size_x: float,
    size_y: float,
) -> PanelSpec:
    return PanelSpec(
        name,
        Vec3(*origin),
        Vec3(*x_dir),
        Vec3(*y_dir),
        size_x,
        size_y,
        "",
        "",
        "PANEL_MX",
        internal=True,
    )


def _with_panels(spec, *panels: PanelSpec, internal_divisions: int | None = None):
    updates: dict[str, object] = {"panels": spec.panels + panels}
    if internal_divisions is not None:
        updates["structural_divisions_internal"] = internal_divisions
    return replace(spec, **updates)


def _bulkhead() -> PanelSpec:
    return _panel("PANEL_BULK", (0.3, 0.0, 0.005), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.60, 0.99)


def _on(panel: PanelSpec, xyz: tuple[float, float, float]) -> bool:
    u, v, distance = _panel_uv(panel, xyz)
    return distance <= 1.0e-6 and -1.0e-5 <= u <= 1.0 + 1.0e-5 and -1.0e-5 <= v <= 1.0 + 1.0e-5


def _shell_components(mesh) -> int:
    parent: dict[int, int] = {}

    def find(node: int) -> int:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    nodes: set[int] = set()
    for quad in mesh.quads:
        nodes.update(quad.nodes)
        first = quad.nodes[0]
        for node in quad.nodes[1:]:
            union(first, node)
    return len({find(node) for node in nodes})


def test_thermal_submodel_names_fit_the_desktop_limit():
    spec = load_spec("inputs/spacecraft_models/internal_z.yaml")
    plan = plan_thermal(spec)
    names = [surface.name for surface in plan.surfaces]
    names.extend(contact.cond_submodel for contact in plan.contactors)
    assert names
    assert max(len(name) for name in names) <= 32
    assert all(name == name.upper() for name in names)
    assert any(name.startswith("TIE_") for name in names)
    assert any(name.startswith("J_INT_") for name in names)
    assert {
        contact.cond_submodel: contact.from_marker
        for contact in plan.contactors
        if contact.cond_submodel.startswith("J_INT_")
    } == {
        "J_INT_U0_MX": 1,
        "J_INT_U1_PX": 4,
        "J_INT_V0_MY": 8,
        "J_INT_V1_PY": 2,
    }
    assert {contact.from_marker for contact in plan.contactors if contact.cond_submodel.startswith("TIE_")} == {4}


def test_baseline_grid_and_contactors_stay_unchanged():
    spec = load_spec()
    expected = [index / 57 for index in range(58)]
    for u_values, v_values in structural_parameters(spec).values():
        assert u_values == pytest.approx(expected)
        assert v_values == pytest.approx(expected)
    plan = plan_thermal(spec)
    assert [surface.name for surface in plan.surfaces] == [panel.name for panel in spec.panels]
    assert [
        (
            contact.source,
            contact.targets,
            contact.from_marker,
            contact.cond_submodel,
            contact.conductance_w_per_k,
            contact.conductance_symbol,
        )
        for contact in plan.contactors
    ] == [
        (
            edge.source,
            edge.targets,
            edge.from_marker,
            edge.cond_submodel,
            spec.edge_conductance_w_per_k,
            spec.edge_conductance_symbol,
        )
        for edge in spec.edge_contactors
    ]
    assert _shell_components(build_mesh(spec)) == 1


def test_bulkhead_shares_each_outer_edge_and_stays_under_the_node_limit():
    spec = load_spec()
    bulk = _bulkhead()
    model = _with_panels(spec, bulk, internal_divisions=4)
    mesh = build_mesh(model)
    baseline = build_mesh(spec)
    assert len(mesh.structural_nodes) == len(baseline.structural_nodes) + 58 * 58
    assert len(mesh.structural_nodes) < STUDENT_NODE_LIMIT
    assert _shell_components(mesh) == 1
    panels = {panel.name: panel for panel in model.panels}
    for name in ("PANEL_MY", "PANEL_PY", "PANEL_MZ", "PANEL_PZ"):
        shared = [
            node
            for node in mesh.structural_nodes
            if _on(panels["PANEL_BULK"], node.xyz) and _on(panels[name], node.xyz)
        ]
        assert len(shared) == spec.structural_divisions


def test_free_internal_direction_uses_its_own_division_count():
    spec = load_spec()
    part = _panel("PANEL_PART", (0.3, 0.0, 0.2), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.60, 0.40)
    model = _with_panels(spec, part, internal_divisions=3)
    u_values, v_values = structural_parameters(model)["PANEL_PART"]
    assert len(u_values) == 3
    assert len(v_values) > 3
    assert _shell_components(build_mesh(model)) == 1


def test_internal_edge_on_an_internal_face_is_one_shell():
    spec = load_spec()
    bulk = _bulkhead()
    rib = _panel("PANEL_RIB", (0.3, 0.3, 0.005), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.295, 0.99)
    model = _with_panels(spec, bulk, rib)
    mesh = build_mesh(model)
    assert _shell_components(mesh) == 1
    panels = {panel.name: panel for panel in model.panels}
    edge = [
        node
        for node in mesh.structural_nodes
        if abs(node.xyz[0] - 0.3) < 1.0e-6 and abs(node.xyz[1] - 0.3) < 1.0e-6
    ]
    assert len(edge) >= spec.structural_divisions
    assert all(_on(panels["PANEL_BULK"], node.xyz) and _on(panels["PANEL_RIB"], node.xyz) for node in edge)


def test_crossing_through_both_faces_is_rejected():
    spec = load_spec()
    bulk = _bulkhead()
    other = _panel("PANEL_CROSS", (0.005, 0.3, 0.005), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.59, 0.99)
    model = _with_panels(spec, bulk, other)
    with pytest.raises(ValueError, match="cross through both faces"):
        build_mesh(model)


def test_diagonal_joint_is_rejected():
    spec = load_spec()
    diagonal = _panel(
        "PANEL_DIAG",
        (0.1, 0.1, 0.005),
        (0.70710678118, 0.70710678118, 0.0),
        (0.0, 0.0, 1.0),
        0.2,
        0.4,
    )
    with pytest.raises(ValueError, match="not parallel"):
        build_mesh(_with_panels(spec, diagonal))


def test_node_budget_names_both_division_settings():
    spec = load_spec()
    coarse = replace(spec, structural_divisions=80, structural_divisions_internal=80)
    with pytest.raises(ValueError, match="32000") as raised:
        build_mesh(coarse)
    message = str(raised.value)
    assert "structural_divisions is 80" in message
    assert "structural_divisions_internal is 80" in message


def test_joint_temperature_comes_from_the_internal_panel():
    spec = load_spec()
    model = _with_panels(spec, _bulkhead())
    mesh = build_mesh(model)
    plan = plan_thermal(model)
    thermal: dict[tuple[str, int], float] = {}
    for surface in plan.surfaces:
        value = 40.0 if surface.panel == "PANEL_BULK" else 0.0
        if surface.panel == "PANEL_BULK":
            assert surface.top_optical == "Black"
            assert surface.bot_optical == "Black"
        for local_id in range(1, spec.divisions**2 + 1):
            thermal[(surface.name, local_id)] = value
    thermal[("LCT", 1)] = 1.0
    thermal[("STT", 1)] = 2.0
    bulk_contact = [
        contact
        for contact in plan.contactors
        if contact.source == "PANEL_BULK" and contact.conductance_symbol == spec.edge_conductance_symbol
    ]
    assert bulk_contact
    assert {contact.conductance_w_per_k for contact in bulk_contact} == {spec.edge_conductance_w_per_k}
    assert any(contact.conductance_symbol is None and contact.conductance_w_per_k == 1.0e6 for contact in plan.contactors)
    my_pieces = [surface for surface in plan.surfaces if surface.panel == "PANEL_MY"]
    assert len(my_pieces) == 2

    mapped = map_structural_temperatures(model, mesh, thermal)
    assert len(mapped) == len(mesh.structural_nodes)
    panels = {panel.name: panel for panel in model.panels}
    joint = next(
        node
        for node in mesh.structural_nodes
        if _on(panels["PANEL_BULK"], node.xyz) and _on(panels["PANEL_MY"], node.xyz)
    )
    outer = next(
        node
        for node in mesh.structural_nodes
        if abs(node.xyz[0] - 0.005) < 1.0e-6 and 0.1 < node.xyz[1] < 0.5 and 0.2 < node.xyz[2] < 0.8
    )
    assert mapped[joint.nid] == pytest.approx(40.0)
    assert mapped[outer.nid] == pytest.approx(0.0)
    assert mapped[mesh.los_nodes["LCT"]] == pytest.approx(1.0)
    assert mapped[mesh.los_nodes["STT"]] == pytest.approx(2.0)


def _mount_names(spec) -> dict[str, tuple[str, ...]]:
    plan = plan_thermal(spec)
    panels = {panel.name: panel for panel in spec.panels}
    return {
        component.name: tuple(
            surface.name
            for surface in component_mount_surfaces(panels[component.panel], component, plan.surfaces)
        )
        for component in spec.components
    }


def test_split_face_contact_uses_only_the_overlapping_piece():
    spec = load_spec(_SPEC_DIR / "internal_zy.yaml")
    assert _mount_names(spec) == {
        "LCT": ("PANEL_MZ",),
        "STT": ("PANEL_PZ__0_0",),
        "PCDU": ("PANEL_MY__1_0",),
        "PROP": ("PANEL_PY__0_0",),
    }


def test_added_components_stay_clear_and_meet_one_piece():
    spec = load_spec(_SPEC_DIR / "internal_zy_c1.yaml")
    assert spec.component_analysis_sides == "OUTSIDE"
    assert _mount_names(spec) == {
        "LCT": ("PANEL_MZ",),
        "STT": ("PANEL_PZ__0_0",),
        "PCDU": ("PANEL_MY__1_0",),
        "PROP": ("PANEL_PY__0_0",),
        "BAT": ("PANEL_MX__0_0",),
        "OBC": ("PANEL_MY__0_0",),
        "TX": ("PANEL_PX__1_1",),
        "RW": ("PANEL_PY__1_0",),
        "GYRO": ("PANEL_PZ__0_0",),
    }
    flags = {item.name: item.value for item in spec.symbols}
    for name in ("BAT", "OBC", "TX", "RW", "GYRO"):
        assert flags[f"IS_COMPO_{name}"] == "1"
        component = next(item for item in spec.components if item.name == name)
        assert component.los is False
        assert component.ray_trace is True
        assert component.optical == "CHIEF_BlackPaint"
