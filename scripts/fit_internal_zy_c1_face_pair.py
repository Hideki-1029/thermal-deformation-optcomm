"""Predict internal_zy_c1 far-field LOS from the six face-center temperatures.

The transferred coefficients are the no-panel PZ fit. The right-hand column
refits that same 2x3 matrix on cases 04, 05, and 09 of this model. A split
face is sampled at the center of the original, unsplit rectangle.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.spacecraft_model.femap.map_temperatures import (  # noqa: E402
    _bilinear_surface,
    _on_surface,
    parse_sinda_nodes,
)
from src.spacecraft_model.joints import panel_point, plan_thermal  # noqa: E402
from src.spacecraft_model.spec import load_spec  # noqa: E402

CASES = (
    ("04", "04_LTAN06_800km_1213COLD_MY_ALL_HEAT_MY_0p5", "MY", "PY", "#1f77b4"),
    ("05", "05_LTAN06_800km_1213COLD_PX_ALL_HEAT_PX_0p5", "PX", "MX", "#d62728"),
    ("09", "09_LTAN06_800km_1213COLD_MX_ALL_HEAT_MX_0p5", "MX", "PX", "#2ca02c"),
)
PAIRS = (("x", "PANEL_PX", "PANEL_MX"), ("y", "PANEL_PY", "PANEL_MY"), ("z", "PANEL_PZ", "PANEL_MZ"))
SPEC = REPO / "inputs" / "spacecraft_models" / "internal_zy_c1.yaml"
SINDA = Path(r"C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_internal_zy_c1\transient")
LOS = REPO / "results" / "femap_deformation" / "internal_zy_c1"
COEF = REPO / "results" / "femap_deformation" / "comparisons" / "formula_face_pair" / "coefficients.csv"
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "internal_zy_c1_face_pair"
ORBIT_S = 18156.0 / 3.0
TERMS = ("a_xx", "a_xy", "a_xz", "b_x", "a_yx", "a_yy", "a_yz", "b_y")


def face_centers(spec) -> dict[str, tuple[object, tuple[object, ...]]]:
    panels = {panel.name: panel for panel in spec.panels}
    surfaces = plan_thermal(spec).surfaces
    centers: dict[str, tuple[object, tuple[object, ...]]] = {}
    for name, panel in panels.items():
        if panel.internal:
            continue
        xyz = panel_point(panel, 0.5, 0.5)
        pieces = tuple(surface for surface in surfaces if surface.panel == name and _on_surface(panel, surface, xyz))
        if not pieces:
            raise RuntimeError(f"{name} center is not on a thermal piece")
        centers[name] = (panel, pieces)
    return centers


def sample_centers(path: Path, spec, centers: dict) -> pd.DataFrame:
    rows = []
    for time_s, nodes in parse_sinda_nodes(path):
        row = {"time_s": round(float(time_s), 2)}
        for name, (panel, pieces) in centers.items():
            xyz = panel_point(panel, 0.5, 0.5)
            samples = [_bilinear_surface(spec, panel, piece, nodes, xyz) for piece in pieces]
            row[name] = float(np.mean(samples))
        rows.append(row)
    frame = pd.DataFrame(rows).drop_duplicates("time_s", keep="last")
    for axis, plus, minus in PAIRS:
        frame[f"dT_{axis}"] = frame[plus] - frame[minus]
    return frame


def design(frame: pd.DataFrame) -> np.ndarray:
    return np.column_stack(
        [
            frame["dT_x"].to_numpy(float),
            frame["dT_y"].to_numpy(float),
            frame["dT_z"].to_numpy(float),
            np.ones(len(frame)),
        ]
    )


def pz_coefficients() -> np.ndarray:
    table = pd.read_csv(COEF)
    values = table[table["geometry"] == "PZ"].set_index("term")["value"]
    coef = np.zeros((4, 2))
    coef[0, 0] = values["a_xx"]
    coef[1, 0] = values["a_xy"]
    coef[2, 0] = values["a_xz"]
    coef[3, 0] = values["b_x"]
    coef[0, 1] = values["a_yx"]
    coef[1, 1] = values["a_yy"]
    coef[2, 1] = values["a_yz"]
    coef[3, 1] = values["b_y"]
    return coef


def rss(error: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.sum(np.square(error), axis=1))))


def plot(samples: pd.DataFrame, path: Path) -> None:
    plt.rcParams["font.family"] = "Meiryo"
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), sharex=True)
    columns = (
        ("pred", "transferred coefficients"),
        ("refit", "refit on internal_zy_c1"),
    )
    cases = (("04", "MY", "#1f77b4"), ("05", "PX", "#d62728"), ("09", "MX", "#2ca02c"))
    for col, (prefix, title) in enumerate(columns):
        for row, (axis, ylabel) in enumerate((("x", r"$\theta_x$ [µrad]"), ("y", r"$\theta_y$ [µrad]"))):
            ax = axes[row, col]
            for case, sun, color in cases:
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
    spec = load_spec(SPEC)
    centers = face_centers(spec)
    for name, (_panel, pieces) in centers.items():
        print(f"{name}: {', '.join(piece.name for piece in pieces)}")
    parts = []
    for number, name, sun, opposite, _color in CASES:
        los = pd.read_csv(LOS / name / "los_angles.csv")
        los["time_s"] = los["time_s"].round(2)
        temp = sample_centers(SINDA / f"{name}.out", spec, centers)
        merged = los.merge(temp, on="time_s", how="inner")
        if len(merged) != len(los):
            raise RuntimeError(f"{name}: matched {len(merged)} of {len(los)} LOS samples")
        merged["dT_sun"] = merged[f"PANEL_{sun}"] - merged[f"PANEL_{opposite}"]
        merged["case"] = int(number)
        parts.append(merged)
    frame = pd.concat(parts, ignore_index=True)
    truth = frame[["far_field_los_angle_x_urad", "far_field_los_angle_y_urad"]].to_numpy(float)
    transferred = design(frame) @ pz_coefficients()
    refit, *_ = np.linalg.lstsq(design(frame), truth, rcond=None)
    fitted = design(frame) @ refit
    frame["pred_x"] = transferred[:, 0]
    frame["pred_y"] = transferred[:, 1]
    frame["refit_x"] = fitted[:, 0]
    frame["refit_y"] = fitted[:, 1]
    OUT.mkdir(parents=True, exist_ok=True)
    columns = [
        "case",
        "time_s",
        "dT_x",
        "dT_y",
        "dT_z",
        "dT_sun",
        "far_field_los_angle_x_urad",
        "far_field_los_angle_y_urad",
        "pred_x",
        "pred_y",
        "refit_x",
        "refit_y",
    ]
    table = OUT / "transfer.csv"
    frame[columns].to_csv(table, index=False)
    figure = OUT / "los_transfer_04_05_09.png"
    plot(frame, figure)
    labels = [("all", frame.index)] + [(int(case), group.index) for case, group in frame.groupby("case")]
    for label, index in labels:
        idx = frame.index.get_indexer(index)
        raw = float(np.sqrt(np.mean(np.sum(np.square(truth[idx]), axis=1))))
        transfer_err = transferred[idx] - truth[idx]
        refit_err = fitted[idx] - truth[idx]
        print(
            f"{label}: raw {raw:.2f}  transfer {rss(transfer_err):.2f}"
            f"  refit {rss(refit_err):.2f}"
            f"  transfer mean {transfer_err.mean(axis=0)[0]:.2f}/{transfer_err.mean(axis=0)[1]:.2f}"
            f"  refit mean {refit_err.mean(axis=0)[0]:.2f}/{refit_err.mean(axis=0)[1]:.2f}"
        )
    for case, group in frame.groupby("case"):
        print(
            f"dT std {int(case)}:"
            f" x {group['dT_x'].std():.3f}"
            f" y {group['dT_y'].std():.3f}"
            f" z {group['dT_z'].std():.3f}"
        )
    flat = refit.reshape(8, order="F")
    print("refit", ", ".join(f"{name} {value:.3f}" for name, value in zip(TERMS, flat)))
    print(figure)


if __name__ == "__main__":
    main()
