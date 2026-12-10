"""Case 08: hand, internal_zy, and internal_zy_c1 on one figure.

ΔT_y = T(PY center) − T(MY center). LOS is the far-field θ_y.
internal_zy has the internal panel and the PZ-side rib, and not the five
thermal solids. internal_zy_c1 adds those solids.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import fit_internal_zy_c1_face_pair as fit  # noqa: E402
from plot_case08_hand_vs_c1 import hand_frame  # noqa: E402

CASE = "08_LTAN06_800km_1213COLD_PY_ALL_HEAT_PY_0p5"
ZY_SINDA = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_internal_zy\transient"
) / f"{CASE}.out"
ZY_LOS = REPO / "results" / "femap_deformation" / "internal_zy" / CASE / "los_angles.csv"
C1 = fit.OUT / "py_08.csv"
OUT = fit.OUT / "case08_hand_zy_c1.png"
ORBIT_S = fit.ORBIT_S
COLUMNS = (
    ("手作業", "#1f77b4"),
    ("internal_zy", "#9467bd"),
    ("internal_zy_c1", "#ff7f0e"),
)


def zy_frame() -> pd.DataFrame:
    spec = fit.load_spec(REPO / "inputs" / "spacecraft_models" / "internal_zy.yaml")
    los = pd.read_csv(ZY_LOS)
    los["time_s"] = los["time_s"].round(2)
    temp = fit.sample_centers(ZY_SINDA, spec, fit.face_centers(spec))
    frame = los.merge(temp, on="time_s", how="inner")
    if len(frame) != len(los):
        raise RuntimeError(f"internal_zy matched {len(frame)} of {len(los)}")
    return frame


def main() -> None:
    frames = (
        hand_frame(CASE),
        zy_frame(),
        pd.read_csv(C1),
    )
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 3, figsize=(14.4, 7.2), sharex=True, sharey="row")
    for column, (frame, (title, color)) in enumerate(zip(frames, COLUMNS)):
        orbit = frame["time_s"].to_numpy(float) / ORBIT_S
        axes[0, column].plot(orbit, frame["dT_y"], color=color, lw=1.6)
        axes[0, column].set_title(title)
        axes[1, column].plot(orbit, frame["far_field_los_angle_y_urad"], color=color, lw=1.6)
        axes[1, column].set_xlabel("Orbit")
        for row in axes[:, column]:
            row.grid(True, color="0.92")
            row.set_xlim(0.0, 3.0)
        print(
            f"{title} dTy {frame['dT_y'].min():.2f}..{frame['dT_y'].max():.2f}"
            f"  theta {frame['far_field_los_angle_y_urad'].min():.1f}"
            f"..{frame['far_field_los_angle_y_urad'].max():.1f}"
        )
    axes[0, 0].set_ylabel(r"$\Delta T_y$ ($T_{PY}-T_{MY}$) [°C]")
    axes[1, 0].set_ylabel(r"$\theta_y$ [µrad]")
    fig.suptitle("Case 08  PY", fontsize=12)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=140)
    plt.close(fig)
    print(OUT)


if __name__ == "__main__":
    main()
