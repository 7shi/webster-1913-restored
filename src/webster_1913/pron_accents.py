"""Measure the accents of the pronunciations in the pictures, to tell the heavy ones from the light.

In the runs 01 to 08 the weights are those of the headword in #673 (see pron_check.py), which are sometimes wrong. In print
the two accents differ in thickness: a line of a light one has the ink of about 2.5 black pixels, of a heavy one 4.

`pron-accents` measures those of all headwords that a first reader read and whose place is known, and writes
work/tables/pron-accents.tsv:

- line, head, image, boxes: as in pron-places.tsv
- pron: the pronunciation as it is in the table
- measured: the accents in their order, `"` heavy, ` light, `?` between the two; empty if not as many were
  found as the pronunciation has
- ink: the measures, separated by spaces

No pronunciation is changed by this: of the accents that differ, many are errors of the measurement (a faded accent, one that
touches a letter). They have to be compared with the picture. No model is used.
"""

import collections
import os
import re
import statistics
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from typing import NamedTuple

from webster_1913 import pron_rest, pron_table
from webster_1913.tables import read_table, write_table

TABLES = "pron-places", "pron-rest", "pron-more"
ACCENT = re.compile(r'["`]')
LIGHT, HEAVY = 3.0, 3.3  # below this it is light, above that heavy
# parts of the way from the darkest to the background that count as ink, until the number is right
LEVELS = (0.5, 0.4, 0.6, 0.3, 0.7, 0.22)
TOP, BOTTOM = (6, 13), (19, 27)  # lines of the picture where an accent begins and ends
WIDTH, SIZE = (3, 11), 80  # of an accent in pixels
SLANT = 2.0  # the top is so far to the right of the bottom
ABOVE, BELOW = 7, 6  # lines of the picture outside the box
LETTER = 18.0  # width of a letter
AWAY = 10, 0.04  # an accent is at most so far from where it is expected, and this part of the way
NARROW, BROAD = "iltfj'(),;:- .r", "mw"
Pixels = list[tuple[int, int]]


class Mark(NamedTuple):
    left: int
    ink: float


def expected(pron: str) -> list[float]:
    """Return about where the accents of a pronunciation begin in its picture."""
    text = "".join(c for c in unicodedata.normalize("NFD", pron) if not unicodedata.combining(c))
    out, x = [], 0.0
    for c in re.sub(r"[+_]", "", text):
        if ACCENT.match(c):
            out.append(x)
        x += LETTER * (1.5 if c in BROAD else 0.55 if c in NARROW or ACCENT.match(c) else 1)
    return out


def spots(image, level: float) -> list[Pixels]:
    """Return the dark spots that hang together."""
    width = image.width
    data = image.tobytes()
    dark = {(k % width, k // width) for k, v in enumerate(data) if v < level}
    out = []
    while dark:
        todo = [dark.pop()]
        spot = []
        while todo:
            x, y = todo.pop()
            spot.append((x, y))
            for near in (
                (x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if (x + i, y + j) in dark
            ):
                dark.discard(near)
                todo.append(near)
        out.append(spot)
    return out


def ink_of(image, spot: Pixels, paper: int, black: int) -> float | None:
    """Return the ink of an accent for each line of its height, or None if the spot is no accent."""
    rows = collections.defaultdict(list)
    for x, y in spot:
        rows[y].append(x)
    left, right = min(x for x, _ in spot), max(x for x, _ in spot)
    if not (
        TOP[0] <= min(rows) <= TOP[1]
        and BOTTOM[0] <= max(rows) <= BOTTOM[1]
        and WIDTH[0] <= right - left + 1 <= WIDTH[1]
        and len(spot) <= SIZE
    ):
        return None
    ys = sorted(rows)
    top = statistics.mean(rows[ys[0]] + rows[ys[1]])
    if top - statistics.mean(rows[ys[-1]] + rows[ys[-2]]) < SLANT:
        return None
    pixels = image.load()
    ink = [
        sum(
            max(0, paper - pixels[x, y])
            for x in range(max(0, min(rows[y]) - 1), min(image.width, max(rows[y]) + 2))
        )
        for y in ys
    ]
    return round(statistics.median(ink) / (paper - black), 2)


def marks(image, places: list[float], exact: bool = True) -> list[Mark]:
    """Return the accents of the picture of a bracket, or [] if not all are found where they are expected.

    Without `exact` only their number has to be right.
    """
    values = sorted(image.tobytes())
    paper, black = values[len(values) * 3 // 4], values[len(values) // 50]
    if paper - black < 30:
        return []
    found: list[Mark | None] = [None] * len(places)
    for part in LEVELS:  # an accent may only come apart from its letter at another level
        here = [
            Mark(min(x for x, _ in spot), ink)
            for spot in spots(image, black + (paper - black) * part)
            if (ink := ink_of(image, spot, paper, black)) is not None
        ]
        if not exact:
            if len(here) == len(places):
                return sorted(here)
            continue
        for k, place in enumerate(places):
            near = min(here, key=lambda m: abs(m.left - place), default=None)
            if (
                not found[k]
                and near
                and abs(near.left - place) <= AWAY[0] + AWAY[1] * place
                and all(not f or abs(f.left - near.left) > 6 for f in found)
            ):
                found[k] = near
        if all(found):
            return [m for m in found if m]
    return []


def weight(ink: float) -> str:
    return "`" if ink < LIGHT else '"' if ink > HEAVY else "?"


def measure(rows: list[tuple[str, ...]]) -> list[tuple[str, ...]]:
    """Fill in the last two columns for the rows of one page."""
    from PIL import Image

    page = pron_rest.picture(int(rows[0][2]))
    out = []
    for r in rows:
        boxes = pron_rest.boxes_of(r[3])
        parts = [page.crop((x0, y0 - ABOVE, x1, y1 + BELOW)) for x0, y0, x1, y1 in boxes]
        whole = Image.new("L", (sum(p.width for p in parts), max(p.height for p in parts)), 255)
        x = 0
        for p in parts:
            whole.paste(p, (x, 0))
            x += p.width
        inks = [m.ink for m in marks(whole, expected(r[4]), len(boxes) == 1)]
        out.append((*r[:5], "".join(map(weight, inks)), " ".join(map(str, inks))))
    return out


def rows() -> list[tuple[str, ...]]:
    """Return the headwords to measure, without the last two columns."""
    read = pron_table.readings()
    places = {r[0]: r for t in TABLES for r in read_table(t) if r[3]}
    out = []
    for name, (found, image, reader) in read.items():
        r = places.get(name)
        if r and reader == pron_table.SONNET and image == r[3] and ACCENT.search(found):
            out.append((name, r[1], image, r[4], found))
    return out


def table() -> None:
    """Write work/tables/pron-accents.tsv."""
    pages = collections.defaultdict(list)
    for r in rows():
        pages[r[2]].append(r)
    out = []
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for n, part in enumerate(pool.map(measure, pages.values(), chunksize=4), 1):
            out += part
            if n % 100 == 0:
                print(f"{n}/{len(pages)} pages", file=sys.stderr)
    write_table("pron-accents", sorted(out, key=lambda r: [int(n) for n in r[0].split(".")]))
    count = collections.Counter()
    for r in out:
        own = "".join(ACCENT.findall(r[4]))
        differs = any(a not in ("?", b) for a, b in zip(r[5], own, strict=False))
        count[
            "not measured"
            if not r[5]
            else "differ"
            if differs
            else "between"
            if "?" in r[5]
            else "same"
        ] += 1
    print(f"{len(out)} headwords", *(f"{k}: {n}" for k, n in count.items()), sep="; ")
