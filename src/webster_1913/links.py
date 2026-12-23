"""Look up the headwords that references and compositions point to, and write links.tsv.

If several candidates remain, all are listed; none is picked. Columns:

- segment: number of the segment in segments.tsv
- reference: the words of the source; spelling: the headword looked up
- qualifier: ordinal, part of speech and gloss given in the source, joined by "; "
- candidates: position:pos:etymology-IDs of heads.tsv, joined by " | ". Several etymology IDs of one
  headword are joined by ","

States:

- unique: only one headword has the spelling
- unique-by-pos: decided by the part of speech in the source (See Light, n.)
- unique-by-ordinal: decided by the ordinal in the source (See 3d Mole), counted among the headwords
  of that spelling. Not decided if the result depends on how variants or parts of speech are counted
- unique-by-gloss: only one headword has all the added words (See Truck a wheel) in its definition
  or etymology
- multiple-one-etymology: candidates remain, but only one etymology among them (noun and verb, for
  example)
- multiple: candidates remain, with several etymologies or none
- no-headword: no headword has the spelling (including misprints, and titles of books taken for one)
- no-word: no word is given (See the preceding word.)

Components in other languages (L. aggressus ...; ad + gradi) are ignored and get no row.
"""

import collections
import re
import sys
import unicodedata

from webster_1913.segment import LANGS
from webster_1913.split import extract
from webster_1913.tables import read_table, write_table
from webster_1913.text import hide, show


def norm(s):
    for a, b in ("æ", "ae"), ("œ", "oe"), ("Æ", "ae"), ("Œ", "oe"):
        s = s.replace(a, b)
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"[`'\"*]", "", s).lower().strip(" .,;")


class Headwords:
    """The rows of heads.tsv, looked up by spelling."""

    def __init__(self, rows, text):
        self.rows = rows
        self.text = (
            text  # full text of the entries; those supplied from #29765 have only the definition
        )
        self.index = collections.defaultdict(list)
        for k, h in enumerate(rows):
            for f in dict.fromkeys(norm(w) for w in (h[1] + ";" + h[2]).split(";")):
                if f:
                    self.index[f].append(k)
        self.words = {}

    def entry(self, k):
        """Return the words of an entry as two sets: in its first 400 characters, and in all of it."""
        if k not in self.words:
            t = self.text.get((self.rows[k][0], self.rows[k][2]), self.rows[k][5]).lower()
            self.words[k] = [set(re.findall(r"[a-zæœ]+", x)) for x in (t[:400], t)]
        return self.words[k]


PTOK = re.compile(
    r"v\. ?t|v\. ?i|vb\. ?n|p\. ?pr|p\. ?p|p\. ?a|adv|prep|conj|interj|pron|imp|pl|n|a|v|t|i"
)


def pos_set(p):
    q = [re.sub(r"\W", "", m) for m in PTOK.findall(p)]
    return {"v" + x if x in "ti" else x for x in q} | (
        {"v"} if any(x[0] == "v" and x != "vbn" for x in q) else set()
    )


def pos_match(spec, pos):
    a, b = pos_set(spec), pos_set(pos)
    if a & {"vt", "vi"}:
        return bool(a & b & {"vt", "vi"}) or ("v" in b and not b & {"vt", "vi"})
    return bool(a & b)


STOP = set(
    "a an the of to in on or and for from with by as at is be not no it its one that which who some any into out up".split()
)


def stem(w):
    return re.sub(r"(?:ing|ed|es|s|e)$", "", w) if len(w) > 4 else w


def narrow(heads, ks, spec_pos, gloss, order):
    """Narrow the candidates by the qualifiers. Return (state, candidates)."""
    if len(ks) == 1:
        return "unique", ks
    if order:
        c = {ks[order - 1]} if order <= len(ks) else set()
        own = [
            k for k in ks if ";" not in heads.rows[k][1]
        ]  # if headwords with variants are not counted
        c |= {own[order - 1]} if order <= len(own) else set()
        if spec_pos:
            q = [k for k in ks if pos_match(spec_pos, heads.rows[k][3])]
            c |= {q[order - 1]} if order <= len(q) else set()
        if len(c) == 1:
            return "unique-by-ordinal", list(c)
        if c:
            ks = sorted(c)
    if spec_pos:
        q = [k for k in ks if pos_match(spec_pos, heads.rows[k][3])]
        if len(q) == 1:
            return "unique-by-pos", q
        ks = q or ks
    if gloss:
        g = {stem(w) for w in re.findall(r"[a-zæœ]+", gloss.lower())} - STOP
        if g:
            for n in (1, 0):  # if the whole entry does not decide, compare only its beginning
                q = [k for k in ks if g <= {stem(w) for w in heads.entry(k)[n]}]
                if len(q) == 1:
                    return "unique-by-gloss", q
    if len({heads.rows[k][4] for k in ks} - {"-"}) == 1:
        return "multiple-one-etymology", ks
    return "multiple", ks


