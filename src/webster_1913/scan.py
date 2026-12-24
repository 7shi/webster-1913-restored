"""Find etymologies on the pages of the scan, and cut them out of the images.

The scan is `webstersinternat00port` of the Internet Archive: Webster's International Dictionary, printed
in 1898. It has the same main part as the edition of 1913, but not its supplement. Its PDF and its OCR
text with the position of each word (djvu.xml) are expected in sources/scan/.

`scan` looks for the etymologies of queue.tsv, and for some that are intact, as a test for the readers:

1. The page: the one that shares the rarest words with the headword, the etymology and the definition.
   The entries are in order, so a doubtful page has to lie between those of the clear ones.
2. The place on the page: a bracket, or the headword, after which the words of the etymology follow

It writes regions.tsv: image is the number of the page image, counted from 0 as in page/nNNN.jpg, score
is a measure of certainty (below 0.9 it is often another entry), and parts are the rectangles left:top:right:bottom,
with the image in front if they go on to the next page. `cut` makes the pictures in work/scan/crops/.

The OCR is used only to find the place. Its letters are not taken over.
"""

import bisect
import gc
import collections
import difflib
import functools
import math
import multiprocessing
import os
import pickle
import random
import re
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from webster_1913.sources import ROOT
from webster_1913.stripped import supplement
from webster_1913.tables import read_table, write_table
from webster_1913.text import HOLE_MARK

