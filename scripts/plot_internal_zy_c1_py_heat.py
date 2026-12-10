"""PY-normal cases on internal_zy_c1: best shared slope and its residual.

One slope for cases 08, 16, 18, and 19. Each case keeps its own intercept.
The dashed line is that fit. The lower panel is FEM minus the line.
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

CASES = (
    ("08", "08_LTAN06_800km_1213COLD_PY_ALL_HEAT_PY_0p5", "08 両方ON", "#ff7f0e"),
    ("16", "16_LTAN06_800km_1213COLD_PY_STTLCT_HEAT_PY_0p5", "16 両方OFF", "#1f77b4"),
    ("18", "18_LTAN06_800km_1213COLD_PY_STTLCT_PROP_HEAT_PY_0p5", "18 PROP", "#d62728"),
    ("19", "19_LTAN06_800km_1213COLD_PY_STTLCT_PCDU_HEAT_PY_0p5", "19 PCDU", "#2ca02c"),
)
ORBIT_S = fit.ORBIT_S
OUT = fit.OUT / "py_heat_best_a.png"


def load_case(case_id: str) -> pd.DataFrame:
    if case_id.startswith("08_"):
        return pd.read_csv(fit.OUT / "py_08.csv")
    los = pd.read_csv(fit.LOS / case_id / "los_angles.csv")
    los["time_s"] = los["time_s"].round(2)
    spec = load_case.spec
    centers = load_case.centers
    temp = fit.sample_centers(fit.SINDA / f"{case_id}.out", spec, centers)
    frame = los.merge(temp, on="time_s", how="inner")
    if len(frame) != len(los):
        raise RuntimeError(f"{case_id} matched {len(frame)} of {len(los)}")
    return frame


def fit_shared(frames: list[pd.DataFrame]) -> tuple[float, np.ndarray, list[np.ndarray]]:
    blocks = []
    truth_parts = []
    for index, frame in enumerate(frames):
        block = np.zeros((len(frame), 1 + len(frames)))
        block[:, 0] = frame["dT_y"].to_numpy(float)
        block[:, 1 + index] = 1.0
        blocks.append(block)
        truth_parts.append(frame["far_field_los_angle_y_urad"].to_numpy(float))
    design = np.vstack(blocks)
    truth = np.concatenate(truth_parts)
    coef, *_ = np.linalg.lstsq(design, truth, rcond=None)
    residuals = []
    start = 0
    for frame in frames:
        stop = start + len(frame)
        residuals.append(truth[start:stop] - design[start:stop] @ coef)
        start = stop
    return float(coef[0]), coef[1:], residuals


def main() -> None:
    spec = fit.load_spec(fit.SPEC)
    load_case.spec = spec
    load_case.centers = fit.face_centers(spec)
    frames = [load_case(case_id) for _label, case_id, _legend, _color in CASES]
    slope, intercepts, residuals = fit_shared(frames)

    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 1, figsize=(11.6, 7.4), sharex=True)
    for (label, _case_id, legend, color), frame, intercept, resid in zip(
        CASES, frames, intercepts, residuals
    ):
        orbit = frame["time_s"].to_numpy(float) / ORBIT_S
        theta = frame["far_field_los_angle_y_urad"].to_numpy(float)
        pred = slope * frame["dT_y"].to_numpy(float) + intercept
        axes[0].plot(orbit, theta, color=color, lw=1.5, label=legend)
        axes[0].plot(orbit, pred, color=color, lw=1.1, ls="--")
        axes[1].plot(orbit, resid, color=color, lw=1.3, label=legend)
        rms = float(np.sqrt(np.mean(np.square(resid))))
        print(f"{label} b {intercept:.1f}  resid_rms {rms:.2f}")
    axes[0].set_ylabel(r"$\theta_y$ [µrad]")
    axes[0].set_title(f"PY直射  共有の傾き a = {slope:.2f} µrad/K  破線はケースごとの切片")
    axes[0].legend(fontsize=8, ncol=4, frameon=False, loc="upper right")
    axes[1].axhline(0.0, color="0.75", lw=0.6)
    axes[1].set_ylabel(r"FEM − 直線 [µrad]")
    axes[1].set_xlabel("Orbit")
    for ax in axes:
        ax.set_xlim(0.0, 3.0)
        ax.grid(True, color="0.92")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=140)
    plt.close(fig)
    print(f"shared a {slope:.3f}")
    print(OUT)


if __name__ == "__main__":
    main()
