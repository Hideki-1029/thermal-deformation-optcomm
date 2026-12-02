"""LOS node config generated from a mounted STT and LCT."""

from __future__ import annotations

from .geometry import ModelMesh
from .spec import BusSpec


def los_node_config(spec: BusSpec, mesh: ModelMesh) -> dict[str, object]:
    """Point ids, LCT boresight, and the STT attitude frame for one model."""
    by_id = {node.nid: node.xyz for node in mesh.structural_nodes}
    components = {component.name: component for component in spec.components}
    positions = {
        name: [float(value) for value in by_id[mesh.los_nodes[name]]]
        for name in ("LCT", "STT")
    }
    points: dict[str, object] = {
        name: {"node_id": mesh.los_nodes[name], "cad_position_m": positions[name]}
        for name in ("LCT", "STT")
    }
    lct = components["LCT"]
    stt = components["STT"]
    stt_point = positions["STT"]
    lct_point = positions["LCT"]
    return {
        "excel_displacement_unit": "m",
        "excel_rotation_unit": "rad",
        "relative_vector_from": "STT",
        "relative_vector_to": "LCT",
        "reference_surfaces": {
            "LCT_nominal_los_axis": {
                "unit_vector": [float(value) for value in lct.boresight],
            },
            "STT_attitude_frame": {
                "boresight": [float(value) for value in stt.boresight],
                "x_axis": [float(value) for value in stt.axis_x],
                "y_axis": [float(value) for value in stt.axis_y],
            },
        },
        "nominal_relative_vector": {
            "from": "STT",
            "to": "LCT",
            "unit_vector": _unit(
                tuple(lct_point[index] - stt_point[index] for index in range(3))
            ),
        },
        "points": points,
    }


def _unit(vector: tuple[float, float, float]) -> list[float]:
    length = sum(component * component for component in vector) ** 0.5
    if length <= 0.0:
        raise ValueError("STT and LCT LOS nodes are at the same point")
    return [component / length for component in vector]
