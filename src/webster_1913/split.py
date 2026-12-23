"""Extract headwords and etymologies verbatim from the split edition (#660 to #670).

One entry is one paragraph, and the etymology is the [...] after the headword, the pronunciation
and the part of speech:

  Pol"y*graph (?), n. [Gr. &?; writing much; poly`s much, many + &?; to write: ...] 1. An ...

- Characters that were not typed are &?;, which stands for a whole word or for a single letter.
- Greek has its own transliteration (poly`s).
- Vowels with a macron or breve may be missing without a mark (ms for mūs).
- Three volumes are garbled throughout (WRONG).

An etymology is the content of the [...], unchanged except for whitespace. Taken are:

- the first [...] before the definition in a headword paragraph, except notes on inflection or
  usage such as [Obs.]. Less regular notes ([Possess. whose (?); object. Whom (?).]) are passed over
  only if an etymology follows directly in a second [...]
- a [...] after a sense number, with the same exception
"""

import re
import unicodedata

from webster_1913 import sources
from webster_1913.text import ONLY_NOTE, load_text, paragraphs

# A headword, with syllable breaks and stress, followed by (pronunciation) or by a comma and a part of speech
WORD = r"[-'A-ZÀ-ÞŒ&][^\[\]()|{}.;:?!]{0,70}?"
POS = r"(?:n|a|v|adv|prep|conj|interj|pron|imp|obs|p|pl|vb|superl|compar|pret|pres|sing|definite|indef|suffix|prefix)\b"
HEAD = re.compile(
    rf"(?:\|\|\s*)?(?:\{{\s*)?(?:\|\|\s*)?({WORD})\s*(?:\((?P<pr>[^()]*)\)|,\s*(?={POS})|,\s*\}})"
)
NOTPRON = re.compile(
    r"^(?:[A-Z][a-zö]+\.?(?: ?& ?[A-Z][a-zö]+\.?)*|[a-z]|.*\b(?:the|of|which|see|See|or|and)\b .*)$"
)

# Garbled volumes: Windows-1252 bytes were read in this encoding and then saved as UTF-8
WRONG = {"661": "cp852", "663": "mac_roman", "666": "mac_roman"}


def fix(s, vol):
    """Reverse the garbling of a volume."""
    out = []
    for c in s:
        if ord(c) > 127:
            try:
                b = (
                    c.encode(WRONG[vol])
                    if vol in WRONG
                    else bytes([ord(c)])
                    if 0x80 <= ord(c) < 0xA0
                    else None
                )
                c = b.decode("cp1252") if b else c
            except UnicodeError:
                pass
        out.append(c)
    return "".join(out)


# Notes on usage, inflection or spelling. A note with a sign of an etymology in it is not a note
SIGN = re.compile(
    r"\+|\bfr\.|\bfrom\b|\bSee\b|\b[Cc]f\.|\b[Aa]kin\b|\b[Cc]orrupt|\b[Cc]ontr|\b[Pp]rob|\b[Pp]erh|\bp\. ?p\. of\b|\b(?:AS|OE|OF|F|L|LL|NL|Gr|G|D|It|Sp|Pg|Icel|Sw|Dan|Skr|Ar|Heb|Per|Hind|Turk|Russ|Gael|Ir|W)\.(?! ?S\.)"
    # Scot. hommelin. and Prov. E. scare scraggy., but not Scot. & Prov. Eng.
    r"|\bof (?:uncertain|unknown|obscure) origin"
    r"|^(?:Scot|Prov\. E|Prov\. Eng)\.;?,? (?!(?:and|or|also|dial|obs|for|in|usually|often)\b)[a-z]{2}"
)
USAGE = re.compile(
    r"(?:R|Obs\w*|Australia\w*|Arch|Law|Turkey|[\w']+ [Cc]ant|prov|Low|Vulgar|Recent|Modern|Rare|Familiar|Ludicrous|Joc\w*|Hum\w*|Poet\w*|Coll\w*|Archaic|Illiterate|Slang|Cant|Naut|Eng|England|Eng\. Univ|Scot|India|Irish|Ireland|Local|"
    r"Prov\w*|Prev\. Eng|Pov\. Eng|Dial\w*|Old|Western|Southern|Northern|New Eng\w*|Political|Sailors?'?s?'?|Newspaper|Ref\. spelling|Thieves'?|College|Univ\w*|Stock|Theat\w*|"
    r"Webster|1913|Mostly|Chiefly|Usually|Commonly|Disused|Used|Spell\w*|Spelt|Also|Written|Often|Sometimes|Formerly|A Latinism|A Gallicism|An Americanism|U\. ?S|Pl\.|Not |Now |Rarely|Little used|More |In sense)\b.*|"
    r"(?:Canada|Canadian, &.*|Burmah|Scotch|Orkney Islands|A (?:dialectic|child's) word\b.*|A term of opprobrium.*)\.?\Z",
    re.S,
)
FORMS = re.compile(
    r"(?:imp|p|pres|pret|compar|superl?|sing|pl|Compar|Superl|Imp|obs|vb|3d pers)\b\.?(?!.*\bp\. of\b).*",
    re.S,
)

