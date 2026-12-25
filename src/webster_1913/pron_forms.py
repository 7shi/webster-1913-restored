"""Find the pronunciations inside the entries, after those of the headwords: mostly of inflected forms.

- inflected forms: `[imp. & p. p. Abased (#); p. pr. & vb. n. Abasing.]`, `; pl. -ties (#).`
- run-on words: `-- Fun`gi*ci"dal (#), n.` in the middle of a paragraph
- others: words with accents, `Am`phi*c&?;"l`, and terms that begin a paragraph, `Genius loci (&?;)`

The headwords that got the bracket of such a form, as `Hang` that of `[imp. & p. p. Hung (hŭng)]`, are looked for once
more here. They keep their line number as `line`, and are not on the sheets.

A bracket is only looked for between the place of the headword of its entry and that of the next one, as found by
pron-places, pron-rest and pron-more; first in the OCR text of the scan, then in the text of GLM-OCR (see
pron_rest.py). So it can not be taken from a neighbour.

`pron-forms` writes work/tables/pron-forms.tsv with the columns of pron-places.tsv. `line` is the line in pg673.txt, an f,
and the number of the bracket among those of the line that are here, as `53148f2`. With a NAME it also makes the sheets
of them in work/pron/NAME/.
"""

import argparse
import bisect
import collections
import re
import sys
from typing import NamedTuple

from webster_1913 import pron, pron_more, pron_rest, scan
from webster_1913.pron import LABEL, OTHER, plain
from webster_1913.stripped import TARGET
from webster_1913.tables import read_table, write_table

BRACKET = re.compile(r"\((?:[^()]|\([^()]*\))*\)")
INNER = re.compile(r"(?<=[( ])([^\s(\[,;:]+) (\([^()]*\))")  # `Crowed (Crown (kr?n), Obs.)`
LOST = re.compile(r"[#?]")  # `(#)`, `(?)`, `(&?;)`, `(k?"z?)`
MARK = r"(?:imp|p\. ?p|p\.? ?pr|vb\. ?n|pl|compar|comp|superl|sing|fem|pres|nom|poss|obj|object)\b"
LANGUAGE = re.compile(
    r"[;,]?\s*\b(?:NL|E|L|F|It|G|Sp|Gr|Heb)\."
)  # `; pl. L. Nimbi (#), E. Nimbuses (#)`
SPAN = 80  # letters from the mark to the bracket
WORD = re.compile(r"([^\s(\[,;:]+)[\s,.]*$")
# the abbreviation before a form, as in print and as the OCR text has it
MARKS = {
    "part": re.compile(r"vb?\W+[nr]|\bp\W+[pv]r|pr\W+&", re.IGNORECASE),
    "past": re.compile(r"\bp\W+p\b|\bimp\b", re.IGNORECASE),
    "plural": re.compile(r"\bp[li1j]\b"),
    "superlative": re.compile(r"\bsup\w+", re.IGNORECASE),
    "comparative": re.compile(r"\bcomp\w*", re.IGNORECASE),
}
RIGHT_BEFORE = re.compile(
    r"(?:\bp\W+p|\bimp|\bvb\W+\w\w?|\bp[li1j]|\bsup[ec]\w{0,3}\.|\bCompar?\.)\W*(?:\b[EL]\W+)?$"
)  # the mark of the form that comes next
LETTER = 16  # width of a letter of a pronunciation, amply
BACK = 9  # words before a bracket that may have the mark
LIKE = 0.45  # likeness of a form after the same mark; the small capitals are often misread
KINDS = "inflected", "run-on", "other", "headword"
Place = tuple[int, int, int, int]  # image, column, top, left


class Form(NamedTuple):
    line: int
    number: int
    head: str
    old: str
    kind: str
    mark: str
    start: int = 0  # of the bracket in the line


def mark_of(before: str) -> str:
    """Return the name of the last mark in a text."""
    ends = {name: m.end() for name, x in MARKS.items() for m in x.finditer(before)}
    return max(ends, key=ends.get, default="")


