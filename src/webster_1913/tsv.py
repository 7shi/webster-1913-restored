"""Extract the tables from the patched #29765, and from nothing else.

The patch is applied in memory, and the tables are written to work/tsv/: heads, etymologies, segments,
links and langs. The last three have the same columns as those of the steps with these names.

- A line is a line of the patched body, counted from the line after the START marker. In heads.tsv
  the position is this number with six digits
- An ID is spelling#number, numbered in the order of appearance. Equal etymologies of one spelling
  share an ID. The IDs are not those of work/tables/

The kinds of etymologies.tsv:

- entry: the etymology of an entry
- sense: it stands after a sense number, and may be true of that sense only
- phrase: it belongs to a phrase within the entry (Etym: [It., bass continued.] after Basso
  continuo), not to the headword
- note: not an etymology, but a note on usage, spelling or inflection. Notes have no segments, and
  heads.tsv does not name them

heads.tsv names the IDs of the kinds entry and sense.
"""

import bisect
import collections
import difflib
import re
import sys

from webster_1913 import langs, links, patch, segment, single, sources, split
from webster_1913.sources import ROOT
from webster_1913.tables import use, write_table
from webster_1913.text import ONLY_NOTE, paragraphs, pos_of

OUTPUT = ROOT / "work" / "tsv"
# What stands before the etymology of a sense: 3. pl. / (e) / 2. (Mus.)
SENSE = re.compile(r"(?:^|\s)(?:\d+\.|\([a-z]\))(?:\s*(?:[a-z]{1,4}\.|\([A-Z][^()]*\)|&))*\s*$")
Place = tuple[tuple[int, int], str, str, str]  # (line, column), spelling, kind, etymology


# A note on spelling or inflection may go on to the etymology: Written also dare, dart, fr. F. dard
ORIGIN = re.compile(
    r"\b(?:E|Scot)\. [a-z]|\bnamed after\b|\borigin\b|\bform of\b|^Compar\. of\b|^Old "
)


def is_note(text: str) -> bool:
    if ONLY_NOTE.fullmatch(text) or split.LOOSE_NOTE.match(text):
        return not (split.SIGN.search(text) or ORIGIN.search(text))
    return not (split.is_etym(text) or split.SIGN.search(text) or ORIGIN.search(text))


def inner(lines: list[str], known: set[tuple[int, int]]) -> list[tuple[tuple[int, int], str, str]]:
    """Return the Etym: [...] that single.scan() passes over, as (place, kind, etymology)."""
    out = []
    paras = paragraphs(lines)
    for n, (at, b) in enumerate(paras):
        t = " ".join(b)
        for m in re.finditer(r"Etym:\s*\[", t):
            start = single.locate(at, b, single.trim(t, m.end(), len(t))[0])
            text = split.groups(t[m.end() - 1 :])[0][2]
            parts = not text
            if parts:  # numbered parts in paragraphs of their own (dumpy)
                rest = " ".join(" ".join(x[1]) for x in paras[n + 1 : n + 4])
                text = (
                    rest.split("]")[0].strip()
                    if "]" in rest and "[" not in rest.split("]")[0]
                    else ""
                )
            if start in known or not text:
                continue
            before = t[: m.start()]
            if parts:
                kind = "entry"
            elif SENSE.search(before) or not before:
                kind = "sense"
            elif before.rstrip().endswith("]") or before.strip() == "Defn:":
                kind = "entry"  # a second bracket after a note
            else:
                kind = "phrase"
            out.append((start, kind, text))
    return out


def unlabelled(
    lines: list[str], blocks, known: set[tuple[int, int]], present: set[tuple[str, str]]
):
    """Return the [...] without Etym: that are known to be etymologies, as (place, kind, etymology)."""
    wanted = collections.defaultdict(list)
    for form, text in present:
        for f in split.norm(form), *(split.norm(w) for w in re.split(r"; | or |  ", form)):
            wanted[f].append(text)
    starts = [b[0] for b in blocks]
    out = []
    for at, b in paragraphs(lines):
        t = " ".join(b)
        k = bisect.bisect_right(starts, at) - 1
        texts = [x for w in blocks[k][1].split(";") for x in wanted.get(split.norm(w), ())]
        for m in re.finditer(r"(?<!Etym: )\[([^\[\]]+)\]", t) if texts else ():
            start = single.locate(at, b, m.start(1))
            if start not in known and any(
                difflib.SequenceMatcher(None, m[1], x, False).ratio() > 0.9 for x in texts
            ):
                kind = "sense" if re.match(r"\s*(?:\d+\.|\([a-z]\)) ", t) else "entry"
                out.append((start, kind, m[1].strip()))
    return out


