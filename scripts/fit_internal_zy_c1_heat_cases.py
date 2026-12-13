"""Validate the internal_zy_c1 rib-temperature model on the heat case campaign."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from fit_internal_zy_face_pair import REPO, face_centers, load_spec, panel_point, parse_sinda_nodes, _bilinear_surface
from src.spacecraft_model.femap.map_temperatures import _on_surface
from src.spacecraft_model.joints import plan_thermal
from src.thermal_desktop.create_td_cases import power_mode_flags


MODEL = 'internal_zy_c1'
HEAT = ('PROP', 'PCDU', 'BAT', 'OBC', 'TX', 'RW', 'GYRO')
CORE = (8, 16, 18, 19, *range(27, 53))
EXTERNAL = (4, 10, 11, 12, 13, 14, 15, 25)
ALL_CASES = (*CORE, 53, *EXTERNAL, 5, 9, 26)
DIRECTION_TESTS = {
    5: (6, 20, 21, 57, 58),
    9: (17, 23, 24, 59, 60),
    26: (54, 55, 56, *range(61, 67)),
}
DIRECTION_CASES = tuple(case for cases in DIRECTION_TESTS.values() for case in cases)
OBLIQUE_CASES = (26, *DIRECTION_TESTS[26])
SIDES = ('PY', 'MY')
LOS = 'far_field_los_angle_y_urad'
X_SIDES = ('PX', 'MX')
X_CASES = tuple(case for anchor in (5, 9) for case in (anchor, *DIRECTION_TESTS[anchor]))
MODELS = (
    ('wall_only', False, True, 'shared', False),
    ('rib_no_heat_flags', True, True, 'none', False),
    ('rib_all_shared', True, False, 'shared', False),
    ('rib_side_b0', True, True, 'shared', False),
    ('rib_side_b0_k', True, True, 'side', False),
    ('rib_side_all', True, True, 'side', True),
)


def read_case(row, spec, centers, *, axis='y', pz_probes=()):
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
    if number in OBLIQUE_CASES:
        px = tuple(float(symbols[f'PX_{term}']) for term in ('alpha', 'ips'))
        if px != (0.5, 0.5) or optics != (0.5, 0.5, 0.974, 0.92):
            raise ValueError(f'TD coatings differ from the PX-PY oblique condition: {case}')

    sides = SIDES if axis == 'y' else X_SIDES
    los_column = f'far_field_los_angle_{axis}_urad'
    samples = []
    for time, nodes in parse_sinda_nodes(transient / f'{case}.out'):
        plus, minus = (center_temperature(spec, centers[f'PANEL_{side}'], nodes) for side in sides)
        difference = plus - minus
        sample = (round(time, 2), difference)
        if axis == 'y':
            rib = nodes['PANEL_INT_Y', 13]
            sample += (rib - (minus + 0.425 / 0.60 * difference),)
        if pz_probes:
            pz_plus, pz_minus = (sample_probe(spec, probe, nodes) for probe in pz_probes)
            sample += (pz_plus - pz_minus,)
        samples.append(sample)
    columns = ['time_s', 'a', 'c'] if axis == 'y' else ['time_s', 'a']
    if pz_probes:
        columns.append(f'd_PZ_{axis}')
    temps = pd.DataFrame(samples, columns=columns)
    case_dir = REPO / 'results/femap_deformation' / MODEL / case
    los = pd.read_csv(case_dir / 'los_angles.csv', usecols=['time_s', los_column])
    los['time_s'] = los.time_s.round(2)
    frame = los.merge(temps, on='time_s', validate='one_to_one')
    if not len(frame) == len(los) == len(temps) or not np.isfinite(frame.to_numpy()).all():
        raise ValueError(f'Temperature and LOS series differ: {case}')
    if number in CORE or number in (26, 53, *DIRECTION_CASES) or axis == 'x':
        if len(frame) != 301 or not np.allclose(frame.time_s, np.arange(301) * 60.52, atol=0.05, rtol=0):
            raise ValueError(f'Expected three complete COLD orbits: {case}')
    frame = frame.assign(**{f'k_{name}': flags[name] for name in HEAT})
    return frame.assign(case=number, sun=row.sun_direction_body), optics


def center_temperature(spec, center, nodes):
    panel, surfaces = center
    return sample_probe(spec, (panel, surfaces, panel_point(panel, 0.5, 0.5)), nodes)


def sample_probe(spec, probe, nodes):
    panel, surfaces, xyz = probe
    return np.mean([_bilinear_surface(spec, panel, surface, nodes, xyz) for surface in surfaces])


def panel_probes(panel, surfaces, locations):
    probes = []
    for u, v in locations:
        xyz = panel_point(panel, u, v)
        pieces = [surface for surface in surfaces if _on_surface(panel, surface, xyz)]
        if not pieces:
            raise ValueError(f'Temperature probe is outside the panel: {xyz}')
        probes.append((panel, pieces, xyz))
    return probes


def design(frame, rib, side_intercept, heat, side_slopes, *, sides=SIDES):
    columns = {}
    for side in sides if side_intercept else ('',):
        columns[f'b0_{side}' if side else 'b0'] = frame.sun.eq(side).astype(float) if side else np.ones(len(frame))
    for term in ('a', 'c') if rib else ('a',):
        if side_slopes:
            for side in sides:
                columns[f'{term}_{side}'] = frame[term] * frame.sun.eq(side)
        else:
            columns[term] = frame[term]
    if heat != 'none':
        for name in HEAT:
            term = f'k_{name}'
            if heat == 'side':
                for side in sides:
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


def validate_direction_transfers(data, coefficients):
    # Calibrate only the intercept on each existing all-ON case.
    output = []
    for model in ('wall_only', 'rib_side_b0'):
        terms = coefficients.loc[coefficients.model.eq(model)].set_index('term').value
        terms = terms.loc[~terms.index.str.startswith('b0')]
        for anchor, cases in DIRECTION_TESTS.items():
            reference = data.loc[data.case.eq(anchor)]
            b0 = (reference[LOS] - reference[terms.index] @ terms).mean()
            for case in cases:
                test = data.loc[data.case.eq(case)]
                residual = test[terms.index] @ terms + b0 - test[LOS]
                off = [name for name in HEAT if not test[f'k_{name}'].iloc[0]]
                row = score(case, model, 'fixed_coefficients', residual)
                output.append(row | dict(anchor=f'{anchor:02d}', sun=test.sun.iloc[0],
                                         off=';'.join(off), b0_urad=b0))
    return pd.DataFrame(output)


def validate_x_wall_only(data, out):
    data = data.loc[data.case.isin(X_CASES)]
    y = data['far_field_los_angle_x_urad']
    models = (
        ('shared_a_b0', False, False, False),
        ('shared_a_side_b0', True, False, False),
        ('side_a_b0', True, True, False),
        ('shared_a_side_b0_heat', True, False, True),
        ('side_a_b0_heat', True, True, True),
    )
    heat_terms = [f'k_{name}' for name in HEAT if data[f'k_{name}'].nunique() > 1]
    coefficients = []
    scores = []
    for model, side_intercept, side_slopes, with_heat in models:
        x = design(data, False, side_intercept, 'none', side_slopes, sides=X_SIDES)
        if with_heat:
            x = x.join(data[heat_terms])
        beta = fit(x, y)
        coefficients.extend(dict(model=model, term=term, value=value) for term, value in beta.items())
        for case in X_CASES:
            test = data.case.eq(case)
            loo = fit(x.loc[~test], y.loc[~test])
            residual = x.loc[test] @ loo - y.loc[test]
            result = score(case, model, 'x_case_holdout', residual)
            scores.append(result | dict(sun=data.loc[test, 'sun'].iloc[0]))
    pd.DataFrame(coefficients).to_csv(out / 'x_wall_coefficients.csv', index=False)
    pd.DataFrame(scores).to_csv(out / 'x_wall_holdout_metrics.csv', index=False)


def validate_x_zero_b0(data, out):
    y = data['far_field_los_angle_x_urad']
    px_mx = data.case.isin(X_CASES)
    oblique = data.case.isin(OBLIQUE_CASES)
    coefficients = []
    scores = []
    for training, train in (('px_mx', px_mx), ('all_direct', px_mx | data.case.isin(CORE))):
        flags = [f'k_{name}' for name in HEAT]
        varied = [term for term in flags if data.loc[train, term].nunique() > 1]
        fixed = [term for term in flags if term not in varied]
        # An OFF switch for a device that was always ON in training cannot be scored as a transfer.
        compatible = data[fixed].eq(data.loc[train, fixed].iloc[0]).all(axis=1)
        for model, thermal in (('zero_b0', ['a']), ('zero_b0_pz_gradient', ['a', 'd_PZ_x'])):
            x = data[[*thermal, *varied]]
            beta = fit(x.loc[train], y.loc[train])
            coefficients.extend(dict(training=training, model=model, term=term, value=value)
                                for term, value in beta.items())
            for case in X_CASES:
                test = data.case.eq(case)
                loo = fit(x.loc[train & ~test], y.loc[train & ~test])
                result = score(case, model, 'x_case_holdout', x.loc[test] @ loo - y.loc[test])
                scores.append(result | dict(training=training))
            for case, test in data.loc[oblique & compatible].groupby('case'):
                index = test.index
                result = score(case, model, 'oblique_direction_holdout', x.loc[index] @ beta - y.loc[index])
                scores.append(result | dict(training=training))
    pd.DataFrame(coefficients).to_csv(out / 'x_zero_b0_coefficients.csv', index=False)
    pd.DataFrame(scores).to_csv(out / 'x_zero_b0_metrics.csv', index=False)


def validate_oblique_wall_gradient(data, out):
    train = data.loc[data.case.isin(CORE)]
    assert len(train) == len(CORE) * 301
    scores = []
    coefficients = []
    base = ['a', 'c', *(f'k_{name}' for name in HEAT)]
    for model, terms in (('zero_b0', base), ('zero_b0_pz_gradient', [*base, 'd_PZ_y'])):
        beta = fit(train[terms], train[LOS])
        coefficients.extend(dict(model=model, term=term, value=value) for term, value in beta.items())
        for case in OBLIQUE_CASES:
            test = data.loc[data.case.eq(case)]
            residual = test[terms] @ beta - test[LOS]
            scores.append(score(case, model, 'oblique_direction_holdout', residual))
    pd.DataFrame(coefficients).to_csv(out / 'oblique_zero_b0_coefficients.csv', index=False)
    pd.DataFrame(scores).to_csv(out / 'oblique_zero_b0_metrics.csv', index=False)


def validate_both_axes_direct(x_data, y_data, out):
    cases = (*X_CASES, *CORE)
    heat_terms = [f'k_{name}' for name in HEAT]
    scores = []
    for axis, data, training_cases, temperature_terms in (
        ('x', x_data, cases, ['a', 'd_PZ_x']),
        ('y', y_data, CORE, ['a', 'c', 'd_PZ_y']),
    ):
        y = data[f'far_field_los_angle_{axis}_urad']
        x = data[[*temperature_terms, *heat_terms]]
        train = data.case.isin(training_cases)
        for case in cases:
            test = data.case.eq(case)
            calibration = train & ~test
            beta = fit(x.loc[calibration], y.loc[calibration])
            residual = x.loc[test] @ beta - y.loc[test]
            result = score(case, 'zero_b0_pz_gradient', 'direct_case_holdout', residual)
            scores.append(result | dict(axis=axis, sun=data.loc[test, 'sun'].iloc[0],
                                        training_cases=data.loc[calibration, 'case'].nunique()))
    result = pd.DataFrame(scores)
    result.to_csv(out / 'both_axes_direct_metrics.csv', index=False)
    summary = result.groupby(['sun', 'axis']).rmse_urad.agg(cases='count', mean_rmse_urad='mean')
    summary.to_csv(out / 'both_axes_direct_summary.csv')


def main():
    spec = load_spec(REPO / 'inputs/spacecraft_models' / f'{MODEL}.yaml')
    matrix = pd.read_excel(REPO / 'cases/case_matrix.xlsx', sheet_name='case_matrix')
    matrix['case'] = matrix.case_id.str[:2].astype(int)
    centers = face_centers(spec)
    pz_panel, _ = centers['PANEL_PZ']
    pz_surfaces = [surface for surface in plan_thermal(spec).surfaces if surface.panel == 'PANEL_PZ']
    pz_probes = panel_probes(pz_panel, pz_surfaces, ((0.5, 0.75), (0.5, 0.25)))
    frames = []
    audit = []
    for case in sorted((*ALL_CASES, *DIRECTION_CASES)):
        row, = matrix.loc[matrix.case.eq(case)].itertuples(index=False)
        frame, optics = read_case(row, spec, centers, pz_probes=pz_probes)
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
    coefficients = pd.DataFrame(coefficients)
    coefficients.to_csv(out / 'coefficients.csv', index=False)
    pd.DataFrame(scores).to_csv(out / 'holdout_metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out / 'case_inputs.csv', index=False)
    validate_direction_transfers(data, coefficients).to_csv(out / 'direction_transfer_metrics.csv', index=False)
    validate_oblique_wall_gradient(data, out)
    pz_x_probes = panel_probes(pz_panel, pz_surfaces, ((0.75, 0.5), (0.25, 0.5)))
    x_frames = []
    for case in (*X_CASES, *CORE, *OBLIQUE_CASES):
        row, = matrix.loc[matrix.case.eq(case)].itertuples(index=False)
        frame, _ = read_case(row, spec, centers, axis='x', pz_probes=pz_x_probes)
        x_frames.append(frame)
    x_data = pd.concat(x_frames, ignore_index=True)
    validate_x_wall_only(x_data, out)
    validate_x_zero_b0(x_data, out)
    validate_both_axes_direct(x_data, data, out)


if __name__ == '__main__':
    main()
