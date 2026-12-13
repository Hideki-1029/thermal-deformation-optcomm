"""Keep generated-model runs in separate output trees.

A case id by itself is not a result identity. Case 04 for two spacecraft
models is written under ``<model_id>/04_...`` and is not mixed into a dataset
or a PAT run unless that model is selected.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import REPO_ROOT


REGISTRY_DIR = REPO_ROOT / "inputs" / "spacecraft_models" / "registry"
RESULTS_DIR = REPO_ROOT / "results" / "femap_deformation"
OUTPUT_MODES = ("reuse", "overwrite", "new")
LIFECYCLES = ("scratch", "candidate", "reference")


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_result_dir(model_id: str, case_id: str, root: Path | None = None) -> Path:
    if not model_id or not case_id:
        raise ValueError("model_id and case_id are both required")
    return (root or RESULTS_DIR) / model_id / case_id


def reserve_case_output(model_id: str, case_id: str, root: Path | None = None) -> Path:
    """Create ``root/model_id/case_id`` without touching another model's tree."""
    destination = case_result_dir(model_id, case_id, root)
    destination.mkdir(parents=True, exist_ok=True)
    marker = destination / "model_id.txt"
    if marker.is_file() and marker.read_text(encoding="utf-8").strip() != model_id:
        raise RuntimeError(f"{destination} is already marked as another model")
    marker.write_text(model_id + "\n", encoding="utf-8")
    return destination


