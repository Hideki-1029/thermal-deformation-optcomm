"""Turn OpenTD / COM values into JSON-safe data without walking the whole model."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def as_data(value: Any, depth: int = 0) -> Any:
    """Convert one API value. Nested entity graphs stop at handles and names."""
    if depth > 4:
        return _text(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (bytes, bytearray)):
        return None

    si = _value_si(value)
    if si is not None:
        return si

    point = _point(value)
    if point is not None:
        return point

    items = _as_list(value)
    if items is not None:
        return [as_data(item, depth + 1) for item in items]

    ref = _entity_ref(value, depth)
    if ref:
        return ref
    return _text(value)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_cell(row.get(key)) for key in fieldnames})


def _csv_cell(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _value_si(value: Any) -> float | None:
    getter = getattr(value, "GetValueSI", None)
    if not callable(getter):
        return None
    try:
        return float(getter())
    except Exception:
        return None


def _point(value: Any) -> list[float] | None:
    if hasattr(value, "Handle") or hasattr(value, "Submodel"):
        return None
    if not all(hasattr(value, axis) for axis in ("X", "Y", "Z")):
        return None
    coords: list[float] = []
    for axis in ("X", "Y", "Z"):
        number = _number(getattr(value, axis))
        if number is None:
            return None
        coords.append(number)
    return coords


def _number(value: Any) -> float | None:
    si = _value_si(value)
    if si is not None:
        return si
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_list(value: Any) -> list[Any] | None:
    if isinstance(value, (str, bytes)):
        return None
    if isinstance(value, (list, tuple)):
        return list(value)
    # .NET lists and arrays. Plain COM objects also expose __iter__ and can
    # throw, or worse, iterate their children. Only accept types that already
    # look like a sequence.
    type_name = type(value).__name__
    if type_name not in {"list", "tuple", "Array", "List"} and "List" not in type_name:
        if not hasattr(value, "Count") and not hasattr(value, "Length"):
            return None
    try:
        return list(value)
    except Exception:
        return None


def _entity_ref(value: Any, depth: int) -> dict[str, Any] | None:
    ref: dict[str, Any] = {}
    for key in ("Handle", "Submodel", "Id", "Name", "TypeName", "Comment"):
        if not hasattr(value, key):
            continue
        try:
            raw = getattr(value, key)
        except Exception:
            continue
        if callable(raw):
            continue
        converted = as_data(raw, depth + 1)
        if converted not in (None, ""):
            ref[key.lower()] = converted
    for key in ("Expression", "expression"):
        if hasattr(value, key):
            ref["expression"] = _text(getattr(value, key))
    return ref or None


def _text(value: Any) -> str | None:
    try:
        text = str(value)
    except Exception:
        return None
    if text.startswith("<") and "object at" in text:
        return None
    return text