def kind_of(before: str, old: str) -> str:
    """Tell what the word before a bracket is, or return "" if this is no pronunciation."""
    lost = bool(LOST.search(old))
    inner = old.strip("() ")
    if not lost and (
        re.search(r"[A-Z=]|\.$", inner) or len(inner.split()) > 1 and " or " not in inner
    ):
        return ""
    if re.search(r"(?:\bGr|\bLL?|\bAS|\bcf|\bSkr|\bF|\bfr)\.\s*$|[+(]\s*$", before):
        return ""  # a lost word of another language
    word = WORD.search(before)
    if not word or not plain(word[1]):
        return ""
    if re.search(r"--\s*[^\s(\[]+(?: [^\s(\[]+)?\s*$", before):
        return "run-on"
    opened = before.rfind("[") > before.rfind("]")
    if opened:
        near = before[before.rfind("[") + 1 :]
        return (
            "inflected" if re.match(rf"\W*(?:\w+[. ]+){{0,3}}?{MARK}", near, re.IGNORECASE) else ""
        )
    near = BRACKET.sub(" ", before[before.rfind("]") + 1 :])  # those of the forms before
    near = LANGUAGE.sub(",", near[-SPAN:])
    if re.search(rf"[;.,:)]\s*(?:{MARK}\W+)+(?:[^.;\[\]]*)$", near, re.IGNORECASE):
        return "inflected"
    if lost and (re.search(r'["`*]', word[1]) or len(before.split()) <= 4 and "[" not in before):
        return "other"
    return ""


def forms(lines: list[str]) -> list[Form]:
    """Return the brackets for a pronunciation that belong to no headword of pron.py and pron_more.py."""
    used = collections.defaultdict(collections.Counter)
    for n, _, old in pron.entries(lines):
        used[n][old] += 1
    for r in pron_more.entries(lines):
        used[r.line][r.old] += 1
    out = []
    for n, line in enumerate(lines, 1):
        number = 0
        for m in BRACKET.finditer(line):
            if used[n][m[0]]:
                used[n][m[0]] -= 1
                continue
            if LABEL.fullmatch(m[0]) or (OTHER.fullmatch(m[0]) and not LOST.search(m[0])):
                continue
            before = line[max(0, m.start() - 400) : m.start()]
            if kind := kind_of(before, m[0]):
                number += 1
                head, old, start = WORD.search(before)[1], m[0], m.start()
                if (inner := INNER.search(old)) and LOST.search(inner[2]):
                    head, old, start = inner[1], inner[2], start + inner.start(2)
                head = re.sub(r"^(?:pl|p|[EL]|Compar)\.(?=[\w-])", "", head)
                out.append(Form(n, number, head, old, kind, mark_of(before[-SPAN:]), start))
    return out


def split(words: list[scan.Word]) -> list[scan.Word]:
    """Part the brackets from the words that the OCR text joins them to, as `Actiniae(-e).`"""
    out = []
    for w in words:
        at = w.text.find("(")
        if at < 2 or not plain(w.text[:at]):
            out.append(w)
            continue
        middle = max(w.left + 10, w.right - LETTER * (len(w.text) - at))
        out.append(w._replace(text=w.text[:at], right=middle))
        out.append(w._replace(text=w.text[at:], left=middle))
    return out


def order_of(pages: list[list[scan.Word]]):
    """Return a function that gives the place of a box in the order of reading."""
    columns = {}

    def order(page: int, box: pron_rest.Box) -> Place:
        if page not in columns:
            columns[page] = [c[0] - 45 for c in scan.full_columns(pages, page)]
        column = max(bisect.bisect(columns[page], box[0] + 20), 1)
        return page, column, box[1], box[0]

    return order


def earlier(a: Place, b: Place) -> bool:
    """Tell whether a stands before b; words of one line differ a little in height."""
    if a[:2] != b[:2]:
        return a[:2] < b[:2]
    return a[3] < b[3] if abs(a[2] - b[2]) <= 14 else a[2] < b[2]


def misplaced() -> set[str]:
    """Return the entries whose place turned out to be that of another bracket, maybe of one of these."""
    out = set()
    for run in ("", "run-09/", "run-10/", "run-11/", "run-12/", "run-13/", "run-14/"):
        for x in (pron.FOLDER / f"{run}fixes.tsv").read_text(encoding="utf-8").split("\n")[1:]:
            f = x.split("\t")
            if len(f) == 6 and (f[4] == "?" or "place" in f[5] or "word" in f[5]):
                out.add(f[0])
    return out


def after_mark(words: list[scan.Word], k: int) -> bool:
    """Tell whether the word before bracket k is the form that a mark right before it announces."""
    end = k - 1
    if end > 0 and words[end - 1].text.endswith("-") and words[end - 1].line != words[end].line:
        end -= 1
    return bool(RIGHT_BEFORE.search(" ".join(w.text for w in words[max(0, end - 5) : end])))


