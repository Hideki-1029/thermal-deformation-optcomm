"""Write a Nastran shell deck from the generated mesh."""

from __future__ import annotations

from ..geometry import ModelMesh
from ..spec import BusSpec

# Femap Student refuses a model at or above this node count.
STUDENT_NODE_LIMIT = 32000


def render_bdf(spec: BusSpec, mesh: ModelMesh) -> str:
    if len(mesh.structural_nodes) >= STUDENT_NODE_LIMIT:
        raise ValueError(
            f"{len(mesh.structural_nodes)} structural nodes reaches the Femap student limit "
            f"of {STUDENT_NODE_LIMIT}"
        )
    lines = [
        f"$ {spec.name}",
        f"$ spec: {spec.source}",
        "$ Structural divisions are shell.structural_divisions. Thermal divisions stay coarser.",
        "$ Material numbers match the hand Femap material Aluminum 5052 Annealed Wrought.",
        "$ One 10 mm shell. The hand model splits that plate into three properties.",
        "$ Constraint set is the hand set 3-2-1-fix-mini-close-STT.",
        "$ LCT and STT are the hand RBE3 spiders plus the hand point masses.",
        "$ RBE3 is fixed-field, with a real weight. Free-field 1 and 123 were read as node ids.",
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
        lines.extend(_rbe3(spider))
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


def _rbe3(spider) -> list[str]:
    """Fixed 8-character fields, in the layout Femap writes for the hand model.

    A free-field card put the weight ``1`` and the component code ``123`` into
    the dependent node list. The weight stays a real, ``1.``, in its own field.
    """
    ref = "".join(str(item) for item in spider.reference_dof)
    dep = "".join(str(item) for item in spider.dependent_dof)
    fields = [
        "RBE3",
        str(spider.eid),
        "",
        str(spider.reference),
        ref,
        _fixed_real(spider.weight),
        dep,
        *(str(nid) for nid in spider.dependents),
    ]
    return _fixed_cards(fields)


def _fixed_cards(fields: list[str]) -> list[str]:
    lines: list[str] = []
    pending = list(fields)
    while pending:
        row, pending = pending[:9], pending[9:]
        body = "".join(
            _fixed_field(item, left=(index == 0))
            for index, item in enumerate(row)
        )
        if pending:
            lines.append(body + "+" + (" " * 7))
            pending.insert(0, "+")
        else:
            lines.append(body.rstrip())
    return lines


def _fixed_field(value: str, *, left: bool = False) -> str:
    if len(value) > 8:
        raise ValueError(f"Nastran field longer than 8 characters: {value}")
    return f"{value:<8}" if left else f"{value:>8}"


def _fixed_real(value: float) -> str:
    if float(value) == 1.0:
        return "1."
    text = _field(value)
    if len(text) > 8:
        raise ValueError(f"Nastran real longer than 8 characters: {text}")
    return text


def _grid(nid: int, xyz: tuple[float, float, float]) -> str:
    x, y, z = (_field(component) for component in xyz)
    return f"GRID,{nid},,{x},{y},{z}"


def _field(value: float) -> str:
    text = f"{value:.8g}"
    if "e" not in text and "E" not in text:
        return text
    mantissa, exponent = f"{value:.8e}".split("e")
    return f"{float(mantissa):.8g}{int(exponent):+d}"
