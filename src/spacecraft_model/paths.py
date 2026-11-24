"""Locations of the hand-built models and the extracted snapshot."""

from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_TD_DIR = Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model")
DEFAULT_TD_DWG = DEFAULT_TD_DIR / "research_thermal_model.dwg"

DEFAULT_FEMAP_DIR = Path(r"C:\Users\Hide\Femap\research_model")
DEFAULT_FEMAP_MODEL = DEFAULT_FEMAP_DIR / "research_model.modfem"

DEFAULT_EXTRACT_DIR = REPO_ROOT / "inputs" / "spacecraft_models" / "extracted"
DEFAULT_SPEC = REPO_ROOT / "inputs" / "spacecraft_models" / "generated_bus.yaml"

# Case 04 is the temperature / LOS check case.
DEFAULT_MAPPER_CASE = "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5"
