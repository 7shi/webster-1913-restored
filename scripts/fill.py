"""Put the values of the tables in place of the placeholders of placeholder.py, one for one.

- pronunciation/: head, pronunciation. It is empty if the print has none, and `?` if it has one that could not be read
- etymology/: head, etymology

There is a file for each letter. All rows stand in the order of the text; `head` only shows that nothing has moved. The
tables have no line breaks; all long lines are broken at the end. extract.py makes the tables from the text again.

    fill.py pronunciation  reads work/placeholder.txt, and writes work/pronunciation.txt
    fill.py etymology      reads work/pronunciation.txt, and writes work/webster-1913.txt
"""

import hashlib
import re
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
TEXT = WORK / "webster-1913.txt"
SEEN = WORK / "webster-1913.sha256"  # the hash of the text when the tables had all that is in it
FILES = {
    "pronunciation": (WORK / "placeholder.txt", WORK / "pronunciation.txt"),
    "etymology": (WORK / "pronunciation.txt", TEXT),
}
HOLDERS = {"pronunciation": re.compile("( ?)##P##"), "etymology": re.compile("()##E##")}
UNREAD = "?"
WIDTH = 69  # the longest line of #29765
# The first line of an entry, the headword in capitals after an empty line. It can run over two lines. The Morse code table (`A .-`), and lines of
# an index with only an initial (`M.`), are none
LINE = r"(?=[^\n]*[A-ZÀ-ÞŒ])[-'A-ZÀ-ÞŒ][-A-ZÀ-ÞŒ0-9 ;'.,]*\n"
ENTRY = re.compile(
    rf"(?:(?<=\n\n)|\A)(?![^\n]*(?:[-.] *\.|\.-|  ))(?![A-Z]\.\n\n){LINE}(?:{LINE}(?=[^\n]))*"
)


def split(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return what stands before the first entry, and (headword, text) of each entry."""
    found = list(ENTRY.finditer(text))
    ends = [m.start() for m in found[1:]] + [len(text)]
    entries = [(" ".join(m[0].split()), text[m.start() : end]) for m, end in zip(found, ends)]
    return text[: found[0].start()] if found else text, entries


def fill(text: str, kind: str, rows: Iterable[tuple[str, str]]) -> str:
    """Put the values of one kind, (head, value), into a text."""
    first, entries = split(text)
    rest = iter(rows)
    head = ""

    def value(m: re.Match) -> str:
        row = next(rest, None)
        if not row or row[0] != head:
            raise ValueError(f"{kind}: a row for {head} is missing; there is {row}")
        return "" if kind == "pronunciation" and row[1] in ("", UNREAD) else m[1] + row[1]

    out = [first]
    for head, x in entries:
        out.append(HOLDERS[kind].sub(value, x))
    if row := next(rest, None):
        raise ValueError(f"{kind}: there is no place for {row}")
    return "".join(out)


def wrap(text: str) -> str:
    """Break the lines that are too long."""
    out = []
    for line in text.split("\n"):
        while len(line) > WIDTH and (at := line.rfind(" ", 1, WIDTH + 1)) > 0:
            out.append(line[:at].rstrip())
            line = line[at + 1 :]
        out.append(line)
    return "\n".join(out)


def read_rows(kind: str) -> list[tuple[str, str]]:
    out = []
    for path in sorted((ROOT / kind).glob("?.tsv")):
        for line in path.read_text(encoding="utf-8").split("\n")[1:-1]:
            head, value = line.split("\t")
            out.append((head, value))
    return out


def digest() -> str:
    return hashlib.sha256(TEXT.read_bytes()).hexdigest() + "\n"


def main(kind: str) -> None:
    source, target = FILES[kind]
    if target == TEXT and TEXT.exists() and not (SEEN.exists() and SEEN.read_text() == digest()):
        sys.exit(f"{TEXT} has corrections; run `make tsv` first, or delete it")
    try:
        text = fill(source.read_text(encoding="utf-8"), kind, read_rows(kind))
    except ValueError as e:
        sys.exit(str(e))
    target.write_text(wrap(text) if target == TEXT else text, encoding="utf-8", newline="\n")
    if target == TEXT:
        SEEN.write_text(digest())


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FILES:
        sys.exit(__doc__)
    main(sys.argv[1])
