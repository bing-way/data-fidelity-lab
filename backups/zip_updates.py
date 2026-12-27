"""Install two generated ZIPs with the Windows tar utility, then restore both versions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo

from roundtrip import Repository, TOOLS, manifest

PRESERVED = "stations.csv"
CONTROL = "updated.csv"


def install(work, tar, gen):
    # Many build tools normalize member times, e.g. for reproducible archives.
    archive = work / f"release-{gen}.zip"
    payload = f"station,stock\nA01,{120 + gen}\n".encode("ascii")
    with ZipFile(archive, "x") as z:
        for name in (PRESERVED, CONTROL):
            date = (2024, 1, 1 + (gen if name == CONTROL else 0), 12, 0, 0)
            z.writestr(ZipInfo(name, date), payload)
    source = work / "source"
    subprocess.run([str(tar), "-xf", str(archive), "-C", str(source)], cwd=work,
                   check=True, timeout=30, capture_output=True)
    assert all((source / name).read_bytes() == payload for name in (PRESERVED, CONTROL))
    return {path.name: path.stat() for path in source.iterdir()}


def run(work, tools, tar, reread):
    src = work / "source"
    src.mkdir()
    repos = [Repository(name, exe, work, reread) for name, exe in tools.items()]
    history, stats = [], []
    for gen in (0, 1):
        stats.append(install(work, tar, gen))
        history.append(manifest(src))
        assert sorted(history[gen][0]) == sorted([PRESERVED, CONTROL])
        for repo in repos:
            repo.snapshot()
    metadata = {
        name: {field: getattr(stats[0][name], field) == getattr(stats[1][name], field)
               for field in ("st_size", "st_mtime_ns", "st_ino", "st_birthtime_ns")}
        for name in (PRESERVED, CONTROL)
    }
    assert metadata[PRESERVED]["st_size"] and metadata[PRESERVED]["st_mtime_ns"]
    assert metadata[CONTROL]["st_size"] and not metadata[CONTROL]["st_mtime_ns"]
    assert history[0][0][PRESERVED] != history[1][0][PRESERVED]
    return {"same_metadata": metadata, "results": {
        repo.tool: [
            repo.compare(gen, history[gen], {PRESERVED}, history[0][0])
            for gen in (1, 0)
        ] for repo in repos
    }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if os.name != "nt" or not __debug__ or not hasattr(os.stat_result, "st_birthtime_ns"):
        parser.error("Requires Windows, Python 3.12+ and assertions")
    root = args.bin_dir.resolve(strict=True)
    tools = {name: (root / (name + ".exe")).resolve(strict=True) for name in TOOLS}
    assert all(exe.parent == root for exe in tools.values())
    tar = (Path(os.environ["SystemRoot"]) / "System32" / "tar.exe").resolve(strict=True)
    scratch = args.scratch.resolve(strict=True)
    version = subprocess.check_output([str(tar), "--version"], text=True, timeout=10).strip()
    report = {
        "platform": platform.system(), "python": platform.python_version(), "tar": version,
        "executables_sha256": {
            name: hashlib.sha256(exe.read_bytes()).hexdigest() for name, exe in tools.items()
        },
    }
    for arm, reread in (("ordinary", False), ("reread", True)):
        with tempfile.TemporaryDirectory(prefix="zip-backup-", dir=scratch) as tmp:
            work = Path(tmp).resolve()
            assert work.parent == scratch and work.name.startswith("zip-backup-")
            report[arm] = run(work, tools, tar, reread)
    if args.check:
        saved = json.loads(Path(__file__).with_name("zip-results.json").read_text("utf-8"))
        for key in ("ordinary", "reread"):
            assert report[key] == saved[key], f"{key} differs from the recorded result"
        print("Reproduced both ZIP installation results")
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
