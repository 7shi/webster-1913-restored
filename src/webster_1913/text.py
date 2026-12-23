"""Helpers shared by both editions: loading, paragraphs, untyped characters, and parts of speech."""

import re
import sys

from webster_1913 import sources

# The mark of characters that were not typed in the split edition (mostly Greek). It contains a
# semicolon, so it is replaced by a single character while text is being cut at ";".
HOLE_MARK = "&?;"
HOLE = "\ue000"


def hide(s: str) -> str:
    return s.replace(HOLE_MARK, HOLE)


def show(s: str) -> str:
    return s.replace(HOLE, HOLE_MARK)


def load_text(ebook: str) -> list[str]:
    """Return the body of a source text. Line 1 is the line after the START marker."""
    path = sources.path(ebook)
    if not path.exists():
        sys.exit(f"{path} is missing; run `webster-1913 fetch`")
    return sources.body(path.read_bytes())


def paragraphs(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Split at blank lines into [(number of the first line, [line])]."""
    result, b = [], []
    for n, line in enumerate([*lines, ""], 1):
        if line:
            b.append(line)
        elif b:
            result.append((n - len(b), b))
            b = []
    return result


# Notes on spelling, inflection or usage alone, with no etymology in them
ONLY_NOTE = re.compile(
    r"-|(?:Formerly |Often |Also )?(?:also )?(?:Written|Spelt|Spelled)\b(?:(?!\b(?:fr\.|from|of|akin|See|[Cc]f\.|OE\.|Icel\.)).)*|Obs\.|R\.|Usually in pl\.|"
    r"Often (?:written )?practis.*|(?:Usually )?(?:imp\.|p\. ?p\.|pl\.) ?(?:& ?p\. ?p\. ?)?[A-Z][^+]*|Compar\. [A-Z].*|Formerly accentuated.*|formerly, All.*|Also ravell\w+\.|Also shoveller\."
)


_K = r"(?:v\. ?(?:t|i|impers|refl)|vb\. ?n|p\. ?pr|p\. ?p|p\. ?a|n|a|v|adv|prep|conj|interj|pron|imp|superl|compar|pl|sing|pres|pret|obs|poss|indef|definite article|suffix|prefix)"
POS = re.compile(
    rf"(?:(?<=[\s,;])|^)({_K}\b\.?(?:(?:,? ?(?:&|or|and) ?|,? ?|\. ?)(?:{_K}|strong|3d pers|(?<=[&r] )[ti]|(?<=&)[ti])\b\.?)*)(?=[\s,;:.]|$)"
)


def pos_of(t: str) -> str:
    """Return the part of speech of a headword paragraph verbatim, skipping parentheses (pronunciation)."""
    t = re.split(r"Etym:|\[|Defn:", t)[0]
    t = re.sub(r"\([^()]*\)", " ", t)
    t = re.split(r"\s\([a-z]\)|\s\d+\. ", t)[0]
    sp = re.search(r"[\s,]", t)  # skip the headword itself (A., N., ...)
    m = POS.search(t, sp.start()) if sp else None
    return m.group(1).strip(" ,") if m else ""
