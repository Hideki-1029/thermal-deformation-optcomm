"""Tests that do not need Thermal Desktop or Femap."""

from src.spacecraft_model.femap.extract_mapper import parse_mapper_grid_points
from src.spacecraft_model.serialize import as_data


SAMPLE = """
input_name x,y,z mapped_tolerance mapped_entity_name u,v,w
    mapped_temperature   mapped_entity_name
1\t5.000000e+00 ,          0.0,5.000000e+00 \t          0.0\tRect[PANEL_MZ]::75B0\t0, 1, 7.4127e-15
2\t5.000000e+00 ,6.000000e+02 ,5.000000e+00 \t          0.0\tRect[PANEL_PY]::794A\t3.67831e-17, 0, 0
    Rect[PANEL_MZ]::75B0
    Rect[PANEL_PY]::794A
"""


def test_parse_mapper_keeps_corner_faces():
    rows = parse_mapper_grid_points(SAMPLE)
    assert [row["femap_node_id"] for row in rows] == [1, 2]
    assert rows[0]["x_mm"] == 5.0
    assert rows[0]["y_mm"] == 0.0
    assert rows[0]["z_mm"] == 5.0
    assert rows[0]["mapped_entity_name"] == "Rect[PANEL_MZ]::75B0"
    assert rows[1]["mapped_entities"] == [
        "Rect[PANEL_PY]::794A",
        "Rect[PANEL_MZ]::75B0",
    ]
    assert rows[1]["y_mm"] == 600.0


class _Point:
    X = 1.0
    Y = 2.0
    Z = 3.5


class _Ref:
    Handle = "7A7E"
    Name = "PANEL_MY"


class _Length:
    def __init__(self, value: float) -> None:
        self.value = value

    def GetValueSI(self) -> float:
        return self.value


class _DimensionalPoint:
    X = _Length(0.005)
    Y = _Length(0.0)
    Z = _Length(0.995)


def test_as_data_point_and_handle():
    assert as_data(_Point()) == [1.0, 2.0, 3.5]
    assert as_data(_DimensionalPoint()) == [0.005, 0.0, 0.995]
    assert as_data(_Ref()) == {"handle": "7A7E", "name": "PANEL_MY"}
