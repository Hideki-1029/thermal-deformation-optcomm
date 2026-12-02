"""Stage 2: moving the STT mount updates contact, RBE3, supports, and LOS together."""

from dataclasses import replace
from pathlib import Path

import pytest

from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.los import los_node_config
from src.spacecraft_model.run_context import plan_reference_write
from src.spacecraft_model.spec import Vec3, _assemble_rigids, load_spec, remount


PX_SPEC = Path("inputs/spacecraft_models/stt_px.yaml")


def _put_stt_on_px(spec):
    components = tuple(
        replace(
            component,
            panel="PANEL_PX",
            mount_uv=(0.470, 0.325),
            size=Vec3(0.08, 0.05, 0.05),
        )
        if component.name == "STT"
        else component
        for component in spec.components
    )
    return remount(replace(spec, components=components))


def _identity(mesh):
    points = {node.nid: node.xyz for node in mesh.structural_nodes}
    return (
        len(mesh.structural_nodes),
        len(mesh.quads),
        [(spider.name, spider.dependents) for spider in mesh.spiders],
        [(support.nid, support.dof) for support in mesh.supports],
        {name: points[nid] for name, nid in mesh.los_nodes.items()},
    )


def test_baseline_mount_keeps_the_hand_los():
    spec = load_spec()
    mesh = build_mesh(spec)
    points = {node.nid: node.xyz for node in mesh.structural_nodes}
    assert points[mesh.los_nodes["LCT"]] == pytest.approx((0.3, 0.3, 0.05))
    assert points[mesh.los_nodes["STT"]] == pytest.approx((0.3, 0.3, 0.95))
    assert [component.from_marker for component in spec.components] == [16, 32, 4, 8]
    assert next(component.boresight for component in spec.components if component.name == "LCT") == pytest.approx(
        (0.0, 0.0, -1.0)
    )


def test_one_stt_mount_edit_moves_contact_rigid_support_and_los():
    baseline = load_spec()
    moved = _put_stt_on_px(baseline)
    stt = next(component for component in moved.components if component.name == "STT")
    assert stt.panel == "PANEL_PX"
    assert stt.from_marker == 2
    assert stt.boresight == pytest.approx((1.0, 0.0, 0.0))
    assert stt.xyz.as_tuple() == pytest.approx((0.5549, 0.3, 0.5))
    rigid = next(item for item in moved.rigids if item.name == "STT")
    assert rigid.panel == "PANEL_PX"
    assert rigid.mass_kg == pytest.approx(2.0)
    assert rigid.reference.as_tuple() == pytest.approx((0.55, 0.3, 0.5))
    assert [node.as_tuple()[0] for node in rigid.nodes] == pytest.approx([0.595, 0.595, 0.595, 0.595])
    assert [constraint.panel for constraint in moved.constraints] == ["PANEL_PX"] * 3
    assert [constraint.dof for constraint in moved.constraints] == [(1, 2, 3), (1, 2), (1,)]
    assert moved.constraints[0].xyz.as_tuple() == pytest.approx((0.595, 0.290, 0.445))
    leg = moved.constraints[1].xyz.as_tuple()[2] - moved.constraints[0].xyz.as_tuple()[2]
    assert leg == pytest.approx(0.02)

    mesh = build_mesh(moved)
    points = {node.nid: node.xyz for node in mesh.structural_nodes}
    assert points[mesh.los_nodes["STT"]] == pytest.approx((0.55, 0.3, 0.5))
    assert points[mesh.los_nodes["LCT"]] == pytest.approx((0.3, 0.3, 0.05))
    stt_spider = next(spider for spider in mesh.spiders if spider.name == "STT")
    assert len(stt_spider.dependents) == 4
    assert [points[nid][0] for nid in stt_spider.dependents] == pytest.approx([0.595] * 4)

    config = los_node_config(moved, mesh)
    assert config["reference_surfaces"]["LCT_nominal_los_axis"]["unit_vector"] == pytest.approx(
        [0.0, 0.0, -1.0]
    )
    assert config["reference_surfaces"]["STT_attitude_frame"]["boresight"] == pytest.approx([1.0, 0.0, 0.0])
    assert config["points"]["STT"]["cad_position_m"] == pytest.approx([0.55, 0.3, 0.5])
    assert config["points"]["STT"]["node_id"] == mesh.los_nodes["STT"]

    restored = remount(
        replace(
            moved,
            components=tuple(
                baseline_component if baseline_component.name == "STT" else moved_component
                for baseline_component, moved_component in zip(
                    baseline.components, moved.components, strict=True
                )
            ),
        )
    )
    assert _identity(build_mesh(restored)) == _identity(build_mesh(baseline))


def test_px_fixture_matches_the_mount_edit_and_leaves_the_reference():
    baseline = load_spec()
    fixture = load_spec(PX_SPEC)
    assert fixture.name == "stt_px"
    assert fixture.thermal_dwg != baseline.thermal_dwg
    assert fixture.structural_dir != baseline.structural_dir
    assert plan_reference_write(fixture.thermal_dwg, "overwrite") == "write"
    assert plan_reference_write(fixture.structural_bdf, "new") == "write"
    assert plan_reference_write(baseline.thermal_dwg, "reuse") == "skip"
    assert _identity(build_mesh(fixture)) == _identity(build_mesh(_put_stt_on_px(baseline)))


def test_stale_rigid_nodes_are_rejected():
    baseline = load_spec()
    moved = _put_stt_on_px(baseline)
    entries = []
    for rigid in baseline.rigids:
        entry = {
            "name": rigid.name,
            "mass_kg": rigid.mass_kg,
            "panel": "PANEL_PX" if rigid.name == "STT" else rigid.panel,
            "nodes_m": [node.as_tuple() for node in rigid.nodes],
        }
        entries.append(entry)
    with pytest.raises(ValueError, match="nodes_m"):
        _assemble_rigids(
            entries,
            moved.components,
            baseline.panels,
            baseline.thickness_m,
            check=True,
        )
