"""Collect the pronunciations inside the entries, and find their places in #29765.

`pron-form-table` joins what was read of the brackets of pron_forms.py with #29765, and writes
work/analysis/pronunciations-forms.tsv:

- line: the line of the form in the body of #29765 as downloaded, counted as in work/analysis/pronunciations.tsv; `-` if the form was
  not found there
- nth: how many times the word is in that line up to the form, mostly 1; `-` without a line
- form: the form as #29765 writes it, as `Abased` or `-ties`. Without a line it is that of #673
- head: the headword of its entry, as #673 has it
- pron, image, reader: as in work/analysis/pronunciations.tsv

The entries are joined as those of work/analysis/pronunciations.tsv. A form is then only looked for between its headword and the
next entry, in the order of #673, and the letters before it must be alike in both editions.

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import bisect
import collections
import concurrent.futures
import re
import sys
from typing import NamedTuple

from webster_1913 import pron, pron_forms, pron_more, pron_table, sources
from webster_1913.pron_table import OPUS, SONNET, UNKNOWN, anywhere, letters, whole
from webster_1913.sources import ANALYSIS
from webster_1913.text import load_text

TABLE = ANALYSIS / "pronunciations-forms.tsv"
HEADER = ("line", "nth", "form", "head", "pron", "image", "reader")
RUN = "run-15"
BARE = re.compile(rf"(?:\|\|\s*)?([^\s,(\[]+(?:[ -][^\s,(\[]+){{0,3}}), ?(?={pron.PART})")
BRACKET = re.compile(r"\([^()A-Z]*\)|\bEtym:")  # not `(Obs. Strid)`
BEFORE = 12  # letters before a form that are compared
CONTEXT = 0.6  # least likeness of them
SPELLING = 0.75  # least likeness of a form that is spelled differently


class Place(NamedTuple):
    line: int
    nth: int
    form: str


def readings() -> dict[str, tuple[str, str, str]]:
    """Return (pronunciation, image, reader) for each form, as `53148f2`."""

    def rows(name: str) -> list[list[str]]:
        text = (pron.FOLDER / RUN / name).read_text(encoding="utf-8")
        return [x.split("\t") for x in text.splitlines()[1:]]

    out = {}
    for name, _, image, found, *_ in rows("checked.tsv"):
        out[name] = found or UNKNOWN, image, SONNET
    for name, _, image, _, new, _ in rows("fixes.tsv"):
        out[name] = new or UNKNOWN, image, OPUS
    return out


def bare(lines: list[str], used: set[int]) -> list[tuple[int, str, str]]:
    """Return the entries whose headword has no bracket, as `Hold, v. t.` after `Hold (hōld), n.`"""
    return [
        (n, m[1], ",") for n, x in enumerate(lines, 1) if n not in used and (m := BARE.match(x))
    ]


def clean(text: str) -> str:
    """Return the letters of a text without its brackets."""
    return letters(BRACKET.sub(" ", text))


def like(a: str, b: str) -> bool:
    """Are the letters before a form alike? They are compared from the end."""
    a, b = clean(a)[-BEFORE:][::-1], clean(b)[-BEFORE:][::-1]
    return pron_table.likeness(a, b) >= CONTEXT


def similar(a: str, b: str) -> bool:
    """Can this be another spelling, as `Glased` and `Glazed`, but not `Forgotten` and `Forgot`?"""
    return (
        a == b
        or a[-1:] == b[-1:]
        and not a.startswith(b)
        and not b.startswith(a)
        and pron.alike(a, b) >= SPELLING
    )


def find(text: str, start: int, name: str, before: str) -> tuple[int, str] | None:
    """Look for a form in the text of an entry; return where it begins, and how it is written."""
    for m in anywhere(name).finditer(text, start):
        at = m.start()
        if text[:at].endswith("-") or text[at - 2 : at - 1] == "-" or like(before, text[:at]):
            return at, name
    for m in re.finditer(r"(?<![\w*\"`-])(?:-(?=[a-z]))?[^\W\d_][\w*\"`]*", text[start:]):
        at = start + m.start()
        if similar(letters(name), letters(m[0])) and like(before, text[:at]):
            return at, m[0]
    return None


def places(
    forms: list[pron_forms.Form], tagged: list[str], lines: list[str]
) -> dict[tuple[int, int], tuple[str, Place | None]]:
    """Return the headword of the entry and the place in #29765 of each form, by line and number."""
    rows = pron.entries(tagged)
    more = pron_more.entries(tagged)
    extra = bare(tagged, {r[0] for r in [*rows, *more]})
    with concurrent.futures.ProcessPoolExecutor(1) as pool:  # both take half a minute
        future = pool.submit(pron_table.join, sorted([*rows, *extra]), tagged, lines)
        joined = pron_table.join(rows, tagged, lines)
        again = future.result()
    entries = {n: (head, joined.get(n)) for n, head, _ in rows}
    ends = pron_table.join_more(more, tagged, lines, joined)
    for r in more:
        form = ends.get((r.line, r.number))
        if form or r.line not in entries:
            entries[r.line] = r.head, form
    taken = {(f.line, f.start) for f in [*joined.values(), *ends.values()]}
    for n, head, _ in extra:
        form = again.get(n)
        entries[n] = head, form if form and (form.line, form.start) not in taken else None
    begins = sorted(entries)
    # an entry of #29765 ends at the next headword in capitals
    capitals = [
        n
        for n, x in enumerate(lines, 1)
        if x and x == x.upper() and x != x.lower() and not lines[n - 2]
    ]
    out: dict[tuple[int, int], tuple[str, Place | None]] = {}
    groups = collections.defaultdict(list)
    for f in forms:
        k = bisect.bisect_right(begins, f.line)
        groups[begins[k - 1] if k else 0].append(f)
    for n, group in groups.items():
        head, first = entries.get(n, ("", None))
        if not first:
            out.update({(f.line, f.number): (head, None) for f in group})
            continue
        k = bisect.bisect_right(capitals, first.line)
        last = capitals[k] - 1 if k < len(capitals) else len(lines)
        starts, size = [], 0  # of the lines in the text of the entry
        for x in lines[first.line - 1 : last]:
            starts.append(size)
            size += len(x) + 1
        text = " ".join(lines[first.line - 1 : last])
        at = first.end
        for f in group:
            before = tagged[n - 1 : f.line]
            line = tagged[f.line - 1]
            before[-1] = line[: line.rindex(f.head, 0, f.start)]
            found = find(text, at, f.head, " ".join(before))
            if not found:
                out[f.line, f.number] = head, None
                continue
            start, name = found
            at = start + len(name)
            row = bisect.bisect_right(starts, start) - 1
            line = lines[first.line - 1 + row]
            column = start - starts[row]
            nth = 1 + sum(m.start() < column for m in whole(name).finditer(line))
            out[f.line, f.number] = head, Place(first.line + row, nth, name)
    return out


