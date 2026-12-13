"""Validate the internal_zy_c1 rib-temperature model on the heat case campaign."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from fit_internal_zy_face_pair import REPO, face_centers, load_spec, panel_point, parse_sinda_nodes, _bilinear_surface
from src.thermal_desktop.create_td_cases import power_mode_flags


MODEL = 'internal_zy_c1'
HEAT = ('PROP', 'PCDU', 'BAT', 'OBC', 'TX', 'RW', 'GYRO')
CORE = (8, 16, 18, 19, *range(27, 53))
EXTERNAL = (4, 10, 11, 12, 13, 14, 15, 25)
ALL_CASES = (*CORE, 53, *EXTERNAL, 5, 9, 26)
SIDES = ('PY', 'MY')
LOS = 'far_field_los_angle_y_urad'
MODELS = (
    ('wall_only', False, True, 'shared', False),
    ('rib_no_heat_flags', True, True, 'none', False),
    ('rib_all_shared', True, False, 'shared', False),
    ('rib_side_b0', True, True, 'shared', False),
    ('rib_side_b0_k', True, True, 'side', False),
    ('rib_side_all', True, True, 'side', True),
)


def read_case(row, spec, centers):
    case = row.case_id
    transient = spec.thermal_dwg.parent / 'transient'
    cc = (transient / f'{case}.cc').read_text(encoding='latin1')
    symbols = dict(re.findall(r'^C\s+(\w+)\s+([+-]?[\d.]+)\s+', cc, re.MULTILINE))
    from_matrix = power_mode_flags(row.power_mode)
    for name in HEAT[2:]:
        value = getattr(row, f'compo_{name.lower()}')
        from_matrix[name] = 1 if pd.isna(value) else int(value)
    flags = {name: int(float(symbols[f'IS_COMPO_{name}'])) for name in (*HEAT, 'LCT', 'STT')}
    if any(flags[name] != int(from_matrix[name]) for name in flags):
        raise ValueError(f'TD heat flags differ from case table: {case}')

    optics = tuple(float(symbols[f'{face}_{term}']) for face in ('PY', 'MY') for term in ('alpha', 'ips'))
    number = int(case[:2])
    if number in CORE or number == 53:
        expected = (0.5, 0.5, 0.974, 0.92) if row.sun_direction_body == 'PY' else (0.974, 0.92, 0.5, 0.5)
        if optics != expected:
            raise ValueError(f'TD coatings differ from planned matched conditions: {case}')

    samples = []
    for time, nodes in parse_sinda_nodes(transient / f'{case}.out'):
        py, my = (center_temperature(spec, centers[f'PANEL_{side}'], nodes) for side in SIDES)
        rib = nodes['PANEL_INT_Y', 13]
        samples.append((round(time, 2), py - my, rib - (my + 0.425 / 0.60 * (py - my))))
    temps = pd.DataFrame(samples, columns=['time_s', 'a', 'c'])
    case_dir = REPO / 'results/femap_deformation' / MODEL / case
    los = pd.read_csv(case_dir / 'los_angles.csv', usecols=['time_s', LOS])
    los['time_s'] = los.time_s.round(2)
    frame = los.merge(temps, on='time_s', validate='one_to_one')
    if not len(frame) == len(los) == len(temps) or not np.isfinite(frame.to_numpy()).all():
        raise ValueError(f'Temperature and LOS series differ: {case}')
    if number in CORE or number == 53:
        if len(frame) != 301 or not np.allclose(frame.time_s, np.arange(301) * 60.52, atol=0.05, rtol=0):
            raise ValueError(f'Expected three complete COLD orbits: {case}')
    frame = frame.assign(**{f'k_{name}': flags[name] for name in HEAT})
    return frame.assign(case=number, sun=row.sun_direction_body), optics


def center_temperature(spec, center, nodes):
    panel, surfaces = center
    xyz = panel_point(panel, 0.5, 0.5)
    return np.mean([_bilinear_surface(spec, panel, surface, nodes, xyz) for surface in surfaces])


def design(frame, rib, side_intercept, heat, side_slopes):
    columns = {}
    for side in SIDES if side_intercept else ('',):
        columns[f'b0_{side}' if side else 'b0'] = frame.sun.eq(side).astype(float) if side else np.ones(len(frame))
    for term in ('a', 'c') if rib else ('a',):
        if side_slopes:
            for side in SIDES:
                columns[f'{term}_{side}'] = frame[term] * frame.sun.eq(side)
        else:
            columns[term] = frame[term]
    if heat != 'none':
        for name in HEAT:
            term = f'k_{name}'
            if heat == 'side':
                for side in SIDES:
                    columns[f'{term}_{side}'] = frame[term] * frame.sun.eq(side)
            else:
                columns[term] = frame[term]
    return pd.DataFrame(columns, index=frame.index)


def fit(x, y):
    beta, _, rank, _ = np.linalg.lstsq(x.to_numpy(), y.to_numpy(), rcond=None)
    if rank != x.shape[1]:
        raise ValueError(f'Unidentifiable coefficient set: {list(x.columns)}')
    return pd.Series(beta, index=x.columns)


def score(case, model, evaluation, residual):
    return dict(case=f'{case:02d}', model=model, evaluation=evaluation, samples=len(residual),
                rmse_urad=np.sqrt(np.mean(residual**2)), bias_urad=np.mean(residual),
                centered_rms_urad=np.std(residual, ddof=0))


def validate_heat_transfers(data):
    prior = pd.read_csv(REPO / 'results/femap_deformation/comparisons/internal_zy_c1_rib_validation/coefficients.csv')
    thermal = prior.loc[prior.model.eq('dy_rib')].set_index('term').value
    temperature_los = thermal.dT_y * data.a + thermal.rib_excess * data.c
    offsets = (data[LOS] - temperature_los).groupby(data.case).mean()
    scores = []
    # Marginalize the other item's ON/OFF state in the complete PY grid.
    k_prop = ((offsets[8] - offsets[19]) + (offsets[18] - offsets[16])) / 2
    k_pcdu = ((offsets[8] - offsets[18]) + (offsets[19] - offsets[16])) / 2
    for anchor, cases in ((27, (28, 29, 30)), (4, (13, 14, 15))):
        for case in cases:
            test = data.loc[data.case.eq(case)]
            shift = k_prop * (test.k_PROP - 1) + k_pcdu * (test.k_PCDU - 1)
            residual = temperature_los.loc[test.index] + offsets[anchor] + shift - test[LOS]
            scores.append(score(case, 'prior_slopes_py_prop_pcdu', f'my_anchor_{anchor:02d}', residual))
    for side, base, all_on, single in (('PY', 31, 8, range(33, 42, 2)), ('MY', 32, 27, range(34, 43, 2))):
        single = dict(zip(HEAT[2:], single))
        kt = {name: offsets[case] - offsets[base] for name, case in single.items()}
        for case in ((all_on, 53) if side == 'PY' else (all_on,)):
            test = data.loc[data.case.eq(case)]
            shift = sum(value * test[f'k_{name}'] for name, value in kt.items())
            residual = temperature_los.loc[test.index] + offsets[base] + shift - test[LOS]
            scores.append(score(case, 'prior_slopes_single_on', f'{side.lower()}_combinations', residual))
    return scores


def main():
    spec = load_spec(REPO / 'inputs/spacecraft_models' / f'{MODEL}.yaml')
    matrix = pd.read_excel(REPO / 'cases/case_matrix.xlsx', sheet_name='case_matrix')
    matrix['case'] = matrix.case_id.str[:2].astype(int)
    centers = face_centers(spec)
    frames = []
    audit = []
    for case in sorted(ALL_CASES):
        row, = matrix.loc[matrix.case.eq(case)].itertuples(index=False)
        frame, optics = read_case(row, spec, centers)
        frames.append(frame)
        record = dict(case=f'{case:02d}', case_id=row.case_id, sun=row.sun_direction_body, samples=len(frame),
                      py_alpha=optics[0], py_epsilon=optics[1], my_alpha=optics[2], my_epsilon=optics[3])
        audit.append(record | {name: int(frame[f'k_{name}'].iloc[0]) for name in HEAT})
    data = pd.concat(frames, ignore_index=True)
    core = data.loc[data.case.isin(CORE)]
    coefficients = []
    scores = []
    for name, *options in MODELS:
        x = design(core, *options)
        beta = fit(x, core[LOS])
        coefficients.extend(dict(model=name, term=term, value=value) for term, value in beta.items())
        for case in CORE:
            test = core.case.eq(case)
            loo = fit(x.loc[~test], core.loc[~test, LOS])
            scores.append(score(case, name, 'matched_case_holdout', x.loc[test] @ loo - core.loc[test, LOS]))
        for case in (53, *EXTERNAL):
            test = data.loc[data.case.eq(case)]
            evaluation = 'combined_heat_holdout' if case == 53 else 'different_boundary_holdout'
            scores.append(score(case, name, evaluation, design(test, *options) @ beta - test[LOS]))
    scores.extend(validate_heat_transfers(data))

    out = REPO / 'results/femap_deformation/comparisons/internal_zy_c1_heat_campaign'
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(coefficients).to_csv(out / 'coefficients.csv', index=False)
    pd.DataFrame(scores).to_csv(out / 'holdout_metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out / 'case_inputs.csv', index=False)


if __name__ == '__main__':
    main()
