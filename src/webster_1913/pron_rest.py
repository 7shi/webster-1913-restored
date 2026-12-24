"""Find the pronunciations that pron-places missed, with the text of whole pages read by GLM-OCR.

The OCR text of the scan loses a headword or its bracket now and then. GLM-OCR reads the letters better, but gives no
positions, and its marks of the pronunciation are unreliable (`sh scripts/ocr.sh pages`). So its text says where
the bracket is among the words, and the words around it, which are in both texts, say where that is on the page.

`pron-rest` looks for the entries without a place, and those whose place turned out to be wrong (`?` in
work/pron/fixes.tsv). It writes work/tables/pron-rest.tsv, with the columns of pron-places.tsv; the last one has what
GLM-OCR read. With a NAME it also makes the sheets of them in work/pron/NAME/.
"""

import argparse
import bisect
import collections
import difflib
import functools
import multiprocessing
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import NamedTuple

from webster_1913 import pron, scan
from webster_1913.pron import alike, plain
from webster_1913.sources import ROOT
from webster_1913.stripped import TARGET
from webster_1913.tables import read_table, write_table

PAGES = ROOT / "work" / "answers" / "glm-ocr-pages"
FIXES = pron.FOLDER / "fixes.tsv"
BRACKET = re.compile(r"\((?:[^()\n]|\([^()\n]*\))*\)")
PICTURES = scan.CROPS.parent / "pages"
EMPTY = 65  # wider than the space after a headword
LEAST = 0.75  # likeness of a headword and what GLM-OCR has for it
WORDS = 4  # in a headword
Box = tuple[int, int, int, int]


class Found(NamedTuple):
    page: int
    column: int
    piece: int
    at: int  # position in the text of the piece
    heads: tuple[str, ...]  # the last word before the bracket, the last two, and so on
    begins: bool  # whether a paragraph begins with the headword
    text: str


def brackets(page: int, labels: set[str], final: bool = False) -> list[Found]:
    """Return the brackets of a page that may be pronunciations, in their order; with `final` also before a period."""
    out = []
    for column in (1, 2, 3):
        for piece in (1, 2, 3, 4):
            text = (PAGES / f"{page:04}-{column}-{piece}.txt").read_text(encoding="utf-8")
            for m in BRACKET.finditer(text):
                inner = plain(m[0])
                if inner in labels or pron.SPECIES.fullmatch(m[0].strip("()*")):
                    continue
                # after the pronunciation of a plural or a participle comes a period
                if re.fullmatch(r"\(\W*\w?\W*\)", m[0]):
                    continue
                if text[m.end() : m.end() + 1] == "." and not final:
                    continue
                line = text[text.rfind("\n", 0, m.start()) + 1 : m.start()]
                words = [w for w in line.split() if plain(w)][-WORDS:]
                heads = tuple(plain("".join(words[-k:])) for k in range(1, len(words) + 1))
                if heads:
                    begins = len([w for w in line.split() if plain(w)]) <= WORDS
                    out.append(Found(page, column, piece, m.start(), heads, begins, m[0]))
    return out


def score(head: str, found: Found, around: set[str]) -> float:
    """Tell how well a bracket fits a headword, or return 0."""
    word = max(found.heads, key=lambda x: alike(head, x))
    r = alike(head, word)
    if r < LEAST or (r < 1 and pron.closer(around - {head}, word, r)):
        return 0
    if len(head) < 4 and not found.begins:
        return 0
    return r + (0.5 if found.begins else 0)


def pair(heads: list[str], found: list[Found], around: list[set[str]]) -> dict[int, int]:
    """Pair headwords with brackets, both in the order of the dictionary, so that the sum of the scores is highest."""
    return best_pairs([[score(h, f, a) for f in found] for h, a in zip(heads, around, strict=True)])


def best_pairs(scores: list[list[float]]) -> dict[int, int]:
    """Return the pairs of row and column, both in their order, with the highest sum of the scores; 0 is no pair."""
    rows, columns = len(scores), len(scores[0]) if scores else 0
    best = [[0.0] * (columns + 1) for _ in range(rows + 1)]
    for a in range(rows - 1, -1, -1):
        for b in range(columns - 1, -1, -1):
            both = best[a + 1][b + 1] + scores[a][b] if scores[a][b] else 0
            best[a][b] = max(best[a + 1][b], best[a][b + 1], both)
    out, a, b = {}, 0, 0
    while a < rows and b < columns:
        if best[a][b] == best[a + 1][b]:
            a += 1
        elif best[a][b] == best[a][b + 1]:
            b += 1
        else:
            out[a] = b
            a, b = a + 1, b + 1
    return out


