"""Cut the etymologies of etym.tsv into segments by role, and write segments.tsv.

The text is not changed: the segments of an etymology, joined in order, give it back exactly
(trailing spaces are kept). Roles:

- origin: whatever is none of the following
- composition: a clause with + (con- + temnere to slight)
- cognate: after akin to, allied to, and the like
- comparison: cf. followed by a word of another language
- reference: after See, and cf. followed by an English headword
- note: So called ..., Named after ..., and the number of a root (√84.)

Nothing is cut inside parentheses or quotes. Agreed rules:

- An etymology that begins with Cf. is a comparison even if an origin is mentioned inside it,
  because Webster does not assert that origin.
- If the origin and the + are in one clause, the whole clause is composition
  (OE. tadde toad + poll;).
- Remarks in the middle of cognates and comparisons are not split off
  (and prob. of Scand. origin).
"""

import collections
import re
import sys

from webster_1913.tables import read_table, write_table
from webster_1913.text import hide, show

QUAL = r"(?:(?:and|but|also|both|probably|prob\.|perhaps|perh\.|possibly|orig\.|originally|further|ultimately|properly|itself|all|or|is|are|word is|the word is),? ){0,4}"
LANGS = r"(?:(?:AS|OE|ME|O?F|NF|G|D|OD|O?HG|MHG|OHG|LG|OLG|Icel|O?Sw|O?Dan|Norw|Goth|OS|OFries|Fries|Fris|It|O?Sp|O?Pg|Pr|Skr|Per|Pers|Ar|Heb|Hind|Turk|Russ|O?Ir|Gael|W|Corn|Armor|Arm|Celt|Scand|Chin|Jap|Malay|L|LL|NL|ML|OL|Gr|NGr|LGr|OSlav|Lith|Pol|E|Prov|Scot|CF|Zend|Hung|Bohem|Syr|Amer)\.|Scot\b)"
# See and cf. as they are misprinted (Srr Fair, Sf. Stake). The text is not corrected
SEE_TYPO = r"(?:Srr|SEe|Seee|Sae|Dee)"
CF_TYPO = r"(?:[SG]f|Cg)\."
ORDINAL = r"(?:\d|l)(?:\s?st|d|nd|rd|th)\.?"
MARK = re.compile(
    rf"""(?P<k>{QUAL}(?:[Aa]kin|[Aa]llied|[Rr]elated|[Cc]ognate)\b(?=[ ,.])|{QUAL}[Tt]he same word as)
  |(?P<s>(?:and )?\bSee\b\.?|\b{SEE_TYPO}(?= [A-Z])|(?:and )?\bsee\b(?= (?:also |under |the |\d+(?:st|d|nd|rd|th) )?[-A-ZÆŒ]))
  |(?P<c>{QUAL}\b(?:[Cc][Ff]\.,?|[Cc]f\b,?)|\b{CF_TYPO}(?=\ [A-Z]))
  |(?P<o>(?<=; )(?:all|both|the whole) (?:(?:prob\.|perh\.|probably|perhaps) )?(?:fr\.|from|of)(?= ))
  |(?P<n>(?:-- )?(?:so|So) (?:called|named)\b|(?:(?<=^)|(?<=[;:.,] ))(?:[Nn]amed|[Cc]alled) (?:after|from|for|in)\b|\bin allusion\b|\*\d+|√ ?\d|\bsq\. ?root)""".replace(
        "\n  |", "|"
    )
)

NODOT = r"(?:AS|OE|OF|OD|OHG|MHG|LL|NL|Icel|It|Sp|Sw|Dan|D|F|G|Gr|Skr|W|O\. Frisian|Walloon|Lowland Scotch) [a-zà-ÿ]"


def depth(x):
    """Tell for each character whether it is inside parentheses or quotes."""
    d, q, out = 0, False, []
    for c in x:
        if c == '"':
            q = not q
        d += c == "("
        out.append(d > 0 or q)
        d = max(0, d - (c == ")"))
    if q or d:  # unclosed parentheses or quotes do not prevent cutting
        return [False] * len(x)
    return out


def segment(x):
    """Cut an etymology into [(role, text)]. Joined together, the texts are x."""
    inside = depth(x)
    cuts = [(0, None)]
    for m in MARK.finditer(x):
        if inside[m.start()]:
            continue
        if m.group("c"):
            rest = re.sub(r"^ ?(?:also |the |with )*", "", x[m.end() :])
            # Irregular abbreviations: with lowercase after the period (As. camel) it is taken as a language. Without a period, only those in NODOT
            lang = (
                re.match(LANGS, rest)
                or re.match(r"[A-Z][A-Za-z]{0,6}\. ?[a-zà-ÿ]", rest)
                or re.match(NODOT, rest)
            )
            # also with an ordinal: cf. 3d Bend
            ref = re.match(rf"(?:{ORDINAL} (?:& {ORDINAL} )?)?[-A-ZÆŒ]", rest) and not lang
            r = "reference" if ref else "comparison"
        else:
            r = (
                "origin"
                if m.group("o")
                else "cognate"
                if m.group("k")
                else "reference"
                if m.group("s")
                else "note"
            )
        cuts.append((m.start(), r))
    segs = []
    for n, (a, r) in enumerate(cuts):
        b = cuts[n + 1][0] if n + 1 < len(cuts) else len(x)
        t = x[a:b]
        if r in (
            None,
            "origin",
        ):  # origin: split into clauses at ;, and a clause with + is composition
            ends = [m.end() for m in re.finditer(r";\s*", t) if not inside[a + m.start()]] + [
                len(t)
            ]
            for p in (t[u:v] for u, v in zip([0] + ends, ends)):
                if p:
                    segs.append(("composition" if "+" in p else "origin", p))
        elif t:
            segs.append((r, t))
    out = []
    for r, t in segs:
        if out and out[-1][0] == r:
            out[-1] = (r, out[-1][1] + t)
        else:
            out.append((r, t))
    assert "".join(t for _, t in out) == x
    return out


def main(texts: list[tuple[str, str]] | None = None) -> None:
    """Cut the given etymologies [(ID, etymology)], or those of etym.tsv."""
    count = collections.Counter()
    rows = []
    for eid, x in texts or read_table("etym"):
        for n, (r, t) in enumerate(segment(hide(x)), 1):
            count[r] += 1
            rows.append((eid, str(n), r, show(t)))
    write_table("segments", rows)
    print(
        f"segments: {len(rows)}: " + ", ".join(f"{r} {c}" for r, c in count.most_common()),
        file=sys.stderr,
    )
