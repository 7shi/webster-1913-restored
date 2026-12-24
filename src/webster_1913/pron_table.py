"""Collect the pronunciations that were read, and put them into #29765.

`pron-table` joins the results of the runs in work/pron/ with the headwords of #29765, and writes
work/analysis/pronunciations.tsv:

- line: the line of the headword in the body of #29765 as downloaded, counted from the line after the START marker; `-`
  if the headword was not found there
- head: the headword as #29765 writes it, with `*` between syllables and `"` and ` for the accents. Without a line it
  is that of #673
- pron: the pronunciation with its brackets, in the notation of pron.py; `?` if it is not known
- image: the image of the scan, counted from 0; `-` if no place was found
- reader: who read it. Corrections are by another reader than the rest

The bracket often has only the part that differs from the entry before, as `(-m_e_nt)`. It is kept as printed.

The headwords with a bracket come from #673 (see `entries` in pron.py). Both editions have the same order, so an entry is
looked for between two that are certain. Among equal headwords the part of speech and the beginning of the text decide.

`pron-patch` writes patches/pronunciations.patch from this table and from nothing else. It comes on top of the three patches
for the etymologies. The bracket goes after the headword, in place of what is left of the old one.
"""

import bisect
import collections
import difflib
import re
import sys
from typing import NamedTuple

from webster_1913 import patch, pron, scan, sources
from webster_1913.sources import ANALYSIS
from webster_1913.text import load_text

TABLE = ANALYSIS / "pronunciations.tsv"
HEADER = ("line", "head", "pron", "image", "reader")
TITLE = "Pronunciations of Project Gutenberg #29765 after print.patch, read from a scan of 1898"
SONNET, OPUS = "Claude Sonnet 5.6", "Claude Opus 5.6"
# the results in the order in which they replace each other
RUNS = [f"run-0{n}" for n in range(1, 9)]
UNKNOWN = "?"
POS = re.compile(rf"(?<![\w.]){pron.PART}(?:\s*(?:&\s*)?(?:t|i|pl|impers|sing)\.)*")
# what is left of a bracket: `(#; 277)`, `(krth)`; or `(`, `(k`, `( or `, which are not closed, before `, n.` or ` v. t.`
LEFT = re.compile(rf" ?(\([^()]*?(?=,? *{pron.PART})|\((?:[^()]|\([^()]*\))*\)|\((?=[,;.]))")
SAME, LIKE = 0.45, 0.75  # least likeness of the texts of equal and of similar headwords
SPELLING = 0.6  # least likeness of similar headwords
SIZE = 110  # letters of the text that are compared
AWAY = 2000  # lines; a few entries have another order in #673


class Form(NamedTuple):
    line: int
    start: int
    end: int
    head: str
    pos: str


def readings() -> dict[str, tuple[str, str, str]]:
    """Return (pronunciation, image, reader) for each line of #673 that was read."""
    out = {}

    def rows(name: str) -> list[list[str]]:
        text = (pron.FOLDER / name).read_text(encoding="utf-8")
        return [x.split("\t") for x in text.splitlines()[1:]]

    def read(run: str) -> None:
        for line, _, image, found, *_ in rows(f"{run}/checked.tsv"):
            out[line] = found or UNKNOWN, image, SONNET

    def fix(name: str) -> None:
        for line, _, image, _, new, _ in rows(name):
            out[line] = new or UNKNOWN, image, OPUS

    for run in RUNS:
        read(run)
    fix("fixes.tsv")
    read("run-09")
    fix("run-09/fixes.tsv")
    fix("run-10/fixes.tsv")
    fix("run-11/fixes.tsv")
    return out


def key(head: str) -> str:
    return re.sub(r"[\s|]", "", head)


def letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower().replace("æ", "ae").replace("œ", "oe"))


def part_of_speech(text: str) -> str:
    m = POS.search(text[:60])
    return re.sub(r"\s", "", m[0]) if m else ""


