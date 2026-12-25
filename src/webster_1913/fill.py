"""Fill the open places of the etymologies with what was read in the scan: work/analysis/fills.tsv.

`fill DIR` reads the transcriptions `DIR/*/out.tsv` (ID, etymology, words that the reader was unsure of),
work/analysis/page-readings.tsv (read by hand; it wins) and work/analysis/trial-readings.tsv. A transcription covers the whole
bracket. It is aligned with our text, and only the words with a `&?;` take what stands at their place. All
other words stay, even if the transcription differs.

Some open words are mistyped as well, or two words in the print, or none. For these, work/analysis/hand-fills.tsv
says what to put in place of a piece of the etymology. It is written by hand from the page, and applied
before the numbers of the open words are counted.

A reading is taken only if

- it has the letters that are known in the word: `b&?;g` takes `bēg`, but not `beorg`
- a neighbour of the word was read as it stands here, so that the alignment is sure
- it has no `_`, the mark of the readers for a letter that they could not read

Columns:

- id, item: the etymology, and the number of the open word in it
- text, result: the word here, and as it is printed
- reader: the model, or `Claude Opus 5.6` for those that were read again on the page
- image: the image of the scan where the etymology begins, counted from 0 (page/nNNN.jpg)

The other words that were read otherwise than they stand here go to work/analysis/print-differences.tsv: id, text,
read, reader, image. They are only candidates. Most are mistakes of typing in our text, but the reader may be
wrong as well, or the words may be aligned wrongly. All of them were compared with the picture:

- work/analysis/print-corrections.tsv has those that are printed as they were read: id, text, result, reader, image.
  `text` is a piece that occurs once in the filled etymology, so it may have a neighbour of the word. The file
  also has a few broken words that the comparison does not show. It is written by hand, and goes to the third
  patch (see patch.py). It also has words of etymologies that no reader saw, where two OCR texts agree against ours
- work/analysis/print-kept.tsv has the others, which stay as they are: id, text, read, reason

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import argparse
import collections
import functools
import re
import sys
import unicodedata
from pathlib import Path

from webster_1913.reading import GREEK, RIGHT_PLACE, TRUTH, aligned, share, words
from webster_1913.sources import ANALYSIS
from webster_1913.stripped import HOLE
from webster_1913.tables import read_table
from webster_1913.text import hide, show

FILLS = ANALYSIS / "fills.tsv"
PAGE_READINGS = ANALYSIS / "page-readings.tsv"
HAND_FILLS = ANALYSIS / "hand-fills.tsv"
DIFFERENCES = ANALYSIS / "print-differences.tsv"
HEADER = ("id", "item", "text", "result", "reader", "image")
CORRECTIONS = ANALYSIS / "print-corrections.tsv"
KEPT = ANALYSIS / "print-kept.tsv"
# Open words whose reading is not taken, because the print has another etymology there. Nototherium comes
# from `the south` in our text, and from `νῶτον the back` in the printing of 1898
OTHER_WORDING = {("nototherium#1", 1)}
HAND = "Claude Opus 5.6"
# A root number, a word with its marks and inner signs, a number, or a single sign
TOKEN = re.compile(
    r"√\s?\d+|(?:-(?=[^\W\d_]|\ue000))?(?:\ue000|[^\W\d]|[\u0300-\u036f]"
    r"|['`^\"ʼʽʻ‘-](?=[^\W\d]|\ue000)|(?<!\w)[ʽ‘](?=\w))+(?:-(?![\w\ue000-]))?|\d+|\S"
)


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", hide(text)).replace("’", "'").replace("‐", "-")
    return [m[0] for m in TOKEN.finditer(text)]


@functools.cache
def bare(word: str) -> str:
    """Return the word without marks, capitals, and hyphens around it."""
    word = word.strip("-") or word
    word = unicodedata.normalize("NFD", word.lower().replace("æ", "ae").replace("œ", "oe"))
    return "".join(c for c in word if not unicodedata.combining(c)).replace("ς", "σ")


@functools.cache
def fits(text: str, read: str) -> bool:
    """Tell whether a reading has the known letters of an open word."""
    if not any(c.isalpha() or c == "√" for c in read):
        return False
    known = re.sub(HOLE + "+", HOLE, bare(text))
    if known == HOLE:
        return True
    pattern = "".join(r"\S{1,4}" if c == HOLE else re.escape(c) for c in known)
    return re.fullmatch(pattern, bare(read)) is not None


@functools.cache
def score(a: str, b: str) -> float:
    if HOLE in a:
        if not fits(a, b):
            return -2
        return 2 if a.strip(HOLE) or GREEK.search(b) or "√" in b else 1.2
    if a == b or bare(a) == bare(b):
        return 3 if a[0].isalnum() else 1
    if not (a[0].isalpha() and b[0].isalpha()):
        return -3
    x, y = collections.Counter(bare(a)), collections.Counter(bare(b))
    return 1 if 2 * (x & y).total() >= 0.7 * (len(a) + len(b)) else -1


def align(ours: list[str], read: list[str]) -> list[str | None]:
    """Return for each word of ours the word that was read there (Needleman-Wunsch)."""
    n, m = len(ours), len(read)
    best = [[-0.8 * (i + j) for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best[i][j] = max(
                best[i - 1][j - 1] + score(ours[i - 1], read[j - 1]),
                best[i - 1][j] - 0.8,
                best[i][j - 1] - 0.8,
            )
    out: list[str | None] = [None] * n
    i, j = n, m
    while i and j:
        if abs(best[i][j] - best[i - 1][j - 1] - score(ours[i - 1], read[j - 1])) < 1e-9:
            i, j = i - 1, j - 1
            out[i] = read[j]
        elif abs(best[i][j] - best[i - 1][j] + 0.8) < 1e-9:
            i -= 1
        else:
            j -= 1
    return out


def taken(text: str, read: str) -> list[tuple[str, str | None, str]]:
    """Return (word, reading, reason) for each open word. The reason is empty if the reading is taken."""
    ours = tokens(text)
    found = align(ours, tokens(read))
    right = [
        HOLE not in a and b is not None and bare(a) == bare(b)
        for a, b in zip(ours, found, strict=True)
    ]
    out = []
    for n, (a, b) in enumerate(zip(ours, found, strict=True)):
        if HOLE not in a:
            continue
        near = right[max(0, n - 2) : n + 3]
        if b is None:
            reason = "no word"
        elif "_" in b:
            reason = "illegible"
        elif not fits(a, b):
            reason = "letters"
        elif not any(near) and len(ours) > 1:
            reason = "no neighbour"
        else:
            reason = ""
        out.append((a, b, reason))
    return out


def differences(text: str, read: str) -> list[tuple[str, str]]:
    """Return (word, reading) for the words without a hole that were read otherwise."""
    ours = tokens(text)
    return [
        (a, b)
        for a, b in zip(ours, align(ours, tokens(read)), strict=True)
        if b and HOLE not in a and a != b and a[0].isalpha() and b[0].isalpha() and "_" not in b
    ]


def filled(text: str, results: dict[int, tuple[str, str]]) -> str:
    """Put {item: (word, reading)} into an etymology."""
    n = 0

    def put(m: re.Match) -> str:
        nonlocal n
        if HOLE not in m[0]:
            return m[0]
        n += 1
        if n not in results:
            return m[0]
        word, result = results[n]
        if hide(word) != m[0]:
            raise ValueError(f"open word {n} is {show(m[0])}, not {word}: {show(text)}")
        return result

    return show(TOKEN.sub(put, hide(text)))


def read_pieces(path: Path) -> list[list[str]]:
    lines = path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else []
    return [line.split("\t") for line in lines]


def put_pieces(texts: dict[str, str], path: Path) -> dict[str, str]:
    """Replace the pieces of a file."""
    return put_rows(texts, read_pieces(path), str(path))


def put_rows(texts: dict, rows: list, name: str) -> dict:
    """Replace pieces of the texts. Each must occur once in the etymology, and none may overlap."""
    places = collections.defaultdict(list)
    for i, text, result, *_ in rows:
        if texts[i].count(text) != 1:
            raise ValueError(f"{name}: {i} has {text} {texts[i].count(text)} times")
        places[i].append((texts[i].index(text), text, result))
    out = dict(texts)
    for i, found in places.items():
        done, at = "", 0
        for start, text, result in sorted(found):
            if start < at:
                raise ValueError(f"{name}: {i}: {text} overlaps another piece")
            done += texts[i][at:start] + result
            at = start + len(text)
        out[i] = done + texts[i][at:]
    return out


def put_by_hand(texts: dict[str, str]) -> dict[str, str]:
    """Apply work/analysis/hand-fills.tsv."""
    return put_pieces(texts, HAND_FILLS)


def correct(texts: dict[str, str]) -> dict[str, str]:
    """Apply work/analysis/print-corrections.tsv to the filled etymologies."""
    return put_pieces(texts, CORRECTIONS)


def apply(texts: dict[str, str]) -> dict[str, str]:
    """Fill the open words of {ID: etymology}."""
    texts = put_by_hand(texts)
    return texts | {i: filled(texts[i], results) for i, results in read_fills().items()}


def read_fills() -> dict[str, dict[int, tuple[str, str]]]:
    out: dict[str, dict[int, tuple[str, str]]] = collections.defaultdict(dict)
    if FILLS.exists():
        for line in FILLS.read_text(encoding="utf-8").splitlines()[1:]:
            i, item, text, result, *_ = line.split("\t")
            out[i][int(item)] = text, result
    return dict(out)


Evidence = dict[str, list[tuple[str, str, str, str]]]


def evidence_of_corrections() -> Evidence:
    out = collections.defaultdict(list)
    for i, *row in read_pieces(CORRECTIONS):
        out[i].append(tuple(row))
    return dict(out)


def evidence() -> Evidence:
    """Return {ID: [(old, new, reader, image)]} of both files."""
    out = collections.defaultdict(list)
    for i, *row in read_pieces(HAND_FILLS):
        out[i].append(tuple(row))
    for line in FILLS.read_text(encoding="utf-8").splitlines()[1:]:
        i, _, *row = line.split("\t")
        out[i].append(tuple(row))
    return dict(out)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path, help="directory with */out.tsv")
    parser.add_argument("--reader", default="Claude Sonnet 5.6")


def work(args) -> None:
    """Run the command line of `fill`."""
    before = {r[0]: r[2] for r in read_table("repaired")}
    texts = put_by_hand(before)
    images = {r[0]: r[3].split(":")[0] for r in read_table("regions")}
    read: dict[str, tuple[str, str, str]] = {}
    for path in sorted(args.folder.glob("*/out.tsv")):
        for line in path.read_text(encoding="utf-8").splitlines():
            i, text, _ = line.split("\t")
            if text.strip() != "?":
                read[i] = text.removesuffix("..."), args.reader, images.get(i, "-")
    for line in PAGE_READINGS.read_text(encoding="utf-8").splitlines():
        i, text, reader, image = line.split("\t")
        read[i] = text, reader, image
    rows, left, others = [], [], []
    for i, (text, reader, image) in read.items():
        if i not in texts:
            sys.exit(f"{i}: no such etymology")
        known = share(aligned(texts[i], text))
        if known >= RIGHT_PLACE:
            others += [(i, a, b, reader, image) for a, b in differences(texts[i], text)]
        for item, (a, b, reason) in enumerate(taken(texts[i], text), 1):
            if not reason and known < RIGHT_PLACE and any(HOLE not in w for w in words(texts[i])):
                reason = "other entry"
            if (i, item) in OTHER_WORDING:
                reason = "other wording"
            if reason:
                left.append((i, str(item), show(a), b or "-", reason))
            else:
                rows.append((i, str(item), show(a), b, reader, image))
    for line in TRUTH.read_text(encoding="utf-8").splitlines():
        i, found = line.split("\t")
        if i not in read:
            open_words = [t for t in tokens(texts[i]) if HOLE in t]
            if len(open_words) != len(found.split(" ")):
                sys.exit(f"{TRUTH}: {i} has {len(open_words)} open words")
            for item, (a, b) in enumerate(zip(open_words, found.split(" "), strict=True), 1):
                rows.append((i, str(item), show(a), b, HAND, images.get(i, "-")))
    order = {i: n for n, i in enumerate(texts)}
    rows.sort(key=lambda r: (order[r[0]], int(r[1])))
    with FILLS.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in [HEADER, *rows])
    others.sort(key=lambda r: order[r[0]])
    with DIFFERENCES.open("w", encoding="utf-8", newline="\n") as f:
        head = ("id", "text", "read", "reader", "image")
        f.writelines("\t".join(r) + "\n" for r in [head, *others])
    print(f"known words that were read otherwise: {len(others)}", file=sys.stderr)
    first, second, last = (
        sum(HOLE in t for text in found.values() for t in tokens(text))
        for found in (before, texts, apply(before))
    )
    print(f"open words: {first}; by hand: {first - second}", file=sys.stderr)
    print(f"filled: {len(rows)}; left: {last}", file=sys.stderr)
    for reason, k in collections.Counter(r[4] for r in left).most_common():
        print(f"not taken, {reason}: {k}", file=sys.stderr)
    for r in left:
        print("\t".join(r))