def collect(
    lines: list[str], notes: set[tuple[str, str]], present: set[tuple[str, str]]
) -> list[Place]:
    """Return all etymologies in the order of the text.

    `notes` and `present` are (spelling, text): what is not an etymology in spite of its place, and
    what is one without the label.
    """
    result, _, places = single.scan(lines)
    texts = dict(result)
    blocks = single.blocks(lines)
    starts = [b[0] for b in blocks]
    found: list[Place] = []
    for i, _, start, _ in places:
        if texts[i] == "-":
            continue
        before = lines[start[0] - 1][: start[1]].removesuffix("Etym: [").removesuffix("[")
        kind = "sense" if re.fullmatch(r"\s*(?:\d+\.|\([a-z]\))\s*", before) else "entry"
        found.append((start, i.rsplit("#", 1)[0], kind, texts[i]))
    spelling = {}
    for start, form, _, _ in found:
        spelling.setdefault(bisect.bisect_right(starts, start[0]) - 1, form)
    known = {f[0] for f in found}
    for start, kind, text in inner(lines, known) + unlabelled(lines, blocks, known, present):
        k = bisect.bisect_right(starts, start[0]) - 1
        form = spelling.get(k) or single.clean_heads(blocks[k][1].lower())
        found.append((start, form, kind, text))
    return [
        (start, form, "note" if is_note(text) or (form, text) in notes else kind, text)
        for start, form, kind, text in sorted(found)
    ]


def tables(lines: list[str], places: list[Place]):
    """Return (rows of heads.tsv, rows of etymologies.tsv, {(position, spelling): full text})."""
    blocks = single.blocks(lines)
    starts = [b[0] for b in blocks]
    count, ids = collections.Counter(), {}
    rows, linked = [], collections.defaultdict(list)
    for start, form, kind, text in places:
        # the same words may be a note at one place and an etymology at another
        key = form, text, kind
        if key not in ids:
            count[form] += 1
            ids[key] = f"{form}#{count[form]}"
            rows.append((ids[key], str(start[0]), kind, text))
        k = bisect.bisect_right(starts, start[0]) - 1
        if kind in ("entry", "sense") and ids[key] not in linked[k]:
            linked[k].append(ids[key])
    heads, full = [], {}
    for k, (at, cap, ps) in enumerate(blocks):
        t = ps[0] if ps else ""
        pre = re.sub(r"\s\((?![a-z]{1,2}\)).*$", "", re.split(r"Etym:|\[", t)[0])
        caps = [w.strip() for w in cap.split(";") if w.strip()]
        form = single.clean_heads(single.split_head(pre, caps)[0])
        definition = re.sub(r"\s+", " ", " ¶ ".join(ps[1:]) if len(ps) > 1 else t)[:200]
        row = f"{at:06}", cap, form, pos_of(t) or "-", " | ".join(linked[k]) or "-"
        heads.append((*row, definition or "-"))
        full[row[0], form] = " ".join(ps)
    return heads, rows, full


def main() -> None:
    try:
        data = patch.patched(
            sources.path(sources.SINGLE).read_bytes(), patch.PATCH.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as e:
        sys.exit(f"#29765: {e}")
    lines = sources.body(data)
    heads, rows, full = tables(
        lines, collect(lines, patch.read_verdict("note"), patch.read_verdict("present"))
    )
    with use(OUTPUT):
        write_table("heads", heads)
        write_table("etymologies", rows)
        segment.main([(r[0], r[3]) for r in rows if r[2] != "note"])
        links.main(full)
        langs.main()
    kinds = collections.Counter(r[2] for r in rows)
    print(
        f"headwords: {len(heads)}; " + ", ".join(f"{kind}: {n}" for kind, n in kinds.most_common()),
        file=sys.stderr,
    )
