"""Run Case 04 thermal strain on the generated Femap model and compare LOS.

The open Femap model must be a generated model. The hand-built
``research_model.modfem`` is not used and is not saved.

Temperatures come from the generated SINDA .out. Each structural node is
bilinear on its panel's 5×5 grid. Shared edges and corners average the faces
they lie on. The LCT and STT nodes take the component temperature.

    python -m src.femap_deformation.run_generated_case
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.spacecraft_model.femap.import_structural import connect_named_modfem
from src.spacecraft_model.run_context import (
    case_result_dir,
    existing_modfem,
    run_manifest,
    write_manifest,
)
from src.spacecraft_model.femap.map_temperatures import (
    apply_local_id_map,
    load_local_id_map,
    map_structural_temperatures,
    parse_sinda_nodes,
    render_temp_cards,
)
from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.los import los_node_config
from src.spacecraft_model.spec import load_spec

from .export_stt_lct_excel import export_stt_lct_results
from .femap_com import (
    FE_OK,
    FT_AMGR_CASE,
    FT_LOAD_DIR,
    FT_OUT_CASE,
    FemapComError,
    entity_count,
    import_nastran_results_op2,
    require_ok,
    set_nastran_output_dir,
)
from .plot_stt_lct_relative_deformation import compute_relative_motion
from .run_femap_case import (
    _nastran_process_count,
    clean_previous_loads_and_results,
    import_mapper_temperature_loads,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CASE_ID = "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5"
DEFAULT_SINDA = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_generated"
    r"\transient"
) / f"{CASE_ID}.out"
DEFAULT_STRUCTURAL_DIR = Path(r"C:\Users\Hide\Femap\research_model_generated")
NASTRAN_EXE = Path(r"C:\Program Files\Siemens\Femap 2412 Student\nastran\bin\nastran.exe")
HAND_LOS = (
    REPO_ROOT
    / "results"
    / "femap_deformation"
    / CASE_ID
    / "los_angles.csv"
)
_LOS_COLUMNS = (
    "stt_relative_los_angle_x_urad",
    "stt_relative_los_angle_y_urad",
    "stt_relative_los_angle_magnitude_urad",
)


def write_temperature_file(
    sinda_out: Path,
    destination: Path,
    *,
    node_table: Path | None = None,
    spec_path: Path | None = None,
) -> list[float]:
    spec = load_spec(spec_path)
    mesh = build_mesh(spec)
    samples = parse_sinda_nodes(sinda_out)
    id_map = load_local_id_map(spec, node_table) if node_table is not None else None
    mapped = [
        (
            time_s,
            map_structural_temperatures(
                spec,
                mesh,
                apply_local_id_map(thermal, id_map) if id_map is not None else thermal,
            ),
        )
        for time_s, thermal in samples
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_temp_cards(mapped), encoding="ascii")
    times = destination.with_suffix(".times.csv")
    pd.DataFrame(
        {"sid": range(1, len(mapped) + 1), "time_s": [time_s for time_s, _temps in mapped]}
    ).to_csv(times, index=False)
    return [time_s for time_s, _temps in mapped]


def compare_los(generated: pd.DataFrame, hand_csv: Path, destination: Path) -> pd.DataFrame:
    hand = pd.read_csv(hand_csv)
    hand = hand.groupby("time_s", as_index=False).first()
    spacing = float(hand["time_s"].diff().median())
    rows = []
    for record in generated.itertuples(index=False):
        gap = (hand["time_s"] - record.time_s).abs()
        nearest = int(gap.idxmin())
        # Generated output is 60.52 s and the hand file is 60.5 s, so the
        # clocks drift by a few seconds. The same output step is still the
        # nearest sample, and it stays inside half a step.
        if float(gap.loc[nearest]) > spacing / 2.0:
            raise FemapComError(
                f"No hand LOS sample within {spacing / 2.0:.3f}s of t={record.time_s}."
            )
        row = {"time_s": record.time_s, "hand_time_s": float(hand.loc[nearest, "time_s"])}
        for column in _LOS_COLUMNS:
            row[f"generated_{column}"] = float(getattr(record, column))
            row[f"hand_{column}"] = float(hand.loc[nearest, column])
            row[f"delta_{column}"] = row[f"generated_{column}"] - row[f"hand_{column}"]
        rows.append(row)
    compared = pd.DataFrame(rows)
    destination.parent.mkdir(parents=True, exist_ok=True)
    compared.to_csv(destination, index=False)
    return compared


def _summary(compared: pd.DataFrame) -> dict[str, float]:
    summary: dict[str, float] = {"n": float(len(compared))}
    for column in _LOS_COLUMNS:
        generated = compared[f"generated_{column}"].to_numpy(dtype=float)
        hand = compared[f"hand_{column}"].to_numpy(dtype=float)
        delta = compared[f"delta_{column}"].to_numpy(dtype=float)
        summary[f"generated_rms_{column}"] = float(np.sqrt(np.mean(generated**2)))
        summary[f"hand_rms_{column}"] = float(np.sqrt(np.mean(hand**2)))
        summary[f"delta_mean_{column}"] = float(np.mean(delta))
        summary[f"delta_maxabs_{column}"] = float(np.max(np.abs(delta)))
    return summary


def _generated_session(modfem: Path):
    """Attach to the Femap window for this modfem path."""
    return connect_named_modfem(modfem)


def _short_path(path: Path) -> str:
    import ctypes

    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
    if length <= 0:
        return str(path)
    return buffer.value


def _node_config(spec, mesh, path: Path) -> Path:
    path.write_text(json.dumps(los_node_config(spec, mesh), indent=2) + "\n", encoding="utf-8")
    return path


def _set_bc(case, index: int, set_id: int) -> None:
    """Write AnalysisCase.BCSet. This Femap build has no SetBCSet method."""
    import pythoncom

    case._oleobj_.Invoke(19000, 0, pythoncom.DISPATCH_PROPERTYPUT, True, index, set_id)


def _rebuild_cases(app, analysis_id: int) -> int:
    """One static case per load set. The constraint set stays 1."""
    am = app.feAnalysisMgr
    require_ok(am.Get(analysis_id), f"AnalysisMgr.Get({analysis_id})")
    ac = app.feAnalysisCase
    old_cases = app.feSet
    require_ok(old_cases.AddAll(FT_AMGR_CASE), "AddAll(FT_AMGR_CASE)")
    from .femap_com import _noarg

    count = _noarg(old_cases, "Count")
    if int(count) > 0:
        _noarg(old_cases, "Reset")
        while _noarg(old_cases, "Next"):
            old_id = int(old_cases.CurrentID)
            rc = ac.DeleteAnalysisCase(analysis_id, old_id)
            if rc not in (FE_OK, 4):
                rc2 = ac.Delete(old_id)
                if rc2 not in (FE_OK, 4):
                    raise FemapComError(
                        f"DeleteAnalysisCase({old_id}) failed with codes {rc}/{rc2}"
                    )
    load_ids = app.feSet
    require_ok(load_ids.AddAll(FT_LOAD_DIR), "AddAll(FT_LOAD_DIR)")
    ids: list[int] = []
    _noarg(load_ids, "Reset")
    while _noarg(load_ids, "Next"):
        ids.append(int(load_ids.CurrentID))
    if not ids:
        raise FemapComError("No temperature load sets were imported.")
    load_obj = app.feLoadSet
    for case_id, load_id in enumerate(sorted(ids), start=1):
        require_ok(load_obj.Get(load_id), f"LoadSet.Get({load_id})")
        ac.SetID = analysis_id
        ac.caseID = case_id
        ac.CaseTitle = str(getattr(load_obj, "title", "") or f"t={load_id}")
        require_ok(ac.InitAnalysisCase(analysis_id, case_id), f"InitAnalysisCase({case_id})")
        _set_bc(ac, 0, 1)
        _set_bc(ac, 2, load_id)
        require_ok(ac.Put(case_id), f"AnalysisCase.Put({case_id})")
    require_ok(am.Put(analysis_id), f"AnalysisMgr.Put({analysis_id})")
    return len(ids)


def _latest_deck(case_dir: Path) -> Path:
    """Newest Nastran deck in the case folder.

    The deck stem follows the open modfem file name. A working copy such as
    ``internal_zy_c1_rib_validation.modfem`` writes
    ``internal_zy_c1_rib_validation-0000.dat``, not ``research_model*.dat``.
    """
    decks = [
        path
        for path in case_dir.glob("*.dat")
        if path.name != "temperatures.dat" and not path.name.endswith("-auth.dat")
    ]
    if not decks:
        raise FemapComError(f"No Nastran deck in {case_dir}")
    return max(decks, key=lambda path: path.stat().st_mtime)


def _deck_finished(deck: Path) -> bool:
    f06 = deck.with_suffix(".f06")
    if not f06.is_file():
        return False
    text = f06.read_text(encoding="utf-8", errors="replace")
    return "END OF JOB" in text


def _authorize_deck(deck: Path) -> Path:
    """Desktop Nastran rejects a Femap deck unless SYSTEM(442)=-1 is set."""
    raw = deck.read_bytes()
    if b"SYSTEM(442)=-1" in raw[:4000]:
        return deck
    needle = b"NASTRAN SYSTEM(319)=1"
    found = raw.find(needle)
    if found < 0 or found > 4000:
        raise FemapComError(f"{deck.name} has no NASTRAN SYSTEM(319) card to authorize.")
    authorized = deck.with_name(f"{deck.stem}-auth.dat")
    authorized.write_bytes(raw[:found] + b"NASTRAN SYSTEM(442)=-1,SYSTEM(319)=1" + raw[found + len(needle) :])
    return authorized


def _run_deck(deck: Path) -> None:
    if not NASTRAN_EXE.is_file():
        raise FemapComError(f"Nastran executable not found: {NASTRAN_EXE}")
    authorized = _authorize_deck(deck)
    command = [
        str(NASTRAN_EXE),
        str(authorized),
        "bat=no",
        f"out={authorized.parent}\\",
        "scr=yes",
    ]
    print(f"  launching {NASTRAN_EXE.name} {authorized.name}", flush=True)
    completed = subprocess.run(command, cwd=authorized.parent, check=False)
    if not _deck_finished(authorized):
        raise FemapComError(
            f"Nastran did not finish {authorized.name} (return code {completed.returncode})."
        )


def _solve(app, case_dir: Path, *, analysis_id: int = 1, timeout_sec: float) -> None:
    """Run the static cases from the generated Femap.

    The analysis set must be Simcenter Nastran. An MSC set writes the deck and
    stops, because this machine has no MSC solver path. Femap has to launch
    Nastran itself so the desktop license checksum is on the ENDDATA line.
    """
    import pythoncom

    exe = _short_path(NASTRAN_EXE)
    app.Pref_SolNXNastProgram = exe
    app.Pref_AnalysisProg = 36
    am = app.feAnalysisMgr
    require_ok(am.Get(analysis_id), f"AnalysisMgr.Get({analysis_id})")
    am._oleobj_.Invoke(10000, 0, pythoncom.DISPATCH_PROPERTYPUT, True, 36)
    am._oleobj_.Invoke(10003, 0, pythoncom.DISPATCH_PROPERTYPUT, True, True)
    am.NasExecOutDir = str(case_dir)
    am.NasExecAnalyzeFilename = ""
    require_ok(am.Put(analysis_id), f"AnalysisMgr.Put({analysis_id})")
    app.DialogAutoSkip = 1
    app.DialogAutoSkipMsg = 1
    print(f"  starting Analyze(1) with Simcenter Nastran ({exe})", flush=True)
    require_ok(am.Analyze(analysis_id), f"Analyze({analysis_id})")
    deadline = time.time() + 60.0
    while time.time() < deadline and _nastran_process_count() <= 0:
        time.sleep(2.0)
    if _nastran_process_count() <= 0:
        raise FemapComError(
            "Analyze did not start nastran.exe. The solver path or analysis program is unset."
        )
    deadline = time.time() + timeout_sec
    while _nastran_process_count() > 0:
        if time.time() > deadline:
            raise FemapComError(f"Nastran still running after {timeout_sec:.0f}s.")
        time.sleep(5.0)
    print(f"  output sets: {entity_count(app, FT_OUT_CASE)}", flush=True)


def _publish(
    app,
    times: list[float],
    case_dir: Path,
    hand_los: Path,
    *,
    tag: str = "",
    case_id: str = CASE_ID,
    model_id: str | None = None,
    spec_path: Path | None = None,
    skip_hand_compare: bool = False,
) -> dict[str, float]:
    if entity_count(app, FT_OUT_CASE) < len(times):
        deck = _latest_deck(case_dir)
        op2 = deck.with_suffix(".op2")
        if not op2.is_file():
            raise FemapComError(f"No results to import: {op2}")
        print(f"  importing {op2.name}", flush=True)
        import_nastran_results_op2(app, op2)
    spec = load_spec(spec_path)
    mesh = build_mesh(spec)
    if model_id:
        result_dir = case_result_dir(model_id, case_id)
    else:
        result_dir = REPO_ROOT / "results" / "femap_deformation" / "generated" / case_id
    if tag:
        result_dir = result_dir / tag
    config = _node_config(spec, mesh, case_dir / "stt_lct_node_config.json")
    excel = result_dir / f"{case_id}.xlsx"
    export_stt_lct_results(app, excel, node_config_path=config, include_panel_centers=False)
    try:
        app.feFileSave(False)
    except Exception as exc:
        print(f"  feFileSave skipped: {exc}", flush=True)

    frame = pd.read_excel(excel)
    if "セット ID" in frame.columns:
        frame = frame.sort_values("セット ID")
    title_col = next((name for name in frame.columns if "タイトル" in str(name)), None)
    if title_col is not None and frame[title_col].duplicated().any():
        # Analyze can attach the output sets, and the OP2 import then adds
        # the same subcases again. The titles match, so keep the first copy.
        frame = frame.drop_duplicates(title_col, keep="first")
    motion, _metadata = compute_relative_motion(frame, json.loads(config.read_text(encoding="utf-8")))
    if len(motion) != len(times):
        raise FemapComError(f"Exported {len(motion)} output rows for {len(times)} times.")
    motion.insert(1, "time_s", times)
    result_dir.mkdir(parents=True, exist_ok=True)
    motion.to_csv(result_dir / "los_angles.csv", index=False)
    if skip_hand_compare or not hand_los.is_file():
        print(f"  generated LOS only ({len(motion)} rows)", flush=True)
        summary = {"n": float(len(motion))}
        for column in _LOS_COLUMNS:
            if column not in motion.columns:
                continue
            values = motion[column].to_numpy(dtype=float)
            summary[f"generated_rms_{column}"] = float(np.sqrt(np.mean(np.square(values))))
    else:
        compared = compare_los(motion, hand_los, result_dir / "los_compare.csv")
        summary = _summary(compared)
    pd.Series(summary).to_csv(result_dir / "los_summary.csv", header=["value"])
    if model_id and spec_path is not None:
        write_manifest(
            result_dir,
            run_manifest(
                model_id=model_id,
                spec_path=spec_path,
                case_id=case_id,
                inputs={"sinda": str(case_dir), "spec": str(spec_path)},
                outputs={"los_angles": str(result_dir / "los_angles.csv")},
            ),
        )
    return summary


def run_case(
    *,
    sinda_out: Path,
    structural_dir: Path,
    hand_los: Path,
    timeout_sec: float,
    resume: bool = False,
    tag: str = "",
    node_table: Path | None = None,
    case_id: str = CASE_ID,
    model_id: str | None = None,
    spec_path: Path | None = None,
    modfem: Path | None = None,
    skip_hand_compare: bool = False,
) -> dict[str, float]:
    case_dir = structural_dir / case_id
    if tag:
        case_dir = case_dir / tag
    temp_file = case_dir / "temperatures.dat"
    times_path = temp_file.with_suffix(".times.csv")
    if resume:
        times = pd.read_csv(times_path)["time_s"].astype(float).tolist()
        print(f"resume {len(times)} times from {times_path}", flush=True)
        app, model_name = _generated_session(modfem or existing_modfem(structural_dir))
        print(f"Femap: {model_name}", flush=True)
        return _publish(
            app,
            times,
            case_dir,
            hand_los,
            tag=tag,
            case_id=case_id,
            model_id=model_id,
            spec_path=spec_path,
            skip_hand_compare=skip_hand_compare,
        )

    if (
        temp_file.is_file()
        and times_path.is_file()
        and temp_file.stat().st_mtime >= sinda_out.stat().st_mtime
    ):
        times = pd.read_csv(times_path)["time_s"].astype(float).tolist()
        print(f"reusing {temp_file} ({len(times)} times)", flush=True)
    else:
        print(f"mapping {sinda_out}", flush=True)
        times = write_temperature_file(
            sinda_out, temp_file, node_table=node_table, spec_path=spec_path
        )
        print(f"  {len(times)} times -> {temp_file}", flush=True)

    app, model_name = _generated_session(modfem or existing_modfem(structural_dir))
    print(f"Femap: {model_name}", flush=True)
    app.DialogAutoSkip = 1
    app.DialogAutoSkipMsg = 1
    clean_previous_loads_and_results(app)
    n_loads = import_mapper_temperature_loads(app, temp_file)
    app.DialogAutoSkip = 1
    app.DialogAutoSkipMsg = 1
    if n_loads != len(times):
        raise FemapComError(f"Imported {n_loads} load sets for {len(times)} times.")
    set_nastran_output_dir(app, str(case_dir))
    n_cases = _rebuild_cases(app, 1)
    print(f"  analysis cases: {n_cases}", flush=True)
    if n_cases != len(times):
        raise FemapComError(f"Built {n_cases} analysis cases for {len(times)} times.")
    _solve(app, case_dir, timeout_sec=timeout_sec)
    return _publish(
        app,
        times,
        case_dir,
        hand_los,
        tag=tag,
        case_id=case_id,
        model_id=model_id,
        spec_path=spec_path,
        skip_hand_compare=skip_hand_compare,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--case", default=CASE_ID)
    parser.add_argument("--sinda-out", type=Path, default=None)
    parser.add_argument("--structural-dir", type=Path, default=DEFAULT_STRUCTURAL_DIR)
    parser.add_argument(
        "--modfem",
        type=Path,
        default=None,
        help="Open this Femap file. The default is research_model_generated.modfem in the structural directory.",
    )
    parser.add_argument("--hand-los", type=Path, default=None)
    parser.add_argument(
        "--skip-hand-compare",
        action="store_true",
        help="Write generated LOS only. Also used automatically when the hand LOS file is missing.",
    )
    parser.add_argument("--timeout-sec", type=float, default=7200.0)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Import an existing op2 and write the LOS comparison.",
    )
    parser.add_argument(
        "--tag",
        default="",
        help="Write this run under a subdirectory so the generated-temperature LOS is kept.",
    )
    parser.add_argument(
        "--thermal-nodes",
        type=Path,
        default=None,
        help="Extracted TD node table, used when submodel ids are not the generated 1..25 grid.",
    )
    args = parser.parse_args(argv)
    spec = load_spec(args.spec) if args.spec or args.model_id else None
    model_id = args.model_id or (spec.name if spec is not None else None)
    structural_dir = args.structural_dir
    modfem = args.modfem
    if spec is not None and args.structural_dir == DEFAULT_STRUCTURAL_DIR and modfem is None:
        structural_dir = spec.structural_dir
    if modfem is not None and args.structural_dir == DEFAULT_STRUCTURAL_DIR:
        structural_dir = modfem.parent
    if modfem is None:
        modfem = existing_modfem(structural_dir)
    sinda_out = args.sinda_out or (
        DEFAULT_SINDA.parent / f"{args.case}.out"
    )
    hand_los = args.hand_los or (
        REPO_ROOT / "results" / "femap_deformation" / "hand" / args.case / "los_angles.csv"
    )
    summary = run_case(
        sinda_out=sinda_out,
        structural_dir=structural_dir,
        hand_los=hand_los,
        timeout_sec=args.timeout_sec,
        resume=args.resume,
        tag=args.tag,
        node_table=args.thermal_nodes,
        case_id=args.case,
        model_id=model_id,
        spec_path=spec.source if spec is not None else None,
        modfem=modfem,
        skip_hand_compare=args.skip_hand_compare,
    )
    for key, value in summary.items():
        print(f"{key}: {value:.6g}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
