"""Compare a fresh roundtrip.py report with the saved results for that workload."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINES = {(300, 2, False): "paired-default.json",
             (300, 2, True): "paired-reread.json",
             (10000, 10, False): "ten-snapshots.json"}
TOOLS = ("restic", "kopia", "rustic")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fingerprint(report):
    return report["files_per_snapshot"], report["snapshots"], report.get("reread", False)


def inspect(report, baseline):
    size, rounds, reread = fingerprint(report)
    if fingerprint(baseline) != (size, rounds, reread):
        raise ValueError("Baseline uses a different workload")
    if set(report["results"]) != set(TOOLS):
        raise ValueError("This comparison expects all three tools")
    for name in TOOLS:
        actual = report["results"][name]
        expected = baseline["results"][name]
        if [r["generation"] for r in actual] != list(reversed(range(rounds))):
            raise ValueError("Missing or out-of-order restore for " + name)
        for r, reference in zip(actual, expected, strict=True):
            if r["paths"] != size or not 0 <= r["in_preserved_group"] <= min(100, r["different_bytes"]):
                raise ValueError("Inconsistent manifest counts")
            for key, value in reference.items():
                if r[key] != value:
                    raise ValueError(f"{name} generation {r['generation']} {key} changed to {r[key]}")
        changed = sum(r["different_bytes"] for r in actual)
        affected = sum(r["in_preserved_group"] for r in actual)
        print(f"{name:6}  {size} files x {rounds} snapshots  reread={reread!s:5}  "
              f"differences={changed}  in preserved group={affected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="*", help="fresh JSON reports to check")
    args = parser.parse_args()
    for path in args.reports or [HERE / name for name in BASELINES.values()]:
        report = read(path)
        workload = fingerprint(report)
        if workload not in BASELINES:
            parser.error(f"No baseline for {workload}")
        baseline = read(HERE / BASELINES[workload])
        if args.reports and report.get("executables_sha256") != read(HERE / "paired-default.json")["executables_sha256"]:
            print("Note: executable digests differ or are missing. Comparing measurements only.")
        inspect(report, baseline)


if __name__ == "__main__":
    main()
