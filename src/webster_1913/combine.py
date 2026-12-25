"""Combine the paired etymologies word by word, by the rules agreed with the maintainer.

Every difference in diffs.tsv gets a decision. Writes:

- changes.tsv: the decision for each difference
- combined.tsv: the resulting etymology of every pair, with the number of undecided differences
- review.tsv: the undecided differences with their context. There the text of #29765 stays, so that
  nothing changes without a decision

Columns:

- source: split or single (the text of that edition), both (letters of both editions in one word),
  inferred (&?; put where a letter must be missing), or review
- result: the chosen text, or - if there is none
- split_count, single_count: how often the word occurs in etymologies on which the editions agree.
  This is evidence for a decision, not a decision

What the rules leave open is decided by reading, in work/analysis/decisions.tsv. That file names each
difference by its ID and item, repeats both texts so that it cannot be applied to anything else, and
gives the source, the result (only for inferred and both) and the reason. The item `*` stands for the
whole etymology: one edition has a note or another entry there, so the text of the other is taken, and
only its root numbers are rewritten. With the source `scan`, the difference stays in review.tsv until
the page image has been read.

Transliterated Greek is copied as it is. It is converted in a later step.

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import collections
import re
import sys
import unicodedata

from webster_1913.align import CODE, TOKEN, VOWELS, fold, lacking
from webster_1913.segment import LANGS
from webster_1913.sources import ANALYSIS
from webster_1913.tables import read_table, write_table
from webster_1913.text import HOLE_MARK

WORD = re.compile(r"[^\W\d_]+")
VOWEL_LETTERS = VOWELS | set("æœ")
LABEL = re.compile(rf"(?:{LANGS}|(?:Gr|Cf|Prov)\.)")
REVIEW = "review"
DECISIONS = ANALYSIS / "decisions.tsv"


def base_letters(s: str) -> str:
    """Remove the accents, one character for one character."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s).lower()


def clusters(word: str) -> list[tuple[int, int, str]]:
    """Return the runs of consonants as [(start, end, key)]; ^ and $ in the key are word edges."""
    s, out = base_letters(word), []
    for m in re.finditer("[^" + "".join(VOWEL_LETTERS) + "]+", s):
        edges = "^" * (m.start() == 0), "$" * (m.end() == len(s))
        out.append((m.start(), m.end(), edges[0] + m[0] + edges[1]))
    return out


class Vocabulary:
    """The words and consonant clusters of the etymologies on which the editions agree."""

    def __init__(self, texts):
        self.words = collections.Counter()
        for text in texts:
            # what follows & or stands beside a mark or a period is not a whole word
            self.words.update(re.findall(r"(?<![\w&`^'\"])[^\W\d_]+(?![\w;`^'\".])", text))
        self.clusters = collections.Counter(
            key for word in self.words for _, _, key in clusters(word)
        )

    def lossy(self, word: str) -> bool:
        """Tell whether a word has consonants together that hardly occur in other words."""
        return any(self.clusters[key] < 3 for *_, key in clusters(word))

    def count(self, text: str) -> int:
        """Return the frequency of a word, or of the rarest word of a longer text."""
        return min((self.words[w] for w in WORD.findall(text)), default=0)


def with_eth(a: str, b: str) -> str | None:
    """Write b with the ð and þ of a, if the rest of a lacks at most vowels."""
    special = re.findall("[ðþÐÞ]", a)
    for pattern in "ð|edh|th|dh", "ð|edh|th|dh|p":
        parts = re.split(pattern, b)
        if special and len(parts) == len(special) + 1:
            s = "".join(x + y for x, y in zip(parts, [*special, ""], strict=True))
            rest = lacking(fold(a), fold(s))
            if fold(a) == fold(s) or rest is not None and set(rest) <= VOWELS:
                return s
    return None


def decode(a: str, b: str) -> tuple[str, str, str]:
    """Decide on a word of #29765 with an unconverted code."""
    s = b.replace("\\'eb", "ð")
    if not CODE.search(s) and (s := with_eth(a, s)):
        return ("split", "code", a) if fold(s) == fold(a) else ("both", "code-vowel", s)
    parts = [re.escape(base_letters(x)).replace("th", "(?:th|ð|þ)") for x in CODE.split(b)]
    m = re.fullmatch("(.*?)".join(parts), base_letters(a))
    if not m:
        return REVIEW, "code", b
    result = a
    for n in range(m.re.groups, 0, -1):
        if not m[n]:  # there is a letter in #29765, but none in the split edition
            result = result[: m.start(n)] + HOLE_MARK + result[m.start(n) :]
    return ("split", "code", a) if result == a else ("inferred", "code-hole", result)


