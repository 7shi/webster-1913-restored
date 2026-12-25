"""Find the exact place of every etymology in the body of #29765.

Writes ranges.tsv, one row for each place. Equal etymologies of one spelling share an ID, so an ID
can have several places. A place excludes the brackets:

- start, end: line of the body and column, both counted as in the body (first line 1, first column
  0). The end is exclusive
- bracket: closed; open if no ] follows, so that the end was guessed (see single.py); or none if no
  [ precedes

The guess was wrong for the paragraphs in work/analysis/single-ranges.tsv, which were read by the maintainer.
That file gives their true etymologies, or - if there is none. The place is found by looking for
that text; a paragraph break and a stray `Defn:` may stand in the middle.

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import re
import sys

from webster_1913 import single, sources
from webster_1913.sources import ANALYSIS
from webster_1913.tables import read_table, write_table
from webster_1913.text import load_text

CORRECTIONS = ANALYSIS / "single-ranges.tsv"
Point = tuple[int, int]


def cut(lines: list[str], start: Point, end: Point) -> str:
    """Return the text between two places, with the line breaks as \\n."""
    (a, p), (b, q) = start, end
    if a == b:
        return lines[a - 1][p:q]
    return "\n".join([lines[a - 1][p:], *lines[a : b - 1], lines[b - 1][:q]])


def search(lines: list[str], at: int, text: str) -> tuple[Point, Point]:
    """Find a text in the paragraph at a line, or running on into the next paragraphs."""
    block = "\n".join(lines[at - 1 : at + 59])
    words = [re.escape(w) for w in text.split()]
    # after the opening bracket, so that the headword or a definition is not found instead
    m = re.search(r"(?<=\[)\s*(?:1\.\s+)?(" + r"\s+(?:Defn:\s+)?".join(words) + ")", block)
    if not m:
        sys.exit(f"{CORRECTIONS}: not found at line {at}: {text}")

    def point(offset: int) -> Point:
        before = block[:offset]
        return at + before.count("\n"), offset - (before.rfind("\n") + 1)

    return point(m.start(1)), point(m.end(1))


def read_corrections() -> dict[int, tuple[str, str]]:
    with CORRECTIONS.open(encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f][1:]
    return {int(line): (spelling, text) for line, spelling, text in rows}


def main() -> None:
    lines = load_text(sources.SINGLE)
    corrections = read_corrections()
    result, _, places = single.scan(lines)
    texts = dict(result)
    base = read_table("base")
    ids = {r[5]: r[0] for r in base if r[5] != "-"}
    # etymologies that found no counterpart because the wrong text was taken from #29765
    unpaired = {r[0].rsplit("#", 1)[0]: r[0] for r in base if r[5] == "-"}
    rows, seen, wrong = [], set(), 0
    for i, at, start, end in places:
        if at in corrections:
            seen.add(at)
            if corrections[at][1] == "-":
                continue
            start, end = search(lines, at, corrections[at][1])
            if i not in ids and corrections[at][0] in unpaired:
                ids[i] = unpaired[corrections[at][0]]
        elif " ".join(cut(lines, start, end).split()) != (texts[i] if texts[i] != "-" else ""):
            wrong += 1
        after = cut(lines, end, (min(end[0] + 3, len(lines)), 0))
        bracket = "closed" if re.match(r"\s*\]", after) else "open"
        before = cut(lines, (max(1, start[0] - 3), 0), start)
        if not re.search(r"\[\s*(?:1\.\s+)?$", before):
            bracket = "none"
        rows.append((ids.get(i, "-"), i, "%d:%d" % start, "%d:%d" % end, bracket))
    if wrong or seen != corrections.keys():
        sys.exit(
            f"places with another text: {wrong}; not used: {sorted(corrections.keys() - seen)}"
        )
    write_table("ranges", rows)
    known = [r for r in rows if r[0] != "-"]
    print(
        f"places: {len(rows)}; of etymologies in base.tsv: {len(known)} "
        f"({len({r[0] for r in known})} IDs, {sum(r[4] == 'open' for r in known)} without ])",
        file=sys.stderr,
    )