def same_line(a: Box, b: Box) -> bool:
    """Tell whether two boxes stand beside each other."""
    return min(a[3], b[3]) - max(a[1], b[1]) > 0.4 * min(a[3] - a[1], b[3] - b[1])


def locate(words: list[scan.Word], column: Box, text: str, at: int, head: str) -> list[Box]:
    """Return the parts of the bracket at this position of the text, from the words that both texts have."""
    end = at + len(BRACKET.match(text, at)[0])
    # a pronunciation may be written as one word or more in either text
    mine = [
        (m.start(), plain(m[0])) for m in re.finditer(r"\S+", text) if not at <= m.start() < end
    ]
    mine = [(n, x) for n, x in mine if len(x) > 1]
    theirs = [(k, plain(w.text)) for k, w in enumerate(words)]
    theirs = [(k, x) for k, x in theirs if len(x) > 1]
    matcher = difflib.SequenceMatcher(None, [x for _, x in mine], [x for _, x in theirs], False)
    before, after = None, None
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            if mine[a + k][0] < at:
                before = theirs[b + k][0]
            elif after is None:
                after = theirs[b + k][0]
    if before is not None and alike(head, plain(words[before].text)) >= 0.6:
        # it may be the pronunciation, and the headword is misread: go back to the opening bracket
        for k in range(before, max(-1, before - 8), -1):
            if k < before and ")" in words[k].text:
                break  # the bracket of another word
            if words[k].text.startswith("("):
                before = k - 1 if k else None
                break
    first = 0 if before is None else before + 1
    gap = range(first, len(words) if after is None else after)
    if not gap or len(gap) > 40:
        return []
    # begin after the headword, which may be misread, and end with the bracket
    near = [k for k in gap if alike(head, plain(words[k].text)) >= 0.6]
    exact = before is not None and alike(head, plain(words[before].text)) >= 0.6
    if near and not exact:
        # the pronunciation itself may be like the headword
        opening = next((k for k in gap if k <= near[0] and "(" in words[k].text), None)
        if opening is not None:
            near, exact = [], True
            gap = range(opening, gap[-1] + 1)
            before = None
        else:
            gap = range(near[0] + 1, gap[-1] + 1)
    # the bracket may be missing in the OCR text
    left = (
        words[near[0]]
        if near and not exact
        else words[before]
        if before is not None and exact
        else None
    )
    if left and gap and same_line(left[1:5], words[gap[0]][1:5]):
        right = words[gap[0]]
        if right.left - left.right > EMPTY:
            return [
                (left.right, min(left.top, right.top), right.left, max(left.bottom, right.bottom))
            ]
    if gap and not left and re.match(pron.PART, words[gap[0]].text):
        # nor is the headword there; it begins the line
        w = words[gap[0]]
        if 100 < w.left - column[0] < 700:
            return [(column[0], w.top, w.left, w.bottom)]
    opening = next((k for k in gap[:4] if "(" in words[k].text), None)
    if opening is not None:
        gap = range(opening, gap[-1] + 1)
    elif not near and not exact and len(gap) > 8:
        return []
    closing = next((k for k in gap if re.search(r"\)\W*$", words[k].text)), None)
    if closing is not None and closing - gap[0] < 9:
        gap = gap[: closing - gap[0] + 1]
    else:  # up to the part of speech, or the bracket of the etymology
        stop = re.compile(pron.PART + r"|\[.*|.*\]")
        gap = gap[: next((k for k, g in enumerate(gap) if stop.match(words[g].text)), 4)]

    lines: list[list[scan.Word]] = []
    for k in gap:
        if lines and same_line(lines[-1][-1][1:5], words[k][1:5]):
            lines[-1].append(words[k])
        else:
            lines.append([words[k]])
    return [
        (
            min(w.left for w in x),
            min(w.top for w in x),
            max(w.right for w in x),
            max(w.bottom for w in x),
        )
        for x in lines[:2]
    ]


@functools.cache
def load_pages() -> list[list[scan.Word]]:
    return scan.load_words()


def _locate(head: str, f: Found) -> list[Box]:
    pages = load_pages()
    left, top, right, bottom = scan.full_columns(pages, f.page)[f.column - 1]
    height = bottom - top + 55
    low = top - 25 + height * (f.piece - 1) // 4 - 60
    high = top - 25 + height * f.piece // 4 + 60
    words = [
        w
        for w in pages[f.page]
        if left - 45 <= (w.left + w.right) / 2 <= right + 30 and low <= w.top <= high
    ]
    text = (PAGES / f"{f.page:04}-{f.column}-{f.piece}.txt").read_text(encoding="utf-8")
    return locate(words, (left, top, right, bottom), text, f.at, head)


def overlap(a: Box, b: Box) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > 20 and min(a[3], b[3]) - max(a[1], b[1]) > 8


