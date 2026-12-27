"""Generate small ZIPs and compare their names, body text and rendered headings."""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import io
import json
import os
import platform
import sys
import zipfile
from pathlib import Path

BODY = b"Example document."
CODECS = ("cp932", "gbk", "big5")


@dataclass(frozen=True)
class Case:
    group: str
    codec: str
    name: str
    flagged: bool = False


def corpus():
    for codec in CODECS:
        for first in range(256):
            pair = bytes([first, 0x5C])
            try:
                letter = pair.decode(codec)
                if len(letter) == 1 and letter.encode(codec) == pair:
                    yield Case("trail_" + codec, codec, letter + ".txt")
            except UnicodeError:
                continue
        for name in ["note.txt", "docs/note.txt", "docs\\note.txt", "docs/part-1/info.txt"]:
            yield Case("ascii", codec, name)
        for name in ["中文.txt", "docs/中文.txt", "docs/🍵.txt"]:
            yield Case("flagged_utf8", codec, name, True)
    for codec, name in [("cp932", "日本語"), ("gbk", "中文"), ("big5", "筆記")]:
        assert b"\\" not in name.encode(codec)
        for prefix in ["", "docs/"]:
            yield Case("legacy_control", codec, prefix + name + ".txt")


def archive(case):
    raw = case.name.encode("utf-8" if case.flagged else case.codec)
    placeholder = b"a" * len(raw)
    stream = io.BytesIO()
    info = zipfile.ZipInfo(case.name if case.flagged else placeholder.decode(), (2020, 1, 1, 0, 0, 0))
    info.create_system = 0
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr(info, BODY)
    data = stream.getvalue()
    if not case.flagged:
        # Exactly two fixed-length filename fields, local and central. Never extract.
        assert data.count(placeholder) == 2
        data = data.replace(placeholder, raw)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entry, = z.infolist()
        assert bool(entry.flag_bits & 0x800) == case.flagged
        assert not entry.extra
        assert entry.orig_filename.encode("utf-8" if case.flagged else "cp437") == raw
        assert z.read(entry) == BODY
    return raw, data, entry


def evaluate(case, converter):
    raw, data, entry = archive(case)
    expected = case.name.replace(os.sep, "/")
    with zipfile.ZipFile(io.BytesIO(data), metadata_encoding=case.codec) as ref:
        assert ref.namelist() == [expected]
        assert ref.read(ref.infolist()[0]) == BODY
    row = {
        "codec": case.codec, "expected": expected, "bytes": raw.hex(),
        "normalized": entry.filename, "original": entry.orig_filename,
        "stdlib_ok": True,
    }
    if converter is not None:
        from markitdown import StreamInfo

        result = converter.convert_stream(
            io.BytesIO(data), stream_info=StreamInfo(extension=".zip"), metadata_encoding=case.codec
        )
        lines = result.markdown.splitlines()
        headings = [line.removeprefix("## File: ") for line in lines if line.startswith("## File: ")]
        row.update(headings=headings, heading_ok=headings == [expected],
                   body_ok=lines.count(BODY.decode()) == 1)
    return row, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--convert", action="store_true", help="also test the installed MarkItDown")
    parser.add_argument("--strict", action="store_true", help="exit 1 for a wrong heading or body")
    args = parser.parse_args()
    if not __debug__ or sys.version_info < (3, 11):
        parser.error("use Python 3.11+ without -O")
    if args.strict and not args.convert:
        parser.error("--strict requires --convert")
    converter = None
    report = dict(python=platform.python_version(), platform=platform.system())
    if args.convert:
        from markitdown import MarkItDown
        from markitdown.converters import _zip_converter

        converter = MarkItDown(enable_plugins=False)
        source = Path(_zip_converter.__file__).read_bytes().replace(b"\r\n", b"\n")
        report["converter_sha256_lf"] = hashlib.sha256(source).hexdigest()
    groups, examples, trails = {}, {}, set()
    for case in corpus():
        row, data = evaluate(case, converter)
        if case.group.startswith("trail_"):
            trails.add(data)
        counts = groups.setdefault(case.group, Counter())
        counts["cases"] += 1
        for metric in ["stdlib_ok", "heading_ok", "body_ok"]:
            if metric in row:
                counts[metric] += int(row[metric])
        if case.name in ("表.txt", "功.txt", "誠.txt"):
            examples[case.codec] = row
        if args.convert and not (row["heading_ok"] and row["body_ok"]):
            examples.setdefault("first_failure_" + case.group, row)
    report.update(groups=groups, distinct_trail_archives=len(trails), examples=examples)
    print(json.dumps(report, indent=2, ensure_ascii=True))
    if args.strict and any(c["heading_ok"] != c["cases"] or c["body_ok"] != c["cases"]
                           for c in groups.values()):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