def forms(lines: list[str]) -> list[Form]:
    """Return the headwords of #29765, and the derived words in the text: `-- Smut"ti*ly, adv.`"""
    out = []
    for n, x in enumerate(lines, 1):
        before = lines[n - 2] if n > 1 else ""
        if x and x != x.upper() and before == before.upper() and not x.startswith("Defn"):
            # the headwords end at the part of speech or at the first bracket
            stop = min(
                [m.start() for m in (POS.search(x), re.search(r"\s?[\[(]", x)) if m] or [len(x)]
            )
            pos = part_of_speech(x[stop:].split("Etym:")[0]) or part_of_speech(x)
            for m in re.finditer(r"(?:(?!,|;| or ).)+", x[:stop]):
                if head := re.sub(r"^\s*(?:or )?\s*", "", m[0]).rstrip():
                    start = m.start() + m[0].index(head)
                    out.append(Form(n, start, start + len(head), head, pos))
        for m in re.finditer(r"(?:^|-- ?)(?=\S*[*\"`])([^\s,;()\[\]]+)(?=,| ?\()", x):
            if m.start() or x.startswith("--"):
                pos = part_of_speech(x[m.end() :] + " " + (lines[n] if n < len(lines) else ""))
                out.append(Form(n, m.start(1), m.end(1), m[1], pos))
    return out


def text_after(lines: list[str], form: Form) -> str:
    """Return the first letters of an entry after the headword."""
    parts = [lines[form.line - 1][form.end :]]
    for n in range(form.line, len(lines)):
        x = lines[n]
        if sum(map(len, parts)) > 3 * SIZE or (x and x == x.upper() and not lines[n - 1]):
            break
        parts.append(re.sub(r"^Defn: ", " ", x))
    return beginning(" ".join(parts))


def beginning(text: str) -> str:
    text = re.sub(r"\([^()]*[#?][^()]*\)|\bEtym:", " ", text)
    return letters(re.sub(r"\([^()\s]*\)(?=,)", " ", text))[:SIZE]


def likeness(a: str, b: str) -> float:
    size = min(len(a), len(b))
    if not size:
        return 1.0
    return difflib.SequenceMatcher(None, a[:size], b[:size], False).ratio()


def join(rows: list[pron.Entry], tagged: list[str], lines: list[str]) -> dict[int, Form]:
    """Return the headword of #29765 for each entry of #673 that has one."""
    found = forms(lines)
    where = collections.defaultdict(list)
    for form in found:
        where[key(form.head)].append(form)
    texts = {}
    for n, head, old in rows:
        after = tagged[n - 1].split(old, 1)[1]
        texts[n] = part_of_speech(after), beginning(after)
    begins: dict[Form, str] = {}

    def score(n: int, form: Form) -> float:
        if form not in begins:
            begins[form] = text_after(lines, form)
        return likeness(texts[n][1], begins[form])

    certain = [
        (n, forms_[0].line)
        for n, head, _ in rows
        if len(forms_ := where.get(key(head), [])) == 1 and texts[n][0] == forms_[0].pos
    ]
    chain = [x for x in scan.rising(certain)]
    left, right = [a for a, _ in chain], [b for _, b in chain]
    at = [form.line for form in found]
    pairs = []
    for n, head, _ in rows:
        k = bisect.bisect_left(left, n)
        first = right[k] if k < len(left) and left[k] == n else right[k - 1] if k else 0
        last = right[k] if k < len(right) else len(lines)
        pos = texts[n][0]
        for form in where.get(key(head), ()):
            if first <= form.line <= last and (r := score(n, form)) + (form.pos == pos) >= SAME:
                pairs.append((2 + r + (form.pos == pos), n, form))
        near = found[bisect.bisect_left(at, first) : bisect.bisect_right(at, last)]
        for form in near if len(near) < 400 else ():
            spelled = pron.alike(letters(head), letters(form.head))
            if key(form.head) == key(head) or spelled < SPELLING:
                continue
            if (form.pos == pos or spelled > 0.9) and (r := score(n, form)) >= LIKE:
                pairs.append((r + spelled, n, form))
    out: dict[int, Form] = {}
    taken = set()

    def take() -> None:
        for _, n, form in sorted(pairs, key=lambda x: (-x[0], x[1], x[2])):
            if n not in out and form not in taken:
                out[n] = form
                taken.add(form)
        pairs.clear()

    take()
    for n, head, _ in rows:
        if n not in out:
            k = min(bisect.bisect_left(left, n), len(right) - 1)
            for form in where.get(key(head), ()):
                if abs(form.line - right[k]) > AWAY or form.pos != texts[n][0]:
                    continue
                if (r := score(n, form)) >= LIKE:
                    pairs.append((r, n, form))
    take()
    return out


