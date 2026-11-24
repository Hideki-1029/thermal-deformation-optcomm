"""Mesh and deck tests that do not need Thermal Desktop or Femap."""

from dataclasses import replace

import pytest

from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.femap.nastran_bdf import render_bdf
from src.spacecraft_model.paths import DEFAULT_FEMAP_DIR, DEFAULT_TD_DWG
from src.spacecraft_model.spec import assert_outputs_are_new, load_spec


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
    assert len(mesh.quads) == 6 * 16
    assert len({support.nid for support in mesh.supports}) == 3
    assert mesh.los_panel_nodes["STT"] != mesh.los_panel_nodes["LCT"]

    text = render_bdf(spec, mesh)
    assert "MAT1,1,7.0327+10,,0.33,2685.002,2.376-5,23.9" in text
    assert "PSHELL,1,1,0.01,1,,1" in text
    assert "CQUAD4,1,1," in text
    assert "SPC1,1,123," in text
    assert text.strip().endswith("ENDDATA")


def test_output_paths_stay_off_the_hand_built_models():
    spec = load_spec()
    assert_outputs_are_new(spec)
    with pytest.raises(ValueError):
        assert_outputs_are_new(replace(spec, thermal_dwg=DEFAULT_TD_DWG))
    with pytest.raises(ValueError):
        assert_outputs_are_new(replace(spec, structural_dir=DEFAULT_FEMAP_DIR))
