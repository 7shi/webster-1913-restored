"""Find the pronunciations on the pages of the scan, and put them on sheets for a reader.

All editions of Project Gutenberg have lost most of the pronunciations. #673 still has their brackets,
nearly all as `(#)` or `(?)`, so it says which headwords have one. `pron-places` looks for these brackets in the
OCR text of the scan (see scan.py), after the headword, and writes work/tables/pron-places.tsv:

- line: the line in work/stripped/pg673.txt, counted from 1. It serves as ID
- head: the headword as #673 writes it, with `*` between syllables and `"` and ` for the accents
- old: what #673 has in the bracket
- image: the image of the scan, counted from 0; empty if no place was found
- boxes: the parts left:top:right:bottom of the bracket; two if it goes on in the next line
- ocr: what the OCR text has there

Only the brackets that stand at the headword of an entry are here, not those of the inflected forms.

`pron-sheets` cuts some of them out and puts 50 on a picture, with numbers. The headwords are not shown, so that the
reader does not guess. work/pron/NAME/index.tsv says what the numbers are.

The symbols of the pronunciations are explained in § 1 of the Guide to Pronunciation (image 66). They are written
so, both by the reader and in the results:

- ā ă â ä ȧ, ē ĕ ẽ, ī ĭ, ō ô ŏ, ū ŭ û, y̆: as printed; `a̤` (all), `ṳ` (rude) with two dots below, `ụ` (full) with one
- a+ e+ i+ o+ u+: with an upright on the macron, as in senate, event, idea, obey, unite
- _a_ _e_: in italics, as in final, recent
- o͞o o͝o: food, foot
- ṉ: the n with a line below, as in ink; ŧh: the crossed th of then; ɴ: the small capital of the nasal vowels
- " and `: the heavy and the light accent; ': the apostrophe of the voice-glide, as in evil (ē"v'l)
"""

import argparse
import bisect
import collections
import difflib
import functools
import itertools
import random
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from webster_1913 import scan
from webster_1913.sources import ROOT
from webster_1913.stripped import TARGET
from webster_1913.tables import read_table, write_table

FOLDER = ROOT / "work" / "pron"
PART = r"(?:n|a|v|adv|prep|conj|interj|pron|pl|p|imp|superl|compar|obs|sing|obj|poss|definite|indefinite)\."
HEAD = re.compile(
    r"^(?:\|\|\s*)?([^\s(\[,]+(?:[ -][^\s(\[,]+){0,3})\s*(\((?:[^()]|\([^()]*\))*\))[\s,]*" + PART
)
LABEL = re.compile(r"\(([A-Z][A-Za-zöë.&, ]{1,30})\)")
# `(a)` counts the meanings, and a pronunciation does not end with a period, as `(Zool.)` misread
OTHER = re.compile(r"\(\w\)|\(.*\.\W*\)")
SPECIES = re.compile(r"(?:[A-Z]\w*\.?|\W{0,2}\w\.) [a-z]\w{3,}")
SURE, LEAST = 0.7, 0.45  # likeness of a headword and its form in the OCR text
NEAR = 12  # headwords before and after an entry that may have the bracket instead
PER_SHEET, ROWS = 50, 25
STRIP = 760, 66  # room for one pronunciation on a sheet
ZOOM = 1.5
Entry = tuple[int, str, str]  # line, headword, bracket


class Bracket(NamedTuple):
    before: str  # the word before it
    page: int
    number: int  # of the first word
    text: str
    inflected: bool


def plain(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("æ", "ae").replace("œ", "oe"))
    return re.sub("[^a-z]", "", s)


@functools.lru_cache(1 << 20)
def alike(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, False).ratio()


def closer(others: set[str], word: str, least: float) -> bool:
    """Tell whether one of the others is more like the word than that."""
    if word in others:
        return True
    m = difflib.SequenceMatcher(None, "", word, False)
    for x in others:
        m.set_seq1(x)
        if m.real_quick_ratio() > least and m.quick_ratio() > least and m.ratio() > least:
            return True
    return False


def entries(lines: list[str]) -> list[Entry]:
    """Return the headwords of #673 that have a bracket for the pronunciation."""
    out = []
    for n, line in enumerate(lines, 1):
        m = HEAD.match(line)
        if m and not LABEL.fullmatch(m[2]):
            out.append((n, m[1], m[2]))
    return out


def neighbours(lines: list[str], rows: list[Entry]) -> list[set[str]]:
    """Return for each entry the headwords around it, also those without a bracket, and their usual inflected forms."""
    heads = []  # each entry begins with the bare headword on a line of its own
    texts = [(n, x) for n, x in enumerate(lines, 1) if x.strip()]
    for (n, x), (_, after) in itertools.pairwise(texts):
        if len(x) < 40 and (h := plain(x)) and plain(after[: 2 * len(x) + 10]).startswith(h):
            heads.append((n, plain(x.split()[-1])))
    out = []
    for n, _, _ in rows:
        at = bisect.bisect(heads, (n, ""))
        around = {h for _, h in heads[max(0, at - NEAR) : at + NEAR] if h}
        for h in list(around):
            stem = h[:-1] if h[-1] in "ey" else h
            around |= {h + "s", stem + "ed", stem + "ied", stem + "ing", stem + "ies", stem + "est"}
        out.append(around)
    return out


def remark(before: str, text: str, vocabulary: set[str]) -> bool:
    """Tell whether a bracket has plain words, the name of a species or only a number, as `(277)`."""
    inner = text.strip("(),;. ")
    if re.fullmatch("277|(?:any )?one", inner):
        return True
    if re.search(r"['\"`;-]|^\w+ or \w+$", inner) or alike(before, plain(text)) >= 0.5:
        return False
    # the OCR text of a short pronunciation may look like a word, as `(but)` for `(blīt)`, `(find)` for `(flūd)`
    words = re.findall(r"[A-Za-z]{3,}", inner)
    known = len("".join(words)) > 5 and all(w.lower() in vocabulary for w in words)
    return known or bool(SPECIES.fullmatch(inner))


def brackets(
    pages: list[list[scan.Word]],
    labels: set[str],
    vocabulary: frozenset[str] | set[str] = frozenset(),
) -> list[Bracket]:
    """Return the brackets that may be pronunciations.

    Others are left out, such as `(Bot.)`. After the pronunciation of a headword comes
    a comma, but after those of the plural and the participles a period, as they end a sentence.
    """
    out = []
    for n in range(scan.FIRST, scan.LAST):
        words = pages[n]
        for k in range(1, len(words)):
            if not words[k].text.startswith("(") or OTHER.match(words[k].text):
                continue
            if plain(words[k].text) in labels:
                continue
            _, text = bracket_boxes(words, k)
            if len(text.split()) > 2 and not re.search(r"\b[ou][rt]\b|\d|;", text):
                continue  # a remark, such as `(a word of Comte's)`
            # a brace or the like may stand between them
            near = [plain(w.text) for w in reversed(words[max(0, k - 2) : k])]
            before = next((x for x in near if x), "")
            if len(before) > 1 and not remark(before, text, vocabulary):
                out.append(Bracket(before, n, k, text, bool(re.search(r"\)\W?\.", text))))
    return out


def likeness(head: str, bracket: Bracket, around: set[str]) -> float:
    """Tell how well a bracket fits a headword, or return 0.

    The OCR text may have misread the headword. Then the pronunciation has to be like it as well.
    A bracket is refused if the word before it is more like another headword around,
    unless the pronunciation is most like this one.
    """
    if bracket.inflected:
        return 0
    r = alike(head, bracket.before)
    if r < SURE and not (r >= LEAST and alike(head, plain(bracket.text)) >= 0.5):
        return 0
    if r == 1 or not closer(around, bracket.before, r):
        return r
    # the word before it may be misread; a whole pronunciation speaks for itself
    text = plain(bracket.text)
    own = alike(head, text)
    if bracket.text.startswith("(-") or own < 0.5 or closer(around - {head}, text, own):
        return 0
    return r - 0.3


def match(heads: list[str], found: list[Bracket], around: list[set[str]]) -> dict[int, int]:
    """Pair the headwords with the brackets. Both are in the order of the dictionary."""
    where = collections.defaultdict(list)
    for j, x in enumerate(found):
        where[x.before].append(j)
    count = collections.Counter(heads)
    clear = [
        (i, where[h][0])
        for i, h in enumerate(heads)
        if count[h] == 1 and len(where[h]) == 1 and len(h) > 3 and not found[where[h][0]].inflected
    ]
    # a word that is by chance unique elsewhere would break the order
    chain = scan.rising(clear)
    out = dict(chain)
    ends = [(-1, -1), *chain], [*chain, (len(heads), len(found))]
    for (i0, j0), (i1, j1) in zip(*ends, strict=True):
        if j1 - j0 <= 2000:
            out |= match_gap(heads, found, around, range(i0 + 1, i1), range(j0 + 1, j1))
    return out


def match_gap(heads, found, around, left: range, right: range) -> dict[int, int]:
    """Pair what is between two clear pairs, so that the likeness of the pairs is highest."""
    if not left or not right:
        return {}
    best = [[0.0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for a in range(len(left) - 1, -1, -1):
        for b in range(len(right) - 1, -1, -1):
            r = likeness(heads[left[a]], found[right[b]], around[left[a]])
            pair = best[a + 1][b + 1] + r if r > 0 else 0
            best[a][b] = max(best[a + 1][b], best[a][b + 1], pair)
    out, a, b = {}, 0, 0
    while a < len(left) and b < len(right):
        if best[a][b] == best[a + 1][b]:
            a += 1
        elif best[a][b] == best[a][b + 1]:
            b += 1
        else:
            out[left[a]] = right[b]
            a, b = a + 1, b + 1
    return out


def bracket_boxes(words: list[scan.Word], k: int) -> tuple[list[tuple[int, int, int, int]], str]:
    """Return the parts and the OCR text of the bracket that begins with word k."""
    taken = []
    for w in words[k : k + 9]:
        if taken and re.match(PART + "$", w.text.strip(",;[")):
            break
        taken.append(w)
        if ")" in w.text:
            break
    lines: dict[int, list[scan.Word]] = {}
    for w in taken:
        lines.setdefault(w.line, []).append(w)
    boxes = [
        (
            min(w.left for w in ws),
            min(w.top for w in ws),
            max(w.right for w in ws),
            max(w.bottom for w in ws),
        )
        for ws in lines.values()
    ]
    return boxes[:2], " ".join(w.text for w in taken)


def places() -> None:
    """Write pron-places.tsv."""
    lines = TARGET.read_text(encoding="utf-8").split("\n")
    rows = entries(lines)
    labels = collections.Counter(plain(m[1]) for x in lines for m in LABEL.finditer(x))
    counts = collections.Counter(w for x in lines for w in re.findall("[a-z]{3,}", x))
    vocabulary = {w for w, n in counts.items() if n > 4}
    pages = scan.load_words()
    found = brackets(pages, {x for x, n in labels.items() if n > 4}, vocabulary)
    pairs = match([plain(h.split()[-1]) for _, h, _ in rows], found, neighbours(lines, rows))
    out = []
    for i, (n, head, old) in enumerate(rows):
        if i in pairs:
            _, page, k, *_ = found[pairs[i]]
            boxes, text = bracket_boxes(pages[page], k)
            shown = " ".join(":".join(map(str, b)) for b in boxes)
            out.append((str(n), head, old, str(page), shown, text))
        else:
            out.append((str(n), head, old, "", "", ""))
    write_table("pron-places", out)
    print(
        f"brackets of #673: {len(rows)}; in the scan: {len(found)}; paired: {len(pairs)}",
        file=sys.stderr,
    )


def render(page: int):
    """Return the image of a page."""
    import subprocess
    import tempfile

    from PIL import Image

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "page"
        number = str(page + 1)
        command = [
            "pdftoppm",
            "-r",
            str(scan.DPI),
            "-gray",
            "-singlefile",
            "-f",
            number,
            "-l",
            number,
        ]
        subprocess.run([*command, scan.FOLDER / f"{scan.SCAN}.pdf", target], check=True)
        with Image.open(target.with_suffix(".pgm")) as image:
            image.load()
            return image


def strip(page, boxes: list[tuple[int, ...]]):
    """Return the picture of one bracket, with its parts side by side."""
    from PIL import Image

    parts = [page.crop((x0 - 8, y0 - 12, x1 + 8, y1 + 10)) for x0, y0, x1, y1 in boxes]
    whole = Image.new("L", (sum(p.width for p in parts), max(p.height for p in parts)), 255)
    x = 0
    for p in parts:
        whole.paste(p, (x, 0))
        x += p.width
    zoom = min(ZOOM, (STRIP[0] - 60) / whole.width, STRIP[1] / whole.height)
    size = int(whole.width * zoom), int(whole.height * zoom)
    return whole.resize(size, Image.Resampling.LANCZOS)


def sheets(rows: list[list[str]], folder: Path, picture=render) -> None:
    """Make the sheets of these rows of pron-places.tsv. `picture` gives the image of a page."""
    from PIL import Image, ImageDraw, ImageFont

    folder.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(24)
    index = []
    strips: dict[int, object] = {}
    by_page = collections.defaultdict(list)
    for n, row in enumerate(rows):
        by_page[int(row[3])].append(n)

    def cut(page: int) -> None:
        image = picture(page)
        for n in by_page[page]:
            strips[n] = strip(image, [tuple(map(int, b.split(":"))) for b in rows[n][4].split(" ")])

    with ThreadPoolExecutor(scan.WORKERS) as pool:
        for done, _ in enumerate(pool.map(cut, sorted(by_page)), 1):
            if done % 100 == 0:
                print(f"{done}/{len(by_page)} pages", file=sys.stderr)
    for first in range(0, len(rows), PER_SHEET):
        name = f"{first // PER_SHEET + 1:04}"
        sheet = Image.new("L", (2 * STRIP[0], ROWS * STRIP[1]), 255)
        draw = ImageDraw.Draw(sheet)
        for k, row in enumerate(rows[first : first + PER_SHEET]):
            x, y = k // ROWS * STRIP[0], k % ROWS * STRIP[1]
            draw.text((x, y + 20), str(k + 1), fill=0, font=font)
            sheet.paste(strips[first + k], (x + 45, y))
            index.append((name, str(k + 1), *row))
        sheet.save(folder / f"{name}.png")
    with (folder / "index.tsv").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in index)
    print(f"{folder}: {len(rows)} on {-(-len(rows) // PER_SHEET)} sheets", file=sys.stderr)


def select(first: int, last: int, sample: int | None, pages: int | None) -> list[list[str]]:
    """Return the rows with a place on these images, or a random sample of them in their order."""
    draw = random.Random(1913)
    rows = [r for r in read_table("pron-places") if r[3] and first <= int(r[3]) <= last]
    if pages is not None:
        numbers = sorted({r[3] for r in rows})
        chosen = set(draw.sample(numbers, min(pages, len(numbers))))
        rows = [r for r in rows if r[3] in chosen]
    if sample is not None and sample < len(rows):
        rows = [rows[n] for n in sorted(draw.sample(range(len(rows)), sample))]
    return rows


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", help="the sheets go to work/pron/NAME/")
    parser.add_argument("first", type=int, nargs="?", default=scan.FIRST, help="first image")
    parser.add_argument("last", type=int, nargs="?", default=scan.LAST, help="last image")
    parser.add_argument("--sample", type=int, help="only so many, drawn at random")
    parser.add_argument(
        "--pages", type=int, help="from so many images only, drawn at random; faster"
    )


def work(args) -> None:
    """Run the command line of `pron-sheets`."""
    folder = FOLDER / args.name
    if folder.exists():
        sys.exit(f"{folder} exists already")
    sheets(select(args.first, args.last, args.sample, args.pages), folder)
