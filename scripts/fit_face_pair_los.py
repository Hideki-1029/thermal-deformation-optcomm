"""Fit thermal far-field LOS from three face-pair temperature differences.

No orbit, attitude, alignment, or drift term is added. Each geometry gets one
2x3 matrix and one bias, fit to Cases 04, 05, and 09. The current per-case
sun-face line is fit on the same samples as a reference.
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
from src.spacecraft_model.spec import load_spec  # noqa: E402

CASES = (
    ("04", "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5", "MY", "PY", "y", "#1f77b4"),
    ("05", "05_LTAN06_800km_1213COLD_PX_ALL_HEAT_PX_0p5", "PX", "MX", "x", "#d62728"),
    ("09", "09_LTAN06_800km_1213COLD_MX_ALL_HEAT_MX_0p5", "MX", "PX", "x", "#2ca02c"),
)
PAIRS = (("x", "PANEL_PX", "PANEL_MX"), ("y", "PANEL_PY", "PANEL_MY"), ("z", "PANEL_PZ", "PANEL_MZ"))
GEOMETRIES = (
    (
        "pz",
        "PZ",
        REPO / "inputs" / "spacecraft_models" / "generated_bus.yaml",
        Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_generated\transient"),
        REPO / "results" / "femap_deformation" / "generated",
    ),
    (
        "px",
        "PX",
        REPO / "inputs" / "spacecraft_models" / "stt_px.yaml",
        Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_stt_px\transient"),
        REPO / "results" / "femap_deformation" / "stt_px",
    ),
)
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "formula_face_pair"
ORBIT_S = 18156.0 / 3.0


def center_node_id(divisions: int) -> int:
    mid = (divisions - 1) // 2
    return mid * divisions + mid + 1


def face_temperatures(path: Path, node_id: int) -> pd.DataFrame:
    rows = []
    for time_s, nodes in parse_sinda_nodes(path):
        row = {"time_s": round(float(time_s), 2)}
        for _axis, plus, minus in PAIRS:
            row[plus] = nodes[(plus, node_id)]
            row[minus] = nodes[(minus, node_id)]
        rows.append(row)
    frame = pd.DataFrame(rows).drop_duplicates("time_s", keep="last")
    for axis, plus, minus in PAIRS:
        frame[f"dT_{axis}"] = frame[plus] - frame[minus]
    return frame


def load_case(geometry_los: Path, case_id: str, sinda_dir: Path, node_id: int) -> pd.DataFrame:
    _short, name, sun, opposite, dominant, color = next(row for row in CASES if row[0] == case_id)
    los = pd.read_csv(geometry_los / name / "los_angles.csv")
    los["time_s"] = los["time_s"].round(2)
    temp = face_temperatures(sinda_dir / f"{name}.out", node_id)
    merged = los.merge(temp, on="time_s", how="inner")
    if len(merged) != len(los):
        raise RuntimeError(f"{name}: matched {len(merged)} of {len(los)} LOS samples")
    sun_col = f"PANEL_{sun}"
    opp_col = f"PANEL_{opposite}"
    merged["dT_sun"] = merged[sun_col] - merged[opp_col]
    merged["case"] = case_id
    merged["sun"] = sun
    merged["dominant"] = dominant
    merged["color"] = color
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


def predict_matrix(coef: np.ndarray, frame: pd.DataFrame) -> np.ndarray:
    return design(frame) @ coef


def rmse(error: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(error))))


def fit_sunface(frame: pd.DataFrame) -> np.ndarray:
    """Per-case line on the sun-face pair, and a constant on the other axis."""
    prediction = np.zeros((len(frame), 2))
    for case, group in frame.groupby("case", sort=False):
        index = group.index.to_numpy()
        local = frame.loc[index]
        dominant = str(local["dominant"].iloc[0])
        dom_col = 0 if dominant == "x" else 1
        other = 1 - dom_col
        slope = np.column_stack([local["dT_sun"].to_numpy(float), np.ones(len(local))])
        target = local[f"far_field_los_angle_{dominant}_urad"].to_numpy(float)
        coef, *_ = np.linalg.lstsq(slope, target, rcond=None)
        prediction[frame.index.get_indexer(index), dom_col] = slope @ coef
        prediction[frame.index.get_indexer(index), other] = float(
            local[f"far_field_los_angle_{'y' if other else 'x'}_urad"].mean()
        )
    return prediction


def metric_rows(model: str, geometry: str, frame: pd.DataFrame, prediction: np.ndarray) -> list[dict]:
    rows = []
    truth = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    groups = [("all", frame.index)] + [
        (case, group.index) for case, group in frame.groupby("case", sort=False)
    ]
    for label, index in groups:
        idx = frame.index.get_indexer(index)
        err = prediction[idx] - truth[idx]
        rows.append(
            {
                "model": model,
                "geometry": geometry,
                "case": label,
                "rmse_x_urad": rmse(err[:, 0]),
                "rmse_y_urad": rmse(err[:, 1]),
                "rmse_rss_urad": rmse(np.linalg.norm(err, axis=1)),
            }
        )
    return rows


def coefficient_frame(geometry: str, coef: np.ndarray, frame: pd.DataFrame) -> pd.DataFrame:
    # Rows of coef are ΔTx, ΔTy, ΔTz, bias. Columns are θx, θy.
    # a_xy is the effect of ΔTy on θx.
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
    residual = predict_matrix(coef, frame) - frame[
        ["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]
    ].to_numpy(float)
    sigma2 = np.sum(np.square(residual), axis=0) / (len(frame) - coef.shape[0])
    gram = np.linalg.inv(design(frame).T @ design(frame))
    se = np.sqrt(np.outer(np.diag(gram), sigma2))
    rows = []
    for (row, col), name in terms:
        rows.append(
            {
                "geometry": geometry,
                "term": name,
                "value": coef[row, col],
                "se": se[row, col],
                "unit": "urad" if name.startswith("b_") else "urad_per_k",
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = []
    metrics = []
    coefficients = []
    for key, label, spec_path, sinda_dir, los_dir in GEOMETRIES:
        spec = load_spec(spec_path)
        node_id = center_node_id(spec.divisions)
        parts = [load_case(los_dir, case[0], sinda_dir, node_id) for case in CASES]
        frame = pd.concat(parts, ignore_index=True)
        frame["geometry"] = key
        frame["geometry_label"] = label
        coef = fit_matrix(frame)
        insample = predict_matrix(coef, frame)
        frame["pred_x"] = insample[:, 0]
        frame["pred_y"] = insample[:, 1]
        frame["loo_x"] = np.nan
        frame["loo_y"] = np.nan
        for held in frame["case"].unique():
            train = frame[frame["case"] != held]
            test_index = frame.index[frame["case"] == held]
            held_pred = predict_matrix(fit_matrix(train), frame.loc[test_index])
            frame.loc[test_index, "loo_x"] = held_pred[:, 0]
            frame.loc[test_index, "loo_y"] = held_pred[:, 1]
        loo = frame[["loo_x", "loo_y"]].to_numpy(float)
        sun = fit_sunface(frame)
        metrics.extend(metric_rows("matrix_insample", label, frame, insample))
        metrics.extend(metric_rows("matrix_loo", label, frame, loo))
        metrics.extend(metric_rows("sunface_case", label, frame, sun))
        coefficients.append(coefficient_frame(label, coef, frame))
        frames.append(frame)
        print(label, "center node", node_id, "n", len(frame))
        for case, group in frame.groupby("case"):
            print(
                f"  case {case} dT std x/y/z",
                f"{group['dT_x'].std():.2f}",
                f"{group['dT_y'].std():.2f}",
                f"{group['dT_z'].std():.2f}",
                "mean",
                f"{group['dT_x'].mean():.2f}",
                f"{group['dT_y'].mean():.2f}",
                f"{group['dT_z'].mean():.2f}",
            )

    samples = pd.concat(frames, ignore_index=True)
    metrics_df = pd.DataFrame(metrics)
    coef_df = pd.concat(coefficients, ignore_index=True)
    samples.to_csv(OUT / "samples.csv", index=False)
    metrics_df.to_csv(OUT / "metrics.csv", index=False)
    coef_df.to_csv(OUT / "coefficients.csv", index=False)
    plot(samples, OUT / "los_fit_04_05_09.png")
    print(metrics_df.to_string(index=False))
    print(coef_df.to_string(index=False))


def plot(samples: pd.DataFrame, path: Path) -> None:
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), sharex=True)
    axes = np.asarray(axes)
    for col, (key, title) in enumerate((("pz", "STT on PZ"), ("px", "STT on PX"))):
        part = samples[samples["geometry"] == key]
        for row, (axis, ylabel) in enumerate((("x", r"$\theta_x$ [µrad]"), ("y", r"$\theta_y$ [µrad]"))):
            ax = axes[row, col]
            for case, group in part.groupby("case", sort=True):
                orbit = group["time_s"].to_numpy(float) / ORBIT_S
                color = group["color"].iloc[0]
                sun = group["sun"].iloc[0]
                ax.plot(orbit, group[f"far_field_los_angle_{axis}_urad"], color=color, lw=1.6, label=f"{case} {sun} FEM")
                ax.plot(orbit, group[f"pred_{axis}"], color=color, lw=1.2, ls="--", label=f"{case} {sun} fit")
            ax.axhline(0.0, color="0.75", lw=0.6)
            ax.set_xlim(0.0, 3.0)
            ax.grid(True, color="0.92")
            ax.set_ylabel(ylabel)
            if row == 0:
                ax.set_title(title)
            if row == 1:
                ax.set_xlabel("Orbit")
            if col == 1 and row == 0:
                ax.legend(fontsize=7, loc="upper right", frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
