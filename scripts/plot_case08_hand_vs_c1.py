"""Hand model beside internal_zy_c1 for one case: ΔT_y and far-field θ_y.

ΔT_y is always T(PY center) − T(MY center). Case 08's sun face is PY.
Case 04's sun face is MY, so this ΔT_y is the opposite of T_sun − T_opposite.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "internal_zy_c1_face_pair"
HAND_ROOT = REPO / "results" / "femap_deformation" / "hand"
CASES = (
    (
        "08_LTAN06_800km_1213COLD_PY_ALL_HEAT_PY_0p5",
        "Case 08  PY",
        "case08_hand_vs_c1.png",
        OUT / "py_08.csv",
        None,
    ),
    (
        "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5",
        "Case 04  MY",
        "case04_hand_vs_c1.png",
        None,
        4,
    ),
)
ORBIT_S = 18156.0 / 3.0
HAND_COLOR = "#1f77b4"
C1_COLOR = "#ff7f0e"


def _unique_times(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.drop_duplicates("time_s", keep="first").sort_values("time_s")


def hand_frame(case: str) -> pd.DataFrame:
    """Align LOS to the face-center temperatures by sample order.

    The LOS csv stores time to 0.1 s, while the temperature csv keeps the
    SINDA sample time. Both series are the same 301 samples.
    """
    folder = HAND_ROOT / case
    los = _unique_times(pd.read_csv(folder / "los_angles.csv"))
    temp = pd.read_csv(folder / "default_surface_9points_temperatures.csv")
    centers = {}
    for probe in ("panel_py_center", "panel_my_center"):
        series = temp.loc[temp["probe_name"] == probe, ["time_s", "temperature_c"]]
        centers[probe] = _unique_times(series).reset_index(drop=True)
    py = centers["panel_py_center"]
    my = centers["panel_my_center"]
    los = los.reset_index(drop=True)
    if not (len(los) == len(py) == len(my)):
        raise RuntimeError(f"hand lengths los={len(los)} py={len(py)} my={len(my)}")
    if not py["time_s"].reset_index(drop=True).equals(my["time_s"]):
        raise RuntimeError("PY and MY center times differ")
    return pd.DataFrame(
        {
            "time_s": py["time_s"].to_numpy(float),
            "dT_y": py["temperature_c"].to_numpy(float) - my["temperature_c"].to_numpy(float),
            "far_field_los_angle_y_urad": los["far_field_los_angle_y_urad"].to_numpy(float),
        }
    )


def c1_frame(csv_path: Path | None, transfer_case: int | None) -> pd.DataFrame:
    if csv_path is not None:
        return pd.read_csv(csv_path)
    frame = pd.read_csv(OUT / "transfer.csv")
    frame = frame.loc[frame["case"] == transfer_case].sort_values("time_s")
    return frame.reset_index(drop=True)


def plot_case(hand: pd.DataFrame, c1: pd.DataFrame, title: str, filename: str) -> Path:
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 2, figsize=(11.6, 7.2), sharex=True, sharey="row")
    for ax, frame, color, label in (
        (axes[0, 0], hand, HAND_COLOR, "手作業モデル"),
        (axes[0, 1], c1, C1_COLOR, "internal_zy_c1"),
    ):
        orbit = frame["time_s"].to_numpy(float) / ORBIT_S
        ax.plot(orbit, frame["dT_y"], color=color, lw=1.6)
        ax.set_title(label)
        ax.grid(True, color="0.92")
        ax.set_xlim(0.0, 3.0)
    for ax, frame, color in (
        (axes[1, 0], hand, HAND_COLOR),
        (axes[1, 1], c1, C1_COLOR),
    ):
        orbit = frame["time_s"].to_numpy(float) / ORBIT_S
        ax.plot(orbit, frame["far_field_los_angle_y_urad"], color=color, lw=1.6)
        ax.grid(True, color="0.92")
        ax.set_xlabel("Orbit")
    axes[0, 0].set_ylabel(r"$\Delta T_y$ ($T_{PY}-T_{MY}$) [°C]")
    axes[1, 0].set_ylabel(r"$\theta_y$ [µrad]")
    fig.suptitle(title, fontsize=12)
    fig.tight_layout()
    path = OUT / filename
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for case, title, filename, csv_path, transfer_case in CASES:
        hand = hand_frame(case)
        c1 = c1_frame(csv_path, transfer_case)
        path = plot_case(hand, c1, title, filename)
        print(title)
        for label, frame in (("hand", hand), ("c1", c1)):
            print(
                f"  {label} n={len(frame)}"
                f"  dTy {frame['dT_y'].min():.2f}..{frame['dT_y'].max():.2f}"
                f" mean {frame['dT_y'].mean():.2f}"
                f"  theta_y {frame['far_field_los_angle_y_urad'].min():.1f}"
                f"..{frame['far_field_los_angle_y_urad'].max():.1f}"
                f" mean {frame['far_field_los_angle_y_urad'].mean():.1f}"
            )
        print(path)


if __name__ == "__main__":
    main()
