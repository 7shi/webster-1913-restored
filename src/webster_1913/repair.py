"""Repair the etymologies of #29765 with the tables of data/, and with nothing else.

All tables name an entry by `head`, the headword in capitals as in the text, and `n`, which is 1 for the first entry with
this headword, 2 for the second, and so on. `etym` counts the etymologies of the entry. They are applied in this order:

1. data/editions/: head, n, etym, old, new. What the comparison with the other editions changed. `old` is a piece that is
   once in the entry as #29765 has it. If it has more words than were changed, that is to make it so
2. data/hand-fills.tsv: head, n, etym, text, result. `text` is a piece that is once in the etymology. These are places where the
   open word is mistyped as well, or is two words in the print, or none
3. data/fills.tsv: head, n, etym, item, text, result. `item` counts the open words, those with `&?;`, in the etymology;
   `text` is the word here, and `result` what was read in the scan
4. data/print-corrections.tsv: head, n, etym, text, result. Known words that are printed otherwise. `text` is a piece that is once
   in the filled etymology

data/print-kept.tsv and data/ocr-kept.tsv have what was read otherwise and not taken, with the reason. They are not used here.
The pronunciations are put in later, see jsonl.py.
"""

import bisect
import collections
import re
from collections.abc import Iterator

from webster_1913 import fill, patch, single, tsv
from webster_1913.tables import read_data

Point = tuple[int, int]  # line, column
Key = tuple[str, int, int]  # head, n, etym


def spans(lines: list[str]) -> list[tuple[str, int, int]]:
    """Return (headword, first line, last line) of all entries. The first line is that of the headword."""
    blocks = single.blocks(lines)
    ends = [b[0] - 1 for b in blocks[1:]] + [len(lines)]
    return [(b[1], b[0], end) for b, end in zip(blocks, ends, strict=True)]


class Text:
    """The lines of an entry as one string, and the way back to the lines."""

    def __init__(self, lines: list[str], first: int, last: int):
        self.first = first
        self.starts, size = [], 0
        for x in lines[first - 1 : last]:
            self.starts.append(size)
            size += len(x) + 1
        self.text = "\n".join(lines[first - 1 : last])

    def offset(self, place: Point) -> int:
        return self.starts[place[0] - self.first] + place[1]

    def place(self, offset: int) -> Point:
        k = bisect.bisect_right(self.starts, offset) - 1
        return self.first + k, offset - self.starts[k]


def pattern(text: str) -> re.Pattern[str]:
    """Match a text whatever its line breaks."""
    return re.compile(r"\s+".join(map(re.escape, text.split())))


def rows_of(name: str) -> Iterator[tuple[Key, list[str]]]:
    for head, n, etym, *row in read_data(name):
        yield (head, int(n), int(etym)), row


def from_editions(lines: list[str]) -> list[str]:
    """Return the body with the changes of data/editions/."""
    found = spans(lines)
    where = dict(zip(tsv.numbered(x[0] for x in found), found, strict=True))
    entries: dict[tuple[str, int], Text] = {}
    edits: list[patch.Edit] = []
    for (head, n, _), (old, new) in rows_of("editions"):
        if (head, n) not in where:
            raise ValueError(f"no entry {head} {n}")
        if (head, n) not in entries:
            entries[head, n] = Text(lines, *where[head, n][1:])
        entry = entries[head, n]
        m = pattern(old).search(entry.text)
        if not m or pattern(old).search(entry.text, m.start() + 1):
            raise ValueError(f"{head} {n}: not there, or more than once: {old}")
        edits.append((entry.place(m.start()), entry.place(m.end()), new))
    return patch.replaced(lines, patch.rewrite(lines, edits))


def from_scan(texts: dict[Key, str]) -> dict[Key, str]:
    """Return the etymologies with what was read in the scan."""

    def pieces(name: str) -> list[tuple[Key, str, str]]:
        return [(key, text, result) for key, (text, result) in rows_of(name)]

    fills: dict[Key, dict[int, tuple[str, str]]] = collections.defaultdict(dict)
    for key, (item, text, result) in rows_of("fills"):
        fills[key][int(item)] = text, result
    texts = fill.put_rows(texts, pieces("hand-fills"), "hand-fills")
    texts = texts | {key: fill.filled(texts[key], found) for key, found in fills.items()}
    return fill.put_rows(texts, pieces("print-corrections"), "print-corrections")


def repaired(lines: list[str]) -> list[str]:
    """Return the body of #29765 with all changes of the etymologies."""
    lines = from_editions(lines)
    found = spans(lines)
    names, starts = list(tsv.numbered(x[0] for x in found)), [x[1] for x in found]
    places: dict[Key, tuple[int, Point]] = {}
    texts: dict[Key, str] = {}
    count: collections.Counter[int] = collections.Counter()
    for start, _, _, text in tsv.collect(lines):
        k = bisect.bisect_right(starts, start[0]) - 1
        count[k] += 1
        key = *names[k], count[k]
        places[key], texts[key] = (k, start), text
    edits: list[patch.Edit] = []
    for key, new in from_scan(texts).items():
        if new == texts[key]:
            continue
        k, start = places[key]
        entry = Text(lines, *found[k][1:])
        m = pattern(texts[key]).search(entry.text, entry.offset(start))
        if not m:
            raise ValueError(f"{key}: not found: {texts[key]}")
        edits.append((entry.place(m.start()), entry.place(m.end()), new))
    return patch.replaced(lines, patch.rewrite(lines, edits))
