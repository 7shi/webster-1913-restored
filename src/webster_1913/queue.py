"""List the places that still have to be read, as input for an open model (or the page image).

Writes queue.tsv, one row for each place. Nothing is corrected here. The kinds:

- hole: a word with `&?;` in it, mostly Greek that neither edition has. `&?;` alone is a whole word,
  a run of them has one for each letter, and inside a word (h&?;tu) it is a letter
- scan: the editions differ and neither could be chosen (review.tsv)
- greek: a Greek word that is probably misprinted; it was converted as it is written
- weak: decided by a rule whose results were not all read (vowel-lost-weak and cut-hole), and not
  confirmed by #673 (stripped.tsv)
- vowel: a word right after a language label without any vowel, so that one must have been lost in
  both editions without a mark

Columns:

- item: number of the row within the etymology
- word: the word in the etymology as it stands now, or its result in changes.tsv
- split_text, single_text: what the editions have there, if they differ
- etymology: the whole etymology as it stands now, with the headword in front for the context. For
  the kinds hole and vowel the place is marked with « »
"""

import collections
import re
import sys

from webster_1913 import greek
from webster_1913.segment import LANGS
from webster_1913.stripped import WEAK
from webster_1913.tables import read_table, write_table

# not followed by a period, which would make it an abbreviation
BARE = re.compile(rf"(?:{LANGS}) ([b-df-hj-np-tv-xzþð]{{2,}})(?![\w.'`^&-])")


HOLED = re.compile(r"[^\W\d_]*(?:&\?;[^\W\d_]*)+")


def mark(text: str, start: int, end: int) -> str:
    return f"{text[:start]}«{text[start:end]}»{text[end:]}"


def places(text: str) -> list[tuple[str, int, int]]:
    """Return the holes and the words without a vowel as (kind, start, end)."""
    holes = [("hole", *m.span()) for m in HOLED.finditer(text)]
    # w is a vowel in Welsh (cwm)
    bare = [m for m in BARE.finditer(text) if not (m[0].startswith("W.") and "w" in m[1])]
    return holes + [("vowel", *m.span(1)) for m in bare]


def main() -> None:
    # weak words that #673 has too, or that it completed
    settled = {(r[0], r[3]) for r in read_table("stripped") if r[2] not in ("known", "choice")}
    changes = collections.defaultdict(list)
    for i, _, _, source, rule, split, single, result in read_table("changes"):
        if rule in WEAK and (i, result) in settled:
            continue
        if rule in WEAK or source == "review":
            changes[i].append(("weak" if rule in WEAK else "scan", result, split, single))
    rows = []
    for i, doubtful, text in read_table("repaired"):
        found = [
            (kind, text[a:b], "-", "-", mark(text, a, b))
            for kind, a, b in sorted(places(text), key=lambda p: p[1])
        ]
        if doubtful != "-":
            found += [("greek", greek.convert(w) or w, w, "-", text) for w in doubtful.split(" ")]
        found += [(kind, *rest, text) for kind, *rest in changes[i]]
        rows += [
            (i, str(n), kind, word, split, single, f"{i.rsplit('#', 1)[0]}: {shown}")
            for n, (kind, word, split, single, shown) in enumerate(found, 1)
        ]
    write_table("queue", rows)
    count = collections.Counter(r[2] for r in rows)
    print(f"places: {len(rows)} in {len({r[0] for r in rows})} etymologies", file=sys.stderr)
    for kind, n in count.most_common():
        print(f"  {kind}\t{n} in {len({r[0] for r in rows if r[2] == kind})}", file=sys.stderr)
