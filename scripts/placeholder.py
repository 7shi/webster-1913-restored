"""Put placeholders for the pronunciations and etymologies into #29765, by rule and with a table.

- `Crane (krn), n.` becomes `Crane ##P##, n.`: what is left of the old pronunciation, if anything is, is taken away
- `Etym: [AS. cran]` becomes `Etym: [##E##]`. A bracket that is not closed is closed

Each headword has a place, and so have the forms that often have a pronunciation, such as the plural. What the rules do not get right is in
data/places.tsv: head, n, old, new. `n` counts the entries with the same headword. `old` is replaced by `new`; the rows of an entry are in
the order of the text, and a row is for the first place of `old` after the row before. `\\n` is a line break.

Reads work/pg29765.txt and data/places.tsv, and writes work/placeholder.txt.
"""

import collections
import hashlib
import re
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "work" / "pg29765.txt"
PLACES = ROOT / "data" / "places.tsv"
TARGET = ROOT / "work" / "placeholder.txt"
# The hash of the lines between the markers. Gutenberg makes the header and footer anew from time to time
WIDTH = 69  # the longest line of #29765
SHA256 = "3dbd4850052697805412b9c4a4dd0194eb591e7cc0539a86879ba0923d27afbb"

PRON = "##P##"
ETYM = "##E##"
Span = tuple[int, int, str]  # start, end, placeholder

# A bracket with inflected forms, not with an etymology
FORMS = re.compile(r"(?:Usually\s)?(?:imp|p\.\s?p|p\.\s?pr|p\.\s?a|pl|sing|compar|superl|pres|pret)\b", re.IGNORECASE)
# An etymology without a label has one of these
ORIGIN = re.compile(
    r"\b(?:fr\.|from|akin|[Cc]f\.|See|Gr\.|L\.|LL\.|NL\.|F\.|OF\.|AS\.|OE\.|E\.|G\.|D\.|It\.|Sp\.|Pg\.|Icel\.|Skr\.|Ar\.|Heb\.|Per\.)"
    r"|\s\+\s"
)
# Where an etymology ends that is not closed: before a field, as (Bot.), or a note
END = re.compile(r"\s(?=\([A-Z][^()]*\)|\[(?:Obs|R|Archaic|Colloq|Prov)\b)|\s*\Z")
# What is left of a bracket: `(krn)`, `(#; 277)`, `(, n.`, `(k, v. t.`, `(p. pr.`
LEFT = re.compile(
    # not `(Bot.)`, `(Sedge)`, `(or Sanguisorba)`, `(1607)`, not the letter of a sense, and not three words
    r"\s*\((?!(?:or\s|see\s|the\s|later\s|formerly\s|subgenus\s)?(?:[A-Z][a-z]|[A-Z]\.|\d{4})|[A-Z][^()]*\.\)|[a-z]\)|[^()]*\b[A-Za-z]+,?\s[a-z]{2,},?\s[a-z]+|[^()]*\b(?:Obs|obs|Archaic|archaic|See|also|properly|used|sense)\b)[^()\[\]]*\)"
    r"|\s?\([a-z]{0,2}(?=p\.\s?pr\.)"
    r"|\s?\((?![A-Z][a-z]|obs)[^\s()\[\],;.]{0,3}(?=[,;.\]]|\s(?:n|a|v|adv|prep|or|and)\b|\Z)"
    r"|\s?\((?=\s?Etym:|\s?\(|\s*\Z)"
)
# A plain word in round brackets, which can be a pronunciation only in the first paragraph
WORD = re.compile(r"\s*\([a-z]{4,}(?:,[^()]*)?\)")
WORDS = r"((?:-\s?)?(?!(?:L|E|F|Gr|Compar|Superl|Obs|Imp|Etym|Pl|D|G|It|Sp|NL|LL)\b[.:])[A-Z][^\s,;.()\[\]]*"
WORDS += r"|-[a-z][^\s,;.()\[\]]*|(?<=p\. )(?!pr?\.|or\b|and\b|vb)[a-z][^\s,;.()\[\]]+(?=[,;\s]))"
# The forms that often have a pronunciation: `p. p. Batted`, `pl. Abaci`, `L. Vertices`
FORM = re.compile(r"(?:[Ii]mp\.|p\.\s?p\.?|vb\.\s?n\.|\bpl\.?|[Cc]ompar\.|\b[LE]\.),?\s?" + WORDS)
# Others, which have one only if a bracket is left: `Chid, or Chode (`, and the words at the end: `-- Pa*læ`ti*o*log"ic*al (, a.`
OTHER = re.compile(
    r"(?:p\.\s?pr\.?|\bn\.|sing\.|[Ss]uperl\.|\b(?:F|Gr)\.|\bsometimes|\brarely|\bor|\band|,|;|&|\[|--),?\s?" + WORDS
)
# A sign for one that is missing: `(#)`
SIGN = re.compile(r"[^\s,;.()\[\]](?=\s?\((?:[^()\[\]]*#[^()\[\]]*|\?|&\?;)\))|[^\s(](?=\s\((?:\s?Etym:|\s\(|\s?[,;]))")
# A word or a bracket right after an old pronunciation, as in `(-bCorybantes`
CLOSE_BY = re.compile(r"[^\W\d]|\[|\(|-\w")
# A headword with its accents, up to what follows it
HEAD = re.compile(
    r"\s*(?:or\s)?([^,(\[]*?)(?=[,;]|\s*\(|\s*\[|\s*Etym:|\.?\s*\Z|\.\s|\s(?:n|a|v)\.)"
)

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


