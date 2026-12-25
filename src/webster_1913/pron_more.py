"""Find the pronunciations of the entries that pron-places leaves out.

pron-places takes only the entries with one headword and its bracket right before the part of speech. These remain:

- several headwords, `Au*ric"u*late (?), Au*ric"u*la`ted (?), a.`; in print a brace joins them. They may have a bracket
  each, or one for all, which #673 has after the last: `Al"ma, Al"mah (#), n.`
- one headword with no part of speech, mostly of two words: `Sea" law"yer (?).`

`pron-more` looks for their brackets among those of the OCR text that are not taken, between the places of the entries
before and after, and then in the text of GLM-OCR (see pron_rest.py). It writes work/tables/pron-more.tsv with
the columns of pron-places.tsv. `line` is the line in pg673.txt, a period, and the number of the bracket in it, as
`53148.2`. With a NAME it also makes the sheets of them in work/pron/NAME/.
"""

import argparse
import bisect
import collections
import re
import sys
from typing import NamedTuple

from webster_1913 import pron, pron_rest, scan
from webster_1913.pron import LABEL, PART, Bracket, plain
from webster_1913.stripped import TARGET
from webster_1913.tables import read_table, write_table

WORD = r"[^\s(\[,;.]+"
ITEM = re.compile(
    rf"(?:\|\|\s*)?({WORD}(?:[ -]{WORD}){{0,3}}?)\s*(?:(\((?:[^()]|\([^()]*\))*\))|(?=,))"
    r"[\s,;]*(?:(?:or|and)\s+)?"
)
MEANING = re.compile(r"\([a-z]\)")  # `Ground plate (a)`
LONGEST = 70  # of the line with the bare headwords that comes before an entry
MOST = 8  # headwords in an entry


class More(NamedTuple):
    line: int
    number: int  # of the bracket in the entry
    head: str
    others: tuple[str, ...]  # headwords right before it that have no bracket
    old: str
    several: bool  # whether the entry has more than one headword


def items(line: str) -> list[tuple[str, str]]:
    """Return the headwords that a line begins with, and their brackets or nothing."""
    out, at = [], 0
    while len(out) < MOST and not (out and re.compile(PART).match(line, at)):
        m = ITEM.match(line, at)
        if not m or (m[2] and (LABEL.fullmatch(m[2]) or MEANING.fullmatch(m[2]))):
            break
        out.append((m[1], m[2] or ""))
        at = m.end()
    while out and not out[-1][1]:  # words after the last bracket, as `a, [L. ...`
        out.pop()
    return out


def entries(lines: list[str]) -> list[More]:
    """Return the brackets of the entries that pron.entries() leaves out."""
    done = {n for n, _, _ in pron.entries(lines)}
    out, bare = [], ""
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        before, bare = bare, line
        if n in done or len(before) > LONGEST:
            continue
        found = items(line)
        if not found or not (h := plain(found[0][0])) or not plain(before).startswith(h):
            continue
        others, number = [], 0
        for head, old in found:
            if old:
                number += 1
                out.append(More(n, number, head, tuple(others), old, len(found) > 1))
                others = []
            else:
                others.append(head)
    return out


def last(head: str) -> str:
    return plain(re.split("[ -]", head.rstrip("-"))[-1]) or plain(head)


def known() -> list[tuple[int, int, list[pron_rest.Box]]]:
    """Return line, page and parts of the brackets that have a place already; the later places replace the earlier."""
    out = {}
    wrong = pron_rest.wrong_places()
    for r in read_table("pron-places"):
        if r[3] and r[0] not in wrong:
            out[r[0]] = r
    for r in read_table("pron-rest"):
        out[r[0]] = r
    return sorted((int(r[0]), int(r[3]), pron_rest.boxes_of(r[4])) for r in out.values())


