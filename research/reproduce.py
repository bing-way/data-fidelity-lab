"""Recompute selected published results and run influence checks (Python 3.10+)."""
import argparse
import csv
import hashlib
import io
import json
import math
from itertools import combinations, product
from pathlib import Path
from statistics import NormalDist, correlation, fmean, linear_regression, median, stdev


HERE = Path(__file__).resolve().parent


def read_table(name, nrows, digests):
    # Universal newlines make the content hashes identical for LF and CRLF checkouts.
    filename = name + ".csv"
    text = (HERE / filename).read_text(encoding="utf-8")
    digests[filename] = hashlib.sha256(text.encode()).hexdigest()
    rows = {}
    for key, *fields in list(csv.reader(io.StringIO(text)))[1:]:
        rows[key] = [float(f) if f else None for f in fields]
    if len(rows) != nrows:
        raise ValueError(f"Expected {nrows} distinct IDs in {filename}")
    return rows


def deletion_test(points, group, inverse=False):
    """Equal-weight OLS with intercept, enumerating all omissions of a fixed size."""
    def estimate(omit):
        x, y = zip(*(pair for key, pair in points.items() if key not in omit))
        slope = linear_regression(x, y).slope
        return 1 / slope if inverse else slope

    all_rows = estimate(())
    target = estimate(group)
    trials = [estimate(subset) for subset in combinations(points, len(group))]
    return {
        "full": all_rows,
        "omitted_ids": group,
        "without_group": target,
        "number_of_subsets": len(trials),
        "min": min(trials),
        "median": median(trials),
        "max": max(trials),
        "absolute_shift_at_least_as_large": sum(
            abs(t - all_rows) >= abs(target - all_rows) for t in trials
        ),
    }


def leavitt(rows):
    out = {"mean_amplitude_mag": fmean(r[1] - r[0] for r in rows.values())}
    x = [math.log10(r[2]) for r in rows.values()]
    longest = sorted(rows, key=lambda k: rows[k][2], reverse=True)[:3]
    for i, name in enumerate(("bright", "faint")):
        # Use -m so an increase in brightness has positive slope.
        y = [-r[i] for r in rows.values()]
        implied = [r[i + 3] - r[i] for r in rows.values()]
        errors = []
        for j, star in enumerate(rows):
            m, b = linear_regression(x[:j] + x[j+1:], implied[:j] + implied[j+1:])
            errors.append((abs(implied[j] - (m * x[j] + b)), star))
        errors.sort(reverse=True)
        out[name] = {
            "r2": correlation(x, y) ** 2,
            "log_period_on_brightness": linear_regression(y, x).slope,
            "inverse_slope_from_implied_line": 1 / linear_regression(x, implied).slope,
            "largest_held_out_line_error_mag": errors[0][0],
            "largest_error_star": errors[0][1],
            "second_largest_error_mag": errors[1][0],
            "inverse_slope_omit_three": deletion_test(dict(zip(rows, zip(x, y))), longest, True),
        }
    return out


def magnitudes(rows):
    vals = {k: row[-1] for k, row in rows.items() if row[-1] is not None}
    return {
        "n": len(vals),
        "mean": fmean(vals.values()),
        "range": max(vals.values()) - min(vals.values()),
        "brightest": min(vals, key=vals.get),
        "faintest": max(vals, key=vals.get),
    }


def hubble(first, second):
    corrected = {k: v - vs for k, (v, vs, *_) in second.items()}
    apparent_mean = fmean(r[-2] for r in second.values())
    velocity_mean = fmean(corrected.values())
    # The alternative calibrations are a sensitivity exercise. Page 172
    # reports the group distance but leaves the exact arithmetic unspecified.
    distances = {
        key: 10 ** ((apparent_mean - magnitude - 25) / 5)
        for key, magnitude in (("p169_reference", -15.2), ("table1_printed", -15.5))
    }
    deviations = {
        k: corrected[k] / 500 - r[2] for k, r in second.items()
        if r[2] is not None and not math.isclose(corrected[k] / 500, r[2])
    }
    points = {k: (r[0], r[1]) for k, r in first.items()}
    return {
        "table1_absolute_mag": magnitudes(first),
        "table2_absolute_mag": magnitudes(second),
        "table2_mean_apparent_mag": apparent_mean,
        "mean_corrected_velocity_kms": velocity_mean,
        "group_k_at_published_1_4_mpc": velocity_mean / 1.4,
        "group_distance_by_calibration_mpc": distances,
        "group_k_by_calibration": {k: velocity_mean / d for k, d in distances.items()},
        "mean_corrected_velocity_without_404": fmean(v for k, v in corrected.items() if k != "404"),
        "table2_corrected_over_500_minus_printed_mpc_nonzero": deviations,
        "raw_velocity_slope_omit_four": deletion_test(points, ["4382", "4472", "4486", "4649"]),
    }


