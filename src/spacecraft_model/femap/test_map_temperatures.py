"""Temperature mapping that does not need Femap."""

from pathlib import Path

import pytest

from src.spacecraft_model.femap.map_temperatures import (
    _bilinear,
    map_structural_temperatures,
    parse_sinda_nodes,
    render_temp_cards,
)
from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.spec import load_spec

_CASE04_OUT = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_generated"
    r"\transient\04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5.out"
)


def _flat(temp: float) -> dict[tuple[str, int], float]:
    thermal: dict[tuple[str, int], float] = {}
    for name in ("PANEL_MX", "PANEL_PX", "PANEL_MY", "PANEL_PY", "PANEL_MZ", "PANEL_PZ"):
        for local_id in range(1, 26):
            thermal[(name, local_id)] = temp
    thermal[("LCT", 1)] = -1.0
    thermal[("STT", 1)] = -2.0
    return thermal


def test_face_center_is_bilinear_and_los_nodes_use_the_component():
    spec = load_spec()
    mesh = build_mesh(spec)
    thermal = _flat(10.0)
    for local_id in range(1, 26):
        thermal[("PANEL_MZ", local_id)] = 10.0
    thermal[("PANEL_MZ", 13)] = 30.0
    mz = next(panel for panel in spec.panels if panel.name == "PANEL_MZ")
    assert _bilinear(spec, mz, thermal, (0.3, 0.3, 0.005)) == pytest.approx(30.0)
    mapped = map_structural_temperatures(spec, mesh, thermal)
    interior = next(
        node
        for node in mesh.structural_nodes
        if abs(node.xyz[2] - 0.005) < 1e-6 and 0.2 < node.xyz[0] < 0.4 and 0.2 < node.xyz[1] < 0.4
    )
    assert mapped[interior.nid] != pytest.approx(10.0)
    assert mapped[mesh.los_nodes["LCT"]] == pytest.approx(-1.0)
    assert mapped[mesh.los_nodes["STT"]] == pytest.approx(-2.0)


def test_shared_corner_averages_the_faces():
    spec = load_spec()
    mesh = build_mesh(spec)
    thermal = _flat(0.0)
    for local_id in range(1, 26):
        thermal[("PANEL_MZ", local_id)] = 10.0
        thermal[("PANEL_PY", local_id)] = 20.0
        thermal[("PANEL_MX", local_id)] = 30.0
    mapped = map_structural_temperatures(spec, mesh, thermal)
    corner = next(
        node
        for node in mesh.structural_nodes
        if abs(node.xyz[0] - 0.005) < 1e-6
        and abs(node.xyz[1] - 0.6) < 1e-6
        and abs(node.xyz[2] - 0.005) < 1e-6
    )
    assert mapped[corner.nid] == pytest.approx(20.0)


def test_parser_keeps_the_later_value_at_the_same_time(tmp_path: Path):
    path = tmp_path / "sample.out"
    path.write_text(
        "\n".join(
            [
                "  SUBMODEL NAME = LCT",
                "         PROBLEM TIME                  TIMEN                   =  0.00000",
                "                                     DIFFUSION NODES IN INPUT NODE NUMBER ORDER",
                "   T       1=  20.000",
                "                                     ARITHMETIC NODES",
                "  SUBMODEL NAME = LCT",
                "         PROBLEM TIME                  TIMEN                   =  0.00000",
                "                                     DIFFUSION NODES IN INPUT NODE NUMBER ORDER",
                "   T       1= 107.310",
                "                                     ARITHMETIC NODES",
                "  SUBMODEL NAME = LCT",
                "         PROBLEM TIME                  TIMEN                   =  60.5000",
                "                                     DIFFUSION NODES IN INPUT NODE NUMBER ORDER",
                "   T       1=  90.000",
                "                                     ARITHMETIC NODES",
            ]
        ),
        encoding="ascii",
    )
    samples = parse_sinda_nodes(path)
    assert samples[0][0] == pytest.approx(0.0)
    assert samples[0][1][("LCT", 1)] == pytest.approx(107.31)
    assert samples[1][1][("LCT", 1)] == pytest.approx(90.0)
    text = render_temp_cards([(0.0, {7: 107.31})])
    assert "TEMP*               1               7    107.31000000" in text


@pytest.mark.skipif(not _CASE04_OUT.exists(), reason="generated Case 04 .out is not on this machine")
def test_case04_steady_lct_replaces_the_initial_temperature():
    samples = parse_sinda_nodes(_CASE04_OUT)
    by_time = dict(samples)
    assert by_time[0.0][("LCT", 1)] == pytest.approx(107.31, abs=0.05)
    assert len(samples) > 200
