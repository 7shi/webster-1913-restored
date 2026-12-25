"""Extract the etymologies from the repaired text of #29765 (see repair.py), and analyse them.

The tables are written to work/tsv/: heads, etymologies, segments, links and langs. The last three have the same
columns as those of the steps with these names. jsonl.py makes the JSONL from them.

- A line is a line of the repaired body, counted from the line after the START marker. In heads.tsv
  the position is this number with six digits
- An ID is spelling#number, numbered in the order of appearance. Equal etymologies of one spelling
  share an ID. The IDs are not those of work/tables/, and stay in work/

data/unlabelled.tsv has what the rules do not see, by entry: etymologies without a label, and one note that looks
like an etymology.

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
from collections.abc import Iterable, Iterator

from webster_1913 import langs, links, segment, single, split
from webster_1913.sources import ROOT
from webster_1913.tables import read_data, use, write_table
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


Name = tuple[str, int]


def numbered(heads: Iterable[str]) -> Iterator[Name]:
    """Return the headwords with their numbers, 1 for the first entry with this headword. They name the entries."""
    count: collections.Counter[str] = collections.Counter()
    for head in heads:
        count[head] += 1
        yield head, count[head]


def unlabelled(
    lines: list[str], blocks, known: set[tuple[int, int]], wanted: dict[Name, list[str]]
):
    """Return the [...] without Etym: that are known to be etymologies, as (place, kind, etymology)."""
    names = list(numbered(b[1] for b in blocks))
    starts = [b[0] for b in blocks]
    out = []
    for at, b in paragraphs(lines):
        texts = wanted.get(names[bisect.bisect_right(starts, at) - 1], ())
        t = " ".join(b) if texts else ""
        for m in re.finditer(r"(?<!Etym: )\[([^\[\]]+)\]", t):
            start = single.locate(at, b, m.start(1))
            # a word may still be open here, or wrong
            if start not in known and any(
                difflib.SequenceMatcher(None, m[1], x, False).ratio() > 0.9 for x in texts
            ):
                kind = "sense" if re.match(r"\s*(?:\d+\.|\([a-z]\)) ", t) else "entry"
                out.append((start, kind, m[1].strip()))
    return out


def collect(lines: list[str]) -> list[Place]:
    """Return all etymologies in the order of the text."""
    result, _, places = single.scan(lines)
    texts = dict(result)
    blocks = single.blocks(lines)
    starts = [b[0] for b in blocks]
    names = list(numbered(b[1] for b in blocks))
    wanted, notes = collections.defaultdict(list), set()
    for head, n, kind, text in read_data("unlabelled"):
        if kind == "note":
            notes.add(((head, int(n)), text))
        else:
            wanted[head, int(n)].append(text)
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
    for start, kind, text in inner(lines, known) + unlabelled(lines, blocks, known, wanted):
        k = bisect.bisect_right(starts, start[0]) - 1
        form = spelling.get(k) or single.clean_heads(blocks[k][1].lower())
        found.append((start, form, kind, text))
    out = []
    for start, form, kind, text in sorted(found):
        name = names[bisect.bisect_right(starts, start[0]) - 1]
        note = is_note(text) or (name, text) in notes
        out.append((start, form, "note" if note else kind, text))
    return out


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


def write(lines: list[str], places: list[Place]) -> None:
    """Write the tables of the repaired body, with its etymologies as collect() returns them."""
    heads, rows, full = tables(lines, places)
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
