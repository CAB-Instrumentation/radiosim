"""
Reference results, to know what a change in the model does to the numbers.

    python -m tests.reference             compare the model with the reference
    python -m tests.reference --update    accept the current model as reference

The reference is a snapshot of the model, NOT a validation of its values. Run
the comparison after each change; update the reference only when the change in
the numbers is the intended one, and commit it together with the change.

    summary.csv   one row per case, over all the pixels of the band
    curves.csv    a few pixels per case: electron rate and total transmission
"""

import argparse
import csv
import pathlib
import sys

import numpy as np

from .headless import FCU_LAMP, SKY_LAMP, HeadlessSim, make_config, make_params

DIR     = pathlib.Path(__file__).parent / 'reference'
SAMPLES = 21
RTOL    = 1e-6

GRATINGS = ['LR1', 'LR2', 'MR1', 'MR2', 'MR3', 'MR4']
SCALES   = {'MCAO': [(25, 25), (6, 6)], 'SCAO': [(25, 25), (6, 6)], 'HCAO': [(3.9, 3.9)]}

# One source per optical path, in all the configurations
PATH_LAMPS  = ['HES100W', FCU_LAMP, SKY_LAMP]

# Other calibration lamps, in one configuration per grating
OTHER_LAMPS = ['HES50W', 'Black body', 'Argon arc lamp', 'Neon arc lamp']

KEYS    = ['lamp', 'grating', 'aomode', 'scale']
SUMMARY = ['R', 'wl_min_um', 'wl_max_um', 'pixels', 'mean_e_s', 'median_e_s',
           'peak_e_s', 'mean_transmission', 't_sat_s']
CURVES  = ['wl_um', 'e_s', 'transmission']


def cases():
    for lamp in PATH_LAMPS:
        for grating in GRATINGS:
            for aomode in SCALES:
                for scale in SCALES[aomode]:
                    yield lamp, grating, aomode, scale
    for lamp in OTHER_LAMPS:
        for grating in GRATINGS:
            yield lamp, grating, 'MCAO', (25, 25)


def run_case(params, lamp, grating, aomode, scale):
    sim    = HeadlessSim(params)
    config = make_config(params, lamp, grating, aomode, scale)

    wl, rate = sim.run(config)
    transmission = sim.make_current_response().get_t_matrix(wl * 1e-6)
    t_sat = sim.detsim.getMaxTexp(wl = wl * 1e-6, count_limit = config.saturation)[0]
    _, _, R, wl_min, wl_max, _ = params.get_grating(grating)

    summary = [R, wl_min * 1e6, wl_max * 1e6, len(wl), rate.mean(),
               np.median(rate), rate.max(), transmission.mean(), t_sat]
    pick = np.linspace(0, len(wl) - 1, SAMPLES).round().astype(int)
    curve = np.column_stack([wl[pick], rate[pick], transmission[pick]])

    return dict(zip(SUMMARY, map(float, summary))), curve


def compute():
    params  = make_params()
    results = {}
    for lamp, grating, aomode, scale in cases():
        key = (lamp, grating, aomode, f'{scale[0]}x{scale[1]}')
        results[key] = run_case(params, lamp, grating, aomode, scale)
    return results


def save(results):
    def write(name, columns, rows):
        with open(DIR / name, 'w', newline = '') as fp:
            writer = csv.writer(fp, lineterminator = '\n')
            writer.writerow(KEYS + columns)
            writer.writerows(rows)

    fmt = lambda values: [f'{v:.10g}' for v in values]
    DIR.mkdir(exist_ok = True)
    write('summary.csv', SUMMARY,
          (list(key) + fmt(s.values()) for key, (s, _) in results.items()))
    write('curves.csv', CURVES,
          (list(key) + fmt(row) for key, (_, c) in results.items() for row in c))


def load():
    def read(name):
        with open(DIR / name, newline = '') as fp:
            for row in csv.DictReader(fp):
                yield tuple(row[k] for k in KEYS), row

    summaries = {k: {c: float(r[c]) for c in SUMMARY} for k, r in read('summary.csv')}
    curves    = {}
    for key, row in read('curves.csv'):
        curves.setdefault(key, []).append([float(row[c]) for c in CURVES])

    return {k: (summaries[k], np.array(curves[k])) for k in summaries}


def same(new, old, scale = 0.):
    """Equal within RTOL. scale: peak of the curve, to ignore its noise floor"""
    return np.abs(new - old) <= RTOL * np.abs(old) + RTOL * 1e-3 * scale


def differences(results, reference):
    """Differences by case: {case: [description, ...]}"""
    diffs = {}
    for key in reference.keys() | results.keys():
        if key not in results or key not in reference:
            diffs[key] = ['new case' if key in results else 'missing case']
            continue

        (new, new_curve), (old, old_curve) = results[key], reference[key]
        found = []
        for name in SUMMARY:
            if not same(new[name], old[name]):
                change = f' ({100 * (new[name] / old[name] - 1):+.3g} %)' if old[name] else ''
                found.append(f'{name}: {old[name]:.5g} -> {new[name]:.5g}{change}')

        if new_curve.shape != old_curve.shape:
            found.append('curve sampled differently')
        else:
            for i, name in enumerate(CURVES):
                bad = ~same(new_curve[:, i], old_curve[:, i], np.abs(old_curve[:, i]).max())
                if bad.any():
                    found.append(f'{name}: differs in {bad.sum()} of {len(bad)} samples')
        if found:
            diffs[key] = found
    return diffs


def report(diffs):
    lines = []
    for key in sorted(diffs):
        lines.append(' | '.join(key))
        lines.extend('    ' + text for text in diffs[key])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description = 'Compare the model with the reference results')
    parser.add_argument('--update', action = 'store_true', help = 'accept the current model as reference')
    args = parser.parse_args()

    results = compute()
    if (DIR / 'summary.csv').exists():
        diffs = differences(results, load())
        if diffs:
            print(report(diffs))
        print(f'{len(diffs)} of {len(results)} cases differ from the reference')
    else:
        diffs = {}
        print('There is no reference yet')

    if args.update:
        save(results)
        print(f'Reference updated: {DIR}')
        return 0
    return 1 if diffs else 0


if __name__ == '__main__':
    sys.exit(main())
