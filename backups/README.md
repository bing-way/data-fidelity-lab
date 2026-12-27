# Which version did the backup actually save?

On Windows NTFS, three backup tools restored **all 300 files** in each snapshot. When we edited 100 files in place while preserving both byte length and modification time, those 100 files came back with their **original bytes** from the second snapshot. Asking each tool to reread or rehash fixed every mismatch on the same workload.

The experiment tests a backup and restore **together**. A snapshot can faithfully restore the data it recorded and still differ from the source at backup time. This can matter with build outputs or synchronized data whose modification times are deliberately preserved.

## Thirty complete restores

Each of the three tools backed up a 10,000-file tree ten times. We restored all ten versions in reverse order after the last update, comparing **300,000 file versions** to manifests taken directly from the source. Generation 0 came back clean. All nine later snapshots showed the same pattern.

| Ordinary scans | Compared | Changed content in generation 0 | Mismatches in each generation 1–9 | Total mismatches | Missing or extra files and directories |
|---|---:|---:|---:|---:|---:|
| restic | 100,000 | 0 | 100 | 900 | 0 |
| Kopia | 100,000 | 0 | 100 | 900 | 0 |
| rustic | 100,000 | 0 | 100 | 900 | 0 |

The 2,700 differing versions correspond to the **same 100 paths** edited in place nine times and restored with three tools. Every other file matched, including the same-size edits with an advanced timestamp. [Per-snapshot data](ten-snapshots.json) record counts and example paths. This run used ordinary scans and predates the runner's explicit mode, binary digest and initial-content match fields. We measured which older version came back and tested full reads in the separate paired experiment below.

## Paired test

Each arm starts from its own empty repository. Generation 0 and generation 1 each have 300 files. Counts in the last three columns refer to generation 1 only. We restored generation 1 first, then generation 0. Every generation 0 check passed. No file or directory path was missing or extra.

| Windows x64 executable | Reread option | Different bytes, ordinary scan | Of those, matched generation 0 | Different bytes, reread |
|---|---|---:|---:|---:|
| [restic 0.20.0](https://github.com/restic/restic/releases/tag/v0.20.0) | `backup --force` | 100 | 100 | 0 |
| [Kopia 0.23.1](https://github.com/kopia/kopia/releases/tag/v0.23.1) | `snapshot create --force-hash=100` | 100 | 100 | 0 |
| [rustic 0.12.0](https://github.com/rustic-rs/rustic/releases/tag/v0.12.0) | `backup --force` | 100 | 100 | 0 |

[Ordinary scans](paired-default.json) · [Full reads](paired-reread.json) · [Runner](roundtrip.py) · [Comparison](check.py)

Restic documents the Windows path, size and modification-time comparison in [file change detection](https://restic.readthedocs.io/en/stable/040_backup.html#file-change-detection). The restic and rustic commands both use `--no-cache` in both arms. Disabling a local cache still permits use of a parent snapshot. Kopia exposes a [percentage for forced hashing](https://kopia.io/docs/reference/command-line/common/snapshot-create/). The controls measure the effect of these options. They do not establish that the three implementations use identical logic. Reading all bytes may cost substantially more I/O.

## Replacing files from a ZIP

An archive can carry the same modification time across releases without any timestamp changes by the installer. [This second experiment](zip_updates.py) creates two small ZIPs and extracts each with Windows System32 `tar.exe` (bsdtar 3.8.9) into the same directory. Both tables change from `A01,120` to `A01,121`. The second ZIP keeps the timestamp for `stations.csv` but advances the date for `updated.csv`. The script checks both files on disk before starting each backup.

| Second snapshot, restored value | restic | Kopia | rustic |
|---|---:|---:|---:|
| Fixed archive time, ordinary scan | **120** | **120** | 121 |
| Updated archive time, ordinary scan | 121 | 121 | 121 |
| Both files, full reads | 121 | 121 | 121 |

Unlike the in-place edits, both extracted files changed NTFS file ID and creation time in this run. The results distinguish these write patterns without isolating which specific attribute affected the decision. The extractor, filesystem and backup versions all matter. [Recorded metadata comparisons and results](zip-results.json) include only equality flags for these attributes.

## Workload

The runner accepts only a scratch **parent** and a trusted binary directory. It creates all source files, local repositories, profiles and restore directories inside a new temporary tree, uses fresh random passwords and cleans up its own tree. It cannot be pointed at an existing source or repository. Do not use production data or credentials. The reference run used CPython 3.12.14 and portable Windows executables from the linked releases. Their SHA-256 values are in the paired reports.

1. Create a deterministic tree with CJK, emoji, spaces, brackets, separate NFC and NFD names and empty directories. The larger workload also includes empty files. The filesystem must support the distinct names and exact whole-second modification times.
2. In each later generation, overwrite the same 100 paths with different bytes of identical size, then set their modification time back to 1700000000 Unix seconds. For a control, edit another 100 files of identical size and advance the modification time. Rename 25 more and replace another 25 with new names and content. All source edits finish before the snapshot commands start.
3. Compute a source manifest from disk before each round of backups. Save the snapshot IDs (Kopia root object IDs) returned by the CLIs. After the last backup, restore every version by its recorded ID into a fresh directory, newest first. Check each relative file path, directory path and SHA-256 against its own generation. Never select by `latest`.
4. Count differing content separately from missing and extra paths. `in_preserved_group` is the overlap with the 100 in-place edits. `different_matching_initial` counts differing files whose restored bytes match the original generation at that path.

This is a targeted test of ordinary files on one filesystem. It excludes ACLs, alternate streams, links, timestamp restoration, repository retention, cloud sync, power loss and concurrent writes. The counts describe designed cases. They do not measure general failure probabilities.

## Reproduce in PowerShell 7

From this directory, place the trusted executables named `restic.exe`, `kopia.exe`, and `rustic.exe` in a separate directory. Set the two paths below to existing local directories. Use a short scratch path on NTFS. The script checks exit codes and removes temporary repositories on normal exit.

```powershell
$bin = 'D:\lab\bin'
$scratch = 'D:\lab\scratch'
python -B roundtrip.py --bin-dir $bin --scratch $scratch --files 300 --rounds 2 | Set-Content -Encoding utf8 paired-a.json
python -B roundtrip.py --bin-dir $bin --scratch $scratch --files 300 --rounds 2 --reread | Set-Content -Encoding utf8 paired-b.json
python check.py paired-a.json paired-b.json
python -B zip_updates.py --bin-dir $bin --scratch $scratch --check
```

The larger test writes and removes hundreds of thousands of temporary files. Allow time for disk I/O. The default size and count reproduce the ten-snapshot run.

```powershell
python -B roundtrip.py --bin-dir $bin --scratch $scratch | Set-Content -Encoding utf8 large.json
python check.py large.json
```

A matching comparison reproduces the known differences too. Without arguments, `check.py` summarizes the committed reports. The ZIP check requires Windows and Python 3.12+ and also checks the file identity and creation time comparisons. For exploration, use `--tools restic` or another subset with the main runner. The comparison script expects all three tools.
