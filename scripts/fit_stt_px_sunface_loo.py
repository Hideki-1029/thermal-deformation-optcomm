"""Nested leave-one-case-out for the hierarchical sun-face model on stt_px.

LCT stays on MZ. STT is on PX. Cases are 04-06 and 08-25, the same 21 cases
as the hand-model fit. Within each case, the first orbit estimates a_emp and
b_emp. a_shared is the median a_emp of that sun face. Level-2 explains b from
the sun face and the PROP/PCDU on/off flags. The held-out case is removed
from both.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from pat_acquisition.models._common.targets import extract_targets  # noqa: E402
from pat_acquisition.models.sunface_deltaT_bcase_los.model import (  # noqa: E402
    BCaseConfig,
    estimate_case_deltaT_params,
    evaluate_case_timeseries_with_b,
    fit_bcase_level2,
    predict_bcase,
    shared_a_by_sun_face,
)
from pat_acquisition.models.sunface_los.dataset import within_case_split_mask  # noqa: E402
from pat_acquisition.models.sunface_los.features import (  # noqa: E402
    resolve_dominant_axis,
)
from src.spacecraft_model.femap.map_temperatures import parse_sinda_nodes  # noqa: E402

SINDA = Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_stt_px\transient")
LOS_ROOT = REPO / "results" / "femap_deformation" / "stt_px"
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "stt_px_sunface_bcase"
CASE_MATRIX = REPO / "cases" / "case_matrix.xlsx"
NUMBERS = set(range(4, 7)) | set(range(8, 26))
PANELS = ("MX", "MY", "MZ", "PX", "PY", "PZ")
CENTER_NODE = 13


def selected_cases(frame: pd.DataFrame) -> pd.DataFrame:
    numbers = frame["case_id"].astype(str).str.slice(0, 2).astype(int)
    chosen = frame.loc[numbers.isin(NUMBERS)].copy()
    if len(chosen) != 21:
        raise RuntimeError(f"expected 21 cases, found {len(chosen)}")
    return chosen


def center_temperatures(path: Path) -> pd.DataFrame:
    rows = []
    for time_s, nodes in parse_sinda_nodes(path):
        row = {"time_s": round(float(time_s), 2)}
        for panel in PANELS:
            row[f"temp_panel_{panel.lower()}_center_c"] = nodes[(f"PANEL_{panel}", CENTER_NODE)]
        rows.append(row)
    return pd.DataFrame(rows).drop_duplicates("time_s", keep="last")


def case_frame(row: pd.Series) -> tuple[pd.DataFrame, float]:
    case_id = str(row["case_id"])
    los_path = LOS_ROOT / case_id / "los_angles.csv"
    sinda_path = SINDA / f"{case_id}.out"
    if not los_path.is_file():
        raise FileNotFoundError(los_path)
    if not sinda_path.is_file():
        raise FileNotFoundError(sinda_path)
    los = pd.read_csv(los_path)
    los["time_s"] = los["time_s"].round(2)
    merged = los.merge(center_temperatures(sinda_path), on="time_s", how="inner")
    if len(merged) != len(los):
        raise RuntimeError(f"{case_id}: matched {len(merged)} of {len(los)} LOS samples")
    merged["case_id"] = case_id
    merged["case_sun_direction_body"] = str(row["sun_direction_body"])
    merged["case_prop_heat_w"] = float(row["prop_heat_w"])
    merged["case_pcdu_heat_w"] = float(row["pcdu_heat_w"])
    period_s = float(row["duration_s"]) / 3.0
    return merged, period_s


def raw_test_rms(frame: pd.DataFrame, period_s: float) -> float:
    y = extract_targets(frame)
    times = frame["time_s"].to_numpy(dtype=float)
    test = ~within_case_split_mask(times, period_s, 1.0)
    axis = 0 if resolve_dominant_axis(frame["case_sun_direction_body"].iloc[0]) == "x" else 1
    return float(np.sqrt(np.mean(y[test, axis] ** 2)))


def main() -> None:
    matrix = selected_cases(pd.read_excel(CASE_MATRIX, sheet_name="case_matrix"))
    frames: dict[str, pd.DataFrame] = {}
    periods: dict[str, float] = {}
    rows = []
    for _, row in matrix.iterrows():
        case_id = str(row["case_id"])
        frame, period_s = case_frame(row)
        frames[case_id] = frame
        periods[case_id] = period_s
        params = estimate_case_deltaT_params(frame, BCaseConfig(orbit_period_s=period_s))
        params["case_id"] = case_id
        params["orbit_period_s"] = period_s
        rows.append(params)

    case_table = pd.DataFrame(rows).sort_values("case_id").reset_index(drop=True)
    config = BCaseConfig()
    level2 = fit_bcase_level2(case_table, config)
    level2_nd = fit_bcase_level2(
        case_table, config, target_col="b_nd_emp_urad", heat_faces=config.nd_heat_faces
    )
    a_shared = shared_a_by_sun_face(case_table)

    loo_b = []
    loo_b_nd = []
    loo_a = []
    test_rmse = []
    raw_rms = []
    for i, row in case_table.iterrows():
        train = case_table.drop(index=i)
        face = str(row["sun_face"])
        if int((train["sun_face"] == face).sum()) < 1:
            loo_b.append(np.nan)
            loo_b_nd.append(np.nan)
            loo_a.append(np.nan)
            test_rmse.append(np.nan)
            raw_rms.append(np.nan)
            continue
        model_i = fit_bcase_level2(train, config)
        model_nd_i = fit_bcase_level2(
            train, config, target_col="b_nd_emp_urad", heat_faces=config.nd_heat_faces
        )
        b = predict_bcase(model_i, face, int(row["i_prop"]), int(row["i_pcdu"]))
        b_nd = predict_bcase(model_nd_i, face, int(row["i_prop"]), int(row["i_pcdu"]))
        a = shared_a_by_sun_face(train)[face]
        case_id = str(row["case_id"])
        metrics = evaluate_case_timeseries_with_b(
            frames[case_id],
            b_urad=b,
            a_urad_per_c=a,
            config=BCaseConfig(orbit_period_s=periods[case_id]),
        )
        loo_b.append(b)
        loo_b_nd.append(b_nd)
        loo_a.append(a)
        test_rmse.append(float(metrics["rmse_dom_test_urad"]))
        raw_rms.append(raw_test_rms(frames[case_id], periods[case_id]))

    case_table["b_pred_loo_urad"] = loo_b
    case_table["b_nd_pred_loo_urad"] = loo_b_nd
    case_table["a_shared_loo_urad_per_c"] = loo_a
    case_table["a_shared_urad_per_c"] = case_table["sun_face"].map(a_shared)
    case_table["rmse_dom_test_loo_urad"] = test_rmse
    case_table["raw_rms_dom_test_urad"] = raw_rms

    coef = pd.DataFrame(
        {
            "axis": ["dominant"] * len(level2.feature_names) + ["non_dominant"] * len(level2_nd.feature_names),
            "feature": list(level2.feature_names) + list(level2_nd.feature_names),
            "coef_urad": np.concatenate([level2.coef, level2_nd.coef]),
        }
    )
    OUT.mkdir(parents=True, exist_ok=True)
    case_table.to_csv(OUT / "case_table.csv", index=False)
    coef.to_csv(OUT / "coefficients.csv", index=False)

    rmse = case_table["rmse_dom_test_loo_urad"].to_numpy(dtype=float)
    raw = case_table["raw_rms_dom_test_urad"].to_numpy(dtype=float)
    print("a_shared µrad/K", {face: round(value, 2) for face, value in a_shared.items()})
    print(coef.to_string(index=False))
    print(
        f"LOO dominant test RMSE median {np.nanmedian(rmse):.2f} µrad, "
        f"mean {np.nanmean(rmse):.2f} µrad"
    )
    print(
        f"raw dominant test RMS median {np.nanmedian(raw):.1f} µrad, "
        f"mean {np.nanmean(raw):.1f} µrad"
    )
    show = case_table[
        ["case_id", "sun_face", "a_emp_urad_per_c", "b_emp_urad", "rmse_dom_test_loo_urad", "raw_rms_dom_test_urad"]
    ]
    print(show.to_string(index=False))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