SCAN = "webstersinternat00port"
FOLDER = ROOT / "sources" / "scan"
WORDS = ROOT / "work" / "scan" / "words.pkl"
CROPS = ROOT / "work" / "scan" / "crops"
TRIAL = ROOT / "work" / "scan" / "trial"  # copies of the pictures for a trial
PITCH = 830  # from one column to the next
COLUMN = 700, 880  # width of a full line
WORKERS = min(8, (os.cpu_count() or 2) // 2)  # pages at the same time
DPI = 350  # of the images, and of the positions in the OCR text
FIRST, LAST = 118, 1799  # images with the main part of the dictionary; the appendices follow
KNOWN = 200  # intact etymologies to look for
BESIDE = 400  # words of the next page to look at


class Word(NamedTuple):
    text: str
    left: int
    top: int
    right: int
    bottom: int
    line: int


def load_words() -> list[list[Word]]:
    """Return the words of each page. The file is large, so that they are kept in work/."""
    if WORDS.exists():
        gc.disable()  # else it looks through the millions of new objects again and again
        try:
            return pickle.loads(WORDS.read_bytes())
        finally:
            gc.enable()
    pages = []
    for _, page in ET.iterparse(FOLDER / f"{SCAN}_djvu.xml"):
        if page.tag != "OBJECT":
            continue
        words = []
        for n, line in enumerate(page.iter("LINE")):
            for w in line.iter("WORD"):
                a, b, c, d = map(int, w.attrib["coords"].split(",")[:4])
                words.append(Word((w.text or "").strip(), a, min(b, d), c, max(b, d), n))
        pages.append(words)
        page.clear()
    WORDS.parent.mkdir(parents=True, exist_ok=True)
    WORDS.write_bytes(pickle.dumps(pages))
    return pages


def norm(s: str) -> str:
    return re.sub("[^a-z]", "", s.lower())


def tokens(s: str, shortest: int = 3) -> list[str]:
    s = s.replace(HOLE_MARK, " ")
    return [x for x in map(norm, re.split(r"[\s-]+", s)) if len(x) >= shortest]


def rising(places: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Return the longest part of [(number, page)] in which the pages do not go back."""
    ends, last, before = [], [], {}
    for k, (_, page) in enumerate(places):
        j = bisect.bisect_right(ends, page)
        ends[j : j + 1], last[j : j + 1] = [page], [k]
        before[k] = last[j - 1] if j else None
    out, k = [], last[-1] if last else None
    while k is not None:
        out.append(places[k])
        k = before[k]
    return out[::-1]


class Finder:
    def __init__(self, pages: list[list[Word]], texts, definitions):
        self.pages, self.texts, self.definitions = pages, texts, definitions
        self.index = collections.defaultdict(set)
        self.known_rarity: dict[str, float] = {}
        for n in range(FIRST, LAST):
            for w in pages[n]:
                for x in tokens(w.text):
                    self.index[x].add(n)

    def rarity(self, word: str) -> float:
        if word not in self.known_rarity:
            count = len(self.index[word]) if word in self.index else LAST - FIRST
            self.known_rarity[word] = math.log((LAST - FIRST) / count)
        return self.known_rarity[word]

    def candidates(self, i: str) -> list[tuple[int, float]]:
        weights: dict[str, float] = collections.defaultdict(float)
        for words, weight in (
            (tokens(self.texts[i]), 1),
            (tokens(i.rsplit("#", 1)[0]), 2),
            (tokens(self.definitions[i])[:40], 0.7),
        ):
            for x in sorted(set(words)):
                weights[x] += weight
        score = collections.Counter()
        for x, weight in weights.items():
            if (r := self.rarity(x)) > 1:
                for n in self.index[x]:
                    score[n] += weight * r
        return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:12]

    def find_pages(self, ids: list[str]) -> dict[str, int]:
        """Return the page of each etymology. The IDs must be in the order of the dictionary."""
        found = [self.candidates(i) for i in ids]
        clear = [
            (k, c[0][0])
            for k, c in enumerate(found)
            if c and c[0][1] > 15 and (len(c) == 1 or c[0][1] > 1.5 * c[1][1])
        ]
        chain = rising(clear)
        numbers, out = [k for k, _ in chain], {}
        for k, i in enumerate(ids):
            j = bisect.bisect_left(numbers, k)
            high = chain[j][1] if j < len(chain) else LAST
            low = high if j < len(chain) and numbers[j] == k else chain[j - 1][1] if j else FIRST
            between = [n for n, _ in found[k] if low <= n <= high]
            if between or high - low <= 1:
                out[i] = between[0] if between else low
        return out

    def misread(self, heads: list[str], plain: list[str]) -> dict[int, float]:
        """Return {number of the word: likeness} of the words that may be a headword misread."""
        out: dict[int, float] = {}
        for h in heads:
            for k, x in enumerate(plain):
                if len(h) > 4 and abs(len(x) - len(h)) < 3 and x[:2] == h[:2] and x != h:
                    alike = difflib.SequenceMatcher(None, h, x, False).ratio()
                    if alike >= 0.75:
                        out[k] = max(alike, out.get(k, 0))
        return out

    def place_near(self, i: str, n: int) -> tuple[float, list[tuple[int, Word]]]:
        """Return the best place on page n, or on the pages beside it if that one is doubtful."""
        found = self.place(i, n)
        if found[0] < 1.0:
            for m in (n - 1, n + 1):
                other = self.place(i, m)
                if other[0] > found[0] + 0.2:
                    found = other
        return found

    def place(self, i: str, n: int) -> tuple[float, list[tuple[int, Word]]]:
        """Return the score and the words of the place on page n, from the headword on."""
        words = [(n, w) for w in self.pages[n]]
        words += [(n + 1, w) for w in self.pages[n + 1][:BESIDE]]
        plain = [norm(w.text) for _, w in words]
        wanted = collections.Counter(tokens(self.texts[i], 2))
        total = 1 + sum((1 + self.rarity(x) / 3) * c for x, c in wanted.items())
        length = len(self.texts[i].split())
        meaning = set(tokens(self.definitions[i])[:15])
        heads = [x for x in dict.fromkeys(map(norm, i.rsplit("#", 1)[0].split(";"))) if x]
        misread = self.misread(heads, plain)
        best = -1.0, 0
        for a, (_, w) in enumerate(words):
            before = a - 1 if a else 0
            if "[" not in w.text and plain[before] not in heads and before not in misread:
                continue
            seen = collections.Counter(plain[a : a + int(length * 1.4) + 4])
            score = (
                sum(min(c, seen[x]) * (1 + self.rarity(x) / 3) for x, c in wanted.items()) / total
            )
            near = "".join(plain[max(0, a - 9) : a])
            likeness = max((misread.get(k, 0) for k in range(max(0, a - 9), a)), default=0)
            for h in heads:
                if h in near:
                    score += 0.5 / len(heads)
                elif likeness:
                    score += 0.5 * likeness / len(heads)
                elif score > 0.3:  # slow, and useless if the words do not fit
                    alike = difflib.SequenceMatcher(None, h, near[-len(h) - 14 :], False).ratio()
                    score += 0.25 * alike / len(heads)
            after = plain[a + length // 2 : a + length * 2 + 25]
            score += 0.4 * len(meaning.intersection(after)) / (len(meaning) or 1)
            best = max(best, (score, a), key=lambda x: x[0])
        score, a = best
        shortest, longest = int(length / 2) - 2, int(length * 1.8) + 12
        # The first bracket that closes may be the one of the inflected forms, as in "[imp. & p. p.
        # Assorted.] [F. assortir ...]": take the first after which no more words of ours follow.
        ends = [
            b
            for b in range(a, min(len(words), a + longest))
            if b - a >= shortest and "]" in words[b][1].text
        ]
        if ends:
            shared = [(wanted & collections.Counter(plain[a : b + 1])).total() for b in ends]
            end = ends[shared.index(max(shared))]
        else:
            end = min(len(words) - 1, a + int(length * 1.4) + 8)
        return score, words[max(0, a - 6) : end + 1]


def line_boxes(words: list[Word]) -> dict[int, tuple[int, int, int, int]]:
    """Return {line: (left, top, right, bottom)} of a page."""
    out: dict[int, tuple[int, int, int, int]] = {}
    for w in words:
        a, b, c, d = out.get(w.line, w[1:5])
        out[w.line] = min(a, w.left), min(b, w.top), max(c, w.right), max(d, w.bottom)
    return out


def rectangles(lines, words: list[tuple[int, Word]]) -> list[tuple[int, ...]]:
    """Return (page, left, top, right, bottom) of the whole lines, joined where they follow each other.

    lines(n) gives the line_boxes of page n.
    """
    out: list[tuple[int, ...]] = []
    for n, line in dict.fromkeys((n, w.line) for n, w in words):
        box = (n, *lines(n)[line])
        p = out[-1] if out else None
        if p and p[0] == n and -30 < box[2] - p[4] < 60 and box[1] < p[3] and box[3] > p[1]:
            out[-1] = (n, min(p[1], box[1]), p[2], max(p[3], box[3]), max(p[4], box[4]))
        else:
            out.append(box)
    # the key to the pronunciation at the foot of the page runs across the columns
    narrow = [b for b in out if b[3] - b[1] < 2 * COLUMN[0]]
    return [widened(lines(b[0]), b) for b in narrow or out]


def widened(boxes: dict[int, tuple[int, int, int, int]], box: tuple[int, ...]) -> tuple[int, ...]:
    """Return the rectangle with the width of its column, as the OCR misses words at the edges."""
    n, left, top, right, bottom = box
    near = [
        (a, c)
        for a, b, c, _ in boxes.values()
        if COLUMN[0] < c - a < COLUMN[1]
        and top - 700 < b < bottom + 700
        and min(c, right) - max(a, left) > 0.7 * (right - left)
    ]
    if len(near) < 5:
        return box
    lefts, rights = sorted(a for a, _ in near), sorted(c for _, c in near)
    # the line of an entry is indented, and the page may be askew
    return n, min(left, lefts[len(near) // 5]), top, max(right, rights[-1 - len(near) // 5]), bottom


def crop_path(i: str) -> Path:
    return CROPS / (re.sub(r"[^\w#'-]+", "_", i) + ".png")


def cut_from(i: str) -> str | None:
    """Return the parts that the picture of this etymology was made of, or None without one."""
    from PIL import Image

    if not crop_path(i).exists():
        return None
    with Image.open(crop_path(i)) as im:
        return im.info.get("parts")


def cut(ids: list[str], scale: int = 2) -> None:
    """Make the pictures of these etymologies that do not exist yet, or are of another place."""
    from PIL import Image
    from PIL.PngImagePlugin import PngInfo

    regions = {r[0]: r for r in read_table("regions")}
    parts = {
        i: [tuple(map(int, p.split(":"))) for p in regions[i][3].split(" ")]
        for i in ids
        if cut_from(i) != regions[i][3]
    }
    users = collections.defaultdict(list)
    for i, boxes in parts.items():
        for k, box in enumerate(boxes):
            users[box[0]].append((i, k, box))
    pieces: dict[str, dict] = collections.defaultdict(dict)

    def render(n: int) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "page"
            command = [
                "pdftoppm",
                "-r",
                str(DPI),
                "-gray",
                "-singlefile",
                "-f",
                str(n + 1),
                "-l",
                str(n + 1),
            ]
            subprocess.run([*command, FOLDER / f"{SCAN}.pdf", target], check=True)
            with Image.open(target.with_suffix(".pgm")) as page:
                for i, k, (_, left, top, right, bottom) in users[n]:
                    pieces[i][k] = page.crop((left - 14, top - 14, right + 14, bottom + 16))

    def save(i: str) -> None:
        found = pieces.pop(i)
        rows = [found[k] for k in sorted(found)]
        whole = Image.new("L", (max(r.width for r in rows), sum(r.height for r in rows)), 255)
        y = 0
        for r in rows:
            whole.paste(r, (0, y))
            y += r.height
        whole = whole.resize((whole.width * scale, whole.height * scale), Image.Resampling.LANCZOS)
        info = PngInfo()
        info.add_text("parts", regions[i][3])
        whole.save(crop_path(i), pnginfo=info)

    CROPS.mkdir(parents=True, exist_ok=True)
    order = sorted(users)
    with ThreadPoolExecutor(WORKERS) as pool:
        for done, (n, _) in enumerate(zip(order, pool.map(render, order), strict=True), 1):
            for i in dict.fromkeys(i for i, *_ in users[n]):
                if len(pieces[i]) == len(parts[i]):  # not if it goes on to the next page
                    save(i)
            if done % 100 == 0:
                print(f"{done}/{len(users)} pages", file=sys.stderr)


def columns(words: list[Word]) -> list[tuple[int, int, int, int]]:
    """Return the rectangles of the columns of a page, from the lines that have the full width."""
    groups: list[list[tuple[int, int, int, int]]] = []
    for box in sorted(b for b in line_boxes(words).values() if COLUMN[0] < b[2] - b[0] < COLUMN[1]):
        if groups and box[0] - groups[-1][-1][0] < 250:
            groups[-1].append(box)
        else:
            groups.append([box])
    return [
        (
            int(statistics.median(b[0] for b in g)),
            min(b[1] for b in g),
            int(statistics.median(b[2] for b in g)),
            max(b[3] for b in g),
        )
        for g in groups
        if len(g) > 5
    ]


def full_columns(pages: list[list[Word]], n: int) -> list[tuple[int, int, int, int]]:
    """Return the three columns of a page, all with the same height.

    A column may begin or end with a picture, or have no full line at all; then it follows the others.
    """
    found = columns(pages[n])
    left = sorted(w.left for w in pages[n])[len(pages[n]) // 50]  # not the letters at the edge
    if not found:  # a table over the columns, or a list of words
        heights = sorted(w.top for w in pages[n])
        found = [(left, heights[len(heights) // 100], left + 800, heights[-len(heights) // 100])]
    top, bottom = min(c[1] for c in found), max(c[3] for c in found)
    first = found[0][0] - round((found[0][0] - left) / PITCH) * PITCH
    out = []
    for k in range(3):
        start = first + k * PITCH
        near = min(found, key=lambda c: abs(c[0] - start))
        if len(found) == 3:
            near = found[k]
        elif abs(near[0] - start) > 300:
            near = (start, top, start + 800, bottom)
        out.append((near[0], top, near[2], bottom))
    return out


def cut_pages(numbers: list[int], folder: Path) -> None:
    """Cut the pages into columns, and each column into four pieces, for an OCR model.

    A whole page is made too small by the model, which then misreads and repeats itself; pieces are
    read better than whole columns in the same time. NNNN-C-P.png is piece P of column C of image NNNN.
    """
    from PIL import Image

    pages = load_words()
    folder.mkdir(parents=True, exist_ok=True)

    def one(n: int) -> None:
        if (folder / f"{n:04}-3-4.png").exists():
            return
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "page"
            command = ["pdftoppm", "-r", str(DPI), "-gray", "-singlefile"]
            command += ["-f", str(n + 1), "-l", str(n + 1)]
            subprocess.run([*command, FOLDER / f"{SCAN}.pdf", target], check=True)
            with Image.open(target.with_suffix(".pgm")) as page:
                for c, (left, top, right, bottom) in enumerate(full_columns(pages, n), 1):
                    column = page.crop((left - 45, top - 25, right + 30, bottom + 30))
                    # the darkness of each row: a cut has to go between two lines
                    rows = list(column.resize((1, column.height), Image.Resampling.BOX).getdata())
                    cuts = [0]
                    for k in (1, 2, 3):
                        y = column.height * k // 4
                        near = range(y - 45, y + 45)
                        cuts.append(
                            max(near, key=lambda r: (min(rows[r - 2 : r + 3]), -abs(r - y)))
                        )
                    cuts.append(column.height)
                    for p in range(4):
                        piece = column.crop((0, cuts[p], column.width, cuts[p + 1]))
                        piece.save(folder / f"{n:04}-{c}-{p + 1}.png")

    with ThreadPoolExecutor(WORKERS) as pool:
        for done, _ in enumerate(pool.map(one, numbers), 1):
            if done % 100 == 0:
                print(f"{done}/{len(numbers)} pages", file=sys.stderr)


def _share(finder: Finder, pages: dict[str, int]) -> None:
    global _shared
    _shared = finder, pages


def _place(i: str):
    finder, pages = _shared
    return finder.place_near(i, pages[i])


def main() -> None:
    texts = {r[0]: r[2] for r in read_table("repaired")}
    base = {r[0]: r for r in read_table("base")}
    later = supplement()
    main_part = {i for i in texts if base[i][2] == "split" and i not in later}
    definitions = {}
    for *_, ids, definition in read_table("heads"):
        for i in ids.split(" | "):
            definitions.setdefault(i, definition)
    main_part &= definitions.keys()
    wanted = {r[0] for r in read_table("queue")}
    others = main_part - wanted
    intact = [
        i
        for i in texts
        if i in others
        and 15 < len(texts[i]) < 400
        and re.search("[\\u0370-\\u03ff\\u1f00-\\u1fffāēīōūǣȳðþ]", texts[i])
    ]
    known = set(random.Random(1913).sample(intact, KNOWN))
    order = sorted(wanted & main_part | known, key=lambda i: int(base[i][1]))
    finder = Finder(load_words(), texts, definitions)
    pages = finder.find_pages(order)
    rows, scores = [], []
    lines = functools.lru_cache(8)(lambda n: line_boxes(finder.pages[n]))
    paged = [i for i in order if i in pages]
    # the workers share the memory of this process
    with multiprocessing.get_context("fork").Pool(4, _share, (finder, pages)) as pool:
        places = pool.map(_place, paged, chunksize=50)
    for i, (score, words) in zip(paged, places, strict=True):
        boxes = rectangles(lines, words)
        shown = " ".join(":".join(map(str, box)) for box in boxes)
        rows.append((i, str(words[0][0]), f"{score:.2f}", shown, "known" if i in known else "open"))
        scores.append(score)
    write_table("regions", rows)
    print(f"etymologies: {len(order)}; not in the scan: {len(wanted - main_part)}", file=sys.stderr)
    print(f"page found: {len(rows)}", file=sys.stderr)
    for limit in (1.4, 1.1, 0.9, 0.7):
        print(f"  score {limit} or more: {sum(s >= limit for s in scores)}", file=sys.stderr)
