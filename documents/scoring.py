"""A small downstream consumer, independent of PDF parsing and page generation."""
import re
from collections import Counter

KEY = r"K(?:0[1-9]|10)"
VALUE = r"[1-9][0-9]{5}"
TOKENS = re.compile(rf"(?:{KEY}(?![0-9])|(?<![0-9]){VALUE}(?![0-9]))")


def score(text, rows):
    expected = {key: values for key, _, values in rows}
    source = {value: key for key, _, values in rows for value in values}
    assert len(source) == 3 * len(rows)
    tokens = TOKENS.findall(text)
    freq = Counter(tokens)
    flat = "".join(text.split())
    counts = Counter(
        pages=1, slots=len(source), numbers_present=sum(bool(freq[v]) for v in source),
        names_present=sum(city in flat for _, city, _ in rows),
        right=0, other_row=0, other_column=0, unknown=0, unassigned=0,
    )
    # Each unique row key opens a record. Do not guess where incomplete rows end.
    chunks = {}
    for token in tokens:
        if token.startswith("K"):
            current = []
            chunks[token] = current
        elif chunks:
            current.append(token)
    for key, values in expected.items():
        got = chunks.get(key, [])
        if freq[key] != 1 or len(got) != 3:
            counts["unassigned"] += 3
            continue
        for found, wanted in zip(got, values):
            if found == wanted:
                counts["right"] += 1
            elif found not in source:
                counts["unknown"] += 1
            elif source[found] == key:
                counts["other_column"] += 1
            else:
                counts["other_row"] += 1
    assert sum(counts[k] for k in ("right", "other_row", "other_column",
                                    "unknown", "unassigned")) == len(source)
    counts["exact_pages"] = int(counts["right"] == len(source))
    return counts


def spatial_text(words):
    # Domain-specific mitigation. No fixture values, coordinates or page labels.
    def y(word):
        return (word["top"] + word["bottom"]) / 2

    keys = [w for w in words if re.fullmatch(KEY, w["text"])]
    buckets = [[] for _ in keys]
    orphan = []
    for word in words:
        if word in keys:
            continue
        possible = [(anchor["x0"], i) for i, anchor in enumerate(keys)
                    if anchor["x0"] < word["x0"] and abs(y(anchor) - y(word)) <= 10]
        if possible:
            buckets[max(possible)[1]].append(word)
        else:
            orphan.append(word["text"])
    # Prepend unanchored words to retain text coverage without assigning a row.
    lines = [" ".join(orphan)]
    for key, values in zip(keys, buckets):
        values.sort(key=lambda w: w["x0"])
        lines.append(" ".join([key["text"], *(w["text"] for w in values)]))
    return "\n".join(lines)


def pipe_slots(text, rows):
    """Only accept one complete four-cell pipe row per ID. Keep blank cells."""
    assignments = {}
    for line in text.splitlines():
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        fields = [f.strip() for f in line[1:-1].split("|")]
        keys = re.findall(KEY, fields[0])
        if len(keys) == 1:
            assignments.setdefault(keys[0], []).append(fields)
    totals = Counter(right=0, wrong=0, unassigned=0)
    for key, _, wanted in rows:
        found = assignments.get(key, [])
        if (len(found) != 1 or len(found[0]) != 4
                or any(not re.fullmatch(VALUE, v) for v in found[0][1:])):
            totals["unassigned"] += 3
            continue
        for value, expected in zip(found[0][1:], wanted):
            totals["right" if value == expected else "wrong"] += 1
    assert sum(totals.values()) == 3 * len(rows)
    return totals
