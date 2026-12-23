"""Extract headwords and etymologies verbatim from the single-file edition (#29765).

Most of the Greek is missing here, with the text around it. This edition supplies entries that the
split edition does not have, and shows the vowels that were lost there (ms for mūs).

Taken as etymologies are:

- Etym: [...] in a headword paragraph; if the first is a note on spelling or inflection, the next
- Etym: [...] after a sense number
- [...] in a headword paragraph without Etym:, except notes on inflection or usage such as [Obs.]

The closing bracket is often missing (4,849 cases). The end is then guessed from field labels such
as (Bot.) and from the start of the definition. Wrong guesses are not corrected: they appear only in
the column for comparison, and do not affect the entries that are supplied from here.
"""

import bisect
import collections
import re

from webster_1913 import sources
from webster_1913.text import ONLY_NOTE, load_text, paragraphs, pos_of

HEAD = re.compile(r"^(?=.*[A-ZÀ-ÞŒ])[-'A-ZÀ-ÞŒ][-A-ZÀ-ÞŒ0-9 ;'.,]*$")
SENSE = re.compile(r"^(?:\d+\.|\([a-z]\))?\s*Etym:")
NOTE = re.compile(
    r"(imp\. ?&|Compar\.|Written|Formerly written|Accented|Spelt|Sometimes written)(?:\b|(?<=[&.]))",
    re.I,
)