# Notes that is_etym() accepts, because they are longer or contain something like a sign
LOOSE_NOTE = re.compile(
    r"(?:Comp(?:er)?|superl|nom|Sing|[Pp]oss(?:ess)?|inf)\.|Farther \(#\)|Positive wanting|"
    r"The regular comparative|The singular is|It has no variation|Generally used|Accented on|"
    r"Mastives is"
)


def is_etym(x):
    """Tell whether x, the content of a [...], is an etymology and not a note."""
    if not x or FORMS.match(x) and not re.search(r"\bfr\.|\bSee\b|\b(?:AS|OE|L|F)\.", x):
        return False
    if (
        re.match(r"(?:Written|Spell?t|Spelled)\b", x)
        or ONLY_NOTE.fullmatch(x)
        or re.match(r"(?:imp\. ?&|Compar\.|Superl\.)", x)
    ):
        return False
    return not USAGE.match(x) or bool(SIGN.search(x))


def paras():
    """Yield the paragraphs as (volume, line, text), without quotations."""
    for vol in sources.SPLIT:
        lines = [fix(line, vol) for line in load_text(vol)]
        for at, b in paragraphs(["" if line == "||" else line for line in lines]):
            b = [b[0]] + [
                re.sub(r"^\|\|", "", line) for line in b[1:]
            ]  # some volumes have || at the start of wrapped lines too
            t = re.sub(
                r"<!?[^<>]*!?>", " ¦ ", " ".join(b)
            )  # a paragraph may run on across a page mark: <! p. 2 !>
            if t[:1] in " \t" and "¦" not in t:  # a quotation
                continue
            for u in t.split("¦"):
                u = re.sub(r"\s+", " ", u).strip()
                if u:
                    yield vol, at, u


def groups(t):
    """Return the outermost [...] of t as [(start, end, content)]."""
    out, d, a = [], 0, 0
    for i, c in enumerate(t):
        if c == "[":
            if d == 0:
                a = i
            d += 1
        elif c == "]" and d:
            d -= 1
            if d == 0:
                out.append((a, i + 1, t[a + 1 : i].strip()))
    if d:
        out.append((a, len(t), t[a + 1 :].strip()))
    return out


def norm(s):
    """Reduce a spelling to lowercase English letters, for matching."""
    s = (
        re.sub(r"&([a-z]+?)(?:breve|macr|dot|tilde|sl|circ|acute|grave|uml);", r"\1", s)
        .lower()
        .replace("æ", "ae")
        .replace("œ", "oe")
    )
    return re.sub(
        r"[^a-z]",
        "",
        "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)),
    )