def table() -> None:
    """Write work/analysis/pronunciations.tsv."""
    if sources.verify(sources.SINGLE) != "ok":
        sys.exit("#29765 is missing or changed; see `verify`")
    tagged = pron.TARGET.read_text(encoding="utf-8").split("\n")
    rows = pron.entries(tagged)
    lines = load_text(sources.SINGLE)
    read = readings()
    joined = join(rows, tagged, lines)
    count = collections.Counter()
    out = []
    for n, head, _ in rows:
        found, image, reader = read.get(str(n), (UNKNOWN, "-", "-"))
        form = joined.get(n)
        count["known"] += found != UNKNOWN
        count["with a line"] += form is not None
        count["known, with a line"] += form is not None and found != UNKNOWN
        out.append(
            (str(form.line) if form else "-", form.head if form else head, found, image, reader)
        )
    with TABLE.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in [HEADER, *out])
    print(f"{len(out)} headwords", *(f"{k}: {n}" for k, n in count.items()), sep="; ")


def follow(places: list[tuple[int, str]], hunks: list) -> list[int]:
    """Return where the lines are after a patch. `places` are (line, headword) in their order."""
    out, at, shift = [], 0, 0
    for line, head in places:
        while at < len(hunks) and line >= hunks[at][0] + len(hunks[at][1]):
            shift += len(hunks[at][2]) - len(hunks[at][1])
            at += 1
        n = line
        if at < len(hunks) and line >= hunks[at][0]:
            start, _, new = hunks[at]
            near = sorted(range(len(new)), key=lambda k: abs(k - (line - start)))
            found = [k for k in near if whole(head).search(new[k])]
            if not found:
                raise ValueError(f"line {line} is lost: {head}")
            n = start + found[0]
        out.append(n + shift)
    return out


def whole(head: str) -> re.Pattern[str]:
    """Match a headword that is not a part of another one; a dash may stand before it."""
    return re.compile(rf"(?<![\w*\"`])(?<!(?<!-)-){re.escape(head)}(?![\w*\"`]|-(?!-))")


def insert(line: str, head: str, found: str) -> str:
    """Put a pronunciation after a headword, in place of what is left of the old one."""
    at = whole(head).search(line)
    if not at:
        raise ValueError(f"{head} is not in {line}")
    m = LEFT.match(line, at.end())
    rest = line[m.end() if m else at.end() :]
    space = " " if re.match(r"[^\W\d]", rest) else ""
    return f"{line[: at.end()]} {found}{space}{rest}"


def write_patch() -> None:
    """Write patches/pronunciations.patch from work/analysis/pronunciations.tsv."""
    try:
        body = sources.body(patch.patched_source(sources.path(sources.SINGLE)))
    except (OSError, ValueError) as e:
        sys.exit(str(e))
    with TABLE.open(encoding="utf-8") as f:
        rows = [x.rstrip("\n").split("\t") for x in f][1:]
    rows = [r for r in rows if r[0] != "-" and r[2] != UNKNOWN]
    rows.sort(key=lambda r: int(r[0]))
    at = [int(r[0]) for r in rows]
    for file in (patch.PATCH, patch.SCAN_PATCH, patch.PRINT_PATCH):
        hunks = patch.parse(file.read_text(encoding="utf-8"))[2]
        at = follow([(n, r[1]) for n, r in zip(at, rows, strict=True)], hunks)
    changed: dict[int, str] = {}
    for n, r in zip(at, rows, strict=True):
        changed[n] = insert(changed.get(n, body[n - 1]), r[1], r[2])
    hunks = [(n, 1, patch.wrap(text)) for n, text in sorted(changed.items())]
    result = patch.replaced(body, hunks)
    text = patch.unified(body, hunks, sources.digest(result), TITLE)
    patch.PRON_PATCH.write_text(text, encoding="utf-8", newline="\n")
    print(
        f"{patch.PRON_PATCH.name}: pronunciations: {len(rows)}; lines: {len(hunks)} -> "
        f"{sum(len(h[2]) for h in hunks)}; body: {len(body)} -> {len(result)}",
        file=sys.stderr,
    )
