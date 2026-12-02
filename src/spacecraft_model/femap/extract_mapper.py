"""Read the TD DataMapper grid summary already written for a Femap case.

This is the node-to-surface correspondence used by the current models.
It is a text file, not a live API call.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ..paths import DEFAULT_EXTRACT_DIR, DEFAULT_FEMAP_DIR, DEFAULT_MAPPER_CASE
from ..run_context import run_manifest, write_manifest
from ..serialize import write_csv, write_json
from ..spec import load_spec


MAPPER_NAME = "outputMapSummaryGridPoints.txt"


def mapper_path(case_dir: Path) -> Path:
    return case_dir / "mapper_from_TD" / MAPPER_NAME


def resolve_case_dir(model_root: Path, case: str) -> Path:
    direct = model_root / case
    if direct.is_dir():
        return direct
    matches = sorted(
        path
        for path in model_root.iterdir()
        if path.is_dir() and (path.name == case or path.name.startswith(f"{case}_"))
    )
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise FileNotFoundError(f"No Femap case folder for {case!r} under {model_root}")
    names = ", ".join(path.name for path in matches)
    raise FileNotFoundError(f"Multiple Femap case folders match {case!r}: {names}")


def parse_mapper_grid_points(text: str) -> list[dict[str, Any]]:
    """Parse ``outputMapSummaryGridPoints.txt``.

    Data lines are tab-separated. Indented lines add another TD surface for
    the same Femap node (corners belong to more than one panel).
    """
    rows: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw[:1].isspace():
            name = raw.strip()
            if current is not None and name and name not in current["mapped_entities"]:
                current["mapped_entities"].append(name)
            continue
        parts = raw.split("\t")
        if len(parts) < 4 or not parts[0].strip().isdigit():
            continue
        xyz = _floats(parts[1])
        uvw = _floats(parts[4]) if len(parts) > 4 else []
        entity = parts[3].strip()
        current = {
            "femap_node_id": int(parts[0].strip()),
            "x_mm": xyz[0] if len(xyz) > 0 else None,
            "y_mm": xyz[1] if len(xyz) > 1 else None,
            "z_mm": xyz[2] if len(xyz) > 2 else None,
            "mapped_tolerance": _float(parts[2]),
            "mapped_entity_name": entity,
            "mapped_entities": [entity] if entity else [],
            "u": uvw[0] if len(uvw) > 0 else None,
            "v": uvw[1] if len(uvw) > 1 else None,
            "w": uvw[2] if len(uvw) > 2 else None,
        }
        rows.append(current)
    return rows


def extract_mapper(
    case_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    path = mapper_path(case_dir)
    if not path.is_file():
        raise FileNotFoundError(f"Mapper grid summary not found: {path}")
    rows = parse_mapper_grid_points(path.read_text(encoding="utf-8", errors="replace"))
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "mapper_grid_points.csv", rows)
    summary = {
        "source": str(path),
        "case_dir": str(case_dir),
        "n_grid_points": len(rows),
        "files": ["mapper_grid_points.csv"],
    }
    write_json(output_dir / "mapper_summary.json", summary)
    return summary


def _floats(text: str) -> list[float]:
    values: list[float] = []
    for piece in text.split(","):
        number = _float(piece)
        if number is None:
            continue
        values.append(number)
    return values


def _float(text: str) -> float | None:
    try:
        return float(text.strip())
    except ValueError:
        return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--model-root", type=Path, default=None)
    parser.add_argument("--case", default=DEFAULT_MAPPER_CASE)
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    spec = load_spec(args.spec) if args.spec or args.model_id else None
    model_id = args.model_id or (spec.name if spec is not None else None)
    model_root = args.model_root or (spec.structural_dir if spec is not None else DEFAULT_FEMAP_DIR)
    output_dir = args.output_dir or (
        DEFAULT_EXTRACT_DIR / model_id / "mapper" if model_id else DEFAULT_EXTRACT_DIR / "mapper"
    )
    case_dir = resolve_case_dir(model_root, args.case)
    summary = extract_mapper(case_dir, output_dir)
    if spec is not None:
        write_manifest(
            output_dir,
            run_manifest(
                model_id=model_id or spec.name,
                spec_path=spec.source,
                case_id=args.case,
                inputs={"case_dir": str(case_dir), "spec": str(spec.source)},
                outputs={"extract": str(output_dir)},
            ),
        )
    print(
        f"mapper grid points: {summary['n_grid_points']} -> {output_dir}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