ORD = r"(?:(?P<o>\d|l)(?:\s?st|d|nd|rd|th|st)\.? )?"
PS = r"(?:v\. ?[ti]\.(?: ?& ?[ti]\.)?|vb\. ?n\.|p\. ?p\.|p\. ?pr\.|p\. ?a\.|n\.|a\.|v\.|adv\.|prep\.|conj\.|interj\.|pron\.)"
ITEM = re.compile(
    rf"""{ORD}(?P<w>-?[A-ZÆŒ][\w'`-]*|-[a-z][\w-]*)(?P<g>(?:[ ](?!(?:and|or|cf)\b[ .])[^,;.()&A-Z]+)?)(?P<p>(?:,?[ ]?(?:the[ ])?{PS}(?:[ ]?(?:&|and)[ ]?{PS})*)?)"""
)
FIRST = re.compile(r"\b(?:See|see|[Cc][Ff])\b\.?,? ?(?:also |under )?")
SKIP = {
    "I",
    "The",
    "This",
    "In",
    "It",
    "From",
    "Hence",
    "Of",
    "E",
    "Prov",
    "Etym",
    "Written",
    "Also",
    "For",
    "Not",
    "A",
    "Both",
    "These",
    "Probably",
    "Perhaps",
    "So",
}


def expand(heads, w, rest):
    """Prefer the longer headword if there is one of two or three words (Blood money)."""
    ws = re.findall(r"^(?: [\w'-]+){1,2}", rest)
    if ws:
        t = ws[0].split()
        for n in range(len(t), 0, -1):
            f = norm(" ".join([w] + t[:n]))
            if f in heads.index:
                return " ".join([w] + t[:n]), rest[len("".join(" " + x for x in t[:n])) :]
    return w, rest


def refs(heads, t):
    """Return [(source, word, pos, gloss, ordinal)] of a reference segment, ignoring quotes and remarks."""
    out = []
    body = re.sub(r'"[^"]*"', lambda m: " " * len(m.group()), t)
    # Only the sentences with See or cf., without explanations that follow (The hyacinth was fabled ...)
    for sent in re.finditer(
        r"(?:(?<=^)|(?<=[.;,] )|(?<=and )|(?<=\())(?:and |but |also )*(?:See|see|[Cc][Ff])\b\.?,? ?.*?(?=\. (?!(?:See|[Cc]f)\b)[A-Z][a-z]+ [a-z]+ [a-z]|$)",
        body,
    ):
        s = sent.group()
        s0 = FIRST.sub(lambda m: " " * len(m.group()), s)
        found = False
        for m in ITEM.finditer(s0):
            w = m.group("w")
            first = (
                not s0[: m.start()].strip(" .,;()").replace("and", "").replace("but", "").strip()
            )
            if w in SKIP and not first or re.match(LANGS + r" ?[^\W\d_A-Z]", s0[m.start("w") :]):
                continue
            w2, g = expand(heads, w, m.group("g"))
            out.append(
                (
                    s[m.start() : m.end()].strip(" ,;"),
                    w2,
                    m.group("p").strip(" ,").replace("the ", ""),
                    g.strip(),
                    m.group("o"),
                )
            )
            found = True
        if not found:
            m = re.match(r"\s*([a-z][\w'-]+-?)", s0)  # See chemise
            if (
                m
                and norm(m.group(1)) in heads.index
                and m.group(1) not in ("the", "def", "also", "under", "last")
            ):
                out.append((s[m.start(1) : m.end(1)], m.group(1), "", "", None))
                found = True
    return out