def mixture(methods, percent=False, bound=None):
    # For positive x, z = (x - h) / sigma falls with h under either convention.
    # At fixed h it is monotone in e, so component CDF extrema occur at corners.
    offsets = (-0.5, 0.5) if bound else (0.0,)
    components = []
    for h, e in methods.values():
        corners = product((h + d for d in offsets), (e + d for d in offsets))
        components.append([NormalDist(m, s * m / 100 if percent else s) for m, s in corners])

    def cdf(x):
        # The lower quantile bound uses the upper CDF envelope and vice versa.
        extreme = min if bound == "upper" else max
        return fmean(extreme(d.cdf(x) for d in group) for group in components)

    def quantile(p):
        lo, hi = 0.0, 150.0
        if not cdf(lo) < p < cdf(hi):
            raise ValueError("Quantile falls outside the search interval")
        for _ in range(60):
            mid = (lo + hi) / 2
            if cdf(mid) < p:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    return {f"p{p}": quantile(p / 100) for p in (16, 50, 84)}


def lmc(rows, i):
    values, counts = zip(*((r[i], r[i+1]) for r in rows.values() if r[i] is not None))
    return {
        "methods": len(values),
        "mean_mag": fmean(values),
        "sample_sd": stdev(values),
        "sem": stdev(values) / math.sqrt(len(values)),
        "count_weighted_mean": math.fsum(x * n for x, n in zip(values, counts)) / sum(counts),
    }


def freedman(methods, moduli, overlap, first):
    ratios = {k: dz / first[k][0] for k, (_, dz) in overlap.items()}
    def mass(percent):
        components = [NormalDist(m, e * m / 100 if percent else e) for m, e in methods.values()]
        return fmean(d.cdf(75) - d.cdf(69) for d in components)

    return {
        "mixture_mass_69_to_75": {"absolute": mass(False), "percent": mass(True)},
        "unit_area_gaussians_absolute_sigma": mixture(methods),
        "unit_area_gaussians_percent_sigma": mixture(methods, percent=True),
        "rounding_bounds": {
            unit: {b: mixture(methods, percent, b) for b in ("lower", "upper")}
            for unit, percent in (("absolute", False), ("percent", True))
        },
        "absolute_sigma_median_omitting_one": {
            key: mixture({k: r for k, r in methods.items() if k != key})["p50"]
            for key in methods
        },
        "gibson": lmc(moduli, 0),
        "westerlund": lmc(moduli, 2),
        "overlap_dz_over_hubble": ratios,
        "median_dz_over_hubble": median(ratios.values()),
        "median_d0_over_hubble": median(d0 / first[k][0] for k, (d0, _) in overlap.items()),
    }


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(value, 6) if isinstance(value, float) else value


def reproduce():
    hashes = {}
    stars = read_table("leavitt", 25, hashes)
    first = read_table("hubble1", 24, hashes)
    second = read_table("hubble2", 22, hashes)
    overlap = read_table("freedman4_overlap", 7, hashes)
    methods = read_table("freedman12", 5, hashes)
    moduli = read_table("freedman13", 7, hashes)
    return rounded({
        "leavitt": leavitt(stars),
        "hubble": hubble(first, second),
        "freedman": freedman(methods, moduli, overlap, first),
        "sha256_lf": hashes,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare against the stored report")
    mode.add_argument("--write", action="store_true", help="replace the stored report")
    parser.add_argument("--verify-pdfs", type=Path, metavar="DIR", help="also check local PDF hashes")
    args = parser.parse_args()
    if args.verify_pdfs:
        sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
        for filename, spec in sources.items():
            digest = hashlib.sha256((args.verify_pdfs / filename).read_bytes()).hexdigest()
            if digest != spec["sha256"]:
                raise SystemExit(f"Source hash mismatch for {filename}")
    result = reproduce()
    report = HERE / "report.json"
    if args.check:
        if result != json.loads(report.read_text(encoding="utf-8")):
            raise SystemExit("Inputs or results differ from report.json")
        print("OK: 3 studies, 6 input hashes and stored results agree")
    elif args.write:
        report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
