"""Compare five text modes and a coordinate-aware consumer on paired PDFs."""
import argparse
import io
import json
import platform
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import pdfplumber
import pypdf
import pypdfium2
from markitdown import MarkItDown, StreamInfo

from fixtures import LAYOUTS, make_page, records, register_font
from scoring import pipe_slots, score, spatial_text


def extract(data, md):
    outputs = {}
    outputs["markitdown"] = md.convert_stream(
        io.BytesIO(data), stream_info=StreamInfo(extension=".pdf")
    ).markdown
    page = pypdf.PdfReader(io.BytesIO(data)).pages[0]
    outputs["pypdf"] = page.extract_text()
    outputs["pypdf_layout"] = page.extract_text(extraction_mode="layout")
    with pdfplumber.open(io.BytesIO(data)) as doc:
        page = doc.pages[0]
        outputs["pdfplumber"] = page.extract_text()
        outputs["anchored_words"] = spatial_text(page.extract_words())
    pdf = pypdfium2.PdfDocument(data)
    try:
        page = pdf[0]
        text = page.get_textpage()
        outputs["pdfium"] = text.get_text_bounded()
        text.close()
        bitmap = page.render(scale=1.5, grayscale=True)
        pixels = bytes(bitmap.buffer)
        bitmap.close()
    finally:
        pdf.close()
    return outputs, pixels


def run(tables, samples):
    md = MarkItDown(enable_plugins=False)
    counts = defaultdict(Counter)
    cells = defaultdict(lambda: defaultdict(Counter))
    changes = Counter()
    pipes = Counter()
    for seed in range(tables):
        rows = records(seed)
        lang = "zh" if seed % 2 == 0 else "en"
        for layout in LAYOUTS:
            for order in ("row", "alt"):
                data = make_page(seed, layout, order == "alt")
                out, pixels = extract(data, md)
                if order == "row":
                    orig, baseline = pixels, out
                else:
                    assert pixels == orig, (seed, layout, "rendered pair differs")
                    for mode, text in out.items():
                        changes[mode] += int(text != baseline[mode])
                for mode, text in out.items():
                    result = score(text, rows)
                    counts[mode].update(result)
                    cells[mode][f"{layout}/{order}/{lang}"].update(result)
                pipes.update(pipe_slots(out["markitdown"], rows))
                if samples and seed < 2:
                    stem = samples / f"{layout}-{order}-{lang}"
                    stem.with_suffix(".pdf").write_bytes(data)
                    stem.with_suffix(".json").write_text(json.dumps(
                        {"truth": rows, "outputs": out}, ensure_ascii=False, indent=2
                    ) + "\n", encoding="utf-8")
    for mode, data in counts.items():
        assert data["slots"] == tables * 8 * 30
        data["pairs_changed_text"] = changes[mode]
    packages = ("reportlab", "fonttools", "markitdown", "pdfminer-six",
                "pypdf", "pdfplumber", "pypdfium2")
    return {
        "python": platform.python_version(), "platform": platform.system(),
        "packages": {pkg: version(pkg) for pkg in packages}, "tables": tables,
        "pairs_rendered_identically": tables * 4, "totals": counts, "strata": cells,
        "markitdown_pipe_consumer": pipes,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--font", type=Path, required=True)
    ap.add_argument("--tables", type=int, default=64, help="run 1 to 64 underlying tables")
    ap.add_argument("--samples", type=Path, help="new directory for the first two tables and text")
    ap.add_argument("--check", type=Path, help="require counts to match saved JSON")
    args = ap.parse_args()
    if not __debug__ or not 1 <= args.tables <= 64:
        ap.error("use 1-64 tables and enable assertions (no -O)")
    if args.samples:
        args.samples.mkdir(parents=True, exist_ok=False)
    register_font(args.font)
    report = run(args.tables, args.samples)
    print(json.dumps(report, sort_keys=True, indent=2))
    if args.check:
        reference = json.loads(args.check.read_text("utf-8"))
        for key in ("tables", "pairs_rendered_identically", "totals", "strata",
                    "markitdown_pipe_consumer"):
            assert report[key] == reference[key], f"{key} differs from reference"


if __name__ == "__main__":
    main()
