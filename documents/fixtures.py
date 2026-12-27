"""Paired one-page reports. Only the paint order changes inside a pair."""
import hashlib
import io
import random

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as ReportFont
from reportlab.pdfgen.canvas import Canvas

FONT_SHA = "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"
LAYOUTS = ("grid", "open", "staggered", "panels")
ZH = "南宁 宁波 成都 杭州 昆明 深圳 青岛 兰州 郑州 贵阳".split()
EN = "Oslo Tokyo Lima Zurich Bristol Goa Sofia Manila Leeds Kyoto".split()


def register_font(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != FONT_SHA:
        raise ValueError("Noto Sans SC checksum mismatch. See README.md.")
    font = TTFont(path, recalcTimestamp=False)
    sub = subset.Subsetter()
    sub.populate(text="".join(ZH) + "月度发货量站点合成数据")
    sub.subset(font)
    instantiateVariableFont(font, {"wght": 500}, inplace=True)
    out = io.BytesIO()
    font.save(out)
    out.seek(0)
    pdfmetrics.registerFont(ReportFont("SC", out))


def records(seed):
    rng = random.Random(137 + seed)
    names = (ZH if seed % 2 == 0 else EN).copy()
    rng.shuffle(names)
    amounts = rng.sample(range(100000, 1000000), 30)
    return [(f"K{i + 1:02}", names[i], list(map(str, amounts[i*3:i*3 + 3])))
            for i in range(10)]


def make_page(seed, layout, alternate):
    rows = records(seed)
    chinese = seed % 2 == 0
    width, height = 700, 458
    stream = io.BytesIO()
    c = Canvas(stream, pagesize=(width, height), invariant=1, pageCompression=1)
    c.setTitle("Dispatch ledger | synthetic table")
    ink, teal, muted = "#192f43", "#006962", "#456072"

    def label(x, y, s, size, color=ink, face="Helvetica"):
        c.setFont(face, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, y, s)

    def rule(x, y, xx, yy):
        c.setStrokeColor(HexColor("#a9c0c5"))
        c.setLineWidth(.6)
        c.line(x, y, xx, yy)

    label(37, 420, "FIELD REPORTS     /     DISPATCH", 10, teal, "Helvetica-Bold")
    label(580, 420, f"SHEET   {seed + 1:02}   /   64", 10, muted)
    label(37, 385, "月度发货量" if chinese else "Monthly shipments",
          22, ink, "SC" if chinese else "Helvetica-Bold")
    label(560, 386, "Units per station", 12, muted)
    rule(37, 51, 663, 51)
    label(37, 29, "合成数据" if chinese else "Synthetic records", 10, muted,
          "SC" if chinese else "Helvetica")
    label(546, 29, "DATA FIDELITY LAB", 10, teal, "Helvetica-Bold")

    panels = layout == "panels"
    blocks = (rows[:5], rows[5:]) if panels else (rows,)
    row_height = 45 if panels else 26
    body_size = (9 if panels else 11) + (seed // 2 % 4) * .4
    draw_rows = []
    for panel, block in enumerate(blocks):
        x, top = 37 + 323 * panel, 354
        w = 303 if panels else 626
        spread = (seed // 8 % 4 - 1) * (2 if panels else 6)
        left = (108 if panels else 200) + spread
        step = (w - left) / 3
        col_x = [x + left + (k + .5)*step for k in range(3)]
        bottom = top - 28 - len(block)*row_height
        c.setFillColor(HexColor("#deeeeb"))
        c.rect(x, top - 28, w, 28, fill=1, stroke=0)
        label(x+9, top-18, "站点" if chinese else "Station", 10, teal,
              "SC" if chinese else "Helvetica-Bold")
        for h, mid in zip(["JAN", "FEB", "MAR"], col_x):
            label(mid-10, top-18, h, 10, teal, "Helvetica-Bold")
        if layout in {"grid", "panels"}:
            for k in range(len(block)+1):
                y = top-28-k*row_height
                rule(x, y, x+w, y)
            for edge in [x, *(x+left+step*k for k in range(4))]:
                rule(edge, top, edge, bottom)
            rule(x, top, x+w, top)
        for i, (key, city, values) in enumerate(block):
            y = top - 28 - (i+.5)*row_height - 3.7
            city_face = "SC" if chinese else "Helvetica"
            code = (x+9, y, key, body_size, teal, "Helvetica-Bold")
            name = (x+40, y, city, body_size, ink, city_face)
            nums = []
            for j, v in enumerate(values):
                shift = (2 + seed % 6) if layout == "staggered" and j == 1 else 0
                mid = col_x[j]
                tw = pdfmetrics.stringWidth(v, "Helvetica", body_size)
                nums.append((mid-tw/2, y+shift, v, body_size))
            draw_rows.append([code, name, *nums])

    if not alternate:
        groups = draw_rows
    elif layout == "open":
        groups = [row[:2] + row[:1:-1] for row in draw_rows]
    elif layout == "staggered":
        groups = reversed(draw_rows)
    else:
        groups = zip(*draw_rows)
    for group in groups:
        for item in group:
            label(*item)
    c.showPage()
    c.save()
    return stream.getvalue()