def search(lines: list[str]) -> tuple[list[More], dict[int, tuple[int, list[pron_rest.Box], str]]]:
    """Return the brackets, and page, parts and text of those that were found."""
    rows = entries(lines)
    around = pron.neighbours(lines, [(r.line, r.head, r.old) for r in rows])
    labels = collections.Counter(plain(m[1]) for x in lines for m in LABEL.finditer(x))
    labels = {x for x, n in labels.items() if n > 4}
    counts = collections.Counter(w for x in lines for w in re.findall("[a-z]{3,}", x))
    pages = pron_rest.load_pages()
    places = known()
    taken = collections.defaultdict(list)
    for _, page, boxes in places:
        taken[page] += boxes
    found: list[Bracket] = []
    where = []
    for b in pron.brackets(pages, labels, {w for w, n in counts.items() if n > 4}):
        boxes, _ = pron.bracket_boxes(pages[b.page], b.number)
        if not any(pron_rest.overlap(p, t) for p in boxes for t in taken[b.page]):
            # after these headwords a period is usual, and says nothing about inflection
            found.append(b._replace(inflected=False))
            where.append(boxes)
    # an entry stands between the pages of the entries before and after
    order = [n for n, _, _ in places]
    begins = [b.page for b in found]
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        k = bisect.bisect(order, r.line)
        first = places[k - 1][1] if k else scan.FIRST
        end = places[k][1] if k < len(places) else scan.LAST - 1
        if end - first > 3 or end < first:  # a wrong place, or a long gap
            first, end = (
                min(p for _, p, _ in places[max(0, k - 5) : k + 5]),
                max(p for _, p, _ in places[max(0, k - 5) : k + 5]),
            )
        groups[first, end].append(i)
    out = {}
    for (first, end), group in groups.items():
        right = range(bisect.bisect_left(begins, first), bisect.bisect(begins, end))
        scores = [[fit(rows[i], found[j], around[i]) for j in right] for i in group]
        for a, b in pron_rest.best_pairs(scores).items():
            j = right[b]
            out[group[a]] = (found[j].page, where[j], found[j].text)
    print(f"in the OCR text: {len(out)} of {len(rows)}", file=sys.stderr)
    for page, boxes, _ in out.values():
        taken[page] += boxes
    tasks = []
    for (first, end), group in groups.items():
        # the headword by which the reader's text names the bracket may be any of those it belongs to
        rest = [(i, plain(rows[i].head), around[i]) for i in group if i not in out]
        near = {p: taken[p] for p in range(first, end + 1) if p in taken}
        if rest:
            tasks.append((range(first, end + 1), rest, near, labels, True))
    for i, f, boxes, state in pron_rest.run(tasks):
        if state == "found":
            out[i] = (f.page, boxes, f.text)
    print(f"with the text of GLM-OCR: {len(out)}", file=sys.stderr)
    return rows, out


def fit(row: More, bracket: Bracket, around: set[str]) -> float:
    """Tell how well a bracket fits one of the headwords it may stand after."""
    return max(pron.likeness(last(h), bracket, around) for h in (row.head, *row.others))


def rows() -> list[tuple[str, ...]]:
    """Return the rows of pron-more.tsv."""
    lines = TARGET.read_text(encoding="utf-8").split("\n")
    wanted, found = search(lines)
    out = []
    for i, r in enumerate(wanted):
        page, boxes, text = found.get(i, ("", [], ""))
        shown = " ".join(":".join(map(str, b)) for b in boxes)
        name = f"{r.line}.{r.number}"
        out.append((name, r.head, r.old, str(page), shown, text.replace("\t", " ")))
    for several in (True, False):
        these = [i for i, r in enumerate(wanted) if r.several == several]
        print(
            f"{'several headwords' if several else 'one headword'}: "
            f"{len({wanted[i].line for i in these})} entries, {len(these)} brackets, "
            f"{sum(i in found for i in these)} with a place",
            file=sys.stderr,
        )
    return out


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", nargs="?", help="also make the sheets in work/pron/NAME/")


def work(args) -> None:
    """Run the command line of `pron-more`."""
    folder = pron.FOLDER / args.name if args.name else None
    if folder and folder.exists():
        sys.exit(f"{folder} exists already")
    table = rows()
    write_table("pron-more", table)
    if folder:
        pron.sheets([list(r) for r in table if r[3]], folder, pron_rest.picture)
