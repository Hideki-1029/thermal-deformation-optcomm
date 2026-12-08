"""Plot the internal-panel LOS against the face-pair formula.

Reads the transfer table written for cases 04, 05, and 09. Solid lines are
the FEM far-field angles. Dashed lines on the left are the no-panel PZ
coefficients applied unchanged. Dashed lines on the right are the same
formula refit on these three cases.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
TABLE = REPO / "results" / "femap_deformation" / "comparisons" / "internal_z_face_pair" / "transfer.csv"
OUT = TABLE.with_name("los_transfer_04_05_09.png")
ORBIT_S = 18156.0 / 3.0
CASES = (
    ("04", "MY", "#1f77b4"),
    ("05", "PX", "#d62728"),
    ("09", "MX", "#2ca02c"),
)


def plot(samples: pd.DataFrame, path: Path) -> None:
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), sharex=True)
    columns = (
        ("pred", "transferred coefficients"),
        ("refit", "refit on internal panel"),
    )
    for col, (prefix, title) in enumerate(columns):
        for row, (axis, ylabel) in enumerate((("x", r"$\theta_x$ [µrad]"), ("y", r"$\theta_y$ [µrad]"))):
            ax = axes[row, col]
            for case, sun, color in CASES:
                group = samples[samples["case"] == int(case)]
                orbit = group["time_s"].to_numpy(float) / ORBIT_S
                ax.plot(orbit, group[f"far_field_los_angle_{axis}_urad"], color=color, lw=1.6, label=f"{case} {sun} FEM")
                ax.plot(orbit, group[f"{prefix}_{axis}"], color=color, lw=1.2, ls="--", label=f"{case} {sun} formula")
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


def main() -> None:
    samples = pd.read_csv(TABLE)
    plot(samples, OUT)
    print(OUT)


if __name__ == "__main__":
    main()
