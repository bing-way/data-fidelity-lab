# A ZIP filename can change before its encoding hint is applied

On Windows, [MarkItDown PR #2756](https://github.com/microsoft/markitdown/pull/2756) at [13eed47](https://github.com/hardikkaurani/markitdown/blob/13eed478a62622ea752a966b8a390dd9530d7a79/packages/markitdown/src/markitdown/converters/_zip_converter.py#L22-L45) produced the wrong Markdown heading for a CP932 file even with `metadata_encoding="cp932"`.

| Stage | Name or bytes |
|---|---|
| Stored name for 表.txt | `95 5c 2e 74 78 74` |
| Default CP437 interpretation, before path normalization | `ò\.txt` |
| Windows `ZipInfo.filename` | `ò/.txt` |
| Re-encoded prefix reaching the decoder | `95 2f` |
| Markdown heading | `## File: Х/.txt` |
| Expected heading | `## File: 表.txt` |

The first character of the observed heading is Cyrillic U+0425. The extra slash is in the heading. Nothing is extracted to disk. The text body still reads `Example document.`.

## Reproduce

Use Windows, CPython 3.12.14 and an isolated environment. The [single-case reproducer](repro.py) runs the public `MarkItDown.convert_stream` entry point. It checks the archive with Python's own explicit decoder first, then asserts that the body and heading both survive conversion.

Here are PowerShell commands for a fresh working directory containing this repository under `data-fidelity-lab`. The example uses a detached, disposable upstream checkout and its source package on PYTHONPATH. The wheel supplies dependencies. The code under test comes from the checkout.

```powershell
py -3.12 -m venv .venv
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -m pip install markitdown==0.1.10 charset-normalizer==3.5.2
git clone --filter=blob:none --no-checkout https://github.com/microsoft/markitdown.git upstream
git -C upstream fetch origin refs/pull/2756/head
git -C upstream checkout --detach 13eed478a62622ea752a966b8a390dd9530d7a79
$env:PYTHONPATH = (Resolve-Path upstream/packages/markitdown/src).Path
& $python -B -X utf8 data-fidelity-lab/zip/repro.py
& $python -B -X utf8 data-fidelity-lab/zip/verify.py --convert --strict
```

The heading assertion and strict check are expected to fail at that commit on the Windows setup above. To evaluate the [experimental change](windows-hint.patch) in the disposable checkout, run the following from the same directory.

```powershell
$patch = (Resolve-Path data-fidelity-lab/zip/windows-hint.patch).Path
git -C upstream apply --check $patch
git -C upstream apply $patch
& $python -B -X utf8 data-fidelity-lab/zip/repro.py
& $python -B -X utf8 data-fidelity-lab/zip/verify.py --convert --strict
```

The local experiment used the Python source directory from the same revision's GitHub archive. Each JSON report contains the SHA-256 of the imported converter source with LF line endings. The converter was run with plugins disabled. Different platform path handling can change the outcome.

## Measured results

[Before](windows-pr2756.json) and [after](windows-candidate.json) contain counts, concrete strings and bytes. Each run exercised 283 conversions. All 283 bodies passed in both runs.

| Input group | Plans | Correct headings before | Correct headings after |
|---|---:|---:|---:|
| CP932, e.g. 表.txt | 50 | 0 | 50 |
| GBK, e.g. 誠.txt | 118 | 0 | 118 |
| Big5, e.g. 功.txt | 88 | 0 | 88 |
| ASCII with directory and separator controls | 12 | 12 | 12 |
| Flagged UTF-8 with legacy hints | 9 | 9 | 9 |
| Other legacy names | 6 | 6 | 6 |

[verify.py](verify.py) enumerates all byte pairs ending in `5C` that decode to a single character and round-trip in each codec. The first three rows give 256 **codec interpretations** of 125 distinct archives. Each ZIP has one uncompressed member, no extra fields and the same short payload. Both filename slots have the same length and contents. The standard library reads every archive by entry and independently verifies the intended name using the known encoding. Running with no arguments checks those controls without importing MarkItDown. Add `--convert` to check the rendered output and `--strict` to return a nonzero status on discrepancies.

## Scope of the proposed change

For the explicit Windows hint path, the patch tries the pre-normalization value only if replacing its backslashes exactly explains the normalized name. It decodes first, then normalizes genuine separators. It keeps the original entry for lookup, respects the UTF-8 flag and leaves automatic guessing unchanged. The patch targets the linked PR, not current upstream main. Its context is used under [MarkItDown's MIT license](LICENSE.markitdown).

This experiment does not cover Unicode path extra fields, mixed encodings, multiple members, extraction to disk or malformed ZIPs. The fixtures intentionally select the troublesome byte boundary. Counts are not estimates of how often users will encounter it.
