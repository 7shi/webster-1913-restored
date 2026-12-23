"""Complete the etymologies with the text of #673, taken without its tags: repaired.tsv.

#673 is an earlier state of the split edition. It lacks the supplement of 1913 and much of the
Greek, but it still has the letters with a macron, which the split edition lost without a mark, and
marks other lost letters. Its tags are copyrighted, and its header invites everyone to strip them and to
use the text, which is in the public domain. So the tags are removed first, and nothing is taken from
them. What is left is typed like the split edition, and its etymologies are found with the same rules
(`split.extract`).

`main` writes the text without tags to work/stripped/pg673.txt, and compares converted.tsv with it word
by word. The words that differ go to stripped.tsv with a rule, and all etymologies, with the words
that a rule took over, to repaired.tsv. The column etymology has the result, with the word
between « ». Rules that change the text:

- macron: #673 has the same letters, and a macron or breve on some of them
- letter: it has a letter with a mark where nothing is here (`dg`, dāg)
- filled: it has the letter for a `&?;`
- hole: it marks a lost letter where nothing is here (`bh`, bh&?;)

They apply only if the two words can be combined in exactly one way (`combined`). Otherwise:

- known: the word here is common in the etymologies and the other one is not, or it is a label (Gr, gr),
  or it has a þ for a p, so nothing changes
- choice: open. The column options has the readings, from which a model has to choose
- reading: such a word, with the reading that the models chose or the scan has (see adopt.py)
- confirmed: a word that a weak rule of combine.py had made, and that #673 has too
"""

import collections
import difflib
import functools
import re
import sys
import unicodedata

from webster_1913 import greek, sources
from webster_1913.adopt import read_readings
from webster_1913.combine import LABEL, Vocabulary
from webster_1913.sources import ROOT
from webster_1913.split import extract, norm
from webster_1913.tables import read_table, write_table
from webster_1913.text import HOLE_MARK, hide, load_text, paragraphs, show

TARGET = ROOT / "work" / "stripped" / "pg673.txt"
# Rules of combine.py whose results were not all read
WEAK = {"vowel-lost-weak", "cut-hole"}
# What stands for a code that is not known
UNKNOWN = "\ufffd"

# The codes \'xx. Up to a7 it is the character set of DOS (cp437); the others were found from the words
CODES = {n: bytes([n]).decode("cp437") for n in range(0x80, 0xA6)} | {
    int(k, 16): v
    for k, v in (
        x.split("=")
        for x in "3c=< 3e=> a6=⅔ a7=⅓ ab=½ ac=¼ b5=§ b6=´ b7=' b8=” bd=“ be=ā bf=‘ c3=– c5=§ c6=ī "
        "c7=ē c8=ḍ c9=ṇ cb=ĕ cc=ĭ cf=- d0=– d1=Œ d2=œ d3=ō d4=ū d6=ǣ df=ȳ eb=ð ed=þ ee=ã ef=ṅ "
        "f0=ṛ f4=ý f6=÷ f7=– f8=° fb=√".split()
    )
}
MARKS = {
    "mac": "\u0304",
    "cr": "\u0306",
    "cir": "\u0302",
    "um": "\u0308",
    "acr": "\u0301",
    "til": "\u0303",
    "dot": "\u0307",
    "sdot": "\u0323",
    "ced": "\u0327",
    "ring": "\u030a",
}
NAMES = {
    "hand": "☞",
    "or": "or",
    "and": "and",
    "root": "√",
    "thorn": "þ",
    "th": "th",
    "edh": "ð",
    "deg": "°",
    "min": "′",
    "sec": "″",
    "sect": "§",
    "oe": "œ",
    "ae": "æ",
    "aemac": "ǣ",
    "oomac": "o͞o",
    "oocr": "o͝o",
    "mdash": "—",
    "gt": ">",
    "lt": "<",
    "EDH": "Ð",
    "AE": "Æ",
    "OE": "Œ",
    "Omac": "Ō",
    "S": "§",
}
GREEK = "alpha beta gamma delta zeta eta theta iota kappa lambda omicron pi rho sigma tau upsilon phi chi omega"


