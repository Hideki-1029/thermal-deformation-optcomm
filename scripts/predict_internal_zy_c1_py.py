"""Hold out the PY-normal case against the frozen internal_zy_c1 face-pair fit.

Coefficients are the 04/05/09 refit. Case 08 is not used to determine them.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import fit_internal_zy_c1_face_pair as fit  # noqa: E402

CASE = "08_LTAN06_800km_1213COLD_PY_ALL_HEAT_PY_0p5"
TRAIN = fit.OUT / "transfer.csv"
OUT = fit.OUT
COLOR = "#ff7f0e"


def frozen_coefficients() -> np.ndarray:
    frame = pd.read_csv(TRAIN)
    truth = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    coef, *_ = np.linalg.lstsq(fit.design(frame), truth, rcond=None)
    return coef


def within_orbit_slope(dT: np.ndarray, theta: np.ndarray) -> float:
    slope, _intercept = np.polyfit(dT, theta, 1)
    return float(slope)


def report_reference(label: str, frame: pd.DataFrame) -> None:
    dT = frame["dT_y"].to_numpy(float)
    theta = frame["far_field_los_angle_y_urad"].to_numpy(float)
    print(
        f"{label} dTy {dT.min():.2f}..{dT.max():.2f} mean {dT.mean():.2f}"
        f"  theta_y mean {theta.mean():.1f}"
        f"  d(theta_y)/d(dTy) {within_orbit_slope(dT, theta):.2f}"
    )


def main() -> None:
    spec = fit.load_spec(fit.SPEC)
    centers = fit.face_centers(spec)
    los = pd.read_csv(fit.LOS / CASE / "los_angles.csv")
    los["time_s"] = los["time_s"].round(2)
    temp = fit.sample_centers(fit.SINDA / f"{CASE}.out", spec, centers)
    frame = los.merge(temp, on="time_s", how="inner")
    if len(frame) != len(los):
        raise RuntimeError(f"matched {len(frame)} of {len(los)} LOS samples")
    coef = frozen_coefficients()
    pred = fit.design(frame) @ coef
    truth = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    error = pred - truth
    frame["pred_x"] = pred[:, 0]
    frame["pred_y"] = pred[:, 1]
    OUT.mkdir(parents=True, exist_ok=True)
    columns = [
        "time_s",
        "dT_x",
        "dT_y",
        "dT_z",
        "far_field_los_angle_x_urad",
        "far_field_los_angle_y_urad",
        "pred_x",
        "pred_y",
    ]
    table = OUT / "py_08.csv"
    frame[columns].to_csv(table, index=False)
    figure = OUT / "los_py_08.png"
    plot(frame, figure)
    rss = float(np.sqrt(np.mean(np.sum(np.square(error), axis=1))))
    centered = error - error.mean(axis=0)
    shape = float(np.sqrt(np.mean(np.sum(np.square(centered), axis=1))))
    raw = float(np.sqrt(np.mean(np.sum(np.square(truth), axis=1))))
    print(f"n={len(frame)} raw {raw:.2f}  frozen {rss:.2f}  shape {shape:.2f}")
    print(f"mean pred-FEM {error.mean(axis=0)[0]:.2f}/{error.mean(axis=0)[1]:.2f}")
    print(
        "FEM theta_x "
        f"{frame['far_field_los_angle_x_urad'].min():.1f}..{frame['far_field_los_angle_x_urad'].max():.1f}"
        "  theta_y "
        f"{frame['far_field_los_angle_y_urad'].min():.1f}..{frame['far_field_los_angle_y_urad'].max():.1f}"
    )
    print(
        "dT mean "
        f"{frame['dT_x'].mean():.2f}/{frame['dT_y'].mean():.2f}/{frame['dT_z'].mean():.2f}"
        "  std "
        f"{frame['dT_x'].std():.3f}/{frame['dT_y'].std():.3f}/{frame['dT_z'].std():.3f}"
        "  dTy "
        f"{frame['dT_y'].min():.2f}..{frame['dT_y'].max():.2f}"
    )
    print(
        "within-orbit d(theta_y)/d(dTy) "
        f"{within_orbit_slope(frame['dT_y'].to_numpy(float), frame['far_field_los_angle_y_urad'].to_numpy(float)):.2f}"
        "  d(theta_x)/d(dTx) "
        f"{within_orbit_slope(frame['dT_x'].to_numpy(float), frame['far_field_los_angle_x_urad'].to_numpy(float)):.2f}"
    )
    train = pd.read_csv(TRAIN)
    report_reference("04", train[train["case"] == 4])
    report_reference("05", train[train["case"] == 5])
    report_reference("09", train[train["case"] == 9])
    report_reference("26", pd.read_csv(OUT / "oblique_26.csv"))
    flat = coef.reshape(8, order="F")
    print("frozen", ", ".join(f"{name} {value:.3f}" for name, value in zip(fit.TERMS, flat)))
    print(figure)


def plot(samples: pd.DataFrame, path: Path) -> None:
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 1, figsize=(11.2, 7.2), sharex=True)
    orbit = samples["time_s"].to_numpy(float) / fit.ORBIT_S
    for axis, ylabel, ax in zip(("x", "y"), (r"$\theta_x$ [µrad]", r"$\theta_y$ [µrad]"), axes):
        ax.plot(orbit, samples[f"far_field_los_angle_{axis}_urad"], color=COLOR, lw=1.6, label="08 PY FEM")
        ax.plot(orbit, samples[f"pred_{axis}"], color=COLOR, lw=1.2, ls="--", label="08 PY formula")
        ax.axhline(0.0, color="0.75", lw=0.6)
        ax.set_xlim(0.0, 3.0)
        ax.grid(True, color="0.92")
        ax.set_ylabel(ylabel)
    axes[0].set_title("frozen coefficients from 04, 05, 09")
    axes[0].legend(fontsize=8, loc="upper right", frameon=False)
    axes[1].set_xlabel("Orbit")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