def of_forms(pages: list[list[scan.Word]]) -> list[list[str]]:
    """Return the headwords, as rows of the tables, that got the bracket of an inflected form."""
    rows = {}
    for table in ("pron-places", "pron-rest", "pron-more"):
        rows |= {r[0]: r for r in read_table(table) if r[3]}
    wrong, out = misplaced(), []
    for r in rows.values():
        box = pron_rest.boxes_of(r[4])[0]
        words = pages[int(r[3])]
        k = next(
            (
                k
                for k, w in enumerate(words)
                if w.text[:1] == "(" and pron_rest.overlap((w.left, w.top, w.right, w.bottom), box)
            ),
            0,
        )
        if k and r[0] not in wrong and after_mark(words, k):
            out.append(r)
    return out


def places(wrong: set[str]) -> list[tuple[int, int, list[pron_rest.Box]]]:
    """Return line, page and parts of the brackets of the headwords."""
    out = [x for x in pron_more.known() if str(x[0]) not in wrong]
    for r in read_table("pron-more"):
        if r[3] and r[0] not in wrong:
            out.append((int(r[0].split(".")[0]), int(r[3]), pron_rest.boxes_of(r[4])))
    return out


def anchors(order, known) -> list[tuple[int, Place, Place]]:
    """Return line, begin and end of the first bracket of the entries, without those that break the order."""
    first = {}
    for n, page, boxes in known:
        first.setdefault(n, (page, boxes))
    rows = [(n, order(p, b[0]), order(p, b[-1])) for n, (p, b) in sorted(first.items())]
    kept = scan.rising([(k, r[1]) for k, r in enumerate(rows)])
    return [rows[k] for k, _ in kept]


def own_head(line: str) -> str:
    """Return the letters of the headword that a line begins with."""
    return plain(re.split(r"[\s,(]", line.strip("| -"))[0])


def fit(row: Form, bracket: pron.Bracket, joined: str, mark: str, around: set[str]) -> float:
    """Tell how well a bracket fits a form. `joined` is the word before it with its beginning in the line above."""
    head = plain(row.head)
    whole = bracket._replace(before=joined)
    r = max(pron.likeness(head, bracket, around), pron.likeness(head, whole, around))
    if row.kind == "headword":
        return 0 if mark.endswith("!") else r
    if not r and mark and mark.rstrip("!") == row.mark:
        like = max(pron.alike(head, bracket.before), pron.alike(head, joined))
        r = 0.8 * like if like >= LIKE else 0
    return r


