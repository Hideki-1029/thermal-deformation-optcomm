"""Map a generated SINDA .out onto the structural mesh.

Each structural node is placed in the panel frames already stored in the spec.
Temperature comes from bilinear interpolation of that face's 5×5 EDGE nodes.
A node on a shared outer edge or corner gets the average of those faces.
A node that also lies on an internal panel uses the internal panel only.
LCT and STT reference nodes are off the panels and take the component temperature.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..geometry import ModelMesh
from ..joints import ThermalSurface, plan_thermal
from ..spec import BusSpec, PanelSpec

_SUBMODEL = re.compile(r"SUBMODEL NAME\s*=\s*(\S+)")
_TIME = re.compile(r"TIMEN\s+=\s+([+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)")
_NODE = re.compile(r"T\s+(\d+)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)")
_ON_FACE_M = 1.0e-4


def parse_sinda_nodes(path: Path) -> list[tuple[float, dict[tuple[str, int], float]]]:
    """Last diffusion-node temperature of each submodel at each output time.

    The .out prints the initial 20 °C at t = 0 and later prints the steady
    solution at the same time. The later value replaces the earlier one.
    """
    current_submodel = ""
    current_time: float | None = None
    in_diffusion = False
    by_time: dict[float, dict[tuple[str, int], float]] = {}
    with Path(path).open(encoding="latin1", errors="replace") as handle:
        for line in handle:
            submodel = _SUBMODEL.search(line)
            if submodel:
                current_submodel = submodel.group(1)
                in_diffusion = False
                continue
            if "PROBLEM TIME" in line:
                match = _TIME.search(line)
                if match:
                    current_time = round(float(match.group(1)), 5)
                continue
            if "DIFFUSION NODES" in line:
                in_diffusion = True
                continue
            if "ARITHMETIC NODES" in line or "BOUNDARY NODES" in line:
                in_diffusion = False
                continue
            if not in_diffusion or current_time is None or not current_submodel:
                continue
            bucket = by_time.setdefault(current_time, {})
            for match in _NODE.finditer(line):
                bucket[(current_submodel, int(match.group(1)))] = float(match.group(2))
    return [(time_s, by_time[time_s]) for time_s in sorted(by_time)]


def load_local_id_map(spec: BusSpec, node_table: Path) -> dict[tuple[str, int], tuple[str, int]]:
    """Map extracted thermal node ids onto the generated 5×5 local ids.

    The hand PANEL_MZ ids start at 101. Positions still lie on the same grid.
    """
    import json

    import pandas as pd

    frames = {panel.name: panel for panel in spec.panels}
    table = pd.read_csv(node_table)
    mapping: dict[tuple[str, int], tuple[str, int]] = {}
    for row in table.itertuples(index=False):
        name = json.loads(row.submodel)["name"]
        panel = frames.get(name)
        if panel is None:
            continue
        origin = panel.origin.as_tuple()
        x_dir = panel.x_dir.as_tuple()
        y_dir = panel.y_dir.as_tuple()
        delta = (row.x - origin[0], row.y - origin[1], row.z - origin[2])
        u = _dot(delta, x_dir) / panel.size_x_m
        v = _dot(delta, y_dir) / panel.size_y_m
        last = spec.divisions - 1
        iu = int(round(u * last))
        iv = int(round(v * last))
        local_id = iv * spec.divisions + iu + 1
        mapping[(name, int(row.id))] = (name, local_id)
    return mapping


def apply_local_id_map(
    thermal: dict[tuple[str, int], float],
    id_map: dict[tuple[str, int], tuple[str, int]],
) -> dict[tuple[str, int], float]:
    return {id_map.get(key, key): value for key, value in thermal.items()}


def map_structural_temperatures(
    spec: BusSpec,
    mesh: ModelMesh,
    thermal: dict[tuple[str, int], float],
) -> dict[int, float]:
    """One temperature per structural node, in °C, for a single output time."""
    panels = {panel.name: panel for panel in spec.panels}
    internal = {panel.name for panel in spec.panels if panel.internal}
    surfaces = plan_thermal(spec).surfaces
    los_names = {nid: name for name, nid in mesh.los_nodes.items()}
    mapped: dict[int, float] = {}
    for node in mesh.structural_nodes:
        component = los_names.get(node.nid)
        if component is not None:
            mapped[node.nid] = thermal[(component, 1)]
            continue
        outer: list[float] = []
        inside: list[float] = []
        for surface in surfaces:
            panel = panels[surface.panel]
            if not _on_surface(panel, surface, node.xyz):
                continue
            sample = _bilinear_surface(spec, panel, surface, thermal, node.xyz)
            if surface.panel in internal:
                inside.append(sample)
            else:
                outer.append(sample)
        samples = inside or outer
        if not samples:
            raise ValueError(f"structural node {node.nid} at {node.xyz} is not on a panel")
        mapped[node.nid] = sum(samples) / len(samples)
    return mapped


def render_temp_cards(samples: list[tuple[float, dict[int, float]]]) -> str:
    """Nastran TEMP* cards, one load set per output time, in the hand mapper layout."""
    lines = [
        "$ Generated temperatures. Bilinear on each face. Shared outer nodes are averaged.",
        "$ A node on an internal panel uses that panel. LCT and STT use the component temperature.",
    ]
    for sid, (time_s, temps) in enumerate(samples, start=1):
        lines.append(f"$ Time = {time_s}")
        for nid in sorted(temps):
            lines.append(f"TEMP*{sid:16d}{nid:16d}{temps[nid]:16.8f}")
    lines.append("")
    return "\n".join(lines)


def _on_surface(panel: PanelSpec, surface: ThermalSurface, xyz: tuple[float, float, float]) -> bool:
    u, v, distance = _panel_uv(panel, xyz)
    return (
        distance <= _ON_FACE_M
        and surface.u0 - 1.0e-6 <= u <= surface.u1 + 1.0e-6
        and surface.v0 - 1.0e-6 <= v <= surface.v1 + 1.0e-6
    )


def _bilinear_surface(
    spec: BusSpec,
    panel: PanelSpec,
    surface: ThermalSurface,
    thermal: dict[tuple[str, int], float],
    xyz: tuple[float, float, float],
) -> float:
    u, v, _distance = _panel_uv(panel, xyz)
    local_u = (u - surface.u0) / (surface.u1 - surface.u0)
    local_v = (v - surface.v0) / (surface.v1 - surface.v0)
    return _bilinear_ids(spec, surface.name, thermal, local_u, local_v)


def _bilinear(
    spec: BusSpec,
    panel: PanelSpec,
    thermal: dict[tuple[str, int], float],
    xyz: tuple[float, float, float],
) -> float:
    u, v, _distance = _panel_uv(panel, xyz)
    return _bilinear_ids(spec, panel.name, thermal, u, v)


def _bilinear_ids(
    spec: BusSpec,
    submodel: str,
    thermal: dict[tuple[str, int], float],
    u: float,
    v: float,
) -> float:
    u = min(max(u, 0.0), 1.0)
    v = min(max(v, 0.0), 1.0)
    last = spec.divisions - 1
    fu = u * last
    fv = v * last
    iu = min(int(fu), last - 1)
    iv = min(int(fv), last - 1)
    tu = fu - iu
    tv = fv - iv

    def at(iu_index: int, iv_index: int) -> float:
        local_id = iv_index * spec.divisions + iu_index + 1
        try:
            return thermal[(submodel, local_id)]
        except KeyError as exc:
            raise KeyError(f"{submodel}.{local_id}") from exc

    return (
        at(iu, iv) * (1.0 - tu) * (1.0 - tv)
        + at(iu + 1, iv) * tu * (1.0 - tv)
        + at(iu, iv + 1) * (1.0 - tu) * tv
        + at(iu + 1, iv + 1) * tu * tv
    )


def _panel_uv(
    panel: PanelSpec,
    xyz: tuple[float, float, float],
) -> tuple[float, float, float]:
    origin = panel.origin.as_tuple()
    x_dir = panel.x_dir.as_tuple()
    y_dir = panel.y_dir.as_tuple()
    delta = tuple(xyz[i] - origin[i] for i in range(3))
    along_x = _dot(delta, x_dir)
    along_y = _dot(delta, y_dir)
    normal = _cross(x_dir, y_dir)
    return along_x / panel.size_x_m, along_y / panel.size_y_m, abs(_dot(delta, normal))


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )
