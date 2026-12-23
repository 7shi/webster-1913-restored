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
import collections
import difflib
import functools
import math
import multiprocessing
import os
import pickle
import random
import re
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
WORKERS = min(8, (os.cpu_count() or 2) // 2)  # pages at the same time
DPI = 350  # of the images, and of the positions in the OCR text
FIRST, LAST = 119, 1960  # images with the main part of the dictionary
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
        return pickle.loads(WORDS.read_bytes())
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
        best = -1.0, 0
        for a, (_, w) in enumerate(words):
            if "[" not in w.text and plain[a - 1 if a else 0] not in heads:
                continue
            seen = collections.Counter(plain[a : a + int(length * 1.4) + 4])
            score = (
                sum(min(c, seen[x]) * (1 + self.rarity(x) / 3) for x, c in wanted.items()) / total
            )
            near = "".join(plain[max(0, a - 9) : a])
            for h in heads:
                if h in near:
                    score += 0.5 / len(heads)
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
    return out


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


def _share(finder: Finder, pages: dict[str, int]) -> None:
    global _shared
    _shared = finder, pages


def _place(i: str):
    finder, pages = _shared
    return finder.place(i, pages[i])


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
        rows.append((i, str(pages[i]), f"{score:.2f}", shown, "known" if i in known else "open"))
        scores.append(score)
    write_table("regions", rows)
    print(f"etymologies: {len(order)}; not in the scan: {len(wanted - main_part)}", file=sys.stderr)
    print(f"page found: {len(rows)}", file=sys.stderr)
    for limit in (1.4, 1.1, 0.9, 0.7):
        print(f"  score {limit} or more: {sum(s >= limit for s in scores)}", file=sys.stderr)
