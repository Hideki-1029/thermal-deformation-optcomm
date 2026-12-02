"""Read the open Femap model through its COM API.

Open ``research_model.modfem`` first. This only reads.

    python -m src.spacecraft_model extract-femap
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pythoncom

from src.femap_deformation.femap_com import FT_NODE, connect_femap, require_ok

from ..paths import DEFAULT_EXTRACT_DIR
from ..run_context import existing_modfem, run_manifest, write_manifest
from ..serialize import write_csv, write_json
from ..spec import load_spec


# Femap zDataType values used by the API beside the ones in femap_com.
FT_ELEM = 8
FT_MATERIAL = 10
FT_PROP = 11

# Late-bound pywin32 exposes Set.Reset/Next as integers. These are the
# dispids from the running Femap type library (Set.Reset, Set.Next).
_SET_RESET = 20005
_SET_NEXT = 20006


def extract_femap(app: Any, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    nodes = _entity_rows(app, FT_NODE, "feNode", _node_row, errors)
    elements = _entity_rows(app, FT_ELEM, "feElem", _element_row, errors)
    properties = _entity_rows(app, FT_PROP, "feProp", _property_row, errors)
    materials = _entity_rows(app, FT_MATERIAL, "feMatl", _material_row, errors)
    constraint_sets = _constraint_sets(app, errors)
    constraints = _walk_bc(app, errors)

    write_csv(output_dir / "femap_nodes.csv", nodes)
    write_csv(output_dir / "femap_elements.csv", elements)
    write_csv(output_dir / "femap_properties.csv", properties)
    write_csv(output_dir / "femap_materials.csv", materials)
    write_csv(output_dir / "femap_constraint_sets.csv", constraint_sets)
    write_csv(output_dir / "femap_constraints.csv", constraints)

    summary = {
        "model": str(getattr(app, "ModelName", "")),
        "n_nodes": len(nodes),
        "n_elements": len(elements),
        "n_properties": len(properties),
        "n_materials": len(materials),
        "n_constraint_sets": len(constraint_sets),
        "n_constraints": len(constraints),
        "errors": errors,
        "notes": [
            "Node coordinates are Femap model units. The Nastran deck for this model is in meters.",
            "Constraint dof_labels are tx ty tz rx ry rz from feBCNode.dof(0..5).",
        ],
    }
    write_json(output_dir / "femap_summary.json", summary)
    return summary


def _ids(app: Any, entity_type: int) -> list[int]:
    entity_set = app.feSet
    require_ok(entity_set.AddAll(entity_type), f"AddAll({entity_type})")
    found: list[int] = []
    _invoke(entity_set, _SET_RESET)
    while _invoke(entity_set, _SET_NEXT):
        found.append(int(entity_set.CurrentID))
        if len(found) > 1_000_000:
            break
    return found


def _dispid(obj: Any, name: str) -> int:
    return int(obj._oleobj_.GetIDsOfNames(name))


def _invoke(obj: Any, dispid: int, *args: Any) -> Any:
    return obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True, *args)


def _entity_rows(
    app: Any,
    entity_type: int,
    object_name: str,
    convert,
    errors: list[str],
) -> list[dict[str, Any]]:
    obj = getattr(app, object_name, None)
    if obj is None:
        _note(errors, f"{object_name} is not on this Femap session")
        return []
    try:
        ids = _ids(app, entity_type)
    except Exception as exc:
        _note(errors, f"AddAll({entity_type}) for {object_name} failed: {exc}")
        return []
    rows: list[dict[str, Any]] = []
    get_dispid: int | None = None
    for entity_id in ids:
        try:
            if get_dispid is None:
                try:
                    require_ok(obj.Get(entity_id), f"{object_name}.Get({entity_id})")
                except Exception:
                    get_dispid = _dispid(obj, "Get")
                    require_ok(
                        _invoke(obj, get_dispid, int(entity_id)),
                        f"{object_name}.Get({entity_id})",
                    )
            else:
                require_ok(
                    _invoke(obj, get_dispid, int(entity_id)),
                    f"{object_name}.Get({entity_id})",
                )
            rows.append(convert(obj, entity_id))
        except Exception as exc:
            _note(errors, f"{object_name} {entity_id}: {exc}")
    return rows


def _note(errors: list[str], message: str) -> None:
    if len(errors) < 20:
        errors.append(message)
    elif len(errors) == 20:
        errors.append("further errors omitted")


def _node_row(node: Any, entity_id: int) -> dict[str, Any]:
    return {
        "id": entity_id,
        "x": _float(getattr(node, "x", None)),
        "y": _float(getattr(node, "y", None)),
        "z": _float(getattr(node, "z", None)),
        "layer": _int(getattr(node, "layer", None)),
        "type": _int(getattr(node, "type", None)),
    }


def _element_row(elem: Any, entity_id: int) -> dict[str, Any]:
    node_ids = _element_nodes(elem)
    return {
        "id": entity_id,
        "type": _int(getattr(elem, "type", None)),
        "prop_id": _int(getattr(elem, "propID", None)),
        "layer": _int(getattr(elem, "layer", None)),
        "node_ids": " ".join(str(node_id) for node_id in node_ids),
        "n_nodes": len(node_ids),
    }


def _element_nodes(elem: Any) -> list[int]:
    count = _int(getattr(elem, "topology", None)) or 0
    nodes = getattr(elem, "Nodes", None)
    if isinstance(nodes, (tuple, list)) and count:
        return [int(node_id) for node_id in list(nodes)[:count] if int(node_id) > 0]
    found = [int(elem.Node(index)) for index in range(count)]
    return [node_id for node_id in found if node_id > 0]


def _property_row(prop: Any, entity_id: int) -> dict[str, Any]:
    return {
        "id": entity_id,
        "type": _int(getattr(prop, "type", None)),
        "title": _text(getattr(prop, "title", None)),
        "layer": _int(getattr(prop, "layer", None)),
        "pval_0": _pval(prop, 0),
        "pval_1": _pval(prop, 1),
        "pval_2": _pval(prop, 2),
    }


def _material_row(mat: Any, entity_id: int) -> dict[str, Any]:
    row: dict[str, Any] = {"id": entity_id}
    for name in (
        "title",
        "type",
        "Ex",
        "Ey",
        "Ez",
        "G",
        "Gxy",
        "Nu",
        "Nu12",
        "Density",
        "thermExp",
        "RefTemp",
        "tref",
        "K",
        "Cp",
    ):
        if hasattr(mat, name):
            row[name] = _plain(getattr(mat, name))
    return row


def _constraint_sets(app: Any, errors: list[str]) -> list[dict[str, Any]]:
    bc_set = getattr(app, "feBCSet", None)
    if bc_set is None:
        return []
    rows: list[dict[str, Any]] = []
    try:
        _invoke(bc_set, _dispid(bc_set, "Reset"))
        nxt = _dispid(bc_set, "Next")
        while _invoke(bc_set, nxt):
            rows.append(
                {
                    "id": _int(getattr(bc_set, "ID", None)),
                    "title": _text(getattr(bc_set, "title", None)),
                }
            )
            if len(rows) > 1000:
                break
    except Exception as exc:
        _note(errors, f"feBCSet walk failed: {exc}")
    return rows


def _walk_bc(app: Any, errors: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for object_name in ("feBCNode", "feBCGeom", "feBCEqn"):
        bc = getattr(app, object_name, None)
        if bc is None:
            continue
        try:
            _invoke(bc, _dispid(bc, "Reset"))
            nxt = _dispid(bc, "Next")
        except Exception as exc:
            _note(errors, f"{object_name}.Reset failed: {exc}")
            continue
        count = 0
        while True:
            try:
                rc = _invoke(bc, nxt)
            except Exception as exc:
                _note(errors, f"{object_name}.Next failed: {exc}")
                break
            if not rc:
                break
            count += 1
            rows.append(_bc_row(object_name, bc, count))
            if count > 100000:
                _note(errors, f"{object_name} stopped at 100000 rows")
                break
    return rows


def _bc_row(object_name: str, bc: Any, index: int) -> dict[str, Any]:
    flags = _dof_flags(bc)
    return {
        "source": object_name,
        "index": index,
        "set_id": _int(getattr(bc, "setID", None)),
        "node": _int(getattr(bc, "ID", None)),
        "dof_labels": " ".join(label for label, flag in zip(_DOF_NAMES, flags) if flag),
        "color": _int(getattr(bc, "color", None)),
        "layer": _int(getattr(bc, "layer", None)),
    }


_DOF_NAMES = ("tx", "ty", "tz", "rx", "ry", "rz")


def _dof_flags(bc: Any) -> list[bool]:
    reader = getattr(bc, "dof", None)
    if not callable(reader):
        return []
    flags: list[bool] = []
    for index in range(6):
        try:
            flags.append(bool(reader(index)))
        except Exception:
            break
    return flags


def _pval(prop: Any, index: int) -> float | None:
    getter = getattr(prop, "pval", None)
    if not callable(getter):
        return None
    try:
        return _float(getter(index))
    except Exception:
        return None


def _plain(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    number = _float(value)
    if number is not None:
        return number
    return _text(value)


def _float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    try:
        return str(value)
    except Exception:
        return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    spec = load_spec(args.spec) if args.spec or args.model_id else None
    model_id = args.model_id or (spec.name if spec is not None else None)
    output_dir = args.output_dir or (
        DEFAULT_EXTRACT_DIR / model_id / "femap" if model_id else DEFAULT_EXTRACT_DIR / "femap"
    )
    if spec is not None:
        from .import_structural import connect_named_modfem

        app, model_name = connect_named_modfem(existing_modfem(spec.structural_dir))
    else:
        app, model_name = connect_femap(start_if_needed=False)
    summary = extract_femap(app, output_dir)
    if spec is not None:
        write_manifest(
            output_dir,
            run_manifest(
                model_id=model_id or spec.name,
                spec_path=spec.source,
                case_id=None,
                inputs={"modfem": model_name, "spec": str(spec.source)},
                outputs={"extract": str(output_dir)},
            ),
        )
    print(
        f"Femap extract ({model_name}): "
        f"nodes={summary['n_nodes']} elements={summary['n_elements']} "
        f"constraints={summary['n_constraints']} -> {output_dir}",
        flush=True,
    )
    if summary["errors"]:
        print(f"  warnings: {len(summary['errors'])} (see femap_summary.json)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