def _gap(task) -> list[tuple[int, Found, list[Box], str]]:
    """Find the brackets of entries that follow each other: their number, the bracket, its place, and what came of it."""
    pages, group, taken, labels, final = task
    found = [f for page in pages for f in brackets(page, labels, final)]
    out = []
    while group and found:
        pairs = pair([h for _, h, _ in group], found, [x for _, _, x in group])
        gone = set()
        for a, b in pairs.items():
            n, head, _ = group[a]
            parts = _locate(head, found[b])
            if any(overlap(p, t) for p in parts for t in taken.get(found[b].page, [])):
                gone.add(b)  # it belongs to another entry, maybe one that is spelled alike
                out.append((n, found[b], parts, "taken"))
            else:
                out.append((n, found[b], parts, "found" if parts else "not located"))
        if not gone:
            break
        out = [x for x in out if x[3] == "taken"]
        found = [f for b, f in enumerate(found) if b not in gone]
    return out


def run(tasks: list[tuple]) -> list[tuple[int, Found, list[Box], str]]:
    """Do the tasks of _gap()."""
    load_pages()  # once, before the processes are forked
    with ProcessPoolExecutor(scan.WORKERS, multiprocessing.get_context("fork")) as pool:
        return [x for part in pool.map(_gap, tasks, chunksize=20) for x in part]


def wrong_places() -> dict[str, str]:
    """Return the entries whose place turned out to be wrong, and the reason."""
    if not FIXES.exists():
        return {}
    rows = [x.split("\t") for x in FIXES.read_text(encoding="utf-8").split("\n")[1:]]
    return {f[0]: f[5] for f in rows if len(f) == 6 and f[4] == "?"}


def boxes_of(shown: str) -> list[Box]:
    return [tuple(map(int, b.split(":"))) for b in shown.split(" ")]


def rest() -> list[tuple[str, ...]]:
    """Return the rows of pron-rest.tsv."""
    lines = TARGET.read_text(encoding="utf-8").split("\n")
    entries = pron.entries(lines)
    around = pron.neighbours(lines, entries)
    rows = read_table("pron-places")
    wrong = wrong_places()
    labels = collections.Counter(plain(m[1]) for x in lines for m in pron.LABEL.finditer(x))
    labels = {x for x, n in labels.items() if n > 4}
    known = [n for n, r in enumerate(rows) if r[3] and r[0] not in wrong]
    taken = collections.defaultdict(list)
    for n in known:
        taken[int(rows[n][3])] += boxes_of(rows[n][4])
    gaps = collections.defaultdict(list)  # entries between the same two that have a place
    for n, r in enumerate(rows):
        if (not r[3] or r[0] in wrong) and wrong.get(r[0]) != "faded":
            k = bisect.bisect(known, n)
            first = int(rows[known[k - 1]][3]) if k else scan.FIRST
            last = int(rows[known[k]][3]) if k < len(known) else scan.LAST - 1
            gaps[first, last].append(n)
    tasks = []
    for (first, last), group in gaps.items():
        pages = range(first, last + 1)
        near = {page: taken[page] for page in pages if page in taken}
        tasks.append(
            (pages, [(n, plain(rows[n][1]), around[n]) for n in group], near, labels, False)
        )
    results = run(tasks)
    out, counts = [], collections.Counter(entries=sum(map(len, gaps.values())))
    for n, f, parts, state in sorted(results, key=lambda x: x[0]):
        counts[state] += 1
        if state == "found":
            shown = " ".join(":".join(map(str, p)) for p in parts)
            out.append((*rows[n][:3], str(f.page), shown, f.text.replace("\t", " ")))
    print(", ".join(f"{k}: {v}" for k, v in counts.items()), file=sys.stderr)
    return out


def picture(page: int):
    """Put the image of a page together from the pieces of its columns (see scan.cut_pages), which is faster."""
    from PIL import Image

    columns = scan.full_columns(load_pages(), page)
    size = max(c[2] for c in columns) + 100, max(c[3] for c in columns) + 100
    whole = Image.new("L", size, 255)
    for c, (left, top, _, _) in enumerate(columns, 1):
        y = top - 25
        for p in (1, 2, 3, 4):
            with Image.open(PICTURES / f"{page:04}-{c}-{p}.png") as piece:
                whole.paste(piece, (left - 45, y))
                y += piece.height
    return whole


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", nargs="?", help="also make the sheets in work/pron/NAME/")


def work(args) -> None:
    """Run the command line of `pron-rest`."""
    folder = pron.FOLDER / args.name if args.name else None
    if folder and folder.exists():
        sys.exit(f"{folder} exists already")
    rows = rest()
    write_table("pron-rest", rows)
    if folder:
        pron.sheets([list(r) for r in rows], folder, picture)
