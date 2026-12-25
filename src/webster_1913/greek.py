"""Convert the transliterated Greek of the split edition, and list what does not convert.

Writes:

- greek.tsv: one row for each distinct word, with what looks wrong
- converted.tsv: all etymologies (combined.tsv, and base.tsv for those of one edition only) with the
  Greek in Greek letters. The column `doubtful` has the words to be checked against the page image

A doubtful word is converted as it is written. It stays transliterated if a character is not in the
notation, or if a mark stands on a letter that cannot have it (bak`tron, mo^ros).

The notation (poly`s is πολύς, a"i^ma is αἷμα, 'w,o`n is ᾠόν):

- letters: q θ, x ξ, h η, w ω, y υ, f φ, ch χ, ps ψ (capitals CH, PS); s is ς at the end of a word
- after the vowel: ` acute, ^ circumflex, a comma for iota subscript, : for diaeresis
- before the vowel, or before the second vowel of a diphthong: ' smooth and " rough breathing

A few words have th for q (thermo`s is θερμός). It is read as θ if a vowel follows, because η before
another vowel hardly occurs there. The problem `th` marks these words.

Some words convert to Greek that looks right, but are misprints (gynh^ for gynh`). Those found by
reading the list are in work/analysis/greek-suspects.tsv, by what is wrong: breathing, accent, letters or joined
(two words run together). They need the page image, and nothing is corrected here.

Endings after a word ('ada`mas, -antos) and letters such as &alpha; and &tsdot; are converted too.

Columns:

- greek: the word in Greek letters, or - if a character has no place in the notation
- problems: why the word cannot be right as Greek (see `problems`), or -
- example: an ID, and the word in its context

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import collections
import html
import re
import sys
import unicodedata

from webster_1913.segment import LANGS
from webster_1913.sources import ANALYSIS
from webster_1913.tables import read_table, write_table

SUSPECTS = ANALYSIS / "greek-suspects.tsv"
LETTERS = dict(zip("abgdezhqiklmnxoprstyfw", "αβγδεζηθικλμνξοπρστυφω", strict=True))
MARKS = {"`": "\u0301", "^": "\u0342", ",": "\u0345", ":": "\u0308", "'": "\u0313", '"': "\u0314"}
VOWEL = "aehiowy"
# Words that have no accent of their own
ATONIC = {'"o', '"h', 'o"i', 'a"i', "'ek", "'ex", "'en", "'es", "e'is", "o'y", "o'yk", "'a", "'an"}
DIPHTHONGS = {"ai", "ei", "oi", "yi", "ay", "ey", "oy", "hy", "wy"}
# A letter or digraph, with the breathing before it and the other marks after it
UNIT = re.compile(
    r"""(['"]?)(ch|ps|th(?=[aehiowy])|C[Hh]|P[Ss]|[A-Za-z])((?:[`^:]|,(?=[A-Za-z`^]|$))*)"""
)
# A comma or colon belongs to the word only between a vowel, with its marks, and another letter
WORD = re.compile(
    r"""(?<![\w&;])-?['"]?[A-Za-z](?:[A-Za-z`^]|['"](?=[aeiouywhr])|[,:](?=[a-z`^])|-(?=[a-z'"]))*-?"""
)
# An ending after a word: 'ada`mas, -antos
ENDING = re.compile(r",? ?-\s?([a-z]+)(?![\w`^'\"])")
# A Greek word and an English one without a space between them
JOINED = {"'orqo`sstraight"}
ENTITIES = {"&tsdot;": "ṭ", "&rsdot;": "ṛ", "&aemacr;": "ǣ", "&frac13;": "⅓", "&UPSILON;": "Υ"}
GREEK = {"alpha", "beta", "rho", "xi", "sigma", "upsilon", "chi", "iota", "omicron"}
LABEL = re.compile(rf"(?:{LANGS}|(?:Gr|NGr|LGr|MGr|Heb|Ar|Per|Skr)\.)")


def units(word: str) -> list[tuple[str, str, str]] | None:
    """Split a word into (breathing, letter, marks), or return None if something is left over."""
    out, at = [], 0
    while at < len(word):
        m = UNIT.match(word, at) if word[at] != "-" else None
        if word[at] == "-":
            out.append(("", "-", ""))
            at += 1
        elif m and (m[2].lower() in LETTERS or m[2].lower() in ("ch", "ps", "th")):
            out.append((m[1], m[2], m[3]))
            at = m.end()
        else:
            return None
    return out


def convert(word: str) -> str | None:
    """Return the word in Greek letters, or None if a character has no place in the notation."""
    parts = units(word)
    if parts is None:
        return None
    out = ""
    for n, (breathing, letter, marks) in enumerate(parts):
        if letter == "-":
            out += "-"
            continue
        c = {"ch": "χ", "ps": "ψ", "th": "θ"}.get(letter.lower()) or LETTERS[letter.lower()]
        if letter == "s" and n == len(parts) - 1:
            c = "ς"
        c = c.upper() if letter[0].isupper() else c
        # the order in which Unicode composes them: diaeresis or breathing, accent, iota
        out += c + "".join(MARKS[m] for m in sorted(breathing + marks, key="'\":`^,".index))
    return unicodedata.normalize("NFC", out)


def syllables(parts: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """Return (vowels, marks after them, breathings) for each syllable."""
    out: list[tuple[str, str, str]] = []
    last = -2
    for n, (breathing, letter, marks) in enumerate(parts):
        x = letter.lower()
        if x not in VOWEL:
            continue
        joined = (
            out
            and last == n - 1
            and len(out[-1][0]) == 1
            and out[-1][0] + x in DIPHTHONGS
            and not out[-1][1]
            and not out[-1][2]
            and ":" not in marks
        )
        if joined:
            out[-1] = (out[-1][0] + x, marks, breathing)
        else:
            out.append((x, marks, breathing))
        last = n
    return out


def problems(word: str) -> list[str]:
    """Name what cannot be right in a Greek word."""
    parts = units(word)
    if parts is None:
        return ["letters"]
    if word in ATONIC:
        return []
    out = ["th"] if any(letter == "th" for _, letter, _ in parts) else []
    s = syllables(parts)
    affix = word.startswith("-") or word.endswith("-")
    accents = [(len(s) - n, v, m) for n, (v, m, _) in enumerate(s) if "`" in m or "^" in m]
    if not s:
        return ["no-vowel"]
    if not accents and not affix:
        out.append("no-accent")
    if len(accents) > 1 or any("`" in m and "^" in m for _, _, m in accents):
        out.append("two-accents")
    if any(place > 3 for place, _, _ in accents) and not word.endswith("-"):
        out.append("accent-place")
    if any("^" in m and (place > 2 or v in "eo") for place, v, m in accents):
        out.append("circumflex")
    if any(place == 3 and s[-1][0] in ("h", "w", "oy", "ey", "ay") for place, _, _ in accents):
        out.append("long-ending")
    first = parts[1:] if word.startswith("-") else parts
    initial = first and first[0][1].lower() in VOWEL + "r"
    breathed = [n for n, p in enumerate(parts) if p[0]]
    if initial and not breathed and not word.startswith("-"):
        out.append("no-breathing")
    if not initial and breathed or len(breathed) > 1:
        out.append("extra-breathing")
    if initial and breathed and first[0][1].lower() != "r":
        if not s[0][2]:
            out.append("breathing-place")
    if not affix and parts[-1][1].lower() not in (*VOWEL, "n", "r", "s", "x", "ps"):
        out.append("ending")
    if any("," in m and v not in "ahw" for v, m, _ in s):
        out.append("iota")
    if any(b[1][0].isupper() for a, b in zip(parts, parts[1:]) if a[1] != "-"):
        out.append("case")
    return out


def find(text: str) -> list[tuple[int, int, str]]:
    """Return (start, end, language) of the words that seem to be transliterated Greek.

    A word needs an accent, or else a breathing with Greek as the last language named before it.
    """
    out = []
    labels = [(m.start(), m[0]) for m in LABEL.finditer(text)]
    # "The Rehearsal": from a double quote to the next one, if that follows a letter or full stop
    quotes = [m.span() for m in re.finditer(r'(?<!\w)"[^"`^]*[\w.,;!?]"(?!\w)', text)]
    for m in WORD.finditer(text):
        if any(a <= m.start() < b for a, b in quotes):
            continue
        language = next((name for at, name in reversed(labels) if at < m.start()), "-")
        word = m[0]
        if (
            re.search("[`^]", word)
            or re.search("""^['"]|[aeo]['"][iy]""", word)
            and "Gr" in language
        ):
            out.append((m.start(), m.end(), language))
    return out


def endings(text: str, words: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Return the places of endings such as -antos that directly follow one of the words."""
    out = []
    for _, end, language in words:
        if m := ENDING.match(text, end):
            out.append((*m.span(1), language))
    return out


def replace(text: str) -> tuple[str, list[str]]:
    """Return the text with Greek letters, and the transliterated words in it that were found."""
    words = find(text)
    out, at = "", 0
    for start, end, _ in sorted(words + endings(text, words)):
        word = text[start:end]
        greek = None if word in JOINED else convert(word)
        if greek and any(unicodedata.combining(c) for c in greek):
            greek = None
        if re.match(r"['\"`^]?[,:]?[a-z`^]", text[end:]):
            greek = None  # the rest of the word is not in the notation: "a',dhs
        out += text[at:start] + (greek or word)
        at = end
    out += text[at:]
    for name, letter in ENTITIES.items():
        out = out.replace(name, letter)
    out = re.sub("&([A-Za-z]+);", lambda m: html.unescape(m[0]) if m[1] in GREEK else m[0], out)
    return out, [text[a:b] for a, b, _ in words]


def read_suspects() -> dict[str, str]:
    with SUSPECTS.open(encoding="utf-8") as f:
        return dict(line.rstrip("\n").split("\t") for line in list(f)[1:])


def main() -> None:
    suspects = read_suspects()
    combined = {r[0]: r[2] for r in read_table("combined")}
    found, where, converted = collections.Counter(), {}, []
    for r in read_table("base"):
        text = combined.get(r[0], r[4])
        result, words = replace(text)
        doubtful = [w for w in words if w in suspects or problems(w) not in ([], ["th"])]
        converted.append((r[0], " ".join(dict.fromkeys(doubtful)) or "-", result))
        for start, end, language in find(text):
            word = text[start:end]
            found[word] += 1
            context = f"{r[0]}: {text[max(0, start - 30) : end + 30]}"
            if word not in where or "Gr" in language and "Gr" not in where[word][0]:
                where[word] = language, context
    rows = [
        (
            w,
            str(n),
            convert(w) or "-",
            " ".join([*problems(w), *(["suspect-" + suspects[w]] if w in suspects else [])]) or "-",
            *where[w],
        )
        for w, n in sorted(found.items())
    ]
    write_table("greek", rows)
    write_table("converted", converted)
    n = sum(r[1] != "-" for r in converted)
    print(f"etymologies: {len(converted)}; with doubtful words: {n}", file=sys.stderr)
    count = collections.Counter(p for r in rows for p in r[3].split(" "))
    print(f"distinct words: {len(rows)}; occurrences: {found.total()}", file=sys.stderr)
    for name, c in count.most_common():
        print(f"  {'no problem' if name == '-' else name}\t{c}", file=sys.stderr)
