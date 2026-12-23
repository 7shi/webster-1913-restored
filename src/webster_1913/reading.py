"""Compare transcriptions of the scan with the etymologies: how good they are, and what they fill.

A transcription covers the whole bracket, and is made without showing the text that is here. So the words
that are known here measure it, and show whether the picture was the right one. The words are
aligned, and each open word of ours gets the word that stands at its place.
"""

import collections
import difflib
import re
import unicodedata
from pathlib import Path

from webster_1913.scan import crop_path
from webster_1913.sources import ANALYSIS
from webster_1913.stripped import HOLE, WORD, plain
from webster_1913.tables import read_table
from webster_1913.text import hide

TRUTH = ANALYSIS / "trial-readings.tsv"  # ID and open words of the trial, read by Claude
# Latin letters that look like Greek ones: a slip of the coding, not of the reading
LOOKALIKE = str.maketrans("avouipxktn", "ανουιρχκτη")
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
RIGHT_PLACE = 0.6  # share of the known words that have to be there


def words(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", hide(text)).replace("’", "'").replace("‐", "-")
    return [m[0] for m in WORD.finditer(text)]


def aligned(ours: str, read: str) -> list[tuple[str, str | None]]:
    """Return each word of ours with the word that was read there, or None."""
    a, b = words(ours), words(read)
    # a hole must not look like another hole, or like a word without letters
    x = [f"hole{n}" if HOLE in w else plain(w) for n, w in enumerate(a)]
    out: list[tuple[str, str | None]] = []
    for op, i, j, k, m in difflib.SequenceMatcher(
        None, x, [plain(w) for w in b], False
    ).get_opcodes():
        same = op == "equal" or j - i == m - k
        out += zip(a[i:j], b[k:m] if same else [None] * (j - i), strict=True)
    return out


def same(a: str, b: str | None) -> bool:
    """Compare two words with their accents. Small capitals and lookalike letters do not count."""

    def key(w: str) -> str:
        w = unicodedata.normalize("NFD", w.casefold())
        return w.translate(LOOKALIKE) if GREEK.search(w) else w

    return b is not None and key(a) == key(b)


def truth() -> dict[str, list[str]]:
    rows = (line.split("\t") for line in TRUTH.read_text(encoding="utf-8").splitlines())
    return {i: found.split(" ") for i, found in rows}


def share(pairs: list[tuple[str, str | None]]) -> float:
    """Return how many of the known words were read, apart from accents."""
    known = [(a, b) for a, b in pairs if HOLE not in a]
    return sum(b is not None and plain(a) == plain(b) for a, b in known) / (len(known) or 1)


def sort_of(word: str) -> str:
    if HOLE in word:
        return "open"
    return "Greek" if GREEK.search(word) else "plain" if word.isascii() else "accented"


def report(rows: list[tuple[str, str, str]]) -> None:
    """Print the results. rows: [(ID, ours, transcription)]"""
    count = collections.defaultdict(collections.Counter)
    places = collections.Counter()
    printed = truth()
    for i, ours, read in rows:
        pairs = aligned(ours, read)
        holes = iter(printed.get(i, ()))
        ok = share(pairs) >= RIGHT_PLACE
        places["right" if ok else "wrong"] += 1
        for a, b in pairs if ok or i in printed else ():
            if HOLE in a and i in printed:
                a = next(holes)
                c = count["filled, " + ("Greek" if GREEK.search(a) else "other")]
            elif ok:
                c = count[sort_of(a)]
            else:
                continue
            c["words"] += 1
            c["exact"] += same(a, b)
            c["letters"] += b is not None and plain(a) == plain(b)
            c["found"] += b is not None and "_" not in b
    print(f"etymologies: {len(rows)}; the known words fit in {places['right']}")
    print("word\tcount\texact\tletters right\tread")
    for name in ("plain", "accented", "Greek", "filled, Greek", "filled, other", "open"):
        c = count[name]
        shares = (f"{c[x]} ({c[x] / (c['words'] or 1):.1%})" for x in ("exact", "letters", "found"))
        print("\t".join([name, str(c["words"]), *shares]))
    print("The text here has mistakes too, so that a difference is not always one of the reader.")


def bracket(text: str, ours: str) -> str:
    """Return the etymology in the text of a whole picture, or "?".

    An OCR model reads the neighbouring entries and the definitions too. The bracket is taken that has
    the most known words of ours; at the same number, the shortest.
    """
    text = re.sub(r"\s+", " ", re.sub(r"(?<=\w)-\s*\n\s*(?=[^\W\d_])", "", text))
    found = []
    for a in (m.end() for m in re.finditer(r"\[", text)):
        for b in (m.start() for m in re.finditer(r"\]|$", text[a:])):
            part = text[a : a + b]
            if len(part) <= 2 * len(ours) + 40:
                known = sum(
                    b is not None and plain(a) == plain(b)
                    for a, b in aligned(ours, part)
                    if HOLE not in a
                )
                found.append((known, -len(part), part.strip()))
    return max(found)[2] if found else "?"


def check(folder: Path) -> None:
    """Compare the text files of `llm7shi ocr`, which are named as the pictures."""
    texts = {r[0]: r[2] for r in read_table("repaired")}
    rows = []
    for i, *_ in read_table("regions"):
        path = folder / f"{crop_path(i).stem}.txt"
        if path.exists():
            rows.append((i, texts[i], bracket(path.read_text(encoding="utf-8"), texts[i])))
    print(f"no bracket: {sum(read == '?' for *_, read in rows)}")
    report([r for r in rows if r[2] != "?"])
