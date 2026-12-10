"""Case 08: hand, internal_z, internal_zy, and internal_zy_c1.

ΔT_y = T(PY center) − T(MY center). LOS is the far-field θ_y.
internal_z has the Z bulkhead only. internal_zy adds the PZ-side Y rib.
internal_zy_c1 adds the five thermal solids.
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
Z_SINDA = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_internal_z\transient"
) / f"{CASE}.out"
Z_LOS = REPO / "results" / "femap_deformation" / "internal_z" / CASE / "los_angles.csv"
ZY_SINDA = Path(
    r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_internal_zy\transient"
) / f"{CASE}.out"
ZY_LOS = REPO / "results" / "femap_deformation" / "internal_zy" / CASE / "los_angles.csv"
C1 = fit.OUT / "py_08.csv"
OUT = fit.OUT / "case08_hand_z_zy_c1.png"
ORBIT_S = fit.ORBIT_S
COLUMNS = (
    ("手作業", "#1f77b4"),
    ("internal_z", "#2ca02c"),
    ("internal_zy", "#9467bd"),
    ("internal_zy_c1", "#ff7f0e"),
)


def generated_frame(spec_name: str, sinda: Path, los_path: Path) -> pd.DataFrame:
    spec = fit.load_spec(REPO / "inputs" / "spacecraft_models" / spec_name)
    los = pd.read_csv(los_path)
    los["time_s"] = los["time_s"].round(2)
    temp = fit.sample_centers(sinda, spec, fit.face_centers(spec))
    frame = los.merge(temp, on="time_s", how="inner")
    if len(frame) != len(los):
        raise RuntimeError(f"{spec_name} matched {len(frame)} of {len(los)}")
    return frame


def main() -> None:
    frames = (
        hand_frame(CASE),
        generated_frame("internal_z.yaml", Z_SINDA, Z_LOS),
        generated_frame("internal_zy.yaml", ZY_SINDA, ZY_LOS),
        pd.read_csv(C1),
    )
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 4, figsize=(19.2, 7.2), sharex=True, sharey="row")
    for column, (frame, (title, color)) in enumerate(zip(frames, COLUMNS)):
        orbit = frame["time_s"].to_numpy(float) / ORBIT_S
        axes[0, column].plot(orbit, frame["dT_y"], color=color, lw=1.6)
        axes[0, column].set_title(title)
        axes[1, column].plot(orbit, frame["far_field_los_angle_y_urad"], color=color, lw=1.6)
        axes[1, column].set_xlabel("Orbit")
        for row in axes[:, column]:
            row.grid(True, color="0.92")
            row.set_xlim(0.0, 3.0)
        theta = frame["far_field_los_angle_y_urad"]
        print(
            f"{title} dTy {frame['dT_y'].min():.2f}..{frame['dT_y'].max():.2f}"
            f"  theta {theta.min():.1f}..{theta.max():.1f}"
            f"  span {theta.max() - theta.min():.1f}"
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
