"""Test intercept-free LOS models on the existing adjacent-face stt_px cases."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from fit_internal_zy_c1_heat_cases import fit, panel_probes, sample_probe, score
from fit_internal_zy_face_pair import REPO, face_centers, load_spec, parse_sinda_nodes
from fit_stt_px_face_pair_loo import PAIRS, selected_cases
from src.spacecraft_model.joints import plan_thermal


MODEL = 'stt_px'
EXTERNAL = (10, 11, 12, 25)
DOMAINS = ('MX', 'PY', 'MY')
LENGTH_M = 0.15
WALL = ['dT_x', 'dT_y', 'dT_z']
STT = ['dT_STT_y', 'dT_STT_z']
LCT = ['dT_LCT_x', 'dT_LCT_y']
HEAT = ['prop_fraction', 'pcdu_fraction']
MODELS = (
    ('wall_sun_b0', WALL, True),
    ('wall_zero_b0', WALL, False),
    ('stt_zero_b0', [*WALL, *STT], False),
    ('lct_zero_b0', [*WALL, *LCT], False),
    ('both_zero_b0', [*WALL, *STT, *LCT], False),
    ('both_sun_b0', [*WALL, *STT, *LCT], True),
)


def mount_probes(spec):
    surfaces = plan_thermal(spec).surfaces
    panel_by_name = {p.name: p for p in spec.panels}
    probes = {}
    for rigid in spec.rigids:
        panel = panel_by_name[rigid.panel]
        local = np.array([panel.x_dir.as_tuple(), panel.y_dir.as_tuple()])
        size = np.array([panel.size_x_m, panel.size_y_m])
        center = (local @ (np.array(rigid.reference.as_tuple()) - panel.origin.as_tuple())) / size
        pieces = [surface for surface in surfaces if surface.panel == panel.name]
        for i, axis in enumerate(('x', 'y', 'z')):
            step = local[:, i] * LENGTH_M / size
            if np.any(step):
                probes[f'dT_{rigid.name}_{axis}'] = panel_probes(panel, pieces, (center + step, center - step))
    return probes


def load_case(row, spec, probes):
    case_id = row.case_id
    transient = spec.thermal_dwg.parent / 'transient'
    samples = []
    for t, nodes in parse_sinda_nodes(transient / f'{case_id}.out'):
        result = dict(time_s=round(t, 2))
        for axis, plus, minus in PAIRS:
            result[f'dT_{axis}'] = nodes[plus, 13] - nodes[minus, 13]
        for term, (plus, minus) in probes.items():
            result[term] = sample_probe(spec, plus, nodes) - sample_probe(spec, minus, nodes)
        samples.append(result)
    temps = pd.DataFrame(samples)
    csv = REPO / 'results/femap_deformation' / MODEL / case_id / 'los_angles.csv'
    los = pd.read_csv(csv)
    los.time_s = los.time_s.round(2)
    frame = los.merge(temps, on='time_s', validate='one_to_one')
    if not len(frame) == len(los) == len(temps) or not len(frame):
        raise ValueError(f'SINDA and LOS time grids differ: {case_id}')
    cc = (transient / f'{case_id}.cc').read_text(encoding='latin1')
    symbols = dict(re.findall(r'^C\s+(\w+)\s+([+-]?[\d.]+)\s+', cc, re.MULTILINE))
    prop = float(symbols['IS_COMPO_PROP']) * float(symbols['INT_HEAT_PROP'])
    pcdu = float(symbols['IS_COMPO_PCDU']) * float(symbols['INT_HEAT_PCDU'])
    if not np.allclose((prop, pcdu), (row.prop_heat_w, row.pcdu_heat_w)):
        raise ValueError(f'TD loads differ from the case matrix: {case_id}')
    return frame.assign(case=int(case_id[:2]), sun=row.sun_direction_body,
                        prop_fraction=prop / 25, pcdu_fraction=pcdu / 10)


def main():
    spec = load_spec(REPO / 'inputs/spacecraft_models' / f'{MODEL}.yaml')
    matrix = pd.read_excel(REPO / 'cases/case_matrix.xlsx', sheet_name='case_matrix')
    probes = mount_probes(spec)
    cases = selected_cases(matrix)
    cases = cases.loc[cases.sun_direction_body.isin(DOMAINS)]
    data = pd.concat([load_case(row, spec, probes) for row in cases.itertuples(index=False)],
                     ignore_index=True)
    train = ~data.case.isin(EXTERNAL)
    metrics = []
    coefficients = []
    for model, terms, intercept in MODELS:
        x = data[[*terms, *HEAT]]
        if intercept:
            for side in DOMAINS:
                x = x.assign(**{f'b0_{side}': data.sun.eq(side).astype(float)})
        for axis in ('x', 'y'):
            y = data[f'far_field_los_angle_{axis}_urad']
            beta = fit(x.loc[train], y.loc[train])
            coefficients.extend(dict(model=model, axis=axis, term=term, value=value)
                                for term, value in beta.items())
            for case, test in data.groupby('case'):
                if case in EXTERNAL:
                    coef = beta
                    evaluation = 'boundary_holdout'
                else:
                    calibration = train & data.case.ne(case)
                    coef = fit(x.loc[calibration], y.loc[calibration])
                    evaluation = 'training_case_holdout'
                residual = x.loc[test.index] @ coef - y.loc[test.index]
                metrics.append(score(case, model, evaluation, residual) | dict(axis=axis, sun=test.sun.iloc[0]))

    out = REPO / 'results/femap_deformation/comparisons/stt_px_mount_gradients'
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(coefficients).to_csv(out / 'coefficients.csv', index=False)
    result = pd.DataFrame(metrics)
    result.to_csv(out / 'holdout_metrics.csv', index=False)
    summary = result.groupby(['evaluation', 'model', 'axis']).rmse_urad.agg(cases='size', mean='mean', max='max')
    summary.to_csv(out / 'summary.csv')


if __name__ == '__main__':
    main()