def write_manifest(directory: Path, payload: dict[str, Any]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "manifest.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def read_manifest(directory: Path) -> dict[str, Any]:
    return json.loads((directory / "manifest.json").read_text(encoding="utf-8"))


def run_manifest(
    *,
    model_id: str,
    spec_path: Path,
    case_id: str | None,
    inputs: dict[str, str],
    outputs: dict[str, str],
    lifecycle: str = "scratch",
) -> dict[str, Any]:
    if lifecycle not in LIFECYCLES:
        raise ValueError(f"lifecycle must be one of {LIFECYCLES}")
    digest = file_hash(spec_path)
    return {
        "model_id": model_id,
        "spec_path": str(spec_path),
        "spec_hash": digest,
        "model_hash": digest,
        "case_id": case_id,
        "lifecycle": lifecycle,
        "inputs": inputs,
        "outputs": outputs,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def select_case_rows(frame: Any, *model_ids: str) -> Any:
    """Keep shared rows and rows labeled with one of these spacecraft models.

    A blank ``spacecraft_model`` cell is a case definition shared by models.
    A filled cell belongs to that model only. Pass every id that should be
    included. ``internal_zy_c1`` rows stay out of a ``baseline_bus`` build
    unless that name is passed too.
    """
    if not model_ids:
        raise ValueError("select_case_rows requires at least one model id")
    if "spacecraft_model" not in frame.columns:
        raise ValueError("case matrix has no spacecraft_model column")
    labels = frame["spacecraft_model"].map(_cell)
    wanted = set(model_ids)
    return frame.loc[(labels == "") | labels.isin(wanted)].copy()


def split_result_path(path: Path) -> tuple[str | None, str]:
    """Return ``(model_id, case_id)`` for a file inside a case directory.

    ``.../femap_deformation/<case_id>/file`` is a legacy result and has no
    model id. ``.../femap_deformation/<model_id>/<case_id>/file`` carries both.
    """
    case_id = path.parent.name
    parent = path.parent.parent
    if parent.name == "femap_deformation":
        return None, case_id
    return parent.name, case_id


def assert_single_model(paths: list[Path], model_id: str | None = None) -> None:
    """Refuse a set of results that mixes spacecraft models for one case id."""
    by_case: dict[str, set[str]] = {}
    for path in paths:
        found, case_id = split_result_path(path)
        label = found or ""
        if model_id is not None and label != model_id:
            raise RuntimeError(f"{path} is not under model {model_id}")
        by_case.setdefault(case_id, set()).add(label)
    mixed = {case: models for case, models in by_case.items() if len(models) > 1}
    if mixed and model_id is None:
        detail = ", ".join(f"{case}: {sorted(models)}" for case, models in sorted(mixed.items()))
        raise RuntimeError(f"case ids belong to more than one model: {detail}")


def resolve_revision(
    *,
    registry: Path,
    model_id: str,
    spec_hash: str,
    mode: str,
    lifecycle: str,
) -> Path:
    """Choose the directory for one generated model.

    ``reuse`` returns an existing revision with the same hash and does not
    create or overwrite anything when the hash differs. ``overwrite`` is only
    allowed for ``scratch``. ``new`` allocates the next ``rNNN_<hash>`` folder.
    """
    if mode not in OUTPUT_MODES:
        raise ValueError(f"output mode must be one of {OUTPUT_MODES}")
    if lifecycle not in LIFECYCLES:
        raise ValueError(f"lifecycle must be one of {LIFECYCLES}")
    model_root = registry / model_id
    revisions = _revision_dirs(model_root)
    if mode == "reuse":
        matches = [path for path in revisions if _manifest_hash(path) == spec_hash]
        if matches:
            return matches[-1]
        scratch = model_root / "scratch" / "manifest.json"
        if revisions or scratch.is_file():
            raise RuntimeError(
                "model hash does not match an existing revision; reuse will not overwrite or create"
            )
        raise RuntimeError("no revision to reuse")
    if mode == "overwrite":
        if lifecycle != "scratch":
            raise RuntimeError(f"overwrite is refused for {lifecycle}")
        scratch_dir = model_root / "scratch"
        scratch_dir.mkdir(parents=True, exist_ok=True)
        return scratch_dir
    number = 1
    for path in revisions:
        prefix = path.name.split("_", 1)[0]
        if prefix.startswith("r") and prefix[1:].isdigit():
            number = max(number, int(prefix[1:]) + 1)
    return model_root / f"r{number:03d}_{spec_hash[:12]}"


def plan_reference_write(output: Path, mode: str, registry: Path | None = None) -> str:
    """Return ``write`` or ``skip``, or raise when a reference would be replaced.

    ``reuse`` of a registered reference skips the write. ``overwrite`` and
    ``new`` cannot aim at a path owned by a reference manifest.
    """
    if mode not in OUTPUT_MODES:
        raise ValueError(f"output mode must be one of {OUTPUT_MODES}")
    owner = _reference_owning(output, registry or REGISTRY_DIR)
    if owner is None:
        return "write"
    if mode == "reuse":
        return "skip"
    raise RuntimeError(
        f"refusing to write {output}: it belongs to reference model {owner['model_id']}"
    )


def register_reference(
    *,
    registry: Path,
    model_id: str,
    spec_path: Path,
    thermal_dwg: Path,
    structural_dir: Path,
    modfem: Path,
) -> Path:
    """Record a reference revision. An existing reference is not replaced."""
    digest = file_hash(spec_path)
    existing = [
        read_manifest(path)
        for path in _revision_dirs(registry / model_id)
        if read_manifest(path).get("lifecycle") == "reference"
    ]
    if existing:
        if existing[0].get("spec_hash") != digest:
            raise RuntimeError(
                f"{model_id} already has a reference with a different spec hash"
            )
        return Path(str(existing[0]["directory"]))
    folder = resolve_revision(
        registry=registry,
        model_id=model_id,
        spec_hash=digest,
        mode="new",
        lifecycle="reference",
    )
    payload = run_manifest(
        model_id=model_id,
        spec_path=spec_path,
        case_id=None,
        inputs={"spec": str(spec_path)},
        outputs={
            "thermal_dwg": str(thermal_dwg),
            "structural_dir": str(structural_dir),
            "modfem": str(modfem),
        },
        lifecycle="reference",
    )
    payload["directory"] = str(folder)
    write_manifest(folder, payload)
    snapshot = folder / "spec_snapshot.yaml"
    snapshot.write_text(spec_path.read_text(encoding="utf-8"), encoding="utf-8")
    return folder


def existing_modfem(structural_dir: Path) -> Path:
    """Prefer the fixed-field RBE3 model when that save is the one on disk."""
    preferred = (
        structural_dir / "research_model_generated_rbe3b.modfem",
        structural_dir / "research_model_generated.modfem",
    )
    for path in preferred:
        if path.is_file():
            return path
    return preferred[-1]


def _cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.casefold() in {"", "nan", "none"}:
        return ""
    return text


def _revision_dirs(model_root: Path) -> list[Path]:
    if not model_root.is_dir():
        return []
    found = [
        path
        for path in model_root.iterdir()
        if path.is_dir() and path.name.startswith("r") and (path / "manifest.json").is_file()
    ]
    return sorted(found, key=lambda path: path.name)


def _manifest_hash(directory: Path) -> str:
    payload = read_manifest(directory)
    return str(payload.get("model_hash") or payload.get("spec_hash") or "")


def _reference_owning(output: Path, registry: Path) -> dict[str, Any] | None:
    if not registry.is_dir():
        return None
    target = output.resolve()
    for manifest_path in registry.glob("*/r*/manifest.json"):
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        if payload.get("lifecycle") != "reference":
            continue
        outputs = payload.get("outputs") or {}
        owned = [Path(text) for text in outputs.values() if text]
        structural = outputs.get("structural_dir")
        if structural:
            owned.append(Path(structural))
        for candidate in owned:
            try:
                resolved = candidate.resolve()
            except OSError:
                resolved = candidate
            if target == resolved or _is_relative_to(target, resolved):
                return payload
    return None


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True
