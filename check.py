"""Offline checks of the recorded results. Use the study runners to repeat measurements."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def read(study, name="results.json"):
    return json.loads((ROOT / study / name).read_text("utf8"))


def execute(*args):
    subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT, check=True)


def dates():
    b = read("backlog")
    counts = Counter()
    for suite in ("calendar_dates", "durations", "iso_weeks"):
        for group in b[suite].values():
            counts.update(group)
    assert counts.total() == b["cases"] == b["adapter_checks_passed"] == 201564
    assert sum(counts[k] for k in ("invalid_accepted", "valid_wrong", "valid_rejected", "wrong")) == 23353
    t = read("time")
    for group in ("gap", "fold"):
        total = Counter()
        for zone in t["zones"].values():
            total.update(zone[group])
        assert dict(total) == t["totals"][group]
        assert total["rules"] == 500 and total["guarded_mismatches"] == 0
    assert t["totals"]["gap"]["rules_with_repeated_utc"] == 500
    assert t["epoch"]["mismatches"] == t["calendar"]["mismatched_rules"] == 0
    assert sum(z["utc_midnights"] for z in t["zones"].values()) == t["totals"]["utc_midnights"]
    print("Dates: counts agree across groups and time zones")


def preview():
    data = read("preview")
    for trial in data.values():
        for field in ("byGap", "byMode", "byChunkSize"):
            total = Counter()
            for group in trial[field].values():
                total.update(group)
            assert dict(total) == trial["all"]
        assert trial["all"]["cases"] == 10368
        assert trial["noLimit"]["cases"] == 2592 and trial["noLimit"]["failedEitherContract"] == 0
        assert sum(group["cases"] for group in trial["streams"].values()) == 400
    assert data["pr1240"]["all"]["wrongRows"] == 331
    assert data["pr1150"]["streams"]["duplexAtOrOverLimit"]["missingFinish"] == 88
    candidate = data["candidate"]
    assert candidate["all"]["failedEitherContract"] == 0
    assert not any(s["failedAny"] for s in candidate["streams"].values())
    print("Preview: the three breakdowns agree for all four variants")


def documents():
    data = read("documents")
    for mode, result in data["totals"].items():
        counts = Counter()
        for group in data["strata"][mode].values():
            counts.update(group)
        assert sorted(counts.items()) == sorted(
            (k, v) for k, v in result.items() if k != "pairs_changed_text")
        assert counts["pages"] == data["pairs_rendered_identically"] * 2 == 512
        assert counts["numbers_present"] == counts["slots"] == 15360
        assert sum(counts[k] for k in ("right", "other_row", "other_column", "unassigned", "unknown")) == 15360
    assert sum(data["markitdown_pipe_consumer"].values()) == 15360
    print("Documents: individual layout totals match all modes")
    execute("documents/test_scoring.py")


def backups():
    a, b = (read("backups", "paired-" + mode + ".json") for mode in ("default", "reread"))
    z = read("backups", "zip-results.json")
    assert a["executables_sha256"] == b["executables_sha256"] == z["executables_sha256"]
    assert not a["reread"] and b["reread"]
    for name in ("restic", "kopia", "rustic"):
        for group, count in ((a, 100), (b, 0), (z["ordinary"], int(name != "rustic")), (z["reread"], 0)):
            one, zero = group["results"][name]
            assert (one["generation"], zero["generation"]) == (1, 0)
            for row, expected in ((one, count), (zero, 0)):
                assert row["different_bytes"] == row["in_preserved_group"] == expected
                assert row["different_matching_initial"] == expected
                assert all(row[k] == 0 for k in ("missing", "extra", "missing_dirs", "extra_dirs"))
    long_run = read("backups", "ten-snapshots.json")
    assert long_run["files_per_snapshot"] == 10000 and long_run["snapshots"] == 10
    assert set(long_run["results"]) == set(a["results"])
    for rows in long_run["results"].values():
        assert [r["generation"] for r in rows] == list(range(9, -1, -1))
        for row in rows:
            assert row["paths"] == 10000
            assert row["different_bytes"] == row["in_preserved_group"] == (100 if row["generation"] else 0)
            assert all(row[k] == 0 for k in ("missing", "extra", "missing_dirs", "extra_dirs"))
    print("Backups: 30 large restores, paired controls and ZIP outcomes agree with the reports")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the checks")
    dates()
    preview()
    documents()
    backups()
    execute("research/reproduce.py", "--check")
    execute("-m", "unittest", "discover", "-s", "research")
    print("Offline checks passed. These checks do not run external tools or parsers.")
