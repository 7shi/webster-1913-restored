"""Check the pronunciations that a reader has written down from the sheets of pron.py.

`pron-check NAME` reads all work/pron/NAME/out-*.tsv (sheet, number, transcription, unsure) and index.tsv, and writes
work/pron/NAME/checked.tsv:

- line, head, image: as in pron-places.tsv
- pron: the pronunciation, in the notation of pron.py; empty if the strip did not show one
- read: what the reader wrote
- reader: the file it is from
- flags: what has to be looked at again, separated by spaces; empty if nothing was found

In the runs 01 to 08 the reader did not tell the heavy accent from the light one. The weights are taken from the
headword, which mostly has the same accents, but not in a second pronunciation, and it may be wrong in #29765. With
`--weights` they stay as the reader wrote them. Flags:

- unread: the reader saw no pronunciation, or could not read it
- unsure: the reader was not sure
- symbol: a character that is not in the key to the symbols
- vowel: a vowel without a mark. Outside `ou`, `oi` and the like this is nearly always an oversight
- accents: not as many accents as the headword has. This is often a wrong place, or an accent missing in the headword
- weight: only with `--weights`: the accents have other weights than those of the headword
- letters: the consonants are not like those of the headword. This is often a wrong place
"""

import argparse
import collections
import difflib
import re
import sys
import unicodedata

from webster_1913.pron import FOLDER, plain

MACRON = "\u0304"
VOWELS = "ā ă â ä ȧ a̤ ē ĕ ẽ ī ĭ ō ô ŏ ū ŭ û ṳ ụ y̆ a+ e+ i+ o+ u+ _a_ _e_ o͞o o͝o".split()
OTHERS = ["ṉ", "ŧh", "ɴ", *"bdfghjklmnprstvwz", "ch", *"\"`'-();, "]
MARKED = "|".join(re.escape(unicodedata.normalize("NFC", x)) for x in sorted(VOWELS, key=len)[::-1])
# not marked: `ou`, `oi`, and a vowel that is written with another one, as the y in `yŭn`
OR = r"(?<=[ ,])or(?= )"  # not in `bo͞or`, where the mark over both o ends a word for `re`
PLAIN = r"ou|oi|y(?=[^\W\d_]|_)"
LETTERS = "|".join(re.escape(unicodedata.normalize("NFC", x)) for x in OTHERS)
# E. is English, F. French and so on
KNOWN = re.compile(rf"(?:{MARKED}|{PLAIN}|{LETTERS}|{OR}|\b\d+\b|\b[EFGL]\.)")
LIGHT = "\ue000"  # stands for the light accent while the others are made alike
ALIKE = 0.7  # least likeness of the consonants


def tidy(text: str, weights: bool = False) -> str:
    """Write the same thing in the same way."""
    if weights:
        text = text.replace("`", LIGHT)
    text = unicodedata.normalize("NFC", text.strip()).replace("\u045e", "y\u0306")
    text = text.replace("\u00e5", "\u0227")  # there is no å in the key, only ȧ
    # ā+ for a+
    text = re.sub(
        r"([āēīōū])\+", lambda m: unicodedata.normalize("NFD", m[1]).replace(MACRON, "") + "+", text
    )
    text = text.replace("`", '"').replace("\u2019", "'").replace("\u2032", '"')
    if '"' not in text and LIGHT not in text:
        # some readers write ' for the accent: it ends a syllable, and the voice-glide stands before l, m or n
        text = re.sub(r"'(?![lmn](?![aeiouy_\u00c0-\u024f\u1e00-\u1eff]))", '"', text)
    # the hyphen at the end of a line, after an accent; but `(bāŧh"-)` stands for a part of the word
    text = re.sub(rf'(["{LIGHT}])-(?!\s*(?:[);,]|or\b|$))\s*', r"\1", text)
    return re.sub(r"\s+", " ", text).replace(LIGHT, "`")


def accents(head: str, pron: str) -> tuple[str, bool]:
    """Give the accents the weights of the headword. Tell also whether their number fits."""
    weights = re.findall(r'["`]', head.split(" ")[-1])
    fits = True
    parts = re.split(f"({OR}|;)", pron)
    for n, part in enumerate(parts):
        count = part.count('"')
        whole = n == 0 and not part.startswith("(-")
        if count > len(weights) or (whole and count != len(weights)):
            fits = False
        elif count:
            # a part of the word is mostly its end
            own = iter(weights[len(weights) - count :])
            parts[n] = re.sub('"', lambda _, own=own: next(own), part)
    return "".join(parts), fits