def cut(a: str, b: str, vocabulary: Vocabulary) -> tuple[str, str, str]:
    """Decide on a word that breaks off in #29765, usually at a special letter."""
    if not a.startswith(b):
        return REVIEW, "cut", b
    rest = a[len(b) :]
    if not rest[0].isalpha() or not rest[0].isascii():
        return "split", "cut-special", a
    if vocabulary.words[a] >= 2:
        return "split", "cut-known-word", a
    if WORD.fullmatch(a):
        at = len(b)
        for start, end, key in clusters(a):
            # no such cluster in other words: the vowel that was here is lost in both editions
            if start <= at <= end and vocabulary.clusters[key] < 3:
                return "inferred", "cut-hole", a[:at] + HOLE_MARK + a[at:]
    return REVIEW, "cut", b


def with_vowels(a: str, b: str, vocabulary: Vocabulary) -> str | None:
    """Join the vowels of b, which breaks off, with the rest of a: fftne and fift give fift&?;ne."""
    if not b.isascii() or not b.isalpha() or not re.fullmatch(r"(?:[^\W\d_]|&\?;|-)+", a):
        return None
    marked = HOLE_MARK in a or re.search("[ðþ]", a)
    if a[0].isupper() != b[0].isupper() or not (marked or vocabulary.lossy(a)):
        return None  # nothing shows a loss in a: rather a misprint
    for n in range(len(a) - 1, 0, -1):
        rest = lacking(fold(a[:n]), fold(b)) if a[:n].isalpha() else None
        if rest and set(rest) <= VOWELS:
            tail = a[n:]
            if not fold(a[:n]).endswith(fold(b)[-1]) and tail[0].isascii():
                return None  # the last vowel of b may be the letter that is missing in a
            hole = "" if tail.startswith(HOLE_MARK) or not tail[0].isascii() else HOLE_MARK
            return b + hole + tail
    return None


def last_word(a: str, b: str, vocabulary: Vocabulary) -> str | None:
    """Correct the last word of a longer text a by the word b, if it lacks only vowels."""
    word = TOKEN.findall(a)[-1]
    if not b.isalpha() or not a.endswith(word) or word[0].isupper() != b[0].isupper():
        return None
    rest = lacking(fold(word), fold(b))
    result = b if rest and set(rest) <= VOWELS else with_vowels(word, b, vocabulary)
    return a[: -len(word)] + result if result else None


def covered(a: str, b: str) -> bool:
    """Tell whether every word of b is the beginning of a word of a, in the same order."""
    words = iter(fold(w) for w in TOKEN.findall(a))
    return all(any(x.startswith(w) for x in words) for w in map(fold, TOKEN.findall(b)) if w)


def space(a: str, b: str, before: str, after: str, vocabulary, affixes) -> tuple[str, str, str]:
    if not a.strip() and not b.strip():
        # between equal words: no space before closing marks and after (, otherwise one
        wanted = "" if after in ",;:.)" or before == "(" else " "
        return ("split" if a == wanted else "single"), "space", wanted
    if {a, b} == {"--", "- -"}:
        return "split" if a == "--" else "single", "dash", "--"
    x, y = (re.sub(r"(?<=-) (?=\w)", "", s) for s in (a, b))
    if x == y:
        first = re.match(r"([\w'-]+-) \w", a if " " in a else b)
        if first and first[1].lower() in affixes:
            return REVIEW, "space", b  # perhaps a prefix and its meaning: in- not
        return (
            "split" if a == x else "single" if b == x else REVIEW,
            "hyphen",
            x if x in (a, b) else b,
        )
    spaced, name = (a, "split") if a.count(" ") > b.count(" ") else (b, "single")
    if vocabulary.count(spaced) >= 2:
        return name, "space", spaced
    return REVIEW, "space", b


