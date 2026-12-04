"""One 2x3 face-pair matrix and one bias for the 21 stt_px cases.

LCT is on MZ and STT is on PX. Cases are 04-06 and 08-25. The fit uses every
sample of the training cases. Leave-one-case-out refits that same matrix and
bias without the held-out case, then predicts the whole held-out case.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.spacecraft_model.femap.map_temperatures import parse_sinda_nodes  # noqa: E402

SINDA = Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_stt_px\transient")
LOS_ROOT = REPO / "results" / "femap_deformation" / "stt_px"
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "stt_px_face_pair"
CASE_MATRIX = REPO / "cases" / "case_matrix.xlsx"
NUMBERS = set(range(4, 7)) | set(range(8, 26))
PAIRS = (("x", "PANEL_PX", "PANEL_MX"), ("y", "PANEL_PY", "PANEL_MY"), ("z", "PANEL_PZ", "PANEL_MZ"))
CENTER_NODE = 13
SUN_AXIS = {"MX": "x", "PX": "x", "MY": "y", "PY": "y"}
SUN_COLOR = {"MY": "#1f77b4", "PY": "#ff7f0e", "PX": "#d62728", "MX": "#2ca02c"}


def selected_cases(frame: pd.DataFrame) -> pd.DataFrame:
    numbers = frame["case_id"].astype(str).str.slice(0, 2).astype(int)
    chosen = frame.loc[numbers.isin(NUMBERS)].copy()
    if len(chosen) != 21:
        raise RuntimeError(f"expected 21 cases, found {len(chosen)}")
    return chosen.sort_values("case_id")


def face_temperatures(path: Path) -> pd.DataFrame:
    rows = []
    for time_s, nodes in parse_sinda_nodes(path):
        row = {"time_s": round(float(time_s), 2)}
        for _axis, plus, minus in PAIRS:
            row[plus] = nodes[(plus, CENTER_NODE)]
            row[minus] = nodes[(minus, CENTER_NODE)]
        rows.append(row)
    frame = pd.DataFrame(rows).drop_duplicates("time_s", keep="last")
    for axis, plus, minus in PAIRS:
        frame[f"dT_{axis}"] = frame[plus] - frame[minus]
    return frame


def load_case(row: pd.Series) -> pd.DataFrame:
    case_id = str(row["case_id"])
    los = pd.read_csv(LOS_ROOT / case_id / "los_angles.csv")
    los["time_s"] = los["time_s"].round(2)
    merged = los.merge(face_temperatures(SINDA / f"{case_id}.out"), on="time_s", how="inner")
    if len(merged) != len(los):
        raise RuntimeError(f"{case_id}: matched {len(merged)} of {len(los)} LOS samples")
    sun = str(row["sun_direction_body"])
    merged["case"] = case_id[:2]
    merged["case_id"] = case_id
    merged["sun"] = sun
    merged["dominant"] = SUN_AXIS[sun]
    return merged


def design(frame: pd.DataFrame) -> np.ndarray:
    return np.column_stack(
        [
            frame["dT_x"].to_numpy(float),
            frame["dT_y"].to_numpy(float),
            frame["dT_z"].to_numpy(float),
            np.ones(len(frame)),
        ]
    )


def fit_matrix(frame: pd.DataFrame) -> np.ndarray:
    target = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    coef, *_ = np.linalg.lstsq(design(frame), target, rcond=None)
    return coef


def predict(coef: np.ndarray, frame: pd.DataFrame) -> np.ndarray:
    return design(frame) @ coef


def rmse(values: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(values))))


def component_rmse(error: np.ndarray, dominant: str) -> dict[str, float]:
    rss = np.linalg.norm(error, axis=1)
    dom = error[:, 0] if dominant == "x" else error[:, 1]
    return {
        "rmse_x_urad": rmse(error[:, 0]),
        "rmse_y_urad": rmse(error[:, 1]),
        "rmse_rss_urad": rmse(rss),
        "rmse_dom_urad": rmse(dom),
    }


def coefficient_frame(coef: np.ndarray, frame: pd.DataFrame) -> pd.DataFrame:
    terms = (
        ((0, 0), "a_xx"),
        ((1, 0), "a_xy"),
        ((2, 0), "a_xz"),
        ((0, 1), "a_yx"),
        ((1, 1), "a_yy"),
        ((2, 1), "a_yz"),
        ((3, 0), "b_x"),
        ((3, 1), "b_y"),
    )
    residual = predict(coef, frame) - frame[
        ["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]
    ].to_numpy(float)
    sigma2 = np.sum(np.square(residual), axis=0) / (len(frame) - coef.shape[0])
    gram = np.linalg.inv(design(frame).T @ design(frame))
    se = np.sqrt(np.outer(np.diag(gram), sigma2))
    rows = []
    for (row, col), name in terms:
        rows.append(
            {
                "term": name,
                "value": coef[row, col],
                "se": se[row, col],
                "unit": "urad" if name.startswith("b_") else "urad_per_k",
            }
        )
    return pd.DataFrame(rows)


def plot(case_table: pd.DataFrame, path: Path) -> None:
    plt.rcParams["font.family"] = "Meiryo"
    fig, ax = plt.subplots(figsize=(10.4, 4.4))
    x = np.arange(len(case_table))
    colors = [SUN_COLOR[sun] for sun in case_table["sun"]]
    ax.bar(x, case_table["loo_rmse_rss_urad"], color=colors, width=0.72)
    ax.set_xticks(x)
    ax.set_xticklabels(case_table["case"], fontsize=8)
    ax.set_ylabel("Leave-one-case-out RSS RMSE [µrad]")
    ax.set_xlabel("Case")
    ax.grid(True, axis="y", color="0.92")
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=SUN_COLOR[sun], label=f"{sun} sun")
        for sun in ("MY", "PY", "PX", "MX")
    ]
    ax.legend(handles=handles, frameon=False, ncol=4, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def main() -> None:
    matrix = selected_cases(pd.read_excel(CASE_MATRIX, sheet_name="case_matrix"))
    frame = pd.concat([load_case(row) for _, row in matrix.iterrows()], ignore_index=True)
    coef = fit_matrix(frame)
    insample = predict(coef, frame)
    truth = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    loo = np.full_like(insample, np.nan)
    for case in frame["case"].unique():
        train = frame[frame["case"] != case]
        test = frame["case"] == case
        loo[test.to_numpy()] = predict(fit_matrix(train), frame.loc[test])

    rows = []
    for case, group in frame.groupby("case", sort=True):
        idx = group.index.to_numpy()
        positions = frame.index.get_indexer(idx)
        dominant = str(group["dominant"].iloc[0])
        ins = component_rmse(insample[positions] - truth[positions], dominant)
        held = component_rmse(loo[positions] - truth[positions], dominant)
        rows.append(
            {
                "case": case,
                "sun": group["sun"].iloc[0],
                "dominant": dominant,
                "n": len(group),
                "dT_x_mean": float(group["dT_x"].mean()),
                "dT_y_mean": float(group["dT_y"].mean()),
                "dT_z_mean": float(group["dT_z"].mean()),
                "dT_x_std": float(group["dT_x"].std()),
                "dT_y_std": float(group["dT_y"].std()),
                "dT_z_std": float(group["dT_z"].std()),
                "insample_rmse_rss_urad": ins["rmse_rss_urad"],
                "insample_rmse_dom_urad": ins["rmse_dom_urad"],
                "loo_rmse_rss_urad": held["rmse_rss_urad"],
                "loo_rmse_dom_urad": held["rmse_dom_urad"],
                "loo_rmse_x_urad": held["rmse_x_urad"],
                "loo_rmse_y_urad": held["rmse_y_urad"],
            }
        )
    case_table = pd.DataFrame(rows)
    coef_table = coefficient_frame(coef, frame)
    OUT.mkdir(parents=True, exist_ok=True)
    case_table.to_csv(OUT / "case_table.csv", index=False)
    coef_table.to_csv(OUT / "coefficients.csv", index=False)
    plot(case_table, OUT / "loo_rss_by_case.png")

    print(coef_table.to_string(index=False))
    print(
        "insample RSS median "
        f"{case_table['insample_rmse_rss_urad'].median():.2f} "
        "mean "
        f"{case_table['insample_rmse_rss_urad'].mean():.2f}"
    )
    print(
        "LOO RSS median "
        f"{case_table['loo_rmse_rss_urad'].median():.2f} "
        "mean "
        f"{case_table['loo_rmse_rss_urad'].mean():.2f}"
    )
    print(
        "LOO dominant median "
        f"{case_table['loo_rmse_dom_urad'].median():.2f} "
        "mean "
        f"{case_table['loo_rmse_dom_urad'].mean():.2f}"
    )
    print(case_table.to_string(index=False))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
