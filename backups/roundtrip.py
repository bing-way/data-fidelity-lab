"""Synthetic backup/restore exercise. Never takes a real data source."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import platform
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

TOOLS = ("restic", "kopia", "rustic")
EPOCH = 1700000000
LABELS = ("数据", "東京", "서울", "é", "e\u0301", "📚", "notes 2020", "7[1]")


def content(i, v):
    if i >= 300 and i % 31 == 0:
        return b""
    return f"record={i:06} generation={v:02}\n".encode() + bytes(range(i % 251))


def write_file(root, rel, data, stamp):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (stamp, stamp))
    assert path.stat().st_mtime_ns == stamp * 10**9


def update(src, files, generation, size):
    if generation == 0:
        for i in range(size):
            rel = f"batch-{i//100:03}/{LABELS[i%8]}/item-{i:05}.bin"
            write_file(src, rel, content(i, 0), EPOCH)
            files[i] = rel
        for name in ("empty-folder", "子目录/空", "é/empty", "e\u0301/empty"):
            (src / name).mkdir(parents=True)
        return
    for i in range(250):
        rel = files[i]
        if i < 100:  # Changed bytes, identical size and mtime
            previous = (src / rel).read_bytes()
            data = content(i, generation)
            assert previous != data and len(previous) == len(data)
            write_file(src, rel, data, EPOCH)
        elif i < 200:  # Ordinary edits with a changed mtime
            write_file(src, rel, content(i, generation), EPOCH + generation * 60)
        elif i < 225:
            new = f"renamed/gen-{generation:02}/note-{i}.txt"
            (src / new).parent.mkdir(parents=True, exist_ok=True)
            (src / rel).rename(src / new)
            files[i] = new
        else:
            (src / rel).unlink()
            new = f"added/gen-{generation:02}/copy-{i}.bin"
            write_file(src, new, content(i, generation), EPOCH + generation * 60)
            files[i] = new


def manifest(root):
    hashes, folders = {}, set()
    for base, dirs, files in os.walk(root, onerror=raise_io):
        path = Path(base)
        for name in dirs:
            folders.add((path / name).relative_to(root).as_posix())
        for name in files:
            p = path / name
            hashes[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes, folders


def raise_io(error):
    raise error


class Repository:
    def __init__(self, tool, exe, work, reread):
        self.tool = tool
        self.reread = reread
        self.src = work / "source"
        self.root = work / tool
        self.root.mkdir()
        self.exe = str(exe)
        self.repo = str(self.root / "repo")
        self.ids = []
        # No ambient backup credentials, remote destinations or inherited profiles.
        safe = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "LANG", "LC_ALL", "PATHEXT"}
        self.env = {k: v for k, v in os.environ.items() if k.upper() in safe}
        for key in ("USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            self.env[key] = str(self.root)
        self.env[tool.upper() + "_PASSWORD"] = secrets.token_hex(24)
        if tool == "kopia":
            self.env.update(KOPIA_CHECK_FOR_UPDATES="false",
                            KOPIA_CONFIG_PATH=str(self.root / "config"),
                            KOPIA_CACHE_DIRECTORY=str(self.root / "cache"))
            self.opts = ["--no-progress", "--disable-file-logging"]
            self.call("repository", "create", "filesystem", "--path=" + self.repo,
                      "--no-persist-credentials", "--no-use-credential-manager", "--no-check-for-updates")
        else:
            self.opts = ["--no-cache", "-r", self.repo]
            if tool == "rustic":
                self.opts.append("--no-progress")
            self.call("init")

    def call(self, *args):
        result = subprocess.run([self.exe, *self.opts, *args], cwd=self.src, env=self.env,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                encoding="utf8", errors="replace", timeout=600)
        if result.returncode:
            raise RuntimeError(f"{self.tool} {args[0]} failed ({result.returncode}): {result.stderr[-700:]}")
        return result.stdout

    def snapshot(self):
        if self.tool == "kopia":
            flags = ["--force-hash=100"] if self.reread else []
            data = json.loads(self.call("snapshot", "create", *flags, "--json", "."))
            assert data["rootEntry"]["summ"]["numFailed"] == 0
            key = data["rootEntry"]["obj"]
        else:
            flags = ["--force"] if self.reread else []
            out = self.call("backup", *flags, "--json", ".")
            key = (json.loads(out.strip().splitlines()[-1])["snapshot_id"]
                   if self.tool == "restic" else json.loads(out)["id"])
        assert key and key not in self.ids
        self.ids.append(key)

    def compare(self, generation, expected, active, original):
        key = self.ids[generation]
        with tempfile.TemporaryDirectory(prefix="restore-", dir=self.root) as tmp:
            out = Path(tmp) / "fresh"
            assert not out.exists() and out.resolve().is_relative_to(self.root)
            if self.tool == "kopia":
                self.call("snapshot", "restore", key, str(out))
            elif self.tool == "rustic":
                self.call("restore", key, str(out))
            else:
                self.call("restore", key, "--target", str(out))
            actual, dirs = manifest(out)
        wanted, wanted_dirs = expected
        different = sorted(k for k in wanted.keys() & actual.keys() if wanted[k] != actual[k])
        missing, extra = wanted.keys() - actual.keys(), actual.keys() - wanted.keys()
        return dict(generation=generation, paths=len(wanted), missing=len(missing), extra=len(extra),
                    missing_dirs=len(wanted_dirs - dirs), extra_dirs=len(dirs - wanted_dirs),
                    different_bytes=len(different), in_preserved_group=len(set(different) & active),
                    different_matching_initial=sum(actual[k] == original.get(k) for k in different),
                    examples=sorted(set(different) | missing | extra)[:2])


def run(work, tools, size, rounds, reread):
    src = work / "source"
    src.mkdir()
    files, history = {}, []
    repos = [Repository(name, exe, work, reread) for name, exe in tools.items()]
    results = {repo.tool: [] for repo in repos}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for gen in range(rounds):
            update(src, files, gen, size)
            state = manifest(src)
            assert len(state[0]) == size
            history.append(state)
            list(pool.map(lambda repo: repo.snapshot(), repos))
            print(f"snapshot {gen} complete", file=sys.stderr, flush=True)
        # Restore historical snapshots only after all writes have finished.
        active = {files[i] for i in range(100)}
        for gen in reversed(range(rounds)):
            jobs = {r.tool: pool.submit(r.compare, gen, history[gen], active, history[0][0])
                    for r in repos}
            for name, job in jobs.items():
                result = job.result()
                results[name].append(result)
                print(name, gen, result["different_bytes"], "content differences",
                      file=sys.stderr, flush=True)
    return {"platform": platform.system(), "python": platform.python_version(),
            "files_per_snapshot": size, "snapshots": rounds, "reread": reread, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True, help="trusted directory with tool executables")
    parser.add_argument("--scratch", type=Path, required=True, help="existing parent directory for a NEW temporary run")
    parser.add_argument("--tools", nargs="+", default=TOOLS, choices=TOOLS)
    parser.add_argument("--files", type=int, default=10000)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--reread", action="store_true", help="request a full file read or 100 percent rehash")
    args = parser.parse_args()
    if not __debug__ or not 300 <= args.files <= 20000 or not 2 <= args.rounds <= 20:
        parser.error("Require assertions, 300..20000 files and 2..20 rounds")
    scratch = args.scratch.resolve(strict=True)
    tools = {}
    for name in args.tools:
        exe = shutil.which(name, path=str(args.bin_dir.resolve(strict=True)))
        if not exe or Path(exe).resolve().parent != args.bin_dir.resolve():
            parser.error("Missing local executable for " + name)
        tools[name] = Path(exe).resolve()
    with tempfile.TemporaryDirectory(dir=scratch, prefix="backup-test-") as tmp:
        work = Path(tmp).resolve()
        assert work.parent == scratch and work.name.startswith("backup-test-")
        report = run(work, tools, args.files, args.rounds, args.reread)
    report["executables_sha256"] = {
        name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in tools.items()
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