def name(x: str) -> str:
    """Return the character with a name such as emac or DELTA."""
    if x in NAMES:
        return NAMES[x]
    if x.lower() in GREEK.split():
        return unicodedata.lookup(
            f"GREEK {'CAPITAL' if x.isupper() else 'SMALL'} LETTER {x.upper().replace('LAMBDA', 'LAMDA')}"
        )
    if (m := re.fullmatch(r"([A-Za-z])([a-z]+)", x)) and m[2] in MARKS:
        return unicodedata.normalize("NFC", m[1] + MARKS[m[2]])
    return UNKNOWN


def strip(text: str) -> str:
    """Return the text of #673 without tags, notes of its editors and page marks."""
    text = re.sub(r"(?s)<--(?:(?!<--).){0,2000}?-->", "", text)
    text = re.sub(r"<--[^\n>]*>?", "", text)  # not closed
    # marks of a page into which other entries were pasted by mistake
    text = re.sub(r"(?m)^<Xpage=(?!\d).*$", "", text)
    text = re.sub(r"<page=[^>]*>\s*Page \w+(?:<p>)?", "", text)
    text = re.sub(r"<\?+/", HOLE_MARK, text)
    text = re.sub(r"<([A-Za-z]+)/", lambda m: name(m[1]), text)
    text = re.sub(r"</?[A-Za-z][\w.]*(?:=[^<>\n]*)?>", "", text)
    text = re.sub(r"\\'([0-9a-f]{2})", lambda m: CODES.get(int(m[1], 16), UNKNOWN), text)
    text = re.sub(r"&([A-Za-z]+);", lambda m: name(m[1]), text)
    return "\n".join(line.rstrip() for line in text.split("\n"))


def body() -> str:
    """Return the entries of #673, from the letter A on."""
    path = sources.path(sources.TAGGED)
    if sources.verify(sources.TAGGED) != "ok":
        sys.exit(f"{path} is missing or not the expected text; run `webster-1913 fetch`")
    text = path.read_bytes().decode("latin-1").replace("\r\n", "\n")
    return text[text.index("<h1>A</h1>") :]


def entries(text: str):
    """Yield the paragraphs of the stripped text as split.paras() does."""
    for at, b in paragraphs(text.split("\n")):
        yield "673", at, re.sub(r"\s+", " ", " ".join(b)).strip()


WORD = re.compile(r"(?:\ue000|\ufffd|[^\W\d_]|[\u0300-\u036f]|['’`^\"-](?=\w))+")
MACRON = set("\u0304\u0306")


def plain(w: str) -> str:
    """Reduce a word to its letters."""
    w = unicodedata.normalize("NFD", w.lower().replace("æ", "ae").replace("œ", "oe"))
    return re.sub(r"[^a-z\u0370-\u03ff]", "", w.replace("ð", "d").replace("þ", "th"))


HOLE = hide(HOLE_MARK)
# The heading of the supplement in the last file of the split edition
SUPPLEMENT = "670", "New Words"
CHANGING = ("macron", "letter", "filled", "hole")
Reading = tuple[str, frozenset[str]]


def letters(word: str) -> list[str]:
    """Return the letters of a word, each with its marks."""
    return re.findall(r"(?s).[\u0300-\u036f]*", word)


def one(ours: str, theirs: str) -> Reading | None:
    """Combine two letters at the same place, or return None if they contradict each other."""
    if ours == theirs or theirs == HOLE:
        return ours, frozenset()
    if ours == HOLE:
        # ý is also what a yogh was turned into, so it does not tell the letter
        if theirs in "ýÝ":
            return HOLE, frozenset()
        # what was lost had a mark, so a plain letter is a guess of whoever typed it
        return theirs, frozenset({"plain" if theirs.isascii() else "filled"})
    a, b = (unicodedata.normalize("NFD", x) for x in (ours, theirs))
    if a[0] != b[0]:
        return None
    if len(a) == 1 and set(b[1:]) <= MACRON:
        return theirs, frozenset({"macron"})
    return (ours, frozenset()) if len(b) == 1 else None