def end_of(text: str, start: int) -> int:
    """Return where the bracket at `start` is closed, or -1."""
    depth = 0
    for m in re.compile(r"[\[\]]").finditer(text, start):
        depth += 1 if m[0] == "[" else -1
        if not depth:
            return m.start()
    return -1


def etymologies(text: str) -> list[Span]:
    """Return where the etymologies of a paragraph stand, without their brackets."""
    at, out = 0, []
    label = re.compile(r"(Etym:\s?)?\[")
    while m := label.search(text, at):
        start, end = m.end(), end_of(text, m.end() - 1)
        inside = text[start : end if end >= 0 else len(text)]
        at = start
        if FORMS.match(inside) or not (m[1] or (end >= 0 and ORIGIN.search(inside))):
            continue
        if end < 0:
            end = END.search(text, start).start()
        if inside := text[start:end].strip():
            start += text[start:end].index(inside)
            end = start + len(inside)
        out.append((start, end, ETYM))
        at = end + 1
    return out


def pronunciations(text: str, heads: int) -> list[Span]:
    """Return where the pronunciations of a paragraph stand. The first one has the `heads`, one after the other."""
    ends, at = set(), 0
    for _ in range(heads):
        m = HEAD.match(text, at)
        if not m or not m[1].strip():
            break
        ends.add(m.end(1))
        left = LEFT.match(text, m.end(1))
        at = left.end() if left else m.end(1)
        at += text[at : at + 1] == ","
    if heads:
        ends |= {m.end() for m in FORM.finditer(text)}
    for m in (*FORM.finditer(text), *OTHER.finditer(text)):
        if LEFT.match(text, m.end()) and (heads or not WORD.match(text, m.end())):
            ends.add(m.end())
    ends |= {m.end() for m in SIGN.finditer(text)}
    out = []
    for end in sorted(ends):
        left = LEFT.match(text, end)
        out.append((end, left.end() if left else end, PRON))
    return out


def spans(text: str) -> list[Span]:
    """Return the places in an entry. The first line is the headword in capitals."""
    head, body = text.split("\n", 1) if "\n" in text else (text, "")
    out, at = [], len(head) + 1
    for k, x in enumerate(body.split("\n\n")):
        if not k or "[" in x or "(" in x:
            found = etymologies(x)
            for p in pronunciations(x, 0 if k else len(head.split(";"))):
                if not any(a <= p[0] <= b for a, b, _ in found):
                    found.append(p)
            out += [(at + a, at + b, c) for a, b, c in sorted(found)]
        at += len(x) + 2
    return out


def mark(text: str) -> str:
    """Return an entry with the placeholders of the rule."""
    out, at = [], 0
    for start, end, holder in spans(text):
        out.append(text[at:start])
        at = end
        if holder == PRON:
            out.append(f" {PRON}{' ' if CLOSE_BY.match(text, end) else ''}")
        else:
            out.append(ETYM if re.compile(r"\s*\]").match(text, end) else f"{ETYM}]")
    return "".join([*out, text[at:]])


def put(text: str, rows: Iterable[tuple[str, str]]) -> str:
    """Apply the rows of places.tsv to an entry."""
    at = text.index("\n") + 1  # after the headword
    for old, new in rows:
        start = text.find(old, at)
        if start < 0 or not old:
            raise ValueError(f"{old!r} is not there, or not after the row before")
        text = text[:start] + new + text[start + len(old) :]
        at = start + len(new)
    return text


def unwrap(text: str) -> str:
    """Join the lines that were broken only since the next word did not fit. fill.py breaks them again.

    Other breaks are meant, as before a quotation, and stay. A paragraph that begins with a headword keeps its first line.
    """
    out = []
    end = 0  # the length of the last line
    keep = True
    for line in text.split("\n"):
        if keep or not line or line[0] == " " or end + 1 + len(line.split(" ", 1)[0]) <= WIDTH:
            out.append(line)
        else:
            out[-1] += " " + line
        end = len(line)
        keep = not line
    return "\n".join(out)


def body(data: bytes) -> str:
    """Return the text of #29765 between the markers, without spaces at the ends of lines."""
    lines = [line.rstrip() for line in data.decode("utf-8-sig").split("\n")]
    marks = [i for i, line in enumerate(lines) if line.startswith(("*** START", "*** END"))]
    text = "\n".join(lines[marks[0] + 1 : marks[1]]) if len(marks) == 2 else ""
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != SHA256:
        sys.exit(f"{SOURCE} is not the text that the tables were made for; has Project Gutenberg changed it?")
    return text


def main() -> None:
    rows = collections.defaultdict(list)
    for line in PLACES.read_text(encoding="utf-8").split("\n")[1:-1]:
        head, n, old, new = line.split("\t")
        rows[head, int(n)].append((old.replace("\\n", "\n"), new.replace("\\n", "\n")))
    first, entries = split(body(SOURCE.read_bytes()))
    count = collections.Counter()
    out = [first]
    for head, text in entries:
        count[head] += 1
        try:
            start = ENTRY.match(text).end()
            text = text[:start] + unwrap("\n" + text[start:])[1:]
            out.append(put(mark(text), rows.pop((head, count[head]), ())))
        except ValueError as e:
            sys.exit(f"{head} {count[head]}: {e}")
    if rows:
        sys.exit(f"data/places.tsv has rows for entries that are not there: {list(rows)[:5]}")
    TARGET.write_text("".join(out).strip("\n") + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