def table() -> None:
    """Write work/analysis/pronunciations-forms.tsv."""
    if sources.verify(sources.SINGLE) != "ok":
        sys.exit("#29765 is missing or changed; see `verify`")
    tagged = pron.TARGET.read_text(encoding="utf-8").split("\n")
    lines = load_text(sources.SINGLE)
    forms = pron_forms.forms(tagged)
    where = places(forms, tagged, lines)
    read = readings()
    count = collections.Counter()
    out = []
    for f in forms:
        head, place = where[f.line, f.number]
        found, image, reader = read.get(f"{f.line}f{f.number}", (UNKNOWN, "-", "-"))
        if found == UNKNOWN and not pron_forms.LOST.search(f.old):
            continue  # `To break (one) all up`
        count["known"] += found != UNKNOWN
        count["with a line"] += place is not None
        count["known, with a line"] += place is not None and found != UNKNOWN
        line, nth, name = place or ("-", "-", f.head)
        out.append((str(line), str(nth), name, head, found, image or "-", reader))
    with TABLE.open("w", encoding="utf-8", newline="\n") as file:
        file.writelines("\t".join(r) + "\n" for r in [HEADER, *out])
    print(f"{len(out)} forms", *(f"{k}: {n}" for k, n in count.items()), sep="; ")
