"""Take the values from the text, a corrected one or that of a release, and write the tables of pronunciation/ and etymology/.

What stands between the placeholders must be as it is in the base text. So the values are known without a guess, and a change anywhere else is
refused.

- To correct what is outside of the places, edit places.tsv as well
- Line breaks outside of the places do not matter
- A pronunciation that could not be read keeps its `?` as long as there is nothing in its place. Only this comes from the tables that are there

Reads work/placeholder.txt and work/webster-1913.txt.
"""

import collections
import hashlib
import itertools
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "work" / "placeholder.txt"
TEXT = ROOT / "work" / "webster-1913.txt"
SEEN = ROOT / "work" / "webster-1913.sha256"  # see fill.py
KINDS = {"##P##": "pronunciation", "##E##": "etymology"}
PRON, ETYM = KINDS
UNREAD = "?"
Rows = list[tuple[str, str]]  # head, value
# The first line of an entry, the headword in capitals after an empty line. It can run over two lines. The Morse code table (`A .-`), and lines of
# an index with only an initial (`M.`), are none
LINE = r"(?=[^\n]*[A-ZÀ-ÞŒ])[-'A-ZÀ-ÞŒ][-A-ZÀ-ÞŒ0-9 ;'.,]*\n"
ENTRY = re.compile(
    rf"(?:(?<=\n\n)|\A)(?![^\n]*(?:[-.] *\.|\.-|  ))(?![A-Z]\.\n\n){LINE}(?:{LINE}(?=[^\n]))*"
)
# A pronunciation. The bracket of *pot-valiant* is not closed in the print
SPOKEN = re.compile(r" \((?:[^()\n]|\([^()\n]*\))*\)*")
LONGEST = 300


def split(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return what stands before the first entry, and (headword, text) of each entry."""
    found = list(ENTRY.finditer(text))
    ends = [m.start() for m in found[1:]] + [len(text)]
    entries = [(" ".join(m[0].split()), text[m.start() : end]) for m, end in zip(found, ends)]
    return text[: found[0].start()] if found else text, entries


def plain(text: str) -> tuple[str, list[int]]:
    """Return a text with one space between words and one line break between paragraphs, and where its characters stand."""
    out, places = [], []
    for m in re.finditer(r"\s+|\S+", text.strip()):
        if m[0].isspace():
            out.append("\n" if m[0].count("\n") > 1 else " ")
            places.append(m.start())
        else:
            out.append(m[0])
            places += range(m.start(), m.end())
    return "".join(out), places


def values(base: str, text: str) -> list[tuple[str, str]]:
    """Return (placeholder, value) for the places of an entry."""
    text = text.strip()
    line, places = plain(text)
    pieces = re.split(f"( ?{PRON}|{ETYM})", plain(base)[0])
    fixed, holders = pieces[::2], [x.strip() for x in pieces[1::2]]
    farthest = 0

    def find(k: int, at: int) -> list[tuple[int, int]] | None:
        """Return where the values from place k on stand, if the text before `at` fits."""
        nonlocal farthest
        farthest = max(farthest, at)
        if k == len(holders):
            return [] if at == len(line) else None
        after, end = fixed[k + 1], at
        while True:
            if k + 1 == len(holders):  # the last one
                end = len(line) - len(after)
                if end < at or not line.endswith(after):
                    return None
            else:
                end = line.find(after, end)
            if end < 0 or (holders[k] == PRON and end - at > LONGEST):
                return None
            good = holders[k] == ETYM or end == at or SPOKEN.fullmatch(line, at, end)
            if good and (rest := find(k + 1, end + len(after))) is not None:
                return [(at, end), *rest]
            if k + 1 == len(holders):
                return None
            end += 1

    found = find(0, len(fixed[0])) if line.startswith(fixed[0]) else None
    if found is None:
        raise ValueError(f"changed outside of the places, after {line[max(0, farthest - 40) : farthest]!r}")
    raw = [text[places[a] : places[b - 1] + 1].strip() if b > a else "" for a, b in found]
    return list(zip(holders, raw, strict=True))


def extract(base: str, text: str) -> dict[str, Rows]:
    """Return the rows of both tables."""
    (top, old), (first, new) = split(base), split(text)
    if [x[0] for x in old] != [x[0] for x in new] or plain(top)[0] != plain(first)[0]:
        one, two = (collections.Counter(x[0] for x in entries) for entries in (old, new))
        raise ValueError(f"the headwords differ: {list(one - two)[:5]} -> {list(two - one)[:5]}")
    out, wrong = {kind: [] for kind in KINDS.values()}, []
    for (head, x), (_, y) in zip(old, new):
        try:
            for holder, value in values(x, y):
                out[KINDS[holder]].append((head, value))
        except ValueError as e:
            wrong.append(f"{head}: {e}")
    if wrong:
        raise ValueError("\n".join([*wrong[:20], f"entries that cannot be taken: {len(wrong)}"]))
    return out


def keep_unread(new: Rows, old: Rows) -> tuple[Rows, list[str]]:
    """Return the new rows with the `?` of the old ones where there is still nothing, and the headwords where the places are not the same."""
    groups = [
        [(head, [x[1] for x in rows]) for head, rows in itertools.groupby(table, lambda x: x[0])]
        for table in (new, old)
    ]
    lost, out, previous = [], [], {}
    count = collections.Counter()
    for head, values_ in groups[1]:
        count[head] += 1
        previous[head, count[head]] = values_
    count.clear()
    for head, values_ in groups[0]:
        count[head] += 1
        marks = previous.get((head, count[head]), [])
        if len(marks) != len(values_):
            if UNREAD in marks:
                lost.append(head)
            marks = [""] * len(values_)
        out += [(head, UNREAD if not x and y == UNREAD else x) for x, y in zip(values_, marks, strict=True)]
    return out, lost


def letter(head: str) -> str:
    """Return the first letter of a headword without its accent."""
    x = unicodedata.normalize("NFD", head.replace("Æ", "AE").replace("Œ", "OE")).lower()
    return next((c for c in x if "a" <= c <= "z"), "a")


def main() -> None:
    try:
        tables = extract(BASE.read_text(encoding="utf-8"), TEXT.read_text(encoding="utf-8"))
    except ValueError as e:
        sys.exit(str(e))
    old = []
    for path in sorted((ROOT / "pronunciation").glob("?.tsv")):
        old += [tuple(line.split("\t")) for line in path.read_text(encoding="utf-8").split("\n")[1:-1]]
    tables["pronunciation"], lost = keep_unread(tables["pronunciation"], old)
    for kind, rows in tables.items():
        (ROOT / kind).mkdir(exist_ok=True)
        files = {c: [f"head\t{kind}"] for c in "abcdefghijklmnopqrstuvwxyz"}
        for head, value in rows:
            if "\t" in value:
                sys.exit(f"{head}: a tab in {value!r}")
            files[letter(head)].append(head + "\t" + value.replace("\n", "\\n"))
        for c, lines in files.items():
            (ROOT / kind / f"{c}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    SEEN.write_text(hashlib.sha256(TEXT.read_bytes()).hexdigest() + "\n")
    if not old:
        print("there were no tables of the pronunciations before, so none has a `?`")
    if lost:
        print("the places are others than before; `?` is lost in:", *lost, sep="\n  ")


if __name__ == "__main__":
    main()
