"""Read a generated Thermal Desktop model back and compare it with the spec."""

from __future__ import annotations

from typing import Any

from ..joints import plan_thermal
from ..spec import BusSpec


def read_thermal_snapshot(td: Any) -> dict[str, list[Any]]:
    """Collect solids, heat expressions, contactor submodels, and node temperatures."""
    return {
        "solids": _solid_names(td),
        "heat_expressions": _heat_expressions(td),
        "contactor_submodels": _contactor_submodels(td),
        "diffusion_temps_c": _diffusion_temps(td),
    }


def check_thermal_contents(
    spec: BusSpec,
    snapshot: dict[str, list[Any]],
    *,
    require_nodes: bool = True,
) -> list[str]:
    """Return mismatches. An empty list means the drawing matches the spec."""
    errors: list[str] = []
    solids = {_text(item) for item in snapshot.get("solids", [])}
    heats = [_text(item) for item in snapshot.get("heat_expressions", [])]
    contactors = {_text(item).casefold() for item in snapshot.get("contactor_submodels", [])}
    for component in spec.components:
        if component.name not in solids:
            errors.append(f"missing solid {component.name}")
        heat = f"INT_HEAT_{component.name}"
        if not any(heat in item for item in heats):
            errors.append(f"missing heat symbol {heat}")
        cond = f"COND_{component.name}_PANEL"
        if cond.casefold() not in contactors:
            errors.append(f"missing contactor {cond}")
    for contact in plan_thermal(spec).contactors:
        if contact.cond_submodel.casefold() not in contactors:
            errors.append(f"missing edge contactor {contact.cond_submodel}")
    temps = [float(item) for item in snapshot.get("diffusion_temps_c", [])]
    if not temps:
        if require_nodes:
            errors.append("no diffusion nodes to read")
    else:
        limit = 1.0e-3
        if any(abs(temp - spec.initial_temp_c) > limit for temp in temps):
            errors.append(
                f"diffusion node initial temperature is not {spec.initial_temp_c}"
            )
    return errors


def _solid_names(td: Any) -> list[str]:
    names: list[str] = []
    for method in ("GetSolidBricks", "GetSolids"):
        for item in _call(td, method):
            submodel = _submodel_name(getattr(item, "StartSubmodel", None))
            if submodel:
                names.append(submodel)
    return names


def _heat_expressions(td: Any) -> list[str]:
    found: list[str] = []
    for item in _call(td, "GetHeatLoads"):
        text = _text(getattr(item, "ValueExp", None))
        if text:
            found.append(text)
    return found


def _contactor_submodels(td: Any) -> list[str]:
    found: list[str] = []
    for item in _call(td, "GetContactors"):
        name = _submodel_name(getattr(item, "CondSubmodel", None))
        if name:
            found.append(name)
    return found


def _diffusion_temps(td: Any) -> list[float]:
    temps: list[float] = []
    for node in _call(td, "GetNodes"):
        kind = _text(getattr(node, "NodeType", None)).casefold()
        if kind and "diff" not in kind and "boundary" not in kind and kind not in {"1", "diffusion"}:
            if "arith" in kind or "arithmetic" in kind:
                continue
        value = getattr(node, "InitialTemp", None)
        number = _number(value)
        if number is None:
            continue
        temps.append(number)
    return temps


def _call(td: Any, name: str) -> list[Any]:
    method = getattr(td, name, None)
    if not callable(method):
        return []
    try:
        result = method(False)
    except TypeError:
        try:
            result = method()
        except Exception:
            return []
    except Exception:
        return []
    return list(result or [])


def _submodel_name(value: Any) -> str:
    if value is None:
        return ""
    for attribute in ("Name", "Value", "Submodel"):
        text = getattr(value, attribute, None)
        if isinstance(text, str) and text:
            return text
    text = _text(value)
    if text.startswith("{") or text.startswith("["):
        return ""
    return text


def _number(value: Any) -> float | None:
    if value is None:
        return None
    getter = getattr(value, "GetValueSI", None)
    if callable(getter):
        try:
            return float(getter())
        except Exception:
            return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    getter = getattr(value, "GetValueSI", None)
    if callable(getter):
        return ""
    try:
        return str(value)
    except Exception:
        return ""