def squash(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def clean_form(s):
    """Remove stress (\" `) and syllable breaks (*) from the headword of a definition line."""
    return re.sub(r'["`*]', "", s).strip()


def split_head(pre, caps):
    """Split the text before Etym: (such as 'Aard"-vark`, n.') into (spelling, part of speech).

    The spelling is checked against the headword in capitals.
    """
    pre = re.sub(r"\[.*?\]", "", pre).strip()
    keys = {squash(c) for c in caps}
    toks = [t.strip() for t in pre.split(",")]
    forms = []
    while toks and squash(clean_form(toks[0])) in keys:
        f = clean_form(toks.pop(0)).rstrip(".")
        forms.append(f[:1].lower() + f[1:])  # Webster capitalizes every headword
    if not forms:
        return "; ".join(c.lower() for c in caps), ""
    return "; ".join(forms), ", ".join(toks).split(";")[0].strip()


def clean_heads(form):
    """Clean up what is left in a spelling: `auto- (`, `replevy (-)`, `{ Alpenhorn; alphorn  }`, `carte. Quarte`."""
    form = re.sub(r"(?<=\w\w)\. (?=[A-Z][a-z])", "; ", form)
    fs = [re.sub(r"\s*\([^()]*\)?\s*$|[{}#]", "", f).strip() for f in form.split(";")]
    return "; ".join(f for f in fs if f)


def find_labels(paras):
    """Collect the field labels: (Bot.) and the like right after a closed etymology."""
    return {
        m.group(1)
        for _, b in paras
        for m in re.finditer(r"Etym: \[[^\[\]]*\]\s*(\([A-Z][^()]*\))", " ".join(b))
    }


# Capitalized words in parentheses that end with a period, as in (Chem. & Astron.), also count as a label
FIELD = re.compile(r"\((?:[A-Z][^\W\d_]*\.?(?:,? & |, | )?)+(?<=\.)\)")


def close(r, labels):
    """Return the etymology at the start of r, which begins with [, and whether the bracket was closed."""
    cut = len(r)
    for m in re.finditer(
        r"\([A-Z][^()]*\)|\([a-z]\) |\[(?:Obs|Written|Antiq|R\.|Archaic|Colloq|Prov)|Defn:", r
    ):
        if m.start() and (
            m.group()[0] != "("
            or m.group() in labels
            or FIELD.fullmatch(m.group())
            or re.match(r"\([a-z]\) ", m.group())
        ):
            cut = m.start()
            break
    d = 0
    for q, c in enumerate(r):
        d += (c == "[") - (c == "]")
        if d == 0:
            # an extra ] further on (a misprint) extends the etymology to it
            while cut > q and (m := re.match(r"[^\[\]]*\]", r[q + 1 : cut])):
                q += m.end()
            return r[1:q].rstrip("]") if "[" not in r[1:q] else r[1:q], True
    m = re.search(r"\]", r[:cut])
    if m and "[" not in r[1 : m.start()]:
        return r[1 : m.start()], True
    return r[1:cut], False


def odd(r, labels):
    """Return the kind of bracket anomaly, or None."""
    if r[:1] != "[":
        return "no opening bracket"
    d = 0
    for q, c in enumerate(r):
        d += (c == "[") - (c == "]")
        if d == 0:
            break
    else:
        return "unclosed"
    rest = re.split(r"Etym:", r[q + 1 :])[0]
    d = 0
    for c in rest:
        d += (c == "[") - (c == "]")
        if d < 0:
            return "extra ]"
    if any(
        m.group() in labels or FIELD.fullmatch(m.group())
        for m in re.finditer(r"\([A-Z][^()]*\)", r[:q])
    ):
        return "field label inside"
    if "Defn:" in r[:q]:
        return "definition inside"
    return None


def trim(s, start, end):
    """Leave the spaces at both ends of s[start:end] out of the span."""
    while start < end and s[start].isspace():
        start += 1
    while start < end and s[end - 1].isspace():
        end -= 1
    return start, end


def etyms(t, nxt, labels):
    """Yield the etymologies of paragraph t as (offset, etymology, anomaly, raw text, spans).

    The spans are the offsets of the etymology in t, and in nxt if it runs on there (or None).
    """
    for m in re.finditer(r"Etym:\s*(?!Etym:)", t):
        r = t[m.end() :]
        more = None
        if r[:1] == "[":
            x, ok = close(r, labels)
            span = trim(t, m.end() + 1, m.end() + 1 + len(x))
            if not ok and len(x) == len(r) - 1:
                n = re.match(r"([^\[\]]*)\]", nxt)
                if n:
                    x += " " + n.group(1)
                    more = trim(nxt, 0, n.end(1))
        else:
            x = re.split(r"\s\([A-Z]|\]|\sEtym:|\sDefn:", r)[0]
            span = trim(t, m.end(), m.end() + len(x))
        raw = r + (" ¶ " + nxt[:400] if nxt else "")
        yield (
            m.start(),
            re.sub(r"\s+", " ", x).strip(),
            odd(r, labels),
            re.sub(r"\s+", " ", raw).strip(),
            (span, more),
        )


# A [...] without Etym: that is a note on inflection or usage, not an etymology
REMARK = re.compile(
    r"\s*(?:$|(?:imp|p|pres|compar|superl?|sing|pl)\b\.?,? ?(?:&|p\.|;|pr|[A-Z]|or )|Compar|Superl|Obs|R\.(?:$| )|(?:Also|Often|More fully|Formerly|Sometimes|"
    r"Written|Accented|Spelt|Pronounced|Usually|Chiefly|Local|Used|Colloq|Archaic|Rare|Slang|Cant|Poetic|Humorous|Trade|In sense)\b|"
    r"(?:Prov\. Eng|Scot|Eng|U\. ?S|Southern U|Dial\. Eng|Australia|A table-mark|Arch)\b\.?(?: ?S\.)?(?:$| ?&| or)|A dialectic word|pret\. |(?:China|Ireland|British|Orkney Islands|Great Britain)$|The pl\. form)",
    re.I,
)


def bare(t, labels):
    """Return the first likely [...] of a headword paragraph without Etym:, like etyms()."""
    i = t.find("[")
    while i >= 0:
        x, ok = close(t[i:], labels)
        if not REMARK.match(x):
            span = trim(t, i + 1, i + 1 + len(x))
            x = re.sub(r"\s+", " ", x).strip()
            return x, odd(t[i:], labels), re.sub(r"\s+", " ", t[i:]), (span, None)
        i = t.find("[", i + 1 + len(x))
    return None


def locate(line, b, offset):
    """Turn an offset in the joined lines b, the first of which is `line`, into (line, column)."""
    for n, s in enumerate(b):
        if offset <= len(s):
            return line + n, offset
        offset -= len(s) + 1
    raise ValueError("offset beyond the paragraph")


def extract(lines):
    """Return [(ID, etymology)] and the IDs at each paragraph {line: [ID]}. Mere notes are included."""
    return scan(lines)[:2]


def scan(lines):
    """Return what extract() does, and the places [(ID, line of the paragraph, start, end)].

    Start and end are (line, column), the end being exclusive. An ID may have several places.
    """
    paras = paragraphs(lines)
    labels = find_labels(paras)
    result, where, places = [], collections.defaultdict(list), []
    count, ids = collections.Counter(), {}
    caps = form = None
    for n, (at, b) in enumerate(paras):
        t = " ".join(b)
        nxt = (
            " ".join(paras[n + 1][1])
            if n + 1 < len(paras) and not HEAD.match(paras[n + 1][1][0])
            else ""
        )
        head = HEAD.match(b[0]) and len(b) > 1 and not HEAD.match(b[1])
        if head:
            caps = [w.strip() for w in b[0].split(";") if w.strip()]
            t = " ".join(b[1:])
            form = clean_heads(split_head(t.split("Etym:")[0], caps)[0])
        found = None  # (spelling, etymology, anomaly, raw text, spans)
        if "Etym:" in t:
            got = [x[1:] for x in etyms(t, nxt, labels) if x[1] or x[2]]
            if head and got:
                found = (form, *next((x for x in got if not NOTE.match(x[0])), got[0]))
            elif (
                not head
                and got
                and form
                and (SENSE.match(t) or re.match(r"^,? ?(?:v|n|a|adv)\. ", t))
            ):
                found = (form, *got[0])
        elif head:
            x = bare(t, labels)
            if x:
                found = (
                    clean_heads(split_head(t.split("[")[0], caps)[0]),
                    x[0],
                    x[1],
                    x[2] + (" ¶ " + nxt if nxt else ""),
                    x[3],
                )
        if not found:
            continue
        f, x, o, raw, (span, more) = found
        # with a bracket anomaly, equal guesses are not merged unless the raw text is equal too
        key = f, raw if o else x
        if key not in ids:
            count[f] += 1
            ids[key] = f"{f}#{count[f]}"
            result.append((ids[key], x or "-"))
        where[at].append(ids[key])
        first = (at + 1, b[1:]) if head else (at, b)
        start, end = (locate(*first, offset) for offset in span)
        if more:
            end = locate(*paras[n + 1], more[1])
        places.append((ids[key], at, start, end))
    return result, where, places


def blocks(lines):
    """Return [(line, headword, [paragraph])]."""
    result = []
    for at, b in paragraphs(lines):
        # the Morse code table (A .-) and index lines with only an initial (M.) are not headwords
        if (
            HEAD.match(b[0])
            and not re.search(r"[-.] *\.|\.-|  ", b[0])
            and not (result and len(b) == 1 and re.fullmatch(r"[A-Z]\.", b[0]))
        ):
            n = 1
            while (
                n < len(b) and HEAD.match(b[n]) and len(b) > n + 1
            ):  # a headword that runs over two lines
                n += 1
            result.append((at, " ".join(b[:n]), [" ".join(b[n:])] if b[n:] else []))
        elif result:
            result[-1][2].append(" ".join(b))
    return result


def load():
    """Return (etymologies [(ID, etymology)], heads [(line, headword, spelling, pos, etymology IDs, definition)]).

    Mere notes are left out of the etymologies, but their IDs remain in the heads.
    """
    lines = load_text(sources.SINGLE)
    etym, where = extract(lines)
    heads = blocks(lines)
    starts = [h[0] for h in heads]
    ids = collections.defaultdict(list)
    for at, es in sorted(where.items()):
        k = bisect.bisect_right(starts, at) - 1
        ids[k] += [e for e in es if e not in ids[k]]
    rows = []
    for k, (at, cap, ps) in enumerate(heads):
        t = ps[0] if ps else ""
        pre = re.split(r"Etym:|\[", t)[0]
        form = split_head(
            re.sub(r"\s\((?![a-z]{1,2}\)).*$", "", pre),
            [w.strip() for w in cap.split(";") if w.strip()],
        )[0]
        d = re.sub(r"\s+", " ", " ¶ ".join(ps[1:]) if len(ps) > 1 else t)[:200]
        rows.append(
            (
                str(at),
                cap,
                clean_heads(form),
                pos_of(t) or "-",
                " | ".join(ids.get(k, [])) or "-",
                d or "-",
            )
        )
    return [r for r in etym if not ONLY_NOTE.fullmatch(r[1])], rows
