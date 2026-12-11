"""Stage 1 checks: spec placement, model namespaces, and output modes."""

from dataclasses import replace
from inspect import signature
from pathlib import Path

import pandas as pd
import pytest

from src.spacecraft_model.femap.import_structural import model_name_matches_modfem
from src.spacecraft_model.femap.nastran_bdf import STUDENT_NODE_LIMIT, render_bdf
from src.spacecraft_model.paths import REPO_ROOT
from src.spacecraft_model.run_context import (
    assert_single_model,
    file_hash,
    plan_reference_write,
    register_reference,
    reserve_case_output,
    resolve_revision,
    run_manifest,
    select_case_rows,
    write_manifest,
)
from src.spacecraft_model.spec import SymbolSpec, _check_component_symbols, load_spec
from src.spacecraft_model.td.build_thermal import _component_solid
from src.spacecraft_model.td.readback import check_thermal_contents, read_thermal_snapshot


def test_mount_uv_matches_the_recorded_origin_and_symbols():
    spec = load_spec()
    assert [component.mount_uv for component in spec.components] == [
        (0.245, 0.35),
        (0.27, 0.275),
        (0.5365, 0.3975),
        (0.0475, 0.1475),
    ]
    _check_component_symbols(spec)


def test_symbol_mismatch_is_rejected():
    spec = load_spec()
    symbols = tuple(
        SymbolSpec("INT_HEAT_LCT", "999", "heat") if item.name == "INT_HEAT_LCT" else item
        for item in spec.symbols
    )
    with pytest.raises(ValueError, match="INT_HEAT_LCT"):
        _check_component_symbols(replace(spec, symbols=symbols))


def test_component_solid_receives_the_td_session():
    assert "td" in signature(_component_solid).parameters


def test_student_node_limit_is_checked_before_the_deck_is_written():
    spec = load_spec()

    class _Mesh:
        structural_nodes = [None] * STUDENT_NODE_LIMIT
        quads = []
        spiders = []
        masses = []
        supports = []
        los_nodes = {}

    with pytest.raises(ValueError, match="32000"):
        render_bdf(spec, _Mesh())


def test_generated_cases_request_catalog_orbits():
    from src.spacecraft_model.td.case_sets import case_orbit_rows

    spec = load_spec()
    rows = case_orbit_rows(model_id=spec.case_model)
    names = [str(row["td_orbit_name"]) for row in rows]
    assert names == [
        "LTAN06_800km_1213COLD_MZ_SUN",
        "LTAN06_800km_1213COLD_MY_SUN",
        "LTAN06_800km_1213COLD_PX_SUN",
        "LTAN06_800km_1213COLD_PY_SUN",
        "LTAN06_800km_1213COLD_MX_SUN",
        "LTAN06_800km_HOT_MY_SUN",
        "LTAN18_693km_SENTINEL1_MY_SUN",
        "LTAN06_800km_1213COLD_PXPY_SUN",
    ]


def test_baseline_spec_selects_the_existing_case_rows():
    spec = load_spec()
    frame = pd.read_excel(REPO_ROOT / "cases" / "case_matrix.xlsx", sheet_name="case_matrix")
    selected = select_case_rows(frame, spec.case_model)
    assert spec.case_model == "baseline_bus"
    labels = frame["spacecraft_model"].map(
        lambda value: "" if pd.isna(value) else str(value).strip()
    )
    expected = frame.loc[(labels == "") | (labels == spec.case_model)]
    assert selected["case_id"].tolist() == expected["case_id"].tolist()


def test_case_matrix_filter_keeps_shared_rows_and_this_model_only():
    frame = pd.DataFrame(
        {
            "case_id": ["04", "05", "09"],
            "spacecraft_model": ["generated_bus", None, "other_bus"],
        }
    )
    selected = select_case_rows(frame, "generated_bus")
    assert selected["case_id"].tolist() == ["04", "05"]


def test_select_case_rows_keeps_each_named_model():
    frame = pd.DataFrame(
        {
            "case_id": ["a", "b", "c"],
            "spacecraft_model": ["baseline_bus", "internal_zy_c1", "other"],
        }
    )
    selected = select_case_rows(frame, "baseline_bus", "internal_zy_c1")
    assert selected["case_id"].tolist() == ["a", "b"]


def test_same_case_id_uses_separate_model_directories(tmp_path: Path):
    case_id = "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5"
    first = reserve_case_output("bus_a", case_id, tmp_path)
    second = reserve_case_output("bus_b", case_id, tmp_path)
    (first / "los_angles.csv").write_text("a\n", encoding="utf-8")
    (second / "los_angles.csv").write_text("b\n", encoding="utf-8")
    assert first != second
    assert (first / "los_angles.csv").read_text(encoding="utf-8") == "a\n"
    with pytest.raises(RuntimeError, match="more than one model"):
        assert_single_model([first / "los_angles.csv", second / "los_angles.csv"])
    assert_single_model([first / "los_angles.csv"], "bus_a")


