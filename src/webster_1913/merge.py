"""Combine the editions: the split edition is the base, and #29765 supplies what only it has.

Writes:

- base.tsv: the etymologies, with their counterparts in #29765
- etym.tsv: ID and etymology only, taken from base.tsv
- heads.tsv: all headwords, including those without an etymology. If the senses have their own
  etymologies, the IDs are joined by " | ". The definition is cut at 200 characters, and " ¶ " is a
  paragraph break

A position is the volume (3 digits) and line (5 digits) in the split edition (66635952), or 29765
and the line (6 digits) in the single file. Lines are counted from the START marker, so that they do
not depend on the Gutenberg header: the line after the marker is 1.

An ID is spelling#number. The numbers follow the order of appearance within a spelling, and equal
etymologies of one spelling share an ID. Different numbers do not always mean different etymologies
(noun and verb, for example).

The etymology is verbatim, except that &amacr; and the like become the letter (ā), and the space in
a "+ - oid" broken at a line end is closed.

Etymologies of the same spelling are paired by similarity. Vowels lost in the split edition are not
restored; the etymology of #29765 stands beside them. Values of the comparison:

- same, symbols (only symbols or spaces differ), near, different
- greek: the split edition has a transliteration or &?;
- split-only, single-only: "+spelling" is added if the other edition has the spelling

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import bisect
import collections
import difflib
import html
import re
import sys
import unicodedata

from webster_1913 import single
from webster_1913.split import extract, groups, norm
from webster_1913.tables import write_table
from webster_1913.text import HOLE_MARK, pos_of

COMBINING = {
    "breve": "\u0306",
    "macr": "\u0304",
    "dot": "\u0307",
    "tilde": "\u0303",
    "circ": "\u0302",
    "acute": "\u0301",
    "grave": "\u0300",
    "uml": "\u0308",
}


def tidy(s):
    """Turn &amacr; and the like into letters and tidy the spaces. &?; and unclear entities remain."""
    s = re.sub(r"(?<=\+ )- (?=[a-zæœ])", "-", s)
    s = re.sub(
        rf"&([A-Za-z])({'|'.join(COMBINING)});",
        lambda m: unicodedata.normalize("NFC", m[1] + COMBINING[m[2]]),
        s,
    )
    s = s.replace("&radic;", "√")
    s = re.sub(
        r"&(?:aelig|AElig|oelig|thorn|eth|amp|ccedil|szlig);", lambda m: html.unescape(m[0]), s
    )
    return re.sub(r"\s+", " ", s).strip()


def forms(form):
    return list(dict.fromkeys(norm(w) for w in form.split("; ")))


def words(s):
    return collections.Counter(
        re.findall(
            r"[a-zà-ÿæœ]{2,}", re.sub(r"&\w+;\??|[a-z\"'^`]*[`^][a-z\"'^`]*", " ", s.lower())
        )
    )


def similarity(a, b):
    """Return the share of common words: the mean of the shares in the shorter and in the longer text."""
    if not a and not b:
        return 0.5
    m, x, y = sum((a & b).values()), sum(a.values()), sum(b.values())
    return m / max(1, min(x, y)) * 0.5 + m / max(x, y) * 0.5


def letters(s):
    s = s.lower().replace("&radic;", "root").replace("sq.", "").replace("æ", "ae")
    return re.sub(r"[^a-z0-9+]", "", s)


def status(old, new, sim):
    if old == new:
        return "same"
    a, b = letters(old), letters(new)
    if a == b:
        return "symbols"
    if "Gr" in new and (HOLE_MARK in new or re.search(r"[a-z][`^]", new)) and sim >= 0.4:
        return "greek"
    return "near" if difflib.SequenceMatcher(None, a, b, False).ratio() > 0.9 else "different"


def match(old, new):
    """Pair old [(ID, etymology)] with new [(position, order, spelling, etymology)].

    Return {ID: index in new}, {ID: similarity}, and both sides by spelling.
    """
    olds, news = collections.defaultdict(list), collections.defaultdict(list)
    for i, x in old:
        for f in forms(i.rsplit("#", 1)[0]):
            olds[f].append((i, words(x)))
    for k, (_, _, form, x) in enumerate(new):
        for f in forms(form):
            news[f].append((k, words(x)))
    order = [f"{r[0][:3]}:{int(r[0][3:])}:{r[1]}" for r in new]
    pairs = {(similarity(a, b), i, k) for f in olds for i, a in olds[f] for k, b in news.get(f, ())}
    to, sims, used = {}, {}, set()
    for sim, i, k in sorted(pairs, key=lambda p: (-p[0], p[1], order[p[2]])):
        if i not in to and k not in used:
            to[i], sims[i] = k, sim
            used.add(k)
    return to, sims, olds, news


def merge():
    """Return (rows of base.tsv, rows of heads.tsv)."""
    entries, new = extract()
    old, old_heads = single.load()
    to, sims, olds, news = match(old, new)
    old_text = dict(old)
    back = {k: i for i, k in to.items()}

    rows, ids, count = [], {}, collections.Counter()

    def add(form, x, at, source, state, old_id):
        if (form, x) not in ids:
            count[form] += 1
            ids[form, x] = f"{form}#{count[form]}"
            rows.append((ids[form, x], at, source, state, x, old_id, old_text.get(old_id, "-")))
        return ids[form, x]

    starts = [e[0] for e in entries]
    linked = collections.defaultdict(list)
    for k, (at, _, form, x) in enumerate(new):
        i = back.get(k)
        state = (
            status(old_text[i], x, sims[i])
            if i
            else "split-only" + ("+spelling" if any(f in olds for f in forms(form)) else "")
        )
        e = add(form, tidy(x), at, "split", state, i or "-")
        n = bisect.bisect_right(starts, at) - 1
        while (
            n and starts[n - 1] == starts[n] and entries[n][1] != form
        ):  # two headwords on one line
            n -= 1
        if e not in linked[n]:
            linked[n].append(e)

    heads = []
    for n, (at, form, ps) in enumerate(entries):
        g = groups(ps[0])
        definition = " ¶ ".join([ps[0][g[0][1] if g else 0 :].strip()] + ps[1:])
        pos = pos_of(re.sub(r"^\|\||\{|\}", " ", ps[0]).strip())
        heads.append(
            (
                at,
                form.upper(),
                form,
                pos or "-",
                " | ".join(linked[n]) or "-",
                tidy(definition)[:200] or "-",
            )
        )

    # Etymologies only in #29765, and headwords not recognized in the split edition (such as compounds without a part of speech)
    def supplement(h, e):
        heads.append(("29765" + h[0].zfill(6), h[1], h[2], h[3], e, h[5]))

    head_of = {}
    for h in old_heads:
        for i in h[4].split(" | "):
            head_of.setdefault(i, h)
    for i, x in old:
        if i not in to:
            h, form = head_of[i], i.rsplit("#", 1)[0]
            state = "single-only" + ("+spelling" if any(f in news for f in forms(form)) else "")
            supplement(h, add(form, x, "29765" + h[0].zfill(6), "single", state, i))

    def keys(form):
        return {norm(w) + "-" * w.endswith("-") for w in form.split("; ")}

    have = {k for h in heads for k in keys(h[2])}
    for h in old_heads:
        if h[4] == "-" and not keys(h[2]) & have:
            supplement(h, "-")
    return rows, heads


def main() -> None:
    rows, heads = merge()
    write_table("base", rows)
    write_table("etym", [(r[0], r[4]) for r in rows])
    write_table("heads", heads)
    c = collections.Counter(r[2] for r in rows)
    print(
        f"etymologies: {len(rows)} (split {c['split']}, single {c['single']}); headwords: {len(heads)}",
        file=sys.stderr,
    )
