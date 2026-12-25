"""Compare the tables of the patched text with those of the merged editions, and explain the rest.

    uv run webster-1913 patch
    uv run webster-1913 export
    uv run python tests/compare_patched.py

Each etymology of repaired.tsv is looked up in work/tsv/etymologies.tsv by its spelling and text. Those
that are not found are sorted by the reason; the ones without a reason are printed.
"""

import collections

from webster_1913 import fill
from webster_1913.merge import letters
from webster_1913.patch import SPLIT_ONLY, read_data
from webster_1913.split import norm
from webster_1913.tables import read_table, use
from webster_1913.tsv import OUTPUT


def forms(i: str) -> set[str]:
    return {norm(w) for w in i.rsplit("#", 1)[0].split("; ")}


def main() -> None:
    base = {r[0]: r for r in read_table("base")}
    replaced = {r[2] for r in read_data(SPLIT_ONLY) if r[1] == "paired"}
    verdict = {r[0]: r[1] for r in read_data(SPLIT_ONLY)}
    placed = {r[0]: (r[1].rsplit("#", 1)[0], int(r[2].split(":")[0])) for r in read_table("ranges")}
    repaired = fill.correct(fill.apply({r[0]: r[2] for r in read_table("repaired")}))
    with use(OUTPUT):
        new = read_table("etymologies")
    index = collections.defaultdict(list)
    for n, r in enumerate(new):
        for f in forms(r[0]):
            index[f].append(n)
    texts = collections.defaultdict(list)
    for n, r in enumerate(new):
        texts[r[3]].append(n)
    used, count, unexplained = set(), collections.Counter(), []
    for i, text in repaired.items():
        names = forms(i) | (forms(placed[i][0]) if i in placed else set())
        same = [n for f in names for n in index[f] if new[n][3] == text]
        if same:
            used.update(same)
            count["found: the same text as " + new[same[0]][2]] += 1
        elif verdict.get(i) in ("absent", "note", "paired"):
            count[f"not found: {verdict[i]} in split-only.tsv"] += 1
        elif base[i][5] in replaced:
            count["not found: replaced by the etymology paired in split-only.tsv"] += 1
        elif verdict.get(i) in ("present", "placed") and texts[text]:
            used.update(texts[text])
            count["found: the same text at another headword"] += 1
        elif near := [n for f in names for n in index[f] if letters(new[n][3]) == letters(text)]:
            used.update(near)
            count["found: only spaces or signs differ"] += 1
        else:
            unexplained.append((i, base[i][2], verdict.get(i, "-"), text))
    for name, n in count.most_common():
        print(f"{n}\t{name}")
    print(f"{len(unexplained)}\t without an explanation")
    for r in unexplained:
        print("  ", *r, sep=" | ")
    rest = [r for n, r in enumerate(new) if n not in used]
    print("only in the patched text:", dict(collections.Counter(r[2] for r in rest)))
    for r in rest:
        if r[2] == "entry":
            print("  ", *r, sep=" | ")


if __name__ == "__main__":
    main()
