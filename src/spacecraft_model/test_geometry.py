"""Mesh and deck tests that do not need Thermal Desktop or Femap."""

from dataclasses import replace

import pytest

from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.femap.nastran_bdf import render_bdf
from src.spacecraft_model.paths import DEFAULT_FEMAP_DIR, DEFAULT_TD_DWG
from src.spacecraft_model.spec import assert_outputs_are_new, component_panel_gap_m, load_spec


def test_box_nodes_match_the_extracted_corners():
    spec = load_spec()
    mesh = build_mesh(spec)
    panel_nodes = [node for node in mesh.thermal_nodes if node.role == "panel"]
    assert len(panel_nodes) == 6 * 25
    assert len(mesh.thermal_nodes) == 154
    mx = next(node for node in panel_nodes if node.submodel == "PANEL_MX" and node.local_id == 1)
    assert mx.xyz == pytest.approx((0.005, 0.0, 0.005))
    py = next(node for node in panel_nodes if node.submodel == "PANEL_PY" and node.local_id == 6)
    assert py.xyz == pytest.approx((0.1525, 0.6, 0.005))

    corner_ids = {
        row["structural_id"]
        for row in mesh.node_map
        if row["role"] == "panel"
        and abs(float(row["x_m"]) - 0.005) < 1e-9
        and abs(float(row["y_m"])) < 1e-9
        and abs(float(row["z_m"]) - 0.005) < 1e-9
    }
    assert len(corner_ids) == 1
    assert spec.structural_divisions == 58
    edge = spec.structural_divisions - 2
    assert len(mesh.structural_nodes) == 6 * edge * edge + 12 * edge + 8 + 2
    assert len(mesh.quads) == 6 * (spec.structural_divisions - 1) ** 2
    assert len({support.nid for support in mesh.supports}) == 3
    assert [(spider.name, len(spider.dependents)) for spider in mesh.spiders] == [
        ("LCT", 4),
        ("STT", 4),
    ]
    assert [mass.kg for mass in mesh.masses] == [5.0, 2.0]
    los = {node.nid: node.xyz for node in mesh.structural_nodes}
    assert los[mesh.los_nodes["LCT"]] == pytest.approx((0.3, 0.3, 0.05))
    assert los[mesh.los_nodes["STT"]] == pytest.approx((0.3, 0.3, 0.95))
    for support, constraint in zip(mesh.supports, spec.constraints, strict=True):
        assert support.xyz == pytest.approx(constraint.xyz.as_tuple(), abs=0.012)
    leg_x = _distance(mesh.supports[0].xyz, mesh.supports[1].xyz)
    leg_y = _distance(mesh.supports[0].xyz, mesh.supports[2].xyz)
    assert leg_x == pytest.approx(0.02, abs=0.003)
    assert leg_y == pytest.approx(0.02, abs=0.003)

    text = render_bdf(spec, mesh)
    assert "MAT1,1,7.0327+10,,0.33,2685.002,2.376-5,23.9" in text
    assert "PSHELL,1,1,0.01,1,,1" in text
    assert "CQUAD4,1,1," in text
    assert "RBE3," not in text
    assert "      1.     123" in text
    assert _rbe3_nodes(text) == [list(spider.dependents) for spider in mesh.spiders]
    assert "CONM2," in text
    assert "RBE2," not in text
    assert "SPC1,1,123," in text
    assert text.strip().endswith("ENDDATA")


def _rbe3_nodes(text: str) -> list[list[int]]:
    cards: list[list[str]] = []
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("RBE3"):
            current = [line]
            cards.append(current)
        elif current is not None and line.startswith("+"):
            current.append(line)
        else:
            current = None
    found: list[list[int]] = []
    for card in cards:
        fields: list[str] = []
        for index, line in enumerate(card):
            body = line[:72].ljust(72)
            row = [body[start : start + 8].strip() for start in range(0, 72, 8)]
            fields.extend(row[1:] if index else row)
        found.append([int(item) for item in fields[7:] if item])
    return found


def _distance(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def test_hand_femap_model_is_recognized():
    from src.spacecraft_model.femap.import_structural import is_hand_femap_model

    assert is_hand_femap_model(
        r"C:\Users\Hide\Femap\research_model\research_model.modfem"
    )
    assert not is_hand_femap_model(
        r"C:\Users\Hide\Femap\research_model_generated\research_model_generated.modfem"
    )
    assert not is_hand_femap_model("")


def test_contactors_match_the_hand_edge_and_face_split():
    spec = load_spec()
    assert spec.node_positions == "EDGE"
    assert spec.contactor_tol_m == pytest.approx(0.001)
    assert spec.contact_divisions == 10
    assert spec.face_gap_m == pytest.approx(0.0001)
    assert [(edge.cond_submodel, edge.from_marker) for edge in spec.edge_contactors] == [
        ("COND_PANEL_MZ", 15),
        ("COND_PANEL_PZ_PXMXPYMY", 15),
        ("COND_PANEL_MX", 10),
        ("COND_PANEL_PX", 10),
    ]
    assert [(item.name, item.from_marker, item.ray_trace) for item in spec.components] == [
        ("LCT", 16, True),
        ("STT", 32, True),
        ("PCDU", 4, True),
        ("PROP", 8, True),
    ]
    assert [(item.name, item.thermo_material, item.optical) for item in spec.components] == [
        ("LCT", "A5052", "CHIEF_BlackPaint"),
        ("STT", "A5052", "CHIEF_BlackPaint"),
        ("PCDU", "CHIEF_POWER_PCDU", "CHIEF_BlackPaint"),
        ("PROP", "CHIEF_FF_THRUSTER", "CHIEF_BlackPaint"),
    ]
    materials = {item.name: item for item in spec.component_materials}
    assert materials["CHIEF_POWER_PCDU"].density_kg_per_m3 == pytest.approx(457.5609756097561)
    assert materials["CHIEF_FF_THRUSTER"].conductivity_w_per_m_k == pytest.approx(1.7)
    assert materials["CHIEF_FF_THRUSTER"].specific_heat_j_per_kg_k == pytest.approx(1711.63)
    paint = next(item for item in spec.optics if item.name == "CHIEF_BlackPaint")
    assert paint.alpha == pytest.approx(0.92)
    assert paint.epsilon == pytest.approx(0.85)
    panels = {panel.name: panel for panel in spec.panels}
    for component in spec.components:
        gap_m = component_panel_gap_m(panels[component.panel], component)
        assert gap_m == pytest.approx(spec.face_gap_m, abs=1e-6)


def test_output_paths_stay_off_the_hand_built_models():
    spec = load_spec()
    assert_outputs_are_new(spec)
    with pytest.raises(ValueError):
        assert_outputs_are_new(replace(spec, thermal_dwg=DEFAULT_TD_DWG))
    with pytest.raises(ValueError):
        assert_outputs_are_new(replace(spec, structural_dir=DEFAULT_FEMAP_DIR))