def punctuation(a: str, b: str, before: str, after: str) -> tuple[str, str, str]:
    if {a, b} <= {"—", "--", "- -"}:
        return "split" if a == "--" else "single", "dash", "--"
    if (a, b) == ("+", "_"):
        return "split", "plus", a
    if re.fullmatch(r"\w+\?\w+", a) and a.replace("?", "") == b:
        return "both", "question-mark", a.replace("?", HOLE_MARK)
    if (a, b) == ("?", "") and before.endswith("Gr. "):
        return "both", "question-mark", HOLE_MARK
    label = re.search(r"(?<![\w.])[A-Za-z]+$", before)
    if "." in (a, b) and set(a + b) <= set(".,") and label and LABEL.fullmatch(label[0] + "."):
        return ("split" if a == "." else "single"), "label", "."
    return REVIEW, "punctuation", b


def form(a: str, b: str, vocabulary: Vocabulary) -> tuple[str, str, str]:
    if a.lower() == b.lower():
        if re.search("[þð]", a.lower()):
            return "split", "case", a
        if {a, b} == {"Cf", "CF"}:
            return "split" if a == "Cf" else "single", "label", "Cf"
        known = [s for s in (a, b) if LABEL.fullmatch(s + ".")]
        if len(known) == 1:
            return ("split" if known[0] == a else "single"), "label", known[0]
        return REVIEW, "case", b
    marks = [sum(not c.isascii() for c in s) for s in (a, b)]
    if marks[0] > marks[1] and base_letters(a) != "":
        return "split", "accent", a
    return REVIEW, "accent", b


def decide(k, a, b, before, after, vocabulary, affixes) -> tuple[str, str, str]:
    """Return (source, rule, result) for a difference of kind k."""
    words = len(TOKEN.findall(a)), len(TOKEN.findall(b))
    if k == "code":
        return decode(a, b)
    if k == "hole-in-word" and words == (1, 1):
        # the letters of #29765 fill the holes
        pattern = r"[^\W\d_]{1,2}".join(re.escape(x) for x in a.split(HOLE_MARK))
        if re.fullmatch(pattern, b) and not re.search("edh", b):
            return "single", "hole-filled", b
    if k in ("hole", "hole-in-word", "transliteration"):
        one_word = k == "transliteration" and words == (1, 1)
        if one_word or covered(a, b):
            return "split", k, a
        if words[0] > 1 and words[1] == 1 and (s := last_word(a, b, vocabulary)):
            return "both", "last-word-vowel", s
        if words == (1, 1) and (s := with_vowels(a, b, vocabulary)):
            return "both", "cut-vowel", s
        return REVIEW, k, b
    if k == "root":
        numbers = [re.findall(r"\d+[ab]?", s) for s in (a, b)]
        if "√" in a and (not numbers[1] or numbers[0] == numbers[1]):
            return "split", "root", a
        if not a and numbers[1]:
            if re.search(rf"√ ?{numbers[1][0]}\W*$", before):
                return "split", "root", a  # already there: the other half of √269. | sq. root269.
            return "single", "root", re.sub(r"(?:sq\. ?)?(?:root ?|\*)(?=\d)", "√", b)
        return REVIEW, "root", b
    if k == "spacing":
        return space(a, b, before[-1:], after[:1], vocabulary, affixes)
    if k == "punctuation":
        return punctuation(a, b, before, after)
    if k == "letter-form":
        return form(a, b, vocabulary)
    if k == "eth-thorn":
        return "split", k, a
    if k == "single-cut" and words == (1, 1):
        return cut(a, b, vocabulary)
    if k == "vowel-lost-split" and words == (1, 1):
        has_vowel = bool(set(base_letters(a)) & VOWEL_LETTERS)
        if has_vowel and vocabulary.words[a] >= 2 or "edh" in b:
            return REVIEW, k, b  # the word of the split edition may be right
        if has_vowel and all(vocabulary.clusters[key] >= 3 for *_, key in clusters(a)):
            return "single", "vowel-lost-weak", b  # nothing in the word itself shows a loss
        return "single", k, b
    if k == "only-split" and re.search("[ðþ√]", a):
        return "split", "lost-with-special", a
    if k == "only-single" and b == "Defn:":
        return "split", "spurious-defn", a
    if words == (1, 1) and (s := with_eth(a, b)):
        return ("split", "eth-thorn", a) if fold(s) == fold(a) else ("both", "eth-vowel", s)
    if words == (1, 1) and (s := with_vowels(a, b, vocabulary)):
        return "both", "cut-vowel", s
    return REVIEW, k, b