def strange(pron: str) -> set[str]:
    """Return the flags for the symbols."""
    body = re.sub(r";.*", "", pron)
    rest = KNOWN.sub("", body)
    return {"vowel" if x in "aeiouy" else "symbol" for x in rest}


def consonants(text: str, head: bool) -> set[str]:
    """Return a rough skeleton of the consonants; for a headword, one for each sound of c and g."""
    text = plain(text.replace("ŧ", "t").replace("ɴ", "n"))
    if head:
        text = re.sub(r"[tsc](?=i[aeou])", "s", text)
        text = text.replace("ae", "e").replace("oe", "e").replace("gh", "")
        text = re.sub(r"c(?=[eiy])", "s", text).replace("tch", "ch").replace("ph", "f")
        text = re.sub(r"^(?:k(?=n)|w(?=r)|g(?=n)|p(?=[ns]))", "", text)
        text = re.sub(r"(?<=[ckfpsx])ed$|(?<=[cs]h)ed$", "t", text)
        text = text.replace("x", "ks").replace("q", "k")
    text = text.replace("ch", "k").replace("c", "k").replace("j", "g").replace("z", "s")
    text = re.sub("[aeiouywh]", "", text)
    return {re.sub(r"(.)\1+", r"\1", text)}


def fits(head: str, pron: str) -> bool:
    """Tell whether the consonants are like those of the headword, or of a part of it."""
    a = next(iter(consonants(head.split(" ")[-1], True)))
    first = re.split(f"{OR}|;", pron)[0]
    sounds = [first]
    if "ch" in plain(head):
        sounds.append(first.replace("sh", "ch"))  # as in `chaise`
    for sound in sounds:
        b = next(iter(consonants(sound, False)))
        if not b:
            return True
        parts = [a]
        if first.startswith("(-"):
            parts = [a[-n:] for n in range(max(1, len(b) - 1), len(b) + 2)]
        if any(difflib.SequenceMatcher(None, p, b, False).ratio() >= ALIKE for p in parts):
            return True
    return False


def check(head: str, read: str, unsure: str, weights: bool = False) -> tuple[str, list[str]]:
    """Return the pronunciation and the flags.

    For a headword of several words, print has the pronunciation of all of them or of the last.
    """
    last = check_word(head, read, unsure, weights)
    if " " not in head or not last[1]:
        return last
    whole = check_word(head.replace(" ", ""), read, unsure, weights)
    return min(last, whole, key=lambda x: len(x[1]))


def check_word(head: str, read: str, unsure: str, weights: bool) -> tuple[str, list[str]]:
    """Return the pronunciation and the flags, for a headword taken as one word."""
    if read.strip() in ("", "?"):
        return "", ["unread"]
    text = tidy(read, weights)
    pron, same = accents(head, text.replace("`", '"'))
    differs = weights and same and pron != text
    if weights:
        pron = text
    flags = strange(pron)
    if differs:
        flags.add("weight")
    if not re.fullmatch(r"\(.+\)", pron):
        flags.add("symbol")
    if unsure.strip() == "x":
        flags.add("unsure")
    if not same:
        flags.add("accents")
    if not fits(head, pron):
        flags.add("letters")
    return pron, sorted(flags)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", help="the sheets are in work/pron/NAME/")
    parser.add_argument(
        "--weights", action="store_true", help="the reader tells the heavy accents from the light"
    )


def work(args) -> None:
    """Run the command line of `pron-check`."""
    folder = FOLDER / args.name
    answers: dict[tuple[str, str], tuple[str, str, str]] = {}
    for path in sorted(folder.glob("out-*.tsv")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            row = line.split("\t")
            if len(row) != 4:
                sys.exit(f"{path}:{n}: {len(row)} columns")
            key = row[0].zfill(4), row[1]
            if key in answers:
                sys.exit(f"{path}:{n}: {key} was read twice")
            answers[key] = row[2], row[3], path.stem
    count = collections.Counter()
    out = ["line\thead\timage\tpron\tread\treader\tflags"]
    index = [x.split("\t") for x in (folder / "index.tsv").read_text(encoding="utf-8").splitlines()]
    for sheet, number, line, head, _, image, *_ in index:
        answer = answers.pop((sheet, number), None)
        if answer is None:
            count["(no answer)"] += 1
            continue
        pron, flags = check(head, answer[0], answer[1], args.weights)
        count.update(flags or ["(no flag)"])
        out.append("\t".join((line, head, image, pron, answer[0], answer[2], " ".join(flags))))
    if answers:
        sys.exit(f"answers without a strip: {sorted(answers)[:5]}")
    (folder / "checked.tsv").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(index)} strips", *(f"{k}: {n}" for k, n in count.most_common()), sep="\n")
