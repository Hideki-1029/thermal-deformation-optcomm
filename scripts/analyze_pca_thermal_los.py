"""PCA of generated-bus shell temperatures and case-wise LOS regression.

Procedure: docs/research_notes/261215_PCAによる温度分布と熱LOSの分析.md.
Cases 04, 05, and 09 only. Reads existing SINDA .out files and
results/femap_deformation/generated LOS csv files. Does not run Thermal
Desktop or Femap, and does not modify those outputs.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cross_decomposition import PLSRegression

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.run_case_batch import load_cases  # noqa: E402
from src.spacecraft_model.femap.map_temperatures import parse_sinda_nodes  # noqa: E402
from src.spacecraft_model.joints import plan_thermal  # noqa: E402
from src.spacecraft_model.spec import BusSpec, PanelSpec, load_spec  # noqa: E402

SPEC_PATH = REPO / "inputs" / "spacecraft_models" / "generated_bus.yaml"
LOS_DIR = REPO / "results" / "femap_deformation" / "generated"
SAMPLES_CSV = REPO / "results" / "femap_deformation" / "comparisons" / "formula_face_pair" / "samples.csv"
OUT = REPO / "results" / "femap_deformation" / "comparisons" / "pca_thermal_los" / "generated_bus"
FIG = OUT / "figures"
CASE_MATRIX = REPO / "cases" / "case_matrix.xlsx"
ORBIT_S = 18156.0 / 3.0
CASE_NUMBERS = (4, 5, 9)
ABSENT_CASE_NUMBER = 8
K_CANDIDATES = (1, 2, 3, 5, 10, 20)
N_PLOT_COMPONENTS = 6
N_KEEP = 20
TEMP_STD_MIN = 1.0e-3
MOMENT_STD_MIN = 1.0e-6
SLOPE_REFERENCE = -28.18
BODY = {
    "x": np.array([1.0, 0.0, 0.0]),
    "y": np.array([0.0, 1.0, 0.0]),
    "z": np.array([0.0, 0.0, 1.0]),
}
FACE_PAIRS = (
    ("x", "PANEL_PX", "PANEL_MX"),
    ("y", "PANEL_PY", "PANEL_MY"),
    ("z", "PANEL_PZ", "PANEL_MZ"),
)
SIDE_PANELS = ("PANEL_MX", "PANEL_PX", "PANEL_MY", "PANEL_PY")
FACE_LAYOUT = (
    ("PANEL_PZ", "PANEL_MX", "PANEL_MY"),
    ("PANEL_MZ", "PANEL_PX", "PANEL_PY"),
)
SUN_COLOR = {"MY": "#1f77b4", "PX": "#d62728", "MX": "#2ca02c", "PY": "#ff7f0e"}
QUANTITY_LABELS = (
    ("mean_temp_c", "全節点平均"),
    ("dT_center_x", "中央 PX−MX"),
    ("dT_center_y", "中央 PY−MY"),
    ("dT_center_z", "中央 PZ−MZ"),
    ("dT_face_x", "面平均 PX−MX"),
    ("dT_face_y", "面平均 PY−MY"),
    ("dT_face_z", "面平均 PZ−MZ"),
    ("dT_MX_y", "MX の +Y−(−Y)"),
    ("dT_PX_y", "PX の +Y−(−Y)"),
    ("dT_PZ_x", "PZ の +X−(−X)"),
    ("dT_PZ_y", "PZ の +Y−(−Y)"),
    ("dT_MZ_x", "MZ の +X−(−X)"),
    ("dT_MZ_y", "MZ の +Y−(−Y)"),
    ("beam_first_moment_y", "梁の Y 一次モーメント"),
)


@dataclass(frozen=True)
class ThermalNode:
    submodel: str
    node_id: int
    u: float
    v: float
    xyz: np.ndarray
    area_m2: float

    @property
    def key(self) -> str:
        return f"{self.submodel}:{self.node_id}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.family"] = "Meiryo"
    plt.rcParams["axes.unicode_minus"] = False

    spec = load_spec(SPEC_PATH)
    if spec.divisions != 5 or spec.node_positions != "EDGE":
        raise RuntimeError(f"expected EDGE divisions 5, got {spec.node_positions} {spec.divisions}")
    cases = case_records(CASE_NUMBERS)
    absent = case_records((ABSENT_CASE_NUMBER,))[0]
    nodes = build_nodes(spec)
    assert_node_geometry(spec, nodes)
    frame, load_audit = load_temperature_los(spec, nodes, cases)
    check_samples(frame)
    quantities = build_quantities(frame, nodes)
    assert_quantity_identities(nodes, quantities)
    temp_cols = [node.key for node in nodes]
    x_all = frame[temp_cols].to_numpy(float)
    y_all = frame[["los_x", "los_y"]].to_numpy(float)

    global_pca = fit_pca(x_all)
    within_pca = fit_pca(within_case_centered(x_all, frame["case"].to_numpy()))
    correlations = correlation_table(frame, quantities, global_pca["scores"])
    loo = leave_one_case_out(frame, x_all, y_all, quantities)

    save_tables(nodes, frame, temp_cols, quantities, global_pca, within_pca, correlations, loo, load_audit)
    plot_all(nodes, spec, frame, global_pca, within_pca, correlations, loo)
    write_run_record(spec, cases, absent, nodes, frame, load_audit, global_pca, within_pca, correlations, loo)
    print(f"wrote {OUT}")


def case_records(numbers: tuple[int, ...]) -> list[dict]:
    matrix = pd.read_excel(CASE_MATRIX, sheet_name="case_matrix")
    records = []
    for number, case_id in load_cases(list(numbers)):
        matched = matrix.loc[matrix["case_id"].astype(str) == case_id]
        if len(matched) != 1:
            raise RuntimeError(f"{case_id} matched {len(matched)} matrix rows")
        row = matched.iloc[0]
        records.append(
            {
                "number": number,
                "case_id": case_id,
                "case": f"{number:02d}",
                "sun": str(row["sun_direction_body"]),
                "power_mode": str(row["power_mode"]),
                "case_group": str(row["case_group"]),
                "use_for_model": str(row["use_for_model"]),
                "optics": {name: str(row[name]) for name in row.index if str(name).startswith("Opt_")},
                "color": SUN_COLOR.get(str(row["sun_direction_body"]), "0.3"),
            }
        )
    return records


def build_nodes(spec: BusSpec) -> list[ThermalNode]:
    panels = {panel.name: panel for panel in spec.panels}
    surfaces = plan_thermal(spec).surfaces
    expected = {"PANEL_MX", "PANEL_PX", "PANEL_MY", "PANEL_PY", "PANEL_MZ", "PANEL_PZ"}
    found = [surface.name for surface in surfaces]
    if set(found) != expected or len(found) != 6:
        raise RuntimeError(f"expected six unsplit shell surfaces, got {found}")
    nodes: list[ThermalNode] = []
    divisions = spec.divisions
    last = divisions - 1
    for surface in surfaces:
        if not (surface.u0 == 0.0 and surface.v0 == 0.0 and surface.u1 == 1.0 and surface.v1 == 1.0):
            raise RuntimeError(f"{surface.name} is split; this script is for the ribless shell")
        panel = panels[surface.panel]
        step_u = panel.size_x_m / last
        step_v = panel.size_y_m / last
        wu = np.full(divisions, step_u)
        wv = np.full(divisions, step_v)
        wu[0] = wu[-1] = 0.5 * step_u
        wv[0] = wv[-1] = 0.5 * step_v
        origin = np.array(panel.origin.as_tuple(), dtype=float)
        x_dir = np.array(panel.x_dir.as_tuple(), dtype=float)
        y_dir = np.array(panel.y_dir.as_tuple(), dtype=float)
        for node_id in range(1, divisions**2 + 1):
            iu = (node_id - 1) % divisions
            iv = (node_id - 1) // divisions
            u = iu / last
            v = iv / last
            xyz = origin + u * panel.size_x_m * x_dir + v * panel.size_y_m * y_dir
            nodes.append(
                ThermalNode(surface.name, node_id, u, v, xyz, float(wu[iu] * wv[iv]))
            )
    if len(nodes) != 150:
        raise RuntimeError(f"expected 150 shell nodes, got {len(nodes)}")
    return nodes


def assert_node_geometry(spec: BusSpec, nodes: list[ThermalNode]) -> None:
    panels = {panel.name: panel for panel in spec.panels}
    for panel_name, panel in panels.items():
        if panel.internal:
            raise RuntimeError(f"{panel_name} is internal")
        center = next(node for node in nodes if node.submodel == panel_name and node.node_id == 13)
        expected = (
            np.array(panel.origin.as_tuple(), dtype=float)
            + 0.5 * panel.size_x_m * np.array(panel.x_dir.as_tuple(), dtype=float)
            + 0.5 * panel.size_y_m * np.array(panel.y_dir.as_tuple(), dtype=float)
        )
        if float(np.max(np.abs(center.xyz - expected))) > 1.0e-9:
            raise RuntimeError(f"{panel_name} node 13 is not the face center: {center.xyz} vs {expected}")
        horizontal, vertical = display_axes(panel)
        expected_axes = {
            "PANEL_PZ": ("X", "Y"),
            "PANEL_MZ": ("X", "Y"),
            "PANEL_MX": ("Y", "Z"),
            "PANEL_PX": ("Y", "Z"),
            "PANEL_MY": ("X", "Z"),
            "PANEL_PY": ("X", "Z"),
        }[panel_name]
        actual_axes = (axis_name(horizontal), axis_name(vertical))
        if actual_axes != expected_axes:
            raise RuntimeError(f"{panel_name} display axes are {actual_axes}, expected {expected_axes}")
        area = sum(node.area_m2 for node in nodes if node.submodel == panel_name)
        if abs(area - panel.size_x_m * panel.size_y_m) > 1.0e-9:
            raise RuntimeError(f"{panel_name} trapezoid weights sum to {area}")
    ones = np.ones(len(nodes))
    moment = beam_moment(ones, nodes)
    if abs(moment) > 1.0e-8:
        raise RuntimeError(f"uniform temperature beam moment is {moment}")


def beam_moment(temperatures: np.ndarray, nodes: list[ThermalNode]) -> float:
    y_my = next(node.xyz[1] for node in nodes if node.submodel == "PANEL_MY")
    y_py = next(node.xyz[1] for node in nodes if node.submodel == "PANEL_PY")
    y0 = 0.5 * (float(y_my) + float(y_py))
    total = 0.0
    for value, node in zip(temperatures, nodes, strict=True):
        if node.submodel in SIDE_PANELS:
            total += (float(node.xyz[1]) - y0) * node.area_m2 * float(value)
    return total


def load_temperature_los(spec: BusSpec, nodes: list[ThermalNode], cases: list[dict]) -> tuple[pd.DataFrame, dict]:
    panel_names = {node.submodel for node in nodes}
    sinda_dir = spec.thermal_dwg.parent / "transient"
    rows = []
    audit = {"ignored_submodels": {}, "times": {}}
    for case in cases:
        out_path = sinda_dir / f"{case['case_id']}.out"
        los_path = LOS_DIR / case["case_id"] / "los_angles.csv"
        if not out_path.is_file():
            raise RuntimeError(f"missing SINDA output: {out_path}")
        if not los_path.is_file():
            raise RuntimeError(f"missing LOS csv: {los_path}")
        samples = parse_sinda_nodes(out_path)
        ignored = sorted({sub for sub, _node in samples[0][1] if sub not in panel_names})
        extra_panels = sorted(sub for sub in ignored if sub.startswith("PANEL_"))
        if extra_panels:
            raise RuntimeError(f"{case['case_id']} has unexpected panel submodels: {extra_panels}")
        audit["ignored_submodels"][case["case"]] = ignored
        by_time: dict[float, np.ndarray] = {}
        for time_s, sample in samples:
            rounded = round(float(time_s), 2)
            values = np.empty(len(nodes))
            for index, node in enumerate(nodes):
                try:
                    values[index] = sample[(node.submodel, node.node_id)]
                except KeyError as exc:
                    raise RuntimeError(f"{case['case_id']} missing {node.key}") from exc
            by_time[rounded] = values
        los = pd.read_csv(los_path)
        for column in ("time_s", "far_field_los_angle_x_urad", "far_field_los_angle_y_urad"):
            if column not in los.columns:
                raise RuntimeError(f"{los_path} missing {column}")
        los["time_s"] = los["time_s"].round(2)
        if los["time_s"].duplicated().any():
            raise RuntimeError(f"{case['case_id']} LOS times are not unique after rounding")
        missing = []
        used = set()
        for record in los.itertuples(index=False):
            time_s = float(record.time_s)
            values = by_time.get(time_s)
            if values is None:
                missing.append(time_s)
                continue
            used.add(time_s)
            if not np.isfinite(values).all():
                raise RuntimeError(f"{case['case_id']} has a non-finite temperature at {time_s}")
            los_x = float(getattr(record, "far_field_los_angle_x_urad"))
            los_y = float(getattr(record, "far_field_los_angle_y_urad"))
            if not np.isfinite(los_x) or not np.isfinite(los_y):
                raise RuntimeError(f"{case['case_id']} has a non-finite LOS at {time_s}")
            row = {
                "case": case["case"],
                "case_id": case["case_id"],
                "sun": case["sun"],
                "time_s": time_s,
                "orbit": time_s / ORBIT_S,
                "los_x": los_x,
                "los_y": los_y,
            }
            for node, value in zip(nodes, values, strict=True):
                row[node.key] = float(value)
            rows.append(row)
        unused = sorted(set(by_time) - used)
        audit["times"][case["case"]] = {
            "sinda_samples": len(samples),
            "sinda_unique_rounded": len(by_time),
            "los_rows": len(los),
            "matched": len(los) - len(missing),
            "los_unmatched": missing,
            "sinda_unmatched": unused,
            "sinda_bytes": out_path.stat().st_size,
            "sinda_mtime": datetime.fromtimestamp(out_path.stat().st_mtime).isoformat(timespec="seconds"),
            "los_mtime": datetime.fromtimestamp(los_path.stat().st_mtime).isoformat(timespec="seconds"),
        }
        if missing or unused or len(los) != 301:
            raise RuntimeError(
                f"{case['case_id']} time join failed: LOS unmatched {missing}, SINDA unmatched {unused}, rows {len(los)}"
            )
    frame = pd.DataFrame(rows)
    if not frame["case"].is_monotonic_increasing and list(frame["case"].unique()) != [case["case"] for case in cases]:
        raise RuntimeError("joined rows are not in case order")
    return frame, audit


def check_samples(frame: pd.DataFrame) -> None:
    usecols = ["case", "geometry", "time_s", "far_field_los_angle_y_urad"]
    header = pd.read_csv(SAMPLES_CSV, nrows=0).columns
    panel_cols = [f"PANEL_{name}" for name in ("PX", "MX", "PY", "MY", "PZ", "MZ")]
    missing = [column for column in panel_cols if column not in header]
    if missing:
        raise RuntimeError(f"samples.csv missing {missing}")
    reference = pd.read_csv(SAMPLES_CSV, usecols=usecols + panel_cols)
    reference = reference.loc[reference["geometry"] == "pz"].copy()
    reference["case"] = reference["case"].map(case_label)
    reference["time_s"] = reference["time_s"].round(2)
    ours = frame[["case", "time_s", "los_y"] + [f"PANEL_{name}:13" for name in ("PX", "MX", "PY", "MY", "PZ", "MZ")]].copy()
    merged = ours.merge(reference, on=["case", "time_s"], how="inner", suffixes=("", "_ref"))
    if len(merged) != len(ours):
        raise RuntimeError(f"samples.csv matched {len(merged)} of {len(ours)} rows")
    for name in ("PX", "MX", "PY", "MY", "PZ", "MZ"):
        delta = (merged[f"PANEL_{name}:13"] - merged[f"PANEL_{name}"]).abs().max()
        if float(delta) > 1.0e-6:
            raise RuntimeError(f"PANEL_{name} node 13 differs from samples.csv by {delta}")
    case04 = merged.loc[merged["case"] == "04"]
    slope = slope_with_intercept(
        (case04["PANEL_PY"] - case04["PANEL_MY"]).to_numpy(float),
        case04["far_field_los_angle_y_urad"].to_numpy(float),
    )
    if abs(slope - SLOPE_REFERENCE) > 0.02:
        raise RuntimeError(f"case 04 slope is {slope}, expected about {SLOPE_REFERENCE}")
    los_delta = (case04["los_y"] - case04["far_field_los_angle_y_urad"]).abs().max()
    if float(los_delta) > 1.0e-6:
        raise RuntimeError(f"case 04 LOS differs from samples.csv by {los_delta}")
    print(f"check case 04 slope {slope:.6f} urad/K")


def case_label(value: object) -> str:
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text.zfill(2)


def slope_with_intercept(x_values: np.ndarray, y_values: np.ndarray) -> float:
    design = np.column_stack([x_values, np.ones(len(x_values))])
    coef, *_ = np.linalg.lstsq(design, y_values, rcond=None)
    return float(coef[0])


def build_quantities(frame: pd.DataFrame, nodes: list[ThermalNode]) -> pd.DataFrame:
    temp_cols = [node.key for node in nodes]
    temperatures = frame[temp_cols].to_numpy(float)
    index = {node.key: position for position, node in enumerate(nodes)}
    weights = {pair[0]: np.zeros(len(nodes)) for pair in FACE_PAIRS}
    center_index = {}
    for axis, plus, minus in FACE_PAIRS:
        for sign, panel in ((1.0, plus), (-1.0, minus)):
            members = [node for node in nodes if node.submodel == panel]
            area = sum(node.area_m2 for node in members)
            for node in members:
                weights[axis][index[node.key]] += sign * node.area_m2 / area
        center_index[axis] = (index[f"{plus}:13"], index[f"{minus}:13"])
    y_my = next(node.xyz[1] for node in nodes if node.submodel == "PANEL_MY")
    y_py = next(node.xyz[1] for node in nodes if node.submodel == "PANEL_PY")
    y0 = 0.5 * (float(y_my) + float(y_py))
    moment_weight = np.zeros(len(nodes))
    for position, node in enumerate(nodes):
        if node.submodel in SIDE_PANELS:
            moment_weight[position] = (float(node.xyz[1]) - y0) * node.area_m2
    ends = centerline_columns(nodes)
    data = {
        "case": frame["case"].to_numpy(),
        "time_s": frame["time_s"].to_numpy(float),
        "mean_temp_c": temperatures.mean(axis=1),
        "beam_first_moment_y": temperatures @ moment_weight,
    }
    for axis, plus_at, minus_at in (
        ("x", center_index["x"][0], center_index["x"][1]),
        ("y", center_index["y"][0], center_index["y"][1]),
        ("z", center_index["z"][0], center_index["z"][1]),
    ):
        data[f"dT_center_{axis}"] = temperatures[:, plus_at] - temperatures[:, minus_at]
        data[f"dT_face_{axis}"] = temperatures @ weights[axis]
    for name, (pos_at, neg_at) in ends.items():
        data[name] = temperatures[:, pos_at] - temperatures[:, neg_at]
    return pd.DataFrame(data)


def centerline_columns(nodes: list[ThermalNode]) -> dict[str, tuple[int, int]]:
    """Body-positive end minus body-negative end on the centerline of a face."""
    index = {(node.submodel, node.node_id): position for position, node in enumerate(nodes)}
    by_panel: dict[str, dict[int, ThermalNode]] = {}
    for node in nodes:
        by_panel.setdefault(node.submodel, {})[node.node_id] = node
    requests = (
        ("dT_MX_y", "PANEL_MX", 1),
        ("dT_PX_y", "PANEL_PX", 1),
        ("dT_PZ_x", "PANEL_PZ", 0),
        ("dT_PZ_y", "PANEL_PZ", 1),
        ("dT_MZ_x", "PANEL_MZ", 0),
        ("dT_MZ_y", "PANEL_MZ", 1),
    )
    ends: dict[str, tuple[int, int]] = {}
    for name, panel, axis in requests:
        x_dir = direction_between(by_panel[panel][1], by_panel[panel][2])
        y_dir = direction_between(by_panel[panel][1], by_panel[panel][6])
        along_u = abs(x_dir[axis]) >= abs(y_dir[axis])
        if max(abs(x_dir[axis]), abs(y_dir[axis])) < 0.5:
            raise RuntimeError(f"{panel} does not span body axis {axis}")
        if along_u:
            node_ids = (2 * 5 + 1, 2 * 5 + 5)  # iu = 0 and 4 at iv = 2
        else:
            node_ids = (3, 23)  # iv = 0 and 4 at iu = 2
        pair = sorted((by_panel[panel][node_id] for node_id in node_ids), key=lambda node: float(node.xyz[axis]))
        if not float(pair[1].xyz[axis]) > float(pair[0].xyz[axis]):
            raise RuntimeError(f"{name} endpoints are not separated")
        ends[name] = (index[(panel, pair[1].node_id)], index[(panel, pair[0].node_id)])
    return ends


def direction_between(start: ThermalNode, stop: ThermalNode) -> np.ndarray:
    delta = stop.xyz - start.xyz
    norm = float(np.linalg.norm(delta))
    if norm == 0.0:
        raise RuntimeError(f"zero edge at {start.key}")
    return delta / norm


def assert_quantity_identities(nodes: list[ThermalNode], quantities: pd.DataFrame) -> None:
    if not np.isfinite(quantities.drop(columns=["case"]).to_numpy(float)).all():
        raise RuntimeError("quantity table has a non-finite value")


def within_case_centered(x_all: np.ndarray, cases: np.ndarray) -> np.ndarray:
    centered = np.empty_like(x_all)
    for case in pd.unique(cases):
        mask = cases == case
        centered[mask] = x_all[mask] - x_all[mask].mean(axis=0)
    return centered


def fit_pca(x_all: np.ndarray) -> dict:
    mean = x_all.mean(axis=0)
    centered = x_all - mean
    u_factors, singular, vt = np.linalg.svd(centered, full_matrices=False)
    loadings = vt.T.copy()
    scores_u = u_factors.copy()
    for component in range(loadings.shape[1]):
        pivot = int(np.argmax(np.abs(loadings[:, component])))
        if loadings[pivot, component] < 0.0:
            loadings[:, component] *= -1.0
            scores_u[:, component] *= -1.0
    scores = scores_u * singular
    reconstructed = centered @ loadings
    if float(np.max(np.abs(reconstructed - scores))) > 1.0e-6:
        raise RuntimeError("PCA scores do not match the centered temperatures")
    variance = singular**2
    explained = variance / variance.sum()
    return {
        "mean": mean,
        "singular": singular,
        "explained": explained,
        "cumulative": np.cumsum(explained),
        "loadings": loadings,
        "scores": scores,
        "rank": numerical_rank(singular, x_all.shape[0], x_all.shape[1]),
    }


def numerical_rank(singular: np.ndarray, n_rows: int, n_cols: int) -> int:
    if singular.size == 0 or singular[0] == 0.0:
        return 0
    tolerance = max(n_rows, n_cols) * np.finfo(float).eps * float(singular[0])
    return int(np.sum(singular > tolerance))


def correlation_table(frame: pd.DataFrame, quantities: pd.DataFrame, scores: np.ndarray) -> pd.DataFrame:
    rows = []
    scopes = [("all", np.ones(len(frame), dtype=bool))]
    for case in pd.unique(frame["case"]):
        scopes.append((str(case), (frame["case"] == case).to_numpy()))
    for scope, mask in scopes:
        for component in range(N_PLOT_COMPONENTS):
            score = scores[mask, component]
            for key, _label in QUANTITY_LABELS:
                values = quantities.loc[mask, key].to_numpy(float)
                threshold = MOMENT_STD_MIN if key == "beam_first_moment_y" else TEMP_STD_MIN
                value_std = float(np.std(values, ddof=1))
                score_std = float(np.std(score, ddof=1))
                low_variance = value_std < threshold or score_std < TEMP_STD_MIN
                coefficient = np.nan if low_variance else float(np.corrcoef(values, score)[0, 1])
                rows.append(
                    {
                        "scope": scope,
                        "component": component + 1,
                        "quantity": key,
                        "correlation": coefficient,
                        "quantity_std": value_std,
                        "score_std": score_std,
                        "low_variance": low_variance,
                    }
                )
    return pd.DataFrame(rows)


def leave_one_case_out(
    frame: pd.DataFrame,
    x_all: np.ndarray,
    y_all: np.ndarray,
    quantities: pd.DataFrame,
) -> dict:
    cases = list(pd.unique(frame["case"]))
    prediction_rows = []
    metric_rows = []
    inner_rows = []
    loading_rows = []
    node_coef_rows = []
    term_rows = []
    variance_rows = []
    selected = {}
    for held in cases:
        train = (frame["case"] != held).to_numpy()
        test = ~train
        x_train = x_all[train]
        y_train = y_all[train]
        mean = x_train.mean(axis=0)
        pca = fit_pca(x_train)
        allowed = [k for k in K_CANDIDATES if k <= pca["rank"]]
        if not allowed:
            raise RuntimeError(f"{held} training rank {pca['rank']} excludes every component count")
        for component, (ratio, cumulative) in enumerate(zip(pca["explained"], pca["cumulative"], strict=True), start=1):
            variance_rows.append(
                {
                    "analysis": "loo",
                    "held_out": held,
                    "component": component,
                    "explained_ratio": float(ratio),
                    "cumulative_ratio": float(cumulative),
                    "rank": pca["rank"],
                }
            )
        for component in range(min(N_KEEP, pca["loadings"].shape[1])):
            for index, value in enumerate(pca["loadings"][:, component]):
                loading_rows.append((held, component + 1, index, float(value)))
        baseline_coef = fit_baseline(quantities.iloc[np.flatnonzero(train)], y_train)
        baseline_test = predict_baseline(baseline_coef, quantities.iloc[np.flatnonzero(test)])
        append_term_rows(term_rows, held, "baseline", None, ("dT_center_x", "dT_center_y", "dT_center_z", "intercept"), baseline_coef)
        pcr_test = {}
        pls_test = {}
        pcr_coef = {}
        pls_models = {}
        for k in allowed:
            loadings_k = pca["loadings"][:, :k]
            score_train = (x_train - mean) @ loadings_k
            design = np.column_stack([score_train, np.ones(len(score_train))])
            coef, *_ = np.linalg.lstsq(design, y_train, rcond=None)
            pcr_coef[k] = coef
            score_test = (x_all[test] - mean) @ loadings_k
            pcr_test[k] = np.column_stack([score_test, np.ones(test.sum())]) @ coef
            append_term_rows(term_rows, held, "pcr", k, tuple(f"pc{i:02d}" for i in range(1, k + 1)) + ("intercept",), coef)
            model = PLSRegression(n_components=k, scale=False)
            model.fit(x_train, y_train)
            pls_models[k] = model
            pls_test[k] = np.asarray(model.predict(x_all[test]), dtype=float)
        inner_summary = inner_validation(frame, x_all, y_all, quantities, held, allowed)
        inner_rows.extend(inner_summary["rows"])
        selected[held] = {"pcr": inner_summary["pcr_k"], "pls": inner_summary["pls_k"], "rank": pca["rank"], "allowed": allowed}
        y_test = y_all[test]
        model_predictions = {"baseline": {None: baseline_test}, "pcr": pcr_test, "pls": pls_test}
        for model_name, by_k in model_predictions.items():
            for k, predicted in by_k.items():
                metric_rows.append(metric_record(held, model_name, k, y_test, predicted, selected[held]))
                for offset, position in enumerate(np.flatnonzero(test)):
                    prediction_rows.append(
                        {
                            "case": held,
                            "time_s": float(frame.iloc[position]["time_s"]),
                            "orbit": float(frame.iloc[position]["orbit"]),
                            "model": model_name,
                            "k": k if k is not None else "",
                            "fem_x": float(y_test[offset, 0]),
                            "fem_y": float(y_test[offset, 1]),
                            "pred_x": float(predicted[offset, 0]),
                            "pred_y": float(predicted[offset, 1]),
                        }
                    )
        for k, coef in pcr_coef.items():
            mapped = pca["loadings"][:, :k] @ coef[:-1, :]
            node_coef_rows.append((held, "pcr", k, mapped))
        for k, model in pls_models.items():
            coef = np.asarray(model.coef_, dtype=float)
            if coef.shape != (x_all.shape[1], 2):
                coef = coef.T
            if coef.shape != (x_all.shape[1], 2):
                raise RuntimeError(f"unexpected PLS coefficient shape {coef.shape}")
            node_coef_rows.append((held, "pls", k, coef))
    return {
        "predictions": pd.DataFrame(prediction_rows),
        "metrics": pd.DataFrame(metric_rows),
        "inner": pd.DataFrame(inner_rows),
        "loading_index": loading_rows,
        "node_coefficients": node_coef_rows,
        "terms": pd.DataFrame(term_rows),
        "variance": pd.DataFrame(variance_rows),
        "selected": selected,
    }


def fit_baseline(quantities: pd.DataFrame, target: np.ndarray) -> np.ndarray:
    design = np.column_stack(
        [
            quantities["dT_center_x"].to_numpy(float),
            quantities["dT_center_y"].to_numpy(float),
            quantities["dT_center_z"].to_numpy(float),
            np.ones(len(quantities)),
        ]
    )
    coef, *_ = np.linalg.lstsq(design, target, rcond=None)
    return coef


def predict_baseline(coef: np.ndarray, quantities: pd.DataFrame) -> np.ndarray:
    design = np.column_stack(
        [
            quantities["dT_center_x"].to_numpy(float),
            quantities["dT_center_y"].to_numpy(float),
            quantities["dT_center_z"].to_numpy(float),
            np.ones(len(quantities)),
        ]
    )
    return design @ coef


def append_term_rows(rows: list[dict], held: str, model: str, k: int | None, names: tuple[str, ...], coef: np.ndarray) -> None:
    for name, values in zip(names, coef, strict=True):
        rows.append(
            {
                "held_out": held,
                "model": model,
                "k": k if k is not None else "",
                "term": name,
                "coef_x": float(values[0]),
                "coef_y": float(values[1]),
            }
        )


def inner_validation(
    frame: pd.DataFrame,
    x_all: np.ndarray,
    y_all: np.ndarray,
    quantities: pd.DataFrame,
    outer_held: str,
    allowed: list[int],
) -> dict:
    train_cases = [case for case in pd.unique(frame["case"]) if case != outer_held]
    rows = []
    totals = {("pcr", k): [] for k in allowed}
    totals.update({("pls", k): [] for k in allowed})
    for inner_held in train_cases:
        train = (frame["case"] != outer_held) & (frame["case"] != inner_held)
        test = frame["case"] == inner_held
        x_train = x_all[train.to_numpy()]
        y_train = y_all[train.to_numpy()]
        pca = fit_pca(x_train)
        mean = pca["mean"]
        for k in allowed:
            if k > pca["rank"]:
                continue
            loadings_k = pca["loadings"][:, :k]
            design = np.column_stack([(x_train - mean) @ loadings_k, np.ones(int(train.sum()))])
            coef, *_ = np.linalg.lstsq(design, y_train, rcond=None)
            score_test = (x_all[test.to_numpy()] - mean) @ loadings_k
            predicted = np.column_stack([score_test, np.ones(int(test.sum()))]) @ coef
            rss = rmse_rss(y_all[test.to_numpy()], predicted)
            totals[("pcr", k)].append(rss)
            rows.append({"outer_held": outer_held, "inner_held": inner_held, "model": "pcr", "k": k, "rmse_rss": rss})
            model = PLSRegression(n_components=k, scale=False)
            model.fit(x_train, y_train)
            pls_predicted = np.asarray(model.predict(x_all[test.to_numpy()]), dtype=float)
            pls_rss = rmse_rss(y_all[test.to_numpy()], pls_predicted)
            totals[("pls", k)].append(pls_rss)
            rows.append({"outer_held": outer_held, "inner_held": inner_held, "model": "pls", "k": k, "rmse_rss": pls_rss})
    def choose(model: str) -> int:
        scored = {k: float(np.mean(totals[(model, k)])) for k in allowed if totals[(model, k)]}
        if not scored:
            raise RuntimeError(f"no inner score for {model} while holding out {outer_held}")
        return min(scored, key=lambda k: (scored[k], k))

    return {"rows": rows, "pcr_k": choose("pcr"), "pls_k": choose("pls")}


def rmse_rss(truth: np.ndarray, predicted: np.ndarray) -> float:
    error = predicted - truth
    return float(np.sqrt(np.mean(np.sum(error**2, axis=1))))


def metric_record(held: str, model: str, k: int | None, truth: np.ndarray, predicted: np.ndarray, selected: dict) -> dict:
    error = predicted - truth
    bias = error.mean(axis=0)
    demeaned = error - bias
    chosen = ""
    if model == "pcr" and k == selected["pcr"]:
        chosen = "inner_cv"
    elif model == "pls" and k == selected["pls"]:
        chosen = "inner_cv"
    return {
        "held_out": held,
        "model": model,
        "k": k if k is not None else "",
        "selection": chosen,
        "rmse_x_urad": float(np.sqrt(np.mean(error[:, 0] ** 2))),
        "rmse_y_urad": float(np.sqrt(np.mean(error[:, 1] ** 2))),
        "bias_x_urad": float(bias[0]),
        "bias_y_urad": float(bias[1]),
        "rms_demean_x_urad": float(np.sqrt(np.mean(demeaned[:, 0] ** 2))),
        "rms_demean_y_urad": float(np.sqrt(np.mean(demeaned[:, 1] ** 2))),
        "rmse_rss_urad": rmse_rss(truth, predicted),
    }


def save_tables(
    nodes: list[ThermalNode],
    frame: pd.DataFrame,
    temp_cols: list[str],
    quantities: pd.DataFrame,
    global_pca: dict,
    within_pca: dict,
    correlations: pd.DataFrame,
    loo: dict,
    load_audit: dict,
) -> None:
    pd.DataFrame(
        [
            {
                "column": index,
                "submodel": node.submodel,
                "node_id": node.node_id,
                "u": node.u,
                "v": node.v,
                "x_m": float(node.xyz[0]),
                "y_m": float(node.xyz[1]),
                "z_m": float(node.xyz[2]),
                "area_weight_m2": node.area_m2,
                "is_center": node.node_id == 13,
            }
            for index, node in enumerate(nodes)
        ]
    ).to_csv(OUT / "nodes.csv", index=False)
    frame[["case", "case_id", "sun", "time_s", "orbit", *temp_cols]].to_csv(OUT / "temperatures.csv", index=False)
    frame[["case", "case_id", "sun", "time_s", "orbit", "los_x", "los_y"]].to_csv(OUT / "los_joined.csv", index=False)
    quantities.to_csv(OUT / "quantities.csv", index=False)
    variance_rows = []
    for analysis, pca in (("global", global_pca), ("within_case", within_pca)):
        for component, (ratio, cumulative) in enumerate(zip(pca["explained"], pca["cumulative"], strict=True), start=1):
            variance_rows.append(
                {
                    "analysis": analysis,
                    "held_out": "",
                    "component": component,
                    "explained_ratio": float(ratio),
                    "cumulative_ratio": float(cumulative),
                    "rank": pca["rank"],
                }
            )
    variance = pd.concat([pd.DataFrame(variance_rows), loo["variance"]], ignore_index=True)
    variance.to_csv(OUT / "pca_variance.csv", index=False)
    loading_rows = []
    for analysis, pca in (("global", global_pca), ("within_case", within_pca)):
        count = min(N_KEEP, pca["loadings"].shape[1])
        for component in range(count):
            for node, value in zip(nodes, pca["loadings"][:, component], strict=True):
                loading_rows.append(loading_record(analysis, "", component + 1, node, float(value)))
    for held, component, index, value in loo["loading_index"]:
        if component <= N_KEEP:
            loading_rows.append(loading_record("loo", held, component, nodes[index], value))
    pd.DataFrame(loading_rows).to_csv(OUT / "pca_loadings.csv", index=False)
    score_rows = []
    for analysis, pca in (("global", global_pca), ("within_case", within_pca)):
        count = min(N_KEEP, pca["scores"].shape[1])
        for row_index, record in enumerate(frame.itertuples(index=False)):
            row = {"analysis": analysis, "case": record.case, "time_s": record.time_s}
            for component in range(count):
                row[f"pc{component + 1:02d}"] = float(pca["scores"][row_index, component])
            score_rows.append(row)
    pd.DataFrame(score_rows).to_csv(OUT / "pca_scores.csv", index=False)
    correlations.to_csv(OUT / "correlations.csv", index=False)
    loo["predictions"].to_csv(OUT / "loo_predictions.csv", index=False)
    loo["metrics"].to_csv(OUT / "loo_metrics.csv", index=False)
    loo["inner"].to_csv(OUT / "loo_inner_cv.csv", index=False)
    loo["terms"].to_csv(OUT / "loo_term_coefficients.csv", index=False)
    coef_rows = []
    for held, model, k, mapped in loo["node_coefficients"]:
        for node, values in zip(nodes, mapped, strict=True):
            coef_rows.append(
                {
                    "held_out": held,
                    "model": model,
                    "k": k,
                    "submodel": node.submodel,
                    "node_id": node.node_id,
                    "coef_x_urad_per_k": float(values[0]),
                    "coef_y_urad_per_k": float(values[1]),
                }
            )
    pd.DataFrame(coef_rows).to_csv(OUT / "loo_node_coefficients.csv", index=False)
    pd.DataFrame(
        [
            {
                "case": case,
                "sinda_samples": item["sinda_samples"],
                "sinda_unique_rounded": item["sinda_unique_rounded"],
                "los_rows": item["los_rows"],
                "matched": item["matched"],
                "los_unmatched": len(item["los_unmatched"]),
                "sinda_unmatched": len(item["sinda_unmatched"]),
            }
            for case, item in load_audit["times"].items()
        ]
    ).to_csv(OUT / "checks_times.csv", index=False)


def loading_record(analysis: str, held: str, component: int, node: ThermalNode, value: float) -> dict:
    return {
        "analysis": analysis,
        "held_out": held,
        "component": component,
        "submodel": node.submodel,
        "node_id": node.node_id,
        "loading": value,
        "x_m": float(node.xyz[0]),
        "y_m": float(node.xyz[1]),
        "z_m": float(node.xyz[2]),
    }


def plot_all(
    nodes: list[ThermalNode],
    spec: BusSpec,
    frame: pd.DataFrame,
    global_pca: dict,
    within_pca: dict,
    correlations: pd.DataFrame,
    loo: dict,
) -> None:
    plot_variance(global_pca, FIG / "variance_global.png", "全時刻を合わせた温度PCA（図示用）")
    plot_variance(within_pca, FIG / "variance_within_case.png", "ケースごとの平均を除いた温度PCA（図示用）")
    for component in range(1, N_PLOT_COMPONENTS + 1):
        plot_component_faces(
            nodes,
            spec,
            global_pca["loadings"][:, component - 1],
            FIG / f"loadings_global_pc{component:02d}.png",
            f"図示用PCA 第{component}主成分の重み",
            "重み",
            diverging=True,
        )
        plot_component_faces(
            nodes,
            spec,
            within_pca["loadings"][:, component - 1],
            FIG / f"loadings_within_pc{component:02d}.png",
            f"ケース内変動PCA 第{component}主成分の重み",
            "重み",
            diverging=True,
        )
    plot_scores(frame, global_pca["scores"], FIG / "scores_global.png", "図示用PCAの得点")
    plot_scores(frame, within_pca["scores"], FIG / "scores_within_case.png", "ケース内変動PCAの得点")
    plot_case_means(nodes, spec, frame, FIG / "case_mean_temperature.png")
    plot_correlation_heatmaps(correlations)
    plot_rmse(loo, FIG / "rmse_vs_components.png")
    plot_prediction_timeseries(frame, loo, FIG / "prediction_timeseries.png")
    plot_regression_maps(nodes, spec, loo)


def plot_variance(pca: dict, path: Path, title: str) -> None:
    count = min(N_KEEP, len(pca["explained"]))
    fig, ax = plt.subplots(figsize=(8.0, 4.4), constrained_layout=True)
    positions = np.arange(1, count + 1)
    ax.bar(positions, pca["explained"][:count] * 100.0, color="#4c78a8", label="寄与率")
    ax.plot(positions, pca["cumulative"][:count] * 100.0, color="#e45756", marker="o", ms=3.5, label="累積")
    ax.set_xlabel("主成分")
    ax.set_ylabel("%")
    ax.set_xticks(positions)
    ax.set_ylim(0.0, 100.0)
    ax.set_title(title)
    ax.grid(True, axis="y", color="0.9")
    ax.legend(frameon=False)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def face_image(nodes: list[ThermalNode], panel: PanelSpec, values: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    horizontal, vertical = display_axes(panel)
    members = [node for node in nodes if node.submodel == panel.name]
    if len(members) != len(values):
        raise RuntimeError(f"{panel.name} value count is {len(values)}")
    h_coord = np.array([float(np.dot(node.xyz, horizontal)) for node in members])
    v_coord = np.array([float(np.dot(node.xyz, vertical)) for node in members])
    h_key = np.round(h_coord, 8)
    v_key = np.round(v_coord, 8)
    h_levels = np.unique(h_key)
    v_levels = np.unique(v_key)
    if len(h_levels) != 5 or len(v_levels) != 5:
        raise RuntimeError(f"{panel.name} display grid is {len(h_levels)} by {len(v_levels)}")
    h_index = {value: index for index, value in enumerate(h_levels)}
    v_index = {value: index for index, value in enumerate(v_levels)}
    image = np.full((5, 5), np.nan)
    for value, hh, vv in zip(values, h_key, v_key, strict=True):
        image[v_index[vv], h_index[hh]] = value
    if not np.isfinite(image).all():
        raise RuntimeError(f"{panel.name} display image is incomplete")
    return image, h_levels, v_levels


def display_axes(panel: PanelSpec) -> tuple[np.ndarray, np.ndarray]:
    x_dir = np.array(panel.x_dir.as_tuple(), dtype=float)
    y_dir = np.array(panel.y_dir.as_tuple(), dtype=float)
    normal = np.cross(x_dir, y_dir)
    body = [np.eye(3)[index] for index in range(3)]

    def in_plane(axis: np.ndarray) -> bool:
        return abs(float(np.dot(normal, axis))) < 0.5

    vertical = next(axis for axis in (body[2], body[1], body[0]) if in_plane(axis))
    horizontal = next(axis for axis in (body[0], body[1], body[2]) if in_plane(axis) and abs(float(np.dot(axis, vertical))) < 0.5)
    return horizontal, vertical


def axis_name(axis: np.ndarray) -> str:
    for name, direction in BODY.items():
        if float(np.dot(axis, direction)) > 0.5:
            return name.upper()
    raise RuntimeError(f"axis is not a body axis: {axis}")


def plot_component_faces(
    nodes: list[ThermalNode],
    spec: BusSpec,
    values: np.ndarray,
    path: Path,
    title: str,
    cbar_label: str,
    diverging: bool,
) -> None:
    panels = {panel.name: panel for panel in spec.panels}
    images = {}
    levels = {}
    node_values = values_by_panel(nodes, values)
    for name, panel in panels.items():
        image, h_levels, v_levels = face_image(nodes, panel, node_values[name])
        images[name] = image
        levels[name] = (h_levels, v_levels)
    finite = np.concatenate([image.ravel() for image in images.values()])
    if diverging:
        limit = float(np.max(np.abs(finite)))
        vmin, vmax = -limit, limit
        cmap = "coolwarm"
    else:
        vmin, vmax = float(finite.min()), float(finite.max())
        cmap = "cividis"
    fig, axes = plt.subplots(2, 3, figsize=(11.2, 7.2), constrained_layout=True)
    image_artist = None
    for row, names in enumerate(FACE_LAYOUT):
        for column, name in enumerate(names):
            ax = axes[row, column]
            panel = panels[name]
            horizontal, vertical = display_axes(panel)
            image_artist = ax.imshow(images[name], origin="lower", cmap=cmap, vmin=vmin, vmax=vmax, aspect="equal")
            ax.set_title(name.removeprefix("PANEL_"), fontsize=11)
            ax.set_xlabel(f"+{axis_name(horizontal)}", fontsize=8)
            ax.set_ylabel(f"+{axis_name(vertical)}", fontsize=8)
            ax.set_xticks([])
            ax.set_yticks([])
            mark_instruments(ax, spec, panel, levels[name])
    fig.colorbar(image_artist, ax=axes.ravel().tolist(), label=cbar_label, shrink=0.85)
    fig.suptitle(title + "\n符号は各主成分で絶対値が最大の重みを正にした。矢印は機体座標の正方向。")
    fig.savefig(path, dpi=140)
    plt.close(fig)


def values_by_panel(nodes: list[ThermalNode], values: np.ndarray) -> dict[str, np.ndarray]:
    grouped: dict[str, list[float]] = {}
    for node, value in zip(nodes, values, strict=True):
        grouped.setdefault(node.submodel, []).append(float(value))
    return {name: np.array(items) for name, items in grouped.items()}


def mark_instruments(ax: plt.Axes, spec: BusSpec, panel: PanelSpec, levels: tuple[np.ndarray, np.ndarray]) -> None:
    horizontal, vertical = display_axes(panel)
    h_levels, v_levels = levels
    x_dir = np.array(panel.x_dir.as_tuple(), dtype=float)
    y_dir = np.array(panel.y_dir.as_tuple(), dtype=float)
    origin = np.array(panel.origin.as_tuple(), dtype=float)
    for component in spec.components:
        if component.panel != panel.name or component.name not in {"STT", "LCT"}:
            continue
        point = origin + component.mount_uv[0] * x_dir + component.mount_uv[1] * y_dir
        h_value = float(np.dot(point, horizontal))
        v_value = float(np.dot(point, vertical))
        if h_value < h_levels[0] - 1.0e-6 or h_value > h_levels[-1] + 1.0e-6:
            raise RuntimeError(f"{component.name} is outside {panel.name} horizontally")
        if v_value < v_levels[0] - 1.0e-6 or v_value > v_levels[-1] + 1.0e-6:
            raise RuntimeError(f"{component.name} is outside {panel.name} vertically")
        ax.scatter(
            np.interp(h_value, h_levels, np.arange(len(h_levels))),
            np.interp(v_value, v_levels, np.arange(len(v_levels))),
            s=36,
            c="white",
            edgecolors="black",
            linewidths=0.6,
            zorder=5,
        )
        ax.annotate(component.name, xy=(np.interp(h_value, h_levels, np.arange(len(h_levels))), np.interp(v_value, v_levels, np.arange(len(v_levels)))), fontsize=7, xytext=(4, 4), textcoords="offset points")


def plot_scores(frame: pd.DataFrame, scores: np.ndarray, path: Path, title: str) -> None:
    fig, axes = plt.subplots(N_PLOT_COMPONENTS, 1, figsize=(8.4, 10.5), sharex=True, constrained_layout=True)
    for component, ax in enumerate(axes):
        for case, group in frame.groupby("case", sort=False):
            ax.plot(group["orbit"], scores[group.index, component], color=SUN_COLOR[str(group["sun"].iloc[0])], lw=1.3, label=f"{case} {group['sun'].iloc[0]}")
        ax.axhline(0.0, color="0.75", lw=0.6)
        ax.set_ylabel(f"PC{component + 1}")
        ax.grid(True, color="0.92")
    axes[0].legend(ncol=3, frameon=False, fontsize=8)
    axes[0].set_title(title)
    axes[-1].set_xlabel("周回")
    axes[-1].set_xlim(0.0, 3.0)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_case_means(nodes: list[ThermalNode], spec: BusSpec, frame: pd.DataFrame, path: Path) -> None:
    temp_cols = [node.key for node in nodes]
    means = []
    labels = []
    for case, group in frame.groupby("case", sort=False):
        means.append(group[temp_cols].to_numpy(float).mean(axis=0))
        labels.append(f"{case} {group['sun'].iloc[0]}")
    finite = np.concatenate(means)
    panels = {panel.name: panel for panel in spec.panels}
    fig, axes = plt.subplots(len(means), 6, figsize=(12.5, 8.4), constrained_layout=True)
    artist = None
    for row, (values, label) in enumerate(zip(means, labels, strict=True)):
        node_values = values_by_panel(nodes, values)
        for column, name in enumerate([name for pair in FACE_LAYOUT for name in pair]):
            ax = axes[row, column]
            image, _h, _v = face_image(nodes, panels[name], node_values[name])
            artist = ax.imshow(image, origin="lower", cmap="cividis", vmin=float(finite.min()), vmax=float(finite.max()), aspect="equal")
            ax.set_xticks([])
            ax.set_yticks([])
            if row == 0:
                ax.set_title(name.removeprefix("PANEL_"))
            if column == 0:
                ax.set_ylabel(label)
    fig.colorbar(artist, ax=axes.ravel().tolist(), label="°C", shrink=0.7)
    fig.suptitle("ケースごとの平均温度")
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_correlation_heatmaps(correlations: pd.DataFrame) -> None:
    keys = [key for key, _label in QUANTITY_LABELS]
    labels = [label for _key, label in QUANTITY_LABELS]
    columns = [f"PC{i}" for i in range(1, N_PLOT_COMPONENTS + 1)]
    all_scope = correlations.loc[correlations["scope"] == "all"]
    matrix = correlation_matrix(all_scope, keys)
    plot_heatmap(FIG / "correlations_all.png", matrix, labels, columns, "全ケースを合わせた図示用PCAとの相関")
    scopes = [scope for scope in pd.unique(correlations["scope"]) if scope != "all"]
    fig, axes = plt.subplots(1, len(scopes), figsize=(14.5, 6.8), constrained_layout=True)
    artist = None
    for ax, scope in zip(axes, scopes, strict=True):
        data = np.ma.masked_invalid(correlation_matrix(correlations.loc[correlations["scope"] == scope], keys))
        cmap = plt.get_cmap("coolwarm").copy()
        cmap.set_bad("0.86")
        artist = ax.imshow(data, vmin=-1.0, vmax=1.0, cmap=cmap, aspect="auto")
        ax.set_xticks(range(len(columns)))
        ax.set_xticklabels(columns, fontsize=8)
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=7)
        ax.set_title(f"Case {scope}")
    fig.colorbar(artist, ax=axes.ravel().tolist(), label="相関係数", shrink=0.8)
    fig.suptitle("ケース別の図示用PCAとの相関。変動が小さい量は空白。")
    fig.savefig(FIG / "correlations_by_case.png", dpi=140)
    plt.close(fig)


def correlation_matrix(frame: pd.DataFrame, keys: list[str]) -> np.ndarray:
    matrix = np.full((len(keys), N_PLOT_COMPONENTS), np.nan)
    for row, key in enumerate(keys):
        for column in range(N_PLOT_COMPONENTS):
            matched = frame.loc[(frame["quantity"] == key) & (frame["component"] == column + 1), "correlation"]
            if len(matched) == 1:
                matrix[row, column] = float(matched.iloc[0])
    return matrix


def plot_heatmap(path: Path, matrix: np.ndarray, row_labels: list[str], col_labels: list[str], title: str) -> None:
    data = np.ma.masked_invalid(matrix)
    cmap = plt.get_cmap("coolwarm").copy()
    cmap.set_bad("0.86")
    fig, ax = plt.subplots(figsize=(8.2, 6.8), constrained_layout=True)
    artist = ax.imshow(data, vmin=-1.0, vmax=1.0, cmap=cmap, aspect="auto")
    ax.set_xticks(range(len(col_labels)))
    ax.set_xticklabels(col_labels)
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=8)
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            value = matrix[row, column]
            if np.isfinite(value):
                ax.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=7)
    fig.colorbar(artist, ax=ax, label="相関係数")
    ax.set_title(title + "\n変動が小さい量は空白。")
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_rmse(loo: dict, path: Path) -> None:
    metrics = loo["metrics"]
    variance = loo["variance"]
    cases = list(pd.unique(metrics["held_out"]))
    fig, axes = plt.subplots(2, len(cases), figsize=(12.2, 6.6), sharex=True, constrained_layout=True)
    for column, held in enumerate(cases):
        part = variance.loc[variance["held_out"] == held]
        for row, (axis_name, metric_name) in enumerate((("θx", "rmse_x_urad"), ("θy", "rmse_y_urad"))):
            ax = axes[row, column]
            baseline = metrics.loc[(metrics["held_out"] == held) & (metrics["model"] == "baseline")].iloc[0]
            ax.axhline(float(baseline[metric_name]), color="0.35", lw=1.0, label="面中央温度差")
            for model, color in (("pcr", "#e45756"), ("pls", "#4c78a8")):
                subset = metrics.loc[(metrics["held_out"] == held) & (metrics["model"] == model)].sort_values("k")
                ax.plot(subset["k"].astype(int), subset[metric_name], marker="o", color=color, lw=1.4, label=model.upper())
                chosen = subset.loc[subset["selection"] == "inner_cv"]
                if len(chosen):
                    ax.scatter(chosen["k"].astype(int), chosen[metric_name], s=48, facecolors="none", edgecolors=color, linewidths=1.4, zorder=4)
            twin = ax.twinx()
            shown = part.loc[part["component"].isin(K_CANDIDATES)]
            twin.plot(shown["component"], shown["cumulative_ratio"] * 100.0, color="0.65", lw=1.0)
            twin.set_ylim(0.0, 100.0)
            if column == len(cases) - 1:
                twin.set_ylabel("学習側の累積寄与率 %")
            else:
                twin.set_yticklabels([])
            ax.set_ylabel(f"{axis_name} RMSE [µrad]" if column == 0 else "")
            ax.grid(True, color="0.92")
            if row == 0:
                ax.set_title(f"評価 Case {held}")
            if row == 1:
                ax.set_xlabel("主成分数 k")
            if row == 0 and column == len(cases) - 1:
                ax.legend(fontsize=7, frameon=False, loc="upper right")
            ax.set_ylim(0.0, series_max(metrics, held, metric_name) * 1.08)
    fig.suptitle("評価ケースのRMSE。丸印は学習側のケース検証で選んだk。灰色は学習側の累積寄与率。")
    fig.savefig(path, dpi=140)
    plt.close(fig)


def series_max(metrics: pd.DataFrame, held: str, metric_name: str) -> float:
    part = metrics.loc[metrics["held_out"] == held, metric_name]
    return float(part.max())


def plot_prediction_timeseries(frame: pd.DataFrame, loo: dict, path: Path) -> None:
    predictions = loo["predictions"]
    cases = list(pd.unique(frame["case"]))
    fig, axes = plt.subplots(2, len(cases), figsize=(12.2, 6.4), sharex=True, constrained_layout=True)
    for column, case in enumerate(cases):
        fem = frame.loc[frame["case"] == case]
        selected = loo["selected"][case]
        series = {
            "FEM": (fem["orbit"], fem["los_x"], fem["los_y"], "black", 1.5, "-"),
        }
        baseline = predictions.loc[(predictions["case"] == case) & (predictions["model"] == "baseline")]
        pcr = predictions.loc[(predictions["case"] == case) & (predictions["model"] == "pcr") & (predictions["k"] == selected["pcr"])]
        pls = predictions.loc[(predictions["case"] == case) & (predictions["model"] == "pls") & (predictions["k"] == selected["pls"])]
        for row, axis in enumerate(("x", "y")):
            ax = axes[row, column]
            ax.plot(fem["orbit"], fem[f"los_{axis}"], color="black", lw=1.5, label="FEM")
            ax.plot(baseline["orbit"], baseline[f"pred_{axis}"], color="#4c78a8", lw=1.1, ls="--", label="面中央温度差")
            ax.plot(pcr["orbit"], pcr[f"pred_{axis}"], color="#e45756", lw=1.1, label=f"PCR k={selected['pcr']}")
            ax.plot(pls["orbit"], pls[f"pred_{axis}"], color="#54a24b", lw=1.0, ls=":", label=f"PLS k={selected['pls']}")
            ax.grid(True, color="0.92")
            ax.set_xlim(0.0, 3.0)
            if column == 0:
                ax.set_ylabel(f"θ{axis} [µrad]")
            if row == 0:
                ax.set_title(f"評価 Case {case}")
            if row == 1:
                ax.set_xlabel("周回")
            if row == 0 and column == len(cases) - 1:
                ax.legend(fontsize=7, frameon=False)
        del series
    fig.suptitle("評価ケースの予測。kは学習側だけで選んだ。")
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_regression_maps(nodes: list[ThermalNode], spec: BusSpec, loo: dict) -> None:
    ks = {3}
    for item in loo["selected"].values():
        ks.add(int(item["pcr"]))
    for k in sorted(ks):
        for axis, column in (("x", 0), ("y", 1)):
            blocks = []
            labels = []
            for held, model, coef_k, mapped in loo["node_coefficients"]:
                if model == "pcr" and coef_k == k:
                    blocks.append(mapped[:, column])
                    labels.append(f"評価 {held}")
            if len(blocks) != 3:
                continue
            finite = np.concatenate(blocks)
            limit = float(np.max(np.abs(finite)))
            panels = {panel.name: panel for panel in spec.panels}
            fig, axes = plt.subplots(3, 6, figsize=(13.0, 8.0), constrained_layout=True)
            artist = None
            for row, (values, label) in enumerate(zip(blocks, labels, strict=True)):
                node_values = values_by_panel(nodes, values)
                for column_index, name in enumerate([name for pair in FACE_LAYOUT for name in pair]):
                    ax = axes[row, column_index]
                    image, _h, _v = face_image(nodes, panels[name], node_values[name])
                    artist = ax.imshow(image, origin="lower", cmap="coolwarm", vmin=-limit, vmax=limit, aspect="equal")
                    ax.set_xticks([])
                    ax.set_yticks([])
                    if row == 0:
                        ax.set_title(name.removeprefix("PANEL_"))
                    if column_index == 0:
                        ax.set_ylabel(label)
            fig.colorbar(artist, ax=axes.ravel().tolist(), label="µrad/K", shrink=0.7)
            fig.suptitle(f"PCR k={k} の節点温度に対するθ{axis}の係数。評価ケースを替えても色の範囲は共通。")
            fig.savefig(FIG / f"coefficients_pcr_k{k:02d}_theta_{axis}.png", dpi=140)
            plt.close(fig)


def write_run_record(
    spec: BusSpec,
    cases: list[dict],
    absent: dict,
    nodes: list[ThermalNode],
    frame: pd.DataFrame,
    load_audit: dict,
    global_pca: dict,
    within_pca: dict,
    correlations: pd.DataFrame,
    loo: dict,
) -> None:
    absent_out = spec.thermal_dwg.parent / "transient" / f"{absent['case_id']}.out"
    absent_los = LOS_DIR / absent["case_id"] / "los_angles.csv"
    lines = [
        "# PCA実行記録",
        "",
        f"実行日時: {datetime.now().isoformat(timespec='seconds')}",
        "",
        "手順は `docs/research_notes/261215_PCAによる温度分布と熱LOSの分析.md`。",
        "全ケースで平均を引いたPCAは図示と比較用である。予測の平均、主成分、回帰係数は、評価ケースを除いた学習側だけで求め直した。",
        "",
        "## 入力",
        "",
        f"- モデル: `{spec.name}`",
        f"- 図面: `{spec.thermal_dwg}`",
        f"- SINDA: `{spec.thermal_dwg.parent / 'transient'}`",
        f"- LOS: `{LOS_DIR}`",
        f"- 節点: {len(nodes)}（6面×25）。機器節点は除いた。",
        f"- 時刻: {len(frame)}行（{', '.join(frame['case'].unique())}、各301時刻）。",
        f"- Case {absent['case']}: SINDA {absent_out.is_file()}、LOS {absent_los.is_file()}。今回の行列には入れていない。",
        "",
        "主成分の符号は、節点重みの絶対値が最大の成分が正になる向きにそろえた。",
        "面平均は端点を半分にした2次元台形則。面内差は面中央を通る線の両端で、機体の正側から負側を引いた。",
        "梁のY一次モーメントは、MY面とPY面の中間を y = 0 とし、MX・PX・MY・PYの4面で y T を台形則の面積重みで積分した値である。単位は K m²。",
        "相関は、その量の標準偏差が温度で 0.001 °C 未満、一次モーメントで 1e-6 K m² 未満のとき計算していない。",
        "",
        "| case | 照射面 | power_mode | case_group | use_for_model | 光学 | SINDA時刻 | LOS |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for case in cases:
        optics = ", ".join(f"{name.removeprefix('Opt_')}={value}" for name, value in case["optics"].items())
        times = load_audit["times"][case["case"]]
        lines.append(
            f"| {case['case']} | {case['sun']} | {case['power_mode']} | {case['case_group']} | {case['use_for_model']} | {optics} | {times['sinda_unique_rounded']} | {times['matched']} |"
        )
    lines.extend(["", "除いたサブモデル:", ""])
    for case, ignored in load_audit["ignored_submodels"].items():
        lines.append(f"- Case {case}: {', '.join(ignored)}")
    lines.extend(
        [
            "",
            "## 図示用PCAの寄与率",
            "",
            "| 主成分 | 全時刻 | 累積 | ケース内変動 | 累積 |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for component in range(N_PLOT_COMPONENTS):
        lines.append(
            f"| {component + 1} | {global_pca['explained'][component] * 100:.3f}% | {global_pca['cumulative'][component] * 100:.3f}% | {within_pca['explained'][component] * 100:.3f}% | {within_pca['cumulative'][component] * 100:.3f}% |"
        )
    lines.extend(
        [
            "",
            "## 学習側で選んだ主成分数と評価誤差",
            "",
            "`selection` が inner_cv の行は、評価ケースを見ずに選んだkである。図の丸印と同じ行。",
            "",
        ]
    )
    lines.append("| 評価 | モデル | k | 選択 | RMSE θx | RMSE θy | 平均誤差 θx | 平均誤差 θy | 平均除去RMS θx | 平均除去RMS θy |")
    lines.append("|---|---|---:|---|---:|---:|---:|---:|---:|---:|")
    metrics = loo["metrics"]
    for record in metrics.itertuples(index=False):
        if record.model == "baseline" or record.selection == "inner_cv":
            lines.append(
                f"| {record.held_out} | {record.model} | {record.k} | {record.selection} | {record.rmse_x_urad:.2f} | {record.rmse_y_urad:.2f} | {record.bias_x_urad:.2f} | {record.bias_y_urad:.2f} | {record.rms_demean_x_urad:.2f} | {record.rms_demean_y_urad:.2f} |"
            )
    strong = correlations.loc[(correlations["scope"] == "all") & correlations["correlation"].notna()].copy()
    strong["abs"] = strong["correlation"].abs()
    strong = strong.sort_values("abs", ascending=False).head(8)
    lines.extend(["", "## 全ケースで絶対相関が大きい組", ""])
    for record in strong.itertuples(index=False):
        lines.append(f"- PC{record.component} と {record.quantity}: {record.correlation:.3f}")
    lines.extend(
        [
            "",
            "予測誤差の全候補は `loo_metrics.csv`。評価ケースで最小だったkは性能として採用していない。",
            "",
            "再実行: `python scripts/analyze_pca_thermal_los.py`",
            "",
        ]
    )
    (OUT / "run_record.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
