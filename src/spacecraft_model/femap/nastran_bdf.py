"""Write a Nastran shell deck from the generated mesh."""

from __future__ import annotations

from ..geometry import ModelMesh
from ..spec import BusSpec


def render_bdf(spec: BusSpec, mesh: ModelMesh) -> str:
    lines = [
        f"$ {spec.name}",
        f"$ spec: {spec.source}",
        "$ Structural divisions are shell.structural_divisions. Thermal divisions stay coarser.",
        "$ Material numbers match the hand Femap material Aluminum 5052 Annealed Wrought.",
        "$ One 10 mm shell. The hand model splits that plate into three properties.",
        "$ Constraint set is the hand set 3-2-1-fix-mini-close-STT.",
        "$ LCT and STT are the hand RBE3 spiders plus the hand point masses.",
        "ID GENERATED,BUS",
        "SOL 101",
        "CEND",
        "SPC = 1",
        "BEGIN BULK",
        _mat1(spec),
        _pshell(spec),
    ]
    lines.extend(_grid(node.nid, node.xyz) for node in mesh.structural_nodes)
    lines.extend(
        f"CQUAD4,{quad.eid},1,{quad.nodes[0]},{quad.nodes[1]},{quad.nodes[2]},{quad.nodes[3]}"
        for quad in mesh.quads
    )
    for spider in mesh.spiders:
        ref = "".join(str(item) for item in spider.reference_dof)
        dep = "".join(str(item) for item in spider.dependent_dof)
        nodes = ",".join(str(nid) for nid in spider.dependents)
        lines.append(
            f"RBE3,{spider.eid},,{spider.reference},{ref},{_field(spider.weight)},{dep},{nodes}"
        )
    for mass in mesh.masses:
        lines.append(f"CONM2,{mass.eid},{mass.nid},0,{_field(mass.kg)}")
    for support in mesh.supports:
        dofs = "".join(str(item) for item in support.dof)
        lines.append(f"SPC1,1,{dofs},{support.nid}")
    for name, nid in mesh.los_nodes.items():
        lines.append(f"$ LOS {name} node {nid}")
    lines.append("ENDDATA")
    lines.append("")
    return "\n".join(lines)


def _mat1(spec: BusSpec) -> str:
    modulus = _field(spec.elastic_modulus_pa)
    nu = _field(spec.poisson_ratio)
    density = _field(spec.structural_density_kg_per_m3)
    alpha = _field(spec.thermal_expansion_1_per_c)
    tref = _field(spec.reference_temperature_c)
    return f"MAT1,1,{modulus},,{nu},{density},{alpha},{tref}"


def _pshell(spec: BusSpec) -> str:
    thickness = _field(spec.thickness_m)
    return f"PSHELL,1,1,{thickness},1,,1"


def _grid(nid: int, xyz: tuple[float, float, float]) -> str:
    x, y, z = (_field(component) for component in xyz)
    return f"GRID,{nid},,{x},{y},{z}"


def _field(value: float) -> str:
    text = f"{value:.8g}"
    if "e" not in text and "E" not in text:
        return text
    mantissa, exponent = f"{value:.8e}".split("e")
    return f"{float(mantissa):.8g}{int(exponent):+d}"