def combined(ours: str, theirs: str) -> set[Reading]:
    """Return all ways to combine two words, as (word, rules)."""
    a, b = letters(ours), letters(theirs)

    @functools.cache
    def rest(i: int, j: int) -> frozenset[Reading]:
        if j == len(b):
            return frozenset({("", frozenset())} if i == len(a) else ())
        found: set[Reading] = set()
        if i < len(a) and (x := one(a[i], b[j])):
            found |= {(x[0] + w, x[1] | r) for w, r in rest(i + 1, j + 1)}
        if b[j] == HOLE:
            found |= {(HOLE + w, r | {"hole"}) for w, r in rest(i, j + 1)}
        elif not b[j].isascii() and b[j] not in "ýÝ" and b[j][0].isalpha():
            found |= {(b[j] + w, r | {"letter"}) for w, r in rest(i, j + 1)}
        return frozenset(found)

    return set(rest(0, 0))


def decide(ours: str, theirs: str, words: collections.Counter) -> tuple[str, str, list[str]] | None:
    """Return (rule, result, options) for two words, or None if there is nothing to learn."""
    if ours == theirs or UNKNOWN in theirs or not theirs.replace(HOLE, ""):
        return None
    if re.search(r"[\u0370-\u03ff\u1f00-\u1fff]", ours + theirs):
        return None  # what little Greek #673 has is also in the split edition
    if re.sub(r"[\W_]", "", ours) == re.sub(r"[\W_]", "", theirs) and HOLE not in ours + theirs:
        return None  # only a hyphen or the like
    found = combined(ours, theirs)
    readings = {w for w, _ in found}
    if readings == {ours}:
        return None
    if len(readings) == 1:
        [result] = readings
        rules = min((r for _, r in found), key=len)
        # a hole beside a complete word may stand for a hyphen
        beside = ours.isascii() and result.strip(HOLE) == ours and re.search("[aeiouy]", ours)
        if "plain" not in rules and (rules != {"hole"} or words[ours] < 2 and not beside):
            return next(r for r in reversed(CHANGING) if r in rules), result, []
    elif not readings:
        if HOLE in theirs:
            return None  # other letters and a hole: worse than what is here
        readings = {theirs}
    clear = LABEL.fullmatch(ours + ".") and len(readings) == 1
    clear = clear or readings == {re.sub("[þÞ]", "p", ours)}  # a þ that was read as p
    if clear or words[ours] >= 2 and not any(words[w] for w in readings):
        return "known", ours, []
    # in the order of the alphabet, so that the order does not tell which one is ours
    return "choice", ours, sorted({ours, *readings})


def pairs(ours: str, theirs: str):
    """Yield the words that stand at the same place as (match, match)."""
    a, b = list(WORD.finditer(ours)), list(WORD.finditer(theirs))
    x, y = [plain(m[0]) for m in a], [plain(m[0]) for m in b]
    for op, i, j, k, n in difflib.SequenceMatcher(None, x, y, False).get_opcodes():
        if op == "equal" or op == "replace" and j - i == n - k:
            yield from zip(a[i:j], b[k:n])


def match(texts: dict[str, str], found: dict[str, list[str]]) -> dict[str, str]:
    """Find for each etymology {ID: text} the most similar one with the same spelling."""
    out = {}
    for i, text in texts.items():
        words = [plain(m[0]) for m in WORD.finditer(text)]
        best = max(
            (
                (
                    difflib.SequenceMatcher(
                        None, words, [plain(m[0]) for m in WORD.finditer(x)], False
                    ).ratio(),
                    x,
                )
                for x in dict.fromkeys(found.get(norm(i.rsplit("#", 1)[0].split(";")[0]), []))
            ),
            default=(0, ""),
        )
        if best[0] >= 0.6:
            out[i] = best[1]
    return out