def head(t):
    """Return the spelling if paragraph t starts with a headword (variants joined by "; "), else None."""
    if re.match(
        r"-\s*-", t
    ):  # -- Strin"gent*ly, adv. (a derivative that belongs to the previous headword)
        return None
    m = re.match(
        r"\{\s*([^{}\[]{2,120}?)\s*\}\s*(?=[(,\[]|[a-z]{1,5}\.)", t
    )  # { Fi"ber, Fi"bre } (?), n.
    if m:
        f = re.sub(r'["`*|]|\([^()]*\)', "", m.group(1))
        # where the comma is missing (Gil"lie Gil"ly), split at a capitalized word with the same start
        ws = f.split(",") if "," in f else re.split(r" +(?=" + re.escape(f[:2]) + ")", f)
        return "; ".join(w[:1].lower() + w[1:] for w in (w.strip() for w in ws) if w) or None
    m = re.match(
        r"(?:\|\|)?([-'A-Z][-A-Za-zà-ÿæœ\"`*']*)\. (?=\[(?!Obs|R\.|Colloq|Slang|Prov|Written|Local|Scot|Eng))",
        t,
    )  # Un-. [OE. un-, ...]
    if m:
        f = re.sub(r'["`*]', "", m.group(1))
        return f[:1].lower() + f[1:]
    # Affixes: Os"te*o- (?). A combining form ... / -ard, -art. The termination ...
    a = r"(?:[A-Z][\w\"`*'-]*-(?![\w\"])|-[a-z][\w\"`*]*)"
    m = re.match(
        rf"(?:\|\|)?\{{?\s*({a}(?:\s*\([^()]*\))?(?:(?:,| or|,? \()\s*{a}(?:\s*\([^()]*\))?\)?)*)\s*\}}?\s*(?:\([^()]*\))?\.? ?(?=[A-Z\[(]|$)",
        t,
    )
    if m and not re.match(r"-[a-z]+ ", t):
        ws = re.split(
            r",| or |\(", re.sub(r"\s\([^()a-z]*\)|\([^()]*[\"?;][^()]*\)", "", m.group(1))
        )
        ws = [
            w
            for w in (re.sub(r'["`*()]', "", w).strip() for w in ws)
            if w.startswith("-") or w.endswith("-")
        ]
        if ws:
            return "; ".join(w[:1].lower() + w[1:] for w in ws)
    # A headword in lowercase (misprint or foreign word) needs a stress or syllable mark, and a pronunciation and part of speech after it
    m = HEAD.match(t) or HEAD.match(
        t[:3].upper() + t[3:]
        if re.match(r"(?:\|\|)?[a-zà-ÿ]\S*[\"`*]\S*.{0,30}\([^()]*\)(?:,|\. \[)", t)
        else ""
    )
    if not m:
        return None
    pr = m.group("pr")
    w = m.group(1)
    if not re.search(r'["`*]', w) and (
        w.count(" ") > 4
        or pr is None
        and not re.match(POS + r"\s?[.,;&]", t[m.end() :])
        or w.count(" ") > 1
        and re.match(r"(?:The|This|It|In|These|That|There|A|An|Among|As|When|If) ", w)
    ):
        return None  # a sentence (This word, when it signifies ...)
    if pr is not None and NOTPRON.match(pr) and not re.match(r"[ ,;.]*" + POS, t[m.end() :]):
        return None  # a phrase such as Light horse (Mil.), ...
    f = re.sub(r'["`*]', "", m.group(1)).strip(" ,")
    return "; ".join(w[:1].lower() + w[1:] for w in re.split(r", (?=[A-ZÀ-ÞŒ])", f))


def extract(source=None):
    """Return (heads [(position, spelling, [paragraph])], etymologies [(position, order, spelling, etymology)]).

    `source` gives the paragraphs like paras(), for another text typed in the same form.

    A position is the volume (3 digits) followed by the line of the body (5 digits).
    """
    heads, etyms = [], []
    cur = None
    for vol, at, t in source or paras():
        at = f"{vol}{at:05}"
        f = head(t)
        if f:
            cur = f
            gs = groups(t)
            n = 0
            for k, (a, end, x) in enumerate(gs):
                before = re.sub(r"\[[^\[\]]*\]|\([^()]*\)", " ", t[:a])
                # inflected forms (n.; pl. Tumuli (#).) are not a definition
                before = re.sub(
                    r"\b(?:pl|sing|fem|masc|dim|compar|superl|imp|p\. p|pr|vb\. n|Compar|Superl|[LEFG])\.(?:,? (?:L\. |E\. |collectively |or |also |& ?)?[A-Z][^\s.;]*)+\.?",
                    " ",
                    before,
                )
                if (
                    re.search(r"(?:^|\s)\d+\. |[a-z]{2,}\. [A-Z]|(?:\b[a-z]{3,}\b[ ,]+){6}", before)
                    or n
                ):
                    break
                if not is_etym(x):
                    continue
                if LOOSE_NOTE.match(x) and k + 1 < len(gs):
                    start, _, y = gs[k + 1]
                    if not t[end:start].strip() and is_etym(y) and SIGN.search(y):
                        continue
                etyms.append((at, "1", f, x))
                n += 1
            heads.append((at, f, [t]))
        elif heads:
            heads[-1][2].append(t)
        if cur:
            for j, m in enumerate(
                re.finditer(r"(?:(?<=\s)|^)(?:\d+\.|\([a-z]\)) (?:\([A-Z][^()]*\) )?(?=\[)", t), 2
            ):
                g = groups(t[m.end() :])
                if (
                    g
                    and is_etym(g[0][2])
                    and (
                        SIGN.search(g[0][2])
                        or re.match(r"From|Properly|Orig|So |Perh|Prob", g[0][2])
                    )
                ):
                    etyms.append((at, str(j), cur, g[0][2]))
    return heads, etyms