def test_output_modes_and_reference_protection(tmp_path: Path):
    spec = tmp_path / "spec.yaml"
    spec.write_text("name: bus\n", encoding="utf-8")
    digest = file_hash(spec)
    registry = tmp_path / "registry"
    created = resolve_revision(
        registry=registry,
        model_id="bus",
        spec_hash=digest,
        mode="new",
        lifecycle="reference",
    )
    write_manifest(created, run_manifest(
        model_id="bus",
        spec_path=spec,
        case_id=None,
        inputs={"spec": str(spec)},
        outputs={"thermal_dwg": str(tmp_path / "bus.dwg"), "structural_dir": str(tmp_path / "femap")},
        lifecycle="reference",
    ))
    assert resolve_revision(
        registry=registry,
        model_id="bus",
        spec_hash=digest,
        mode="reuse",
        lifecycle="reference",
    ) == created
    with pytest.raises(RuntimeError, match="will not overwrite or create"):
        resolve_revision(
            registry=registry,
            model_id="bus",
            spec_hash="0" * 64,
            mode="reuse",
            lifecycle="reference",
        )
    with pytest.raises(RuntimeError, match="refused for reference"):
        resolve_revision(
            registry=registry,
            model_id="bus",
            spec_hash=digest,
            mode="overwrite",
            lifecycle="reference",
        )
    scratch = resolve_revision(
        registry=registry,
        model_id="bus",
        spec_hash=digest,
        mode="overwrite",
        lifecycle="scratch",
    )
    assert scratch.name == "scratch"
    nxt = resolve_revision(
        registry=registry,
        model_id="bus",
        spec_hash=digest,
        mode="new",
        lifecycle="reference",
    )
    assert nxt.name.startswith("r002_")


def test_registered_reference_cannot_be_overwritten(tmp_path: Path):
    spec = tmp_path / "spec.yaml"
    spec.write_text("name: bus\n", encoding="utf-8")
    thermal = tmp_path / "model.dwg"
    thermal.write_text("dwg", encoding="utf-8")
    structural = tmp_path / "femap"
    structural.mkdir()
    folder = register_reference(
        registry=tmp_path / "registry",
        model_id="B0_hand_equivalent",
        spec_path=spec,
        thermal_dwg=thermal,
        structural_dir=structural,
        modfem=structural / "research_model_generated.modfem",
    )
    assert (folder / "spec_snapshot.yaml").is_file()
    assert plan_reference_write(thermal, "reuse", tmp_path / "registry") == "skip"
    with pytest.raises(RuntimeError, match="reference"):
        plan_reference_write(structural / "bus.bdf", "overwrite", tmp_path / "registry")
    with pytest.raises(RuntimeError, match="different spec hash"):
        spec.write_text("name: changed\n", encoding="utf-8")
        register_reference(
            registry=tmp_path / "registry",
            model_id="B0_hand_equivalent",
            spec_path=spec,
            thermal_dwg=thermal,
            structural_dir=structural,
            modfem=structural / "research_model_generated.modfem",
        )


def test_femap_window_match_uses_the_whole_file_name():
    plain = Path("research_model_generated.modfem")
    fixed = Path("research_model_generated_rbe3b.modfem")
    assert model_name_matches_modfem(
        r"C:\Users\Hide\Femap\research_model_generated\research_model_generated_rbe3b.modfem",
        fixed,
    )
    assert not model_name_matches_modfem(
        r"C:\Users\Hide\Femap\research_model_generated\research_model_generated_rbe3b.modfem",
        plain,
    )
    assert model_name_matches_modfem(
        "Simcenter Femap - [research_model_generated.modfem] - [Default View]",
        plain,
    )
    assert not model_name_matches_modfem(
        "Simcenter Femap - [research_model_generated_rbe3b.modfem] - [Default View]",
        plain,
    )


def test_thermal_readback_accepts_a_complete_snapshot():
    spec = load_spec()
    snapshot = {
        "solids": [component.name for component in spec.components],
        "heat_expressions": [f"IS_COMPO_{component.name}*INT_HEAT_{component.name}" for component in spec.components],
        "contactor_submodels": [f"COND_{component.name}_PANEL" for component in spec.components]
        + [edge.cond_submodel for edge in spec.edge_contactors],
        "diffusion_temps_c": [spec.initial_temp_c, spec.initial_temp_c],
    }
    assert check_thermal_contents(spec, snapshot) == []
    snapshot["diffusion_temps_c"] = [spec.initial_temp_c + 5.0]
    assert check_thermal_contents(spec, snapshot)


class _Name:
    def __init__(self, name: str) -> None:
        self.Name = name


class _FakeTd:
    def GetSolidBricks(self, _search: bool = False):
        return [type("Solid", (), {"StartSubmodel": _Name(name)})() for name in ("LCT", "STT", "PCDU", "PROP")]

    def GetHeatLoads(self, _search: bool = False):
        return [
            type("Heat", (), {"ValueExp": f"IS_COMPO_{name}*INT_HEAT_{name}"})()
            for name in ("LCT", "STT", "PCDU", "PROP")
        ]

    def GetContactors(self, _search: bool = False):
        names = [f"COND_{name}_PANEL" for name in ("LCT", "STT", "PCDU", "PROP")]
        names += ["COND_PANEL_MZ", "COND_PANEL_PZ_PXMXPYMY", "COND_PANEL_MX", "COND_PANEL_PX"]
        return [type("Contactor", (), {"CondSubmodel": _Name(name)})() for name in names]

    def GetNodes(self, _search: bool = False):
        return [type("Node", (), {"NodeType": "Diffusion", "InitialTemp": 20.0})()]


def test_thermal_readback_reads_a_fake_session():
    spec = load_spec()
    assert check_thermal_contents(spec, read_thermal_snapshot(_FakeTd())) == []