def confirms(ours: str, theirs: str) -> bool:
    """Tell whether #673 has the letters, or the hole, that a weak rule put into a word."""
    if re.search("[ýÝ]", ours) or HOLE in theirs.replace(HOLE, "", ours.count(HOLE)):
        return False  # a yogh, or more is lost than the rule assumed
    return {w for w, r in combined(ours, theirs) if r <= {"macron", "filled"}} != set() and (
        HOLE in ours or HOLE not in theirs
    )


def supplement() -> set[str]:
    """Return the IDs of the etymologies from the supplement of 1913, which #673 lacks."""
    ebook, heading = SUPPLEMENT
    lines = load_text(ebook)
    first = next(n for n, x in enumerate(lines, 1) if x.startswith("====") and heading in x)
    return {
        r[0]
        for r in read_table("base")
        if r[2] == "split" and r[1].startswith(ebook) and int(r[1][len(ebook) :]) > first
    }


def main() -> None:
    text = strip(body())
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"written: {TARGET}; unknown codes: {text.count(UNKNOWN)}", file=sys.stderr)
    found = collections.defaultdict(list)
    for _, _, spelling, x in extract(entries(text))[1]:
        for w in {norm(w) for w in spelling.split(";")}:
            found[w].append(hide(unicodedata.normalize("NFC", greek.replace(x)[0])))
    converted = read_table("converted")
    texts = {r[0]: hide(unicodedata.normalize("NFC", r[2])) for r in converted}
    later = supplement()
    matched = match({i: x for i, x in texts.items() if i not in later}, found)
    readings, unused = read_readings(), set(read_readings())
    agreed = (r[4] for r in read_table("base") if r[3] == "same")
    vocabulary = Vocabulary(agreed).words
    weak = collections.defaultdict(set)
    for i, _, _, _, rule, _, _, result in read_table("changes"):
        if rule in WEAK:
            weak[i].add(hide(greek.replace(result)[0]))
    rows, count, ids = [], collections.Counter(), collections.defaultdict(set)
    results = {}
    for i, theirs in matched.items():
        n, text, edits, fields = 0, texts[i], [], []
        for a, b in pairs(text, theirs):
            decision = decide(a[0], b[0], vocabulary)
            rule, result, options = decision or ("", a[0], [])
            if a[0] in weak[i] and rule not in ("known", "choice") and confirms(a[0], b[0]):
                rule = rule or "confirmed"
            key = i, show(a[0]), show(" | ".join(options))
            if rule == "choice" and key in readings:
                rule, result, options = "reading", hide(readings[key]), []
                unused.discard(key)
            if not rule:
                continue
            n += 1
            count[rule] += 1
            ids[rule].add(i)
            edits.append((*a.span(), result))
            fields.append((i, str(n), rule, a[0], b[0], result, " | ".join(options) or "-"))
        for start, end, result in reversed(edits):
            text = text[:start] + result + text[end:]
        shift = 0
        for (start, end, result), row in zip(edits, fields, strict=True):
            at = start + shift
            shift += len(result) - (end - start)
            marked = f"{text[:at]}«{result}»{text[at + len(result) :]}"
            rows.append(tuple(map(show, (*row, marked))))
        results[i] = show(text)
    if unused:
        print(f"readings that fit nowhere: {sorted(unused)}", file=sys.stderr)
    write_table("stripped", rows)
    write_table("repaired", [(i, d, results.get(i, text)) for i, d, text in converted])
    print(f"etymologies: {len(texts)}, found in #673: {len(matched)}", file=sys.stderr)
    for k, c in count.most_common():
        print(f"{k}: {c} words in {len(ids[k])} etymologies", file=sys.stderr)
