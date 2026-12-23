"""Take the words labelled L., LL., ML., NL., Gr., LGr. and G. from segments.tsv, and write langs.tsv.

The text runs to the next language label, ;, :, + or the end of the sentence. It contains the form
and the meaning, which are not separated. Marks:

- explicit: the form right after a label
- inherited: no label; a guess that the previous language continues
  (con- and temnere in L. contemnere; con- + temnere)
- no-form: no form after the label, because it equals the headword. The text is the meaning, or -
- missing: the Greek form is not in the source (&?;, or a word without marks of transliteration)
- partly-missing: both transliteration and &?;
- dialect: Prov. G. and dial. G.

Words of Webster's before a form are left out (pref. in-, the root of tangere, the unused anfringere). A
text that is only a remark (the same Oriental source as) is not taken after an inherited language, and is a
meaning without a form after a label (L., also, a convent).

Agreed rules:

- Latin and Greek are taken only from origin and composition, German from any role.
- No language is supplied for references (See Bench) and English components
  (Titanium + -ferous).
"""

import collections
import re
import sys

from webster_1913.tables import read_table, write_table
from webster_1913.text import HOLE, hide, show

TAGS = r"AS|OE|ME|OF|NF|F|OHG|MHG|HG|OLG|LG|G|OD|D|Icel|OSw|Sw|ODan|Dan|Norw|Goth|OS|OFries|Fries|Fris|OIt|It|OSp|Sp|OPg|Pg|Pr|Skr|Pers|Per|Ar|Heb|Hind|Turk|Russ|OIr|Ir|Gael|W|Corn|Armor|Arm|Celt|Scand|Chin|Jap|Malay|LL|NL|Nl|ML|OL|L|NGr|LGr|OGr|Gr|OSlav|Lith|Pol|E|Scot|Zend|Hung|Syr|Amer|Isel"
ONE = rf"(?:(?:Prov\.|[Dd]ial\.|Low|Late) ?)?(?:{TAGS})\."
RUN = re.compile(rf"(?<![\w.-])(?:{ONE})(?:(?:,? ?(?:&|and|or) ?|, ?|(?<=\.) ?){ONE})*")
# Gr is accepted without its period
GR = re.compile(r"(?<![\w.-])Gr(?=$|[ ,;:])")
WANT = {
    "L": "L",
    "LL": "LL",
    "ML": "ML",
    "NL": "NL",
    "Nl": "NL",
    "Gr": "Gr",
    "LGr": "LGr",
    "G": "G",
}
MARKED = re.compile(
    r"[\"`^~\u0370-\u03ff\u1f00-\u1fff]|(?<=[a-z])'(?=[a-z])|(?<![\w])'[a-z]"
)  # breathings and accents of the transliteration, or Greek letters
TAIL = re.compile(
    r"(?:[,\s(]|\b(?:and|or|from|of|to|both|all|also|prob|probably|perh|perhaps|akin|through|orig|whence)\b\.?|\b(?:fr|cf)\.|\+)+$",
    re.I,
)
SPLIT = re.compile(
    r"(;|:|\+|(?<=[a-zà-ÿ)`'^\u0370-\u03ff\u1f00-\u1fff]{2})(?<!\bpr)(?<!\bpl)(?<!\bsc)(?<!\bfem)(?<!\bdim)(?<!\bgen)(?<!\bneut)(?<!\bprob)(?<!\bperh)(?<!\bequiv)(?<!\bcompar)(?<!\bsuperl)\.(?= +[A-Z]| *$)|,? ?\(?\b(?:fr|cf)\. |,? from (?=[a-z])|,? akin to )"
)


def pieces(t):
    """Split the text after a label at derivations (fr.) and components (+): [(separator before, text)]."""
    out, sep, pos = [], "", 0
    for m in SPLIT.finditer(t):
        out.append((sep, t[pos : m.start()]))
        sep, pos = m.group(1).strip(" ,("), m.end()
    out.append((sep, t[pos:]))
    return out


def tidy(s, cut=False):
    """Trim a text. With cut, it ended at the next label, so prepositions left at its end are removed."""
    s = s.strip(" ,;:")
    if cut:
        s = TAIL.sub("", s).strip(" ,;:")
    if s.count(")") > s.count("("):
        s = s[: s.index(")")] if "(" not in s else s.rstrip(")")
    elif s.count("(") > s.count(")"):
        s = s[: s.rindex("(")].rstrip(" ,") if s.endswith("(") else s
    return s.strip()


LEAD = re.compile(
    r"pref(?:\.|ix\.?) (?=[\w-]+-)|combining form (?=\w+-)|"
    r"(?:(?:the|an?) )?(?:(?:same|old|lost) )?(?:(?:root|stem|dim\.|compar\.|derivative) of|"
    r"(?:root|source) as|root (?:in|seen in|found in)) (?=[a-zæœ]{2})|"
    r"(?:(?:the|a) )?root (?!signifying|meaning)(?=\w+ to )|"
    r"(?:the|an?) (?:inchoative|(?:unused|assumed|obsolete)(?: verb)?) (?!word)"
)
REMARK = re.compile(
    r"(?:the|its|which|some|or|it|below|either|perh|perhaps|prob|probably|ending|one to|an (?!on\b)|"
    r"a (?!from|away|off|priv)[a-z]{3})\b(?!-)|an? (?!from|away|off|priv|on\b)[a-z]{3,}"
)
MEANING = re.compile(
    r"also, |(?:the|to|he|it is) [a-z]|an [a-z]{3,}|a (?!from|away|off|priv)[a-z]{3,}"
)


