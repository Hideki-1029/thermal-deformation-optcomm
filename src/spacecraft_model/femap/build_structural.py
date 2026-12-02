"""Write the Nastran shell for the generated bus.

    python -m src.spacecraft_model build-structural
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..geometry import ModelMesh, build_mesh
from ..los import los_node_config
from ..run_context import (
    REGISTRY_DIR,
    plan_reference_write,
    run_manifest,
    write_manifest,
)
from ..serialize import write_csv
from ..spec import BusSpec, load_spec
from .nastran_bdf import render_bdf


def build_structural(
    spec: BusSpec,
    *,
    output_mode: str = "reuse",
    registry: Path | None = None,
    model_id: str | None = None,
) -> dict[str, object]:
    decision = plan_reference_write(spec.structural_bdf, output_mode, registry or REGISTRY_DIR)
    if decision == "skip":
        if not spec.structural_bdf.is_file():
            raise RuntimeError(f"reference structural deck is missing: {spec.structural_bdf}")
        return {
            "reused": True,
            "spec": str(spec.source),
            "bdf": str(spec.structural_bdf),
            "model_id": model_id or spec.name,
        }
    mesh = build_mesh(spec)
    out_dir = spec.structural_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bdf_path = spec.structural_bdf
    bdf_path.write_text(render_bdf(spec, mesh), encoding="utf-8")
    write_csv(out_dir / "node_map.csv", list(mesh.node_map))
    summary = _summary(spec, mesh, bdf_path)
    summary["reused"] = False
    summary["model_id"] = model_id or spec.name
    (out_dir / "mesh_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "stt_lct_node_config.json").write_text(
        json.dumps(los_node_config(spec, mesh), indent=2) + "\n",
        encoding="utf-8",
    )
    write_manifest(
        out_dir,
        run_manifest(
            model_id=model_id or spec.name,
            spec_path=spec.source,
            case_id=None,
            inputs={"spec": str(spec.source)},
            outputs={"bdf": str(bdf_path), "structural_dir": str(out_dir)},
        ),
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
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-mode", choices=("reuse", "overwrite", "new"), default="reuse")
    args = parser.parse_args(argv)
    summary = build_structural(
        load_spec(args.spec),
        output_mode=args.output_mode,
        model_id=args.model_id,
    )
    if summary.get("reused"):
        print(f"reused structural deck -> {summary['bdf']}")
        return 0
    print(
        f"Structural bdf ({summary['n_structural_nodes']} nodes, "
        f"{summary['n_quads']} quads) -> {summary['bdf']}"
    )
    return 0
