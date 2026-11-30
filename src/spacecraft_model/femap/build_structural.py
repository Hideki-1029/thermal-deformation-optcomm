"""Write the Nastran shell for the generated bus.

    python -m src.spacecraft_model build-structural
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..geometry import ModelMesh, build_mesh
from ..serialize import write_csv
from ..spec import BusSpec, load_spec
from .nastran_bdf import render_bdf


def build_structural(spec: BusSpec) -> dict[str, object]:
    mesh = build_mesh(spec)
    out_dir = spec.structural_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bdf_path = spec.structural_bdf
    bdf_path.write_text(render_bdf(spec, mesh), encoding="utf-8")
    write_csv(out_dir / "node_map.csv", list(mesh.node_map))
    summary = _summary(spec, mesh, bdf_path)
    (out_dir / "mesh_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def _summary(spec: BusSpec, mesh: ModelMesh, bdf_path: Path) -> dict[str, object]:
    return {
        "spec": str(spec.source),
        "bdf": str(bdf_path),
        "n_thermal_nodes": len(mesh.thermal_nodes),
        "n_structural_nodes": len(mesh.structural_nodes),
        "n_quads": len(mesh.quads),
        "n_rbe3": len(mesh.spiders),
        "n_conm2": len(mesh.masses),
        "supports": [
            {"node": support.nid, "dof": list(support.dof), "xyz_m": list(support.xyz)}
            for support in mesh.supports
        ],
        "los_nodes": mesh.los_nodes,
        "notes": [
            "Import the bdf into a new Femap model in this folder.",
            "Do not import it into research_model.modfem.",
            "Edge nodes are welded. Thermal faces still have their own edge nodes; node_map.csv joins them.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    args = parser.parse_args(argv)
    summary = build_structural(load_spec(args.spec))
    print(
        f"Structural bdf ({summary['n_structural_nodes']} nodes, "
        f"{summary['n_quads']} quads) -> {summary['bdf']}"
    )
    return 0