def pick(segs, suffix):
    """Return [(segment, role, language, mark, text)] from segs [(segment, role, text)].

    suffix is the set of English suffixes.
    """
    out, last = [], []  # last: language of the previous label, inherited from origin by composition
    for n, role, x in segs:
        runs = sorted(
            [(m.start(), m.end(), m.group()) for m in RUN.finditer(x)]
            + [(m.start(), m.end(), "Gr.") for m in GR.finditer(x)]
        )
        cuts = [(0, 0, None)] + runs
        if role not in ("origin", "composition"):
            last = []
        for k, (a, b, tag) in enumerate(cuts):
            t = x[b : cuts[k + 1][0] if k + 1 < len(cuts) else len(x)]
            cut = k + 1 < len(cuts)
            before = x[:a]
            depth = before.count("(") - before.count(")")
            side = depth > 0 and re.search(
                r"\((?:[^()]*\b)?(?:akin|cf\.|see)\b[^()]*$", before, re.I
            )
            if depth > 0:  # a label inside parentheses reaches only to their end
                d = 0
                for q, c in enumerate(t):
                    d += (c == "(") - (c == ")")
                    if d < 0:
                        t, cut = t[:q], False
                        break
            if tag is None:
                langs = last if role == "composition" else []
                if not langs or not t.strip():
                    continue
                first = "inherited"
            else:
                langs = [
                    (g, bool(d))
                    for d, g in re.findall(rf"((?:Prov\.|[Dd]ial\.) ?)?({TAGS})\.", tag)
                ]
                first = "explicit"
                if not side:
                    last = langs[-1:]
            for lang, dial in langs:
                if lang not in WANT or side and lang != "G":
                    continue
                if role not in ("origin", "composition") and lang != "G":
                    continue
                if lang == "G" and (
                    re.search(r"\b[A-Z]\. ?$", before)
                    and not re.search(rf"(?:{TAGS})\. ?$", before)
                    or re.match(r" ?(?:[A-Z]\.|[A-Z][a-z]+)", t)
                ):
                    continue  # the initial of a person
                got = False
                ps = pieces(t)
                for j, (sep, s) in enumerate(ps):
                    if j and sep in (";", ":", ".", "cf.", "akin to"):
                        break
                    s = tidy(s, cut and j == len(ps) - 1)
                    if s.split(" ")[0].lower() in suffix:
                        continue
                    if not s:
                        if (
                            j == 0 and tag is not None
                        ):  # G., from um about: the headword itself is the word of that language
                            out.append(
                                (
                                    n,
                                    role,
                                    WANT[lang],
                                    "missing" if lang in ("Gr", "LGr") else "no-form",
                                    "-",
                                )
                            )
                            got = True
                        continue
                    mark = (
                        "dialect"
                        if dial
                        else first
                        if not got and first == "explicit" and j == 0
                        else "inherited"
                    )
                    if j == 0 and tag is not None and t.startswith(",") and not dial:
                        mark = "no-form"  # L., horsefly: same form as the headword, with only the meaning given
                    if lang not in ("Gr", "LGr"):
                        if (m := LEAD.match(s)) and (mark == "inherited" or m[0][:4] == "pref"):
                            s = s[m.end() :]
                        if s == "origin":  # of G. origin
                            got = True
                            continue
                        if mark == "inherited" and REMARK.match(s):
                            continue
                        if mark == "explicit" and MEANING.match(s):
                            mark = "no-form"
                    else:
                        mark = mark if MARKED.search(s) else "missing"
                    out.append((n, role, WANT[lang], mark, s))
                    got = True
                if not got and tag is not None:
                    out.append(
                        (
                            n,
                            role,
                            WANT[lang],
                            "missing" if lang in ("Gr", "LGr") else "no-form",
                            "-",
                        )
                    )
    return out


def main() -> None:
    # English suffixes (-oid, -ous) do not count as a continuation of L. or Gr.
    suffix = {
        w.strip().lower()
        for h in read_table("heads")
        for w in h[2].split(";")
        if w.strip().startswith("-")
    }
    segs = collections.OrderedDict()
    for i, n, role, t in read_table("segments"):
        segs.setdefault(i, []).append((n, role, hide(t)))
    rows, stat, ids = [], collections.Counter(), collections.defaultdict(set)
    for i, s in segs.items():
        for k, (n, role, lang, mark, t) in enumerate(pick(s, suffix), 1):
            if lang in ("Gr", "LGr") and HOLE in t:
                mark = "partly-missing" if MARKED.search(t) else "missing"
            rows.append((i, n, str(k), role, lang, mark, show(t)))
            stat[lang, mark] += 1
            ids[lang].add(i)
    write_table("langs", rows)
    for lang in ids:
        print(
            f"{lang}: {len(ids[lang])} etymologies ("
            + ", ".join(f"{m} {c}" for (x, m), c in stat.most_common() if x == lang)
            + ")",
            file=sys.stderr,
        )