def search(lines: list[str]) -> tuple[list[Form], dict[int, tuple[int, list[pron_rest.Box], str]]]:
    """Return the brackets, and page, parts and text of those that were found."""
    pages = [split(words) for words in pron_rest.load_pages()]
    again = of_forms(pages)
    known = places(misplaced() | {r[0] for r in again})
    rows = forms(lines)
    for r in again:
        line, _, number = r[0].partition(".")
        rows.append(Form(int(line), int(number or 0) - 99, r[1], r[2], "headword", ""))
    rows.sort()
    around = pron.neighbours(lines, [(r.line, r.head, r.old) for r in rows])
    for i, r in enumerate(rows):
        around[i] |= {
            plain(x.head) for x in rows[max(0, i - 4) : i + 5] if abs(x.line - r.line) < 60
        }
        # the bracket of its own headword is taken already
        own = own_head(lines[r.line - 1])
        stem = own[:-1] if own[-1:] in ("e", "y") else own
        around[i] -= {own + "s"} | {stem + x for x in ("ed", "ied", "ing", "ies", "est")}
        around[i] -= {plain(r.head), own, ""}
    labels = collections.Counter(plain(m[1]) for x in lines for m in LABEL.finditer(x))
    labels = {x for x, n in labels.items() if n > 4}
    counts = collections.Counter(w for x in lines for w in re.findall("[a-z]{3,}", x))
    order = order_of(pages)
    fixed = anchors(order, known)
    taken = collections.defaultdict(list)
    for _, page, boxes in known:
        taken[page] += boxes
    found, tops = [], {}
    for page, words in enumerate(pages):  # brackets of one line differ a little in height
        for w in words:
            tops[page, w.line] = min(w.top, tops.get((page, w.line), w.top))
    for b in pron.brackets(pages, set(), {w for w, n in counts.items() if n > 4}):
        if b.text[1:2].isupper() and plain(b.text) in labels:
            continue  # `(lad)` of Laid is no label
        boxes, _ = pron.bracket_boxes(pages[b.page], b.number)
        if not any(pron_rest.overlap(p, t) for p in boxes for t in taken[b.page]):
            top = tops[b.page, pages[b.page][b.number].line]
            here = order(b.page, boxes[0])
            words = pages[b.page][max(0, b.number - BACK) : b.number]
            joined = b.before
            if len(words) > 1 and words[-2].text.endswith("-") and words[-2].line != words[-1].line:
                joined = plain(words[-2].text) + joined
            mark = mark_of(" ".join(w.text for w in words))
            if after_mark(pages[b.page], b.number):
                mark = f"{mark}!"
            b = b._replace(inflected=False)
            found.append((here, (b, joined, mark), boxes, (*here[:2], top, here[3])))
    found.sort(key=lambda x: x[3])
    begins = [x[0][:2] for x in found]
    at = [n for n, _, _ in fixed]
    names = [own_head(lines[n - 1]) for n in at]
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        # an entry of the same spelling may have its bracket in another order in print
        name = own_head(lines[r.line - 1])
        first = bisect.bisect(at, r.line) - 1
        last = first + 1
        while first >= 0 and names[first] == name:
            first -= 1
        while last < len(at) and names[last] == name:
            last += 1
        groups[first, last].append(i)
    out, tasks, limits, gone = {}, [], {}, set()
    for (k, end), group in groups.items():
        first = fixed[k][1] if k >= 0 else (scan.FIRST, 0, 0, 0)
        last = fixed[end][1] if end < len(fixed) else (scan.LAST, 0, 0, 0)
        near = range(bisect.bisect_left(begins, first[:2]), bisect.bisect(begins, last[:2]))
        right = [
            j
            for j in near
            if j not in gone and earlier(first, found[j][0]) and earlier(found[j][0], last)
        ]
        scores = [[fit(rows[i], *found[j][1], around[i]) for j in right] for i in group]
        for a, b in pron_rest.best_pairs(scores).items():
            _, (bracket, _, _), boxes, _ = found[right[b]]
            gone.add(right[b])
            out[group[a]] = bracket.page, boxes, bracket.text
        limits |= dict.fromkeys(group, (first, last))
    print(f"in the OCR text: {len(out)} of {len(rows)}", file=sys.stderr)
    for page, boxes, _ in out.values():
        taken[page] += boxes
    for group in groups.values():
        first, last = limits[group[0]]
        wide = range(first[0], min(last[0], scan.LAST - 1) + 1)
        rest = [(i, plain(rows[i].head), around[i]) for i in group if i not in out]
        if rest and len(wide) < 5:
            near = {p: taken[p] for p in wide if p in taken}
            tasks.append((wide, rest, near, labels, True))
    outside = 0
    for i, f, boxes, state in pron_rest.run(tasks):
        if state == "found":
            here = order(f.page, boxes[0])
            if earlier(limits[i][0], here) and earlier(here, limits[i][1]):
                out[i] = f.page, boxes, f.text
            else:
                outside += 1
    print(f"with the text of GLM-OCR: {len(out)}; refused: {outside}", file=sys.stderr)
    return rows, out


def rows() -> list[tuple[str, ...]]:
    """Return the rows of pron-forms.tsv."""
    lines = TARGET.read_text(encoding="utf-8").split("\n")
    wanted, found = search(lines)
    out = []
    for i, r in enumerate(wanted):
        page, boxes, text = found.get(i, ("", [], ""))
        shown = " ".join(":".join(map(str, b)) for b in boxes)
        name = f"{r.line}f{r.number}"
        if r.kind == "headword":
            name = f"{r.line}.{r.number + 99}".removesuffix(".0")
        out.append((name, r.head, r.old, str(page), shown, text.replace("\t", " ")))
    for kind in KINDS:
        these = [i for i, r in enumerate(wanted) if r.kind == kind]
        print(
            f"{kind}: {len(these)} brackets, {sum(i in found for i in these)} with a place",
            file=sys.stderr,
        )
    return out


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", nargs="?", help="also make the sheets in work/pron/NAME/")


def work(args) -> None:
    """Run the command line of `pron-forms`."""
    folder = pron.FOLDER / args.name if args.name else None
    if folder and folder.exists():
        sys.exit(f"{folder} exists already")
    table = rows()
    write_table("pron-forms", table)
    if folder:
        pron.sheets([list(r) for r in table if r[3] and "f" in r[0]], folder, pron_rest.picture)