def build(a: str, b: str, items) -> str:
    """Put the decided texts between the equal parts. items: [(span in a, span in b, source, text)]

    The spaces beside a decided text come from the edition it was taken from. If one word
    replaces another, they come from the split edition, because #29765 often lost them.
    """
    out, p, r, left = [], 0, 0, None
    for (p1, p2), (r1, r2), source, text in [*items, ((len(a),) * 2, (len(b),) * 2, None, "")]:
        word = p1 < p2 and re.fullmatch(r"[\w'-]+", a[p1:p2]) and re.fullmatch(r"[\w'-]+", text)
        right = "single" if source == REVIEW or source == "single" and not word else "split"
        x, y = a[p:p1], b[r:r1]
        assert x.strip() == y.strip(), (x, y)
        if not x.strip():
            out.append(x if "split" in (left, right) else y)
        else:
            sides = [y if side == "single" else x for side in (left, right)]
            head, tail = sides[0], sides[1]
            out.append(
                head[: len(head) - len(head.lstrip())] + x.strip() + tail[len(tail.rstrip()) :]
            )
        out.append(text)
        p, r, left = p2, r2, right
    return "".join(out)


def read_decisions() -> dict[tuple[str, str], list[str]]:
    with DECISIONS.open(encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f][1:]
    return {(r[0], r[1]): r[2:] for r in rows}


def span(s: str) -> tuple[int, int]:
    start, end = s.split(":")
    return int(start), int(end)


def main() -> None:
    pairs = {r[0]: (r[4], r[6]) for r in read_table("base") if r[2] == "split" and r[5] != "-"}
    vocabulary = Vocabulary(a for a, b in pairs.values() if a == b)
    affixes = {w.lower() for h in read_table("heads") for w in h[2].split("; ") if w.endswith("-")}
    decisions, used = read_decisions(), set()
    changes, review = [], []
    items, count = collections.defaultdict(list), collections.Counter()
    for i, n, k, at, bt, _, _ in read_table("diffs"):
        (a, b), (p, q), (r, s) = pairs[i], span(at), span(bt)
        x, y = a[p:q], b[r:s]
        if (i, "*") in decisions:
            used.add((i, "*"))
            whole = decisions[i, "*"][2]
            count[whole, "whole"] += 1
            result = x if whole == "split" else y
            changes.append((i, n, k, whole, "whole", x or "-", y or "-", result or "-"))
            continue
        source, rule, result = decide(k, x, y, a[:p], a[q:], vocabulary, affixes)
        reason = "-"
        if source == REVIEW and (i, n) in decisions:
            x_, y_, chosen, text, why = decisions[i, n]
            if (x_, y_) != (x or "-", y or "-"):
                sys.exit(f"{DECISIONS}: {i} {n} was decided for other texts: {x_} | {y_}")
            used.add((i, n))
            if chosen == "scan":
                reason = why
            else:
                source, rule = chosen, "decision"
                result = {"split": x, "single": y}.get(chosen, text)
        count[source, rule] += 1
        items[i].append(((p, q), (r, s), source, result))
        changes.append((i, n, k, source, rule, x or "-", y or "-", result or "-"))
        if source == REVIEW:
            context = a[max(0, p - 30) : p] + "[" + x + "|" + y + "]" + a[q : q + 30]
            counts = str(vocabulary.count(x)), str(vocabulary.count(y))
            review.append((i, n, k, x or "-", y or "-", *counts, context, reason))
    if unused := decisions.keys() - used:
        print(f"decisions no longer needed: {len(unused)}", file=sys.stderr)
    combined = []
    for i, (a, b) in pairs.items():
        if (i, "*") in decisions:
            text = re.sub(
                r"(?:(?:sq\. ?)?root ?|\*)(?=\d)", "√", a if decisions[i, "*"][2] == "split" else b
            )
        else:
            text = re.sub(r"\s+", " ", build(a, b, items[i])).strip()
        combined.append((i, str(sum(x[2] == REVIEW for x in items[i])), text))
    write_table("changes", changes)
    write_table("review", review)
    write_table("combined", combined)
    open_pairs = sum(r[1] != "0" for r in combined)
    print(
        f"decided: {len(changes) - len(review)}; to review: {len(review)} in {open_pairs} pairs",
        file=sys.stderr,
    )
    for (source, rule), c in count.most_common():
        print(f"  {source}\t{rule}\t{c}", file=sys.stderr)