TERM = re.compile(
    rf"^(?:(?:[Pp]rob\.|[Pp]erh\.|[Pp]robably|[Pp]erhaps) )?(?:(?:a|the|from|From|fr\.|formed from) )?{ORD}(?P<k>(?:[Pp]ref(?:ix|\.)|[Ss]uff(?:ix|\.)|E\.) ?)?(?:(?P<o2>\d)(?:st|d|nd|rd|th) )?(?P<w>-?[^\W\d_](?:[\w'`]|-(?=\w))*-?)(?P<g>[^,;.(]*)(?P<p>(?:, ?{PS})?)"
)


def parts(heads, t):
    """Return the components of t that look like English words or affixes.

    [(source, word, pos, gloss, ordinal, whether it is called a prefix)]
    """
    out, lang = [], None
    for n, p in enumerate(re.split(r"\s*\+\s*", t)):
        p = p.strip()
        q = re.sub(r"\([^()]*\)?", "", p)
        tags = re.findall(rf"(?<![\w-]){LANGS}", q)
        if not tags and re.match(r"(?:NL|Gr|L|F|AS|OE)\b", q):
            tags = ["?"]
        tags = [x for x in tags if x != "E."]
        m = TERM.match(p)
        if not m:
            continue
        w, eng = m.group("w"), bool(re.match(r"(?:\d\w+ )?(?:E\.)", p))
        if tags:
            lang = tags[-1]
            if not eng:
                continue
        elif n == 0 and not (p[:1].isupper() or p[:1].isdigit() or p[:1] == "-"):
            lang = "?"  # in lowercase: a component in the language of the preceding origin
            continue
        elif lang and not (w[0] == "-" or w[0].isupper() or eng or m.group("k") and p[0].isupper()):
            continue
        w2, g = expand(heads, w, m.group("g"))
        out.append(
            (
                re.split(r"[;:]", p)[0].strip(),
                w2,
                m.group("p").strip(" ,"),
                g.strip(" :;"),
                m.group("o") or m.group("o2"),
                bool(m.group("k") and m.group("k")[0] in "Pp"),
            )
        )
    return out


def find(heads, w, pre=False):
    n = norm(w)
    c = (
        [n + "-", n]
        if pre and n[-1:] != "-"
        else [n, n[:-1]]
        if n[-1:] == "-"
        else [n, n[1:]]
        if n[:1] == "-"
        else [n]
    )
    return next(((f, heads.index[f]) for f in c if f in heads.index), (n, []))


def main(text: dict[tuple[str, str], str] | None = None) -> None:
    """`text` has the full text of the entries by (position, spelling), if not the split edition's."""
    if text is None:
        text = {h[:2]: " ".join(h[2]) for h in extract()[0]}
    heads = Headwords(read_table("heads"), text)
    stat = collections.Counter()
    rows = []
    for i, n, role, t in read_table("segments"):
        if role not in ("reference", "composition"):
            continue
        t = hide(t)
        items = [(*x, False) for x in refs(heads, t)] if role == "reference" else parts(heads, t)
        if not items:
            stat[role, "no-word" if role == "reference" else "(foreign components only)"] += 1
            if role == "reference":
                rows.append((i, n, "1", role, show(t.strip()), "-", "-", "no-word", "-"))
            continue
        for k, (raw, w, pos, gloss, order, pre) in enumerate(items, 1):
            f, ks = find(heads, w, pre)
            ks = [x for x in ks if i not in heads.rows[x][4].split(" | ")] or (
                [] if role == "reference" else ks
            )
            st, ks = (
                narrow(heads, ks, pos, gloss, int(order.replace("l", "1")) if order else 0)
                if ks
                else ("no-headword", [])
            )
            spec = "; ".join(x for x in (order and f"ordinal {order}", pos, gloss) if x)
            stat[role, st] += 1
            rows.append(
                (
                    i,
                    n,
                    str(k),
                    role,
                    show(raw),
                    show(f),
                    show(spec) or "-",
                    st,
                    " | ".join(
                        ":".join(
                            (
                                heads.rows[x][0],
                                heads.rows[x][3],
                                heads.rows[x][4].replace(" | ", ","),
                            )
                        )
                        for x in ks
                    )
                    or "-",
                )
            )
    write_table("links", rows)
    for role in ("reference", "composition"):
        print(
            role + ": " + ", ".join(f"{st} {c}" for (r, st), c in stat.most_common() if r == role),
            file=sys.stderr,
        )
