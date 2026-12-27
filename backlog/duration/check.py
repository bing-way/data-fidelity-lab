"""Run the upstream tests and a narrow candidate in a disposable source tree."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
SDIST = "d7295ff14fdc0f92f662100bfb6c551d160ca090f2939f1ec5b9794265c03f06"
PATCHED = "bf6ed7ffaee9018f649c8f5f296b6db97ab605a159e88f1e705c7dc68385355c"


def stage(archive, root):
    # Copy Python files from a pinned archive. Never install or edit a package.
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SDIST:
            raise ValueError("Expected the official python-dateutil 4.0.0 source archive")
        stream.seek(0)
        with tarfile.open(fileobj=stream) as source:
            for entry in source:
                if not entry.isfile() or not entry.name.endswith(".py"):
                    continue
                name = entry.name.removeprefix("python_dateutil-4.0.0/")
                if name.startswith("src/dateutil/"):
                    name = name.removeprefix("src/")
                elif name not in {"tests/__init__.py", "tests/_common.py",
                                  "tests/conftest.py", "tests/test_relativedelta.py"}:
                    continue
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.extractfile(entry).read())


def apply_candidate(source):
    # A single, exact unified diff hunk. Both the old text and output must match.
    lines = (HERE / "integer-scale.patch").read_text("utf-8").splitlines(True)[3:]
    old = "".join(line[1:] for line in lines if line.startswith((" ", "-")))
    new = "".join(line[1:] for line in lines if line.startswith((" ", "+")))
    if source.count(old) != 1:
        raise ValueError("Unexpected relativedelta implementation")
    data = source.replace(old, new).encode("utf-8")
    if hashlib.sha256(data).hexdigest() != PATCHED:
        raise ValueError("Unexpected candidate source")
    return data


def run(root, *paths):
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="",
               PYTHONPATH="", PYTHONNOUSERSITE="1")
    subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "--basetemp", str(root / "pytest-tmp"), *paths],
                   cwd=root, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="python_dateutil-4.0.0.tar.gz")
    args = parser.parse_args()
    upstream = "tests/test_relativedelta.py"
    with tempfile.TemporaryDirectory(prefix="dateutil-duration-") as temp:
        root = Path(temp)
        stage(args.archive, root)
        module = root / "dateutil" / "relativedelta.py"
        print("Original upstream suite", flush=True)
        run(root, upstream)
        (module.parent / "_baseline.py").write_bytes(module.read_bytes())
        module.write_bytes(apply_candidate(module.read_text("utf-8")))
        (root / "checks.py").write_bytes((HERE / "checks.py").read_bytes())
        print("Patched upstream suite and local checks", flush=True)
        run(root, upstream, "checks.py")


if __name__ == "__main__":
    main()
