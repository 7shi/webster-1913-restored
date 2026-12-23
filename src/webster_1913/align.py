"""Align the words of the paired etymologies in base.tsv, and write their differences to diffs.tsv.

This only describes the differences. It does not decide which edition is right. Columns:

- split_span, single_span: start:end of the text in etymology and single_etymology of base.tsv
- split_text, single_text: the text there, or - if there is none

Kinds, tested in this order:

- code: #29765 has an unconverted character code (th\\'d6ra)
- hole-in-word: the split edition has &?; inside a word of Latin letters (bl&?;stmian)
- hole: the split edition has &?; for a whole word, usually Greek
- transliteration: the split edition has transliterated Greek and no &?;
- transliteration-single: only #29765 has transliterated Greek
- root: the root sign or the number after it (√269, sq. root269, *269)
- spacing: only spaces differ; if the words around are equal, the text is just the space or -
- punctuation: only punctuation or symbols differ
- letter-form: only case, accents or ligatures differ (Þak and þak)
- eth-thorn: ð or þ, against its spelling in other letters (veðja and veedhja)
- only-split, only-single: words that the other edition does not have
- single-cut: the word of #29765 is only the beginning of the word (ljga and lj)
- vowel-lost-split: the split edition lacks only vowels (std and stod)
- letter-lost-split, letter-lost-single: other letters are lacking
- similar: one word against one word, with similar letters, such as misprints
- other: none of these, mostly longer passages
"""

import collections
import difflib
import re
import sys
import unicodedata

from webster_1913.tables import read_table, write_table

TOKEN = re.compile(r"(?:&\?;|&\w+;|\\'[0-9a-f]{2}|[\w\"'`^*-])+|\S")
CODE = re.compile(r"\\'[0-9a-f]{2}")
HOLE_IN_WORD = re.compile(r"[^\W\d_]&\?;|&\?;[^\W\d_]")
# Accents and breathings, as in poly`s and "rei^n. A final ' or a quoted word is not enough.
GREEK = re.compile(r"[a-z][`^]")
ROOT = re.compile(r"(?:√|&radic;|\broot) ?(?:\d+[ab]?\b)?|\*\d+[ab]?\b")
VOWELS = set("aeiouy")


def fold(s: str) -> str:
    """Reduce to lowercase letters and digits without accents."""
    s = s.lower().replace("æ", "ae").replace("œ", "oe")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"[\W_]", "", s)


def lacking(short: str, long: str) -> str | None:
    """Return the letters to add to short to get long, or None if letters differ otherwise."""
    if len(short) >= len(long):
        return None
    rest, k = [], 0
    for c in long:
        if k < len(short) and short[k] == c:
            k += 1
        else:
            rest.append(c)
    return "".join(rest) if k == len(short) else None


def kind(a: str, b: str) -> str:
    """Classify a difference between a of the split edition and b of #29765."""
    if CODE.search(b):
        return "code"
    if "&?;" in a:
        return "hole-in-word" if HOLE_IN_WORD.search(a) else "hole"
    if GREEK.search(a):
        return "transliteration"
    if GREEK.search(b):
        return "transliteration-single"
    x, y = ROOT.sub("", a), ROOT.sub("", b)
    if (x, y) != (a, b) and not fold(x.replace("sq", "")) and not fold(y.replace("sq", "")):
        return "root"
    if re.sub(r"\s", "", a) == re.sub(r"\s", "", b):
        return "spacing"
    x, y = fold(a), fold(b)
    if not x and not y or re.sub(r"[\W_]", "", a) == re.sub(r"[\W_]", "", b):
        return "punctuation"
    if x == y:
        return "letter-form"
    if not y:
        return "only-split"
    if not x:
        return "only-single"
    if len(TOKEN.findall(a)) > 3 or len(TOKEN.findall(b)) > 3:
        return "other"
    if re.search("[ðþ]", x + y):
        plain = [re.sub("edh|[ðþ]|th|dh", "\0", s) for s in (x, y)]
        if plain[0] == plain[1] or re.sub("[ðþ]", "p", x) == re.sub("[ðþ]", "p", y):
            return "eth-thorn"
    if x.startswith(y):
        return "single-cut"
    if (rest := lacking(x, y)) is not None:
        return "vowel-lost-split" if set(rest) <= VOWELS else "letter-lost-split"
    if lacking(y, x) is not None:
        return "letter-lost-single"
    return "similar" if difflib.SequenceMatcher(None, x, y, False).ratio() > 0.6 else "other"


def differences(a: str, b: str) -> list[tuple[int, int, int, int]]:
    """Return the differing ranges as [(start in a, end in a, start in b, end in b)]."""
    ta, tb = list(TOKEN.finditer(a)), list(TOKEN.finditer(b))
    matcher = difflib.SequenceMatcher(None, [m[0] for m in ta], [m[0] for m in tb], False)

    def span(tokens, i, j, end):
        if i < j:
            return tokens[i].start(), tokens[j - 1].end()
        at = tokens[i].start() if i < len(tokens) else end
        return at, at

    out = []
    for op, i, j, k, m in matcher.get_opcodes():
        if op == "equal":
            # the words are equal, but the space between two of them may differ
            for n in range(1, j - i):
                x = ta[i + n - 1].end(), ta[i + n].start()
                y = tb[k + n - 1].end(), tb[k + n].start()
                if x[1] - x[0] != y[1] - y[0]:
                    out.append((*x, *y))
            continue
        # as many words on both sides: one difference for each pair
        pairs = [(n, n + 1, k + n - i, k + n - i + 1) for n in range(i, j)]
        for p, q, r, s in pairs if j - i == m - k else [(i, j, k, m)]:
            out.append((*span(ta, p, q, len(a)), *span(tb, r, s, len(b))))
    return out


def main() -> None:
    rows, count, ids = [], collections.Counter(), collections.defaultdict(set)
    compared = 0
    for i, _, edition, _, a, single_id, b in read_table("base"):
        if edition != "split" or single_id == "-":
            continue
        compared += 1
        if a == b:
            continue
        for n, (p, q, r, s) in enumerate(differences(a, b), 1):
            k = kind(a[p:q], b[r:s])
            count[k] += 1
            ids[k].add(i)
            rows.append((i, str(n), k, f"{p}:{q}", f"{r}:{s}", a[p:q] or "-", b[r:s] or "-"))
    write_table("diffs", rows)
    total = len({r[0] for r in rows})
    print(f"differences: {len(rows)} in {total} of {compared} pairs", file=sys.stderr)
    for k, c in count.most_common():
        print(f"  {k}: {c} in {len(ids[k])}", file=sys.stderr)
