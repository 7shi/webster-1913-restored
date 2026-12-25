"""Write the patches for #29765, and apply them.

`patch` replaces the etymologies in the body of #29765 with those of repaired.tsv and writes:

- patches/editions.patch: a unified diff on the body, whose lines are counted from the line after the
  START marker. The first lines give the hashes of the body before and after
- patches/editions.tsv: the evidence, one row for each changed place

`apply` checks the hash of the body, applies the patch, and checks the result. The Gutenberg header
and footer, the line ends and all other lines stay as they are, byte for byte.

Where the text comes from:

- the places in ranges.tsv take the etymology of their ID. A bracket that is missing is added
- work/analysis/split-only.tsv gives a verdict on each etymology that was found only in the split edition.
  `paired` ones belong to a place whose headword is spelled otherwise (single_id). The others do not
  change anything here: they stand in #29765 already (present), are no etymologies (note), belong to
  entries that #29765 lacks (absent), or are in the next file (placed)
- work/analysis/extra-places.tsv has places that the extraction does not reach, with the old and the new text.
  {} is the etymology of the ID. A row overrides the places that it overlaps; if both texts are the
  same, it only protects the place

Columns of the evidence:

- line, column: start of the old text in the body
- old, new: the text without the brackets, with single spaces
- sources: where the changed words come from (split, single, both or inferred, see combine.py; or
  stripped, which is #673, see stripped.py), with
  `bracket` if only a bracket was added, and `paired` or `placed` for the two files above
- rules: the rules of combine.py and stripped.py that decided them
- transliterated: the Greek words before the conversion
- doubtful: those among them that may be misprints (see greek.py)

The second patch, patches/scan.patch, is made for the body that the first one gives. It fills the words
that no edition has, as they were read on the page images of the printing of 1898 (see fill.py). In
its evidence, patches/scan.tsv, line and column count in the body after the first patch, and

- filled: the words, as `old > new`, with | between them
- readers: who read them
- images: the images of the scan, counted from 0 (page/nNNN.jpg)

The third patch, patches/print.patch, comes on top of the second. It corrects known words that are printed
otherwise (work/analysis/print-corrections.tsv; each was compared with the picture). Its evidence, patches/print.tsv,
has the same columns, and counts in the body after the second patch.

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import difflib
import re
import sys
from pathlib import Path

from webster_1913 import fill, greek, sources
from webster_1913.ranges import Point, cut
from webster_1913.sources import ANALYSIS, ROOT
from webster_1913.tables import read_table
from webster_1913.text import load_text

EXTRA = ANALYSIS / "extra-places.tsv"
SPLIT_ONLY = ANALYSIS / "split-only.tsv"
PATCH = ROOT / "patches" / "editions.patch"
EVIDENCE = ROOT / "patches" / "editions.tsv"
SCAN_PATCH = ROOT / "patches" / "scan.patch"
SCAN_EVIDENCE = ROOT / "patches" / "scan.tsv"
PRINT_PATCH = ROOT / "patches" / "print.patch"
PRINT_EVIDENCE = ROOT / "patches" / "print.tsv"
PRON_PATCH = ROOT / "patches" / "pronunciations.patch"  # see pron_table.py
SCAN_HEADER = ("line", "column", "id", "old", "new", "filled", "readers", "images")
TITLE = "Etymologies of Project Gutenberg #29765, repaired from the editions #660 to #670 and #673"
SCAN_TITLE = (
    "Etymologies of Project Gutenberg #29765 after editions.patch, filled from a scan of 1898"
)
PRINT_TITLE = (
    "Etymologies of Project Gutenberg #29765 after scan.patch, corrected from a scan of 1898"
)
HEADER = (
    "line",
    "column",
    "id",
    "old",
    "new",
    "sources",
    "rules",
    "transliterated",
    "doubtful",
)
# The longest line of the body
WIDTH = 71
CONTEXT = 3
Edit = tuple[Point, Point, str]
Hunk = tuple[int, int, list[str]]


def read_data(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f][1:]


def read_verdict(verdict: str) -> set[tuple[str, str]]:
    """Return (spelling, text) of the etymologies with a verdict in work/analysis/split-only.tsv."""
    text = fill.correct(fill.apply({r[0]: r[2] for r in read_table("repaired")}))
    return {(r[0].rsplit("#", 1)[0], text[r[0]]) for r in read_data(SPLIT_ONLY) if r[1] == verdict}


def locate(lines: list[str], at: int, text: str) -> tuple[Point, Point]:
    """Find a text near a line, whatever its line breaks. It must start in the next 12 lines."""
    block = "\n".join(lines[at - 1 : at + 30])
    m = re.search(r"\s+".join(re.escape(w) for w in text.split()), block)
    if not m or block.count("\n", 0, m.start()) > 12:
        sys.exit(f"{EXTRA}: not found at line {at}: {text}")

    def point(offset: int) -> Point:
        before = block[:offset]
        return at + before.count("\n"), offset - (before.rfind("\n") + 1)

    return point(m.start()), point(m.end())


def lay_out(old: str, new: str) -> str:
    """Return the new text with the line breaks of the old one where the words are the same."""
    a, b = old.split(), new.split()
    # gaps[i] stands before word i of the old text; a blank line inside an etymology is a mistake
    gaps = ["\n" if "\n" in g else " " for g in re.findall(r"\s+", " " + old.strip())]
    out = []
    for _, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, False).get_opcodes():
        for j in range(j1, j2):
            i = i1 + j - j1
            out += [gaps[i] if i < i2 else " ", b[j]]
        if i2 - i1 > j2 - j1 and "\n" in gaps[i1 + j2 - j1 : i2] and i2 < len(a):
            gaps[i2] = "\n"
    return "".join(out[1:])


def wrap(text: str) -> list[str]:
    """Break lines that are too long, and pass what is left on to the next line."""
    out, rest = [], ""
    lines = text.split("\n")
    for n, line in enumerate(lines):
        line = f"{rest} {line}".rstrip() if rest else line
        rest = ""
        if len(line) > WIDTH and (at := line.rfind(" ", 1, WIDTH + 1)) > 0:
            line, rest = line[:at].rstrip(), line[at + 1 :]
        out.append(line)
        while rest and n == len(lines) - 1:
            at = rest.rfind(" ", 1, WIDTH + 1) if len(rest) > WIDTH else -1
            out.append(rest if at < 0 else rest[:at])
            rest = "" if at < 0 else rest[at + 1 :]
    return out


def rewrite(lines: list[str], edits: list[Edit]) -> list[Hunk]:
    """Return the changed blocks as (first line, number of old lines, new lines)."""
    groups: list[list[Edit]] = []
    for edit in sorted(edits):
        if groups and edit[0] < groups[-1][-1][1]:
            sys.exit(f"two edits overlap at line {edit[0][0]}")
        if groups and edit[0][0] <= groups[-1][-1][1][0]:
            groups[-1].append(edit)
        else:
            groups.append([edit])
    out = []
    for group in groups:
        first, last = group[0][0][0], group[-1][1][0]
        text, at = "", (first, 0)
        for start, end, new in group:
            text += cut(lines, at, start) + lay_out(cut(lines, start, end), new)
            at = end
        text += lines[at[0] - 1][at[1] :]
        out.append((first, last - first + 1, wrap(text)))
    return out


def replaced(lines: list[str], hunks: list[Hunk]) -> list[str]:
    out, at = [], 0
    for first, count, new in hunks:
        out += lines[at : first - 1] + new
        at = first - 1 + count
    return out + lines[at:]


def unified(lines: list[str], hunks: list[Hunk], after: str, title: str = TITLE) -> str:
    """Return the changes as a unified diff, with the hashes of both bodies in front."""
    # only the lines that change, so that each part has the same context before and after
    changes = [
        (first + i1, first + i2, new[j1:j2])
        for first, count, new in hunks
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, lines[first - 1 : first - 1 + count], new, False
        ).get_opcodes()
        if tag != "equal"
    ]
    parts: list[list[tuple[int, int, list[str]]]] = []
    for change in changes:
        if parts and change[0] - parts[-1][-1][1] <= 2 * CONTEXT:
            parts[-1].append(change)
        else:
            parts.append([change])
    out = [
        title,
        f"body-sha256-before: {sources.digest(lines)}",
        f"body-sha256-after: {after}",
        "--- a/pg29765-body.txt",
        "+++ b/pg29765-body.txt",
    ]
    shift = 0
    for part in parts:
        start = max(1, part[0][0] - CONTEXT)
        stop = min(len(lines) + 1, part[-1][1] + CONTEXT)
        added = sum(len(new) - (end - first) for first, end, new in part)
        out.append(f"@@ -{start},{stop - start} +{start + shift},{stop - start + added} @@")
        at = start
        for first, end, new in part:
            out += [" " + x for x in lines[at - 1 : first - 1]]
            out += ["-" + x for x in lines[first - 1 : end - 1]] + ["+" + x for x in new]
            at = end
        out += [" " + x for x in lines[at - 1 : stop - 1]]
        shift += added
    return "\n".join(out) + "\n"


def parse(text: str) -> tuple[str, str, list[Hunk]]:
    """Return (hash before, hash after, hunks with their context) of a patch."""
    hashes = dict(re.findall(r"^body-sha256-(before|after): (\w+)$", text, re.M))
    hunks: list[tuple[int, list[str], list[str]]] = []
    lines = iter(text.split("\n"))
    for line in lines:
        if m := re.match(r"@@ -(\d+),(\d+) \+\d+,(\d+) @@", line):
            start, a, b = map(int, m.groups())
            old, new = [], []
            while len(old) < a or len(new) < b:
                row = next(lines)
                if row[:1] in (" ", "-"):
                    old.append(row[1:])
                if row[:1] in (" ", "+"):
                    new.append(row[1:])
            hunks.append((start, old, new))
    return hashes["before"], hashes["after"], hunks


def patched(data: bytes, patch: str) -> bytes:
    """Apply a patch to a whole source file, or raise ValueError."""
    before, after, hunks = parse(patch)
    try:
        found = sources.digest(sources.body(data))
    except (StopIteration, UnicodeDecodeError):
        raise ValueError("this is not a Gutenberg text with START and END markers") from None
    if found == after:
        raise ValueError("the patch has been applied to this file already")
    if found != before:
        raise ValueError("the body is not the one that the patch was made for")
    raw = data.decode("utf-8").split("\n")
    offset = next(i for i, x in enumerate(raw) if x.lstrip("\ufeff").startswith("*** START")) + 1
    out, at = [], 0
    for start, old, new in hunks:
        first = offset + start - 1
        kept = raw[first : first + len(old)]
        if [x.rstrip() for x in kept] != old:
            raise ValueError(f"line {start} of the body differs")
        out += raw[at:first]
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, False).get_opcodes():
            # unchanged lines keep their bytes, and new ones get the line end of the text around them
            end = "\r" if kept[0].endswith("\r") else ""
            out += kept[i1:i2] if tag == "equal" else [x + end for x in new[j1:j2]]
        at = first + len(old)
    result = "\n".join(out + raw[at:]).encode("utf-8")
    if sources.digest(sources.body(result)) != after:
        raise ValueError("the result is not the expected body")
    return result


def evidence() -> dict[str, tuple[set[str], set[str]]]:
    """Return the sources and rules of the words in which the result differs from #29765."""
    out: dict[str, tuple[set[str], set[str]]] = {}
    for i, _, _, source, rule, _, single, result in read_table("changes"):
        if result != single:
            found = out.setdefault(i, (set(), set()))
            found[0].add(source)
            found[1].add(rule)
    for i, _, rule, text, _, result, _, _ in read_table("stripped"):
        if result != text:
            found = out.setdefault(i, (set(), set()))
            found[0].add("stripped")
            found[1].add(f"stripped-{rule}")
    return out


def collect(lines: list[str]) -> tuple[list[Edit], list[list[str]]]:
    """Return the edits and the rows of the evidence table."""
    repaired = {r[0]: r for r in read_table("repaired")}
    original = {r[0]: r[4] for r in read_table("base")}
    original |= {r[0]: r[2] for r in read_table("combined")}
    paired = {r[2]: r[0] for r in read_data(SPLIT_ONLY) if r[1] == "paired"}
    why = evidence()
    edits: list[Edit] = []
    rows: list[list[str]] = []

    def add(start, end, old, new, i, found, rules, brackets=("", "")):
        words = [original[i][a:b] for a, b, _ in greek.find(original[i])] if i in original else []
        words = [w for w in words if w not in new] if new != old else []
        doubtful = repaired[i][1] if i in repaired and new != old else "-"
        rows.append(
            [
                str(start[0]),
                str(start[1]),
                i,
                old or "-",
                new,
                " ".join(sorted(found)) or "greek",
                " ".join(sorted(rules)) or "-",
                " ".join(words) or "-",
                doubtful,
            ]
        )
        edits.append((start, end, brackets[0] + new + brackets[1]))

    blocked = []
    for at, i, old, new, source, _ in read_data(EXTRA):
        start, end = locate(lines, int(at), old)
        blocked.append((start, end))
        if "{}" in new:
            new = new.replace("{}", repaired[i][2])
        if new != old:
            add(start, end, old, new, i, {"placed", source}, set())
    used = set()
    for i, single_id, start, end, bracket in read_table("ranges"):
        start, end = (tuple(map(int, x.split(":"))) for x in (start, end))
        if single_id in paired:
            i = paired[single_id]
            used.add(i)
        if i == "-" or any(a < end and start < b for a, b in blocked):
            continue
        old, new = " ".join(cut(lines, start, end).split()), repaired[i][2]
        brackets = "[" * (bracket == "none"), "]" * (bracket != "closed")
        if bracket == "none" and re.match(r"\s*\]", cut(lines, end, (end[0] + 2, 0))):
            brackets = "[", ""
        if old == new and brackets == ("", ""):
            continue
        found, rules = why.get(i, (set(), set()))
        if i in used:
            found, rules = {"paired", "split"}, set()
        elif old == new:
            found, rules = {"bracket"}, set()
        add(start, end, old, new, i, found, rules, brackets)
    if missing := set(paired.values()) - used:
        sys.exit(f"{SPLIT_ONLY}: no place for {sorted(missing)}")
    return edits, sorted(rows, key=lambda r: (int(r[0]), int(r[1])))


def moved(line: int, hunks: list[Hunk]) -> int:
    """Return where a line is after a patch, or the first line of the block that it was in."""
    shift = 0
    for first, count, new in hunks:
        if line < first:
            break
        if line < first + count:
            return first + shift
        shift += len(new) - count
    return line + shift


Place = tuple[Point, str, str]


def etymology_places(before: list[str], rows: list[list[str]], hunks: list[Hunk]) -> list[Place]:
    """Return (start, ID, text) of the etymologies in the body that the first patch gives.

    `before` is the body that it was made for, with its evidence `rows` and its `hunks`. Only the line
    of the start is right, or a little before the etymology.
    """
    repaired = {r[0]: r[2] for r in read_table("repaired")}
    places = [((int(r[0]), int(r[1])), r[2], r[4]) for r in rows]
    known = {p[0] for p in places}
    paired = {r[2] for r in read_data(SPLIT_ONLY) if r[1] == "paired"}
    for i, single_id, start, end, _ in read_table("ranges"):
        start, end = (tuple(map(int, x.split(":"))) for x in (start, end))
        text = " ".join(cut(before, start, end).split())
        if i != "-" and single_id not in paired and start not in known and text == repaired[i]:
            places.append((start, i, text))
    return [((moved(start[0], hunks), start[1]), i, text) for start, i, text in sorted(places)]


def collect_filled(
    lines: list[str],
    places: list[Place],
    old: dict[str, str],
    result: dict[str, str],
    words: fill.Evidence,
) -> tuple[list[Edit], list[list[str]], list[Place]]:
    """Return the edits, the rows of evidence and the places with the new text.

    `lines` is the body so far, which has the etymologies `old` at `places`. They become `result`.
    """
    edits, evidence, after = [], [], []
    for start, i, text in places:
        if i not in old or result[i] == old[i] or old[i] not in text:
            after.append((start, i, text))
            continue
        new = text.replace(old[i], result[i])
        a, b = locate(lines, start[0], text)
        edits.append((a, b, new))
        after.append((a, i, new))
        found = words[i]
        evidence.append(
            [
                str(a[0]),
                str(a[1]),
                i,
                text,
                new,
                " | ".join(f"{x} > {y}" for x, y, _, _ in found),
                ", ".join(sorted({x[2] for x in found})),
                " ".join(sorted({x[3] for x in found})),
            ]
        )
    return edits, evidence, after


def write(
    lines: list[str],
    edits: list[Edit],
    rows: list[list[str]],
    patch: Path,
    evidence: Path,
    title: str = TITLE,
    header: tuple[str, ...] = HEADER,
) -> tuple[list[Hunk], list[str]]:
    """Write a patch and its evidence, and return the changed blocks and the new body."""
    hunks = rewrite(lines, edits)
    result = replaced(lines, hunks)
    patch.parent.mkdir(exist_ok=True)
    text = unified(lines, hunks, sources.digest(result), title)
    patch.write_text(text, encoding="utf-8", newline="\n")
    with evidence.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in [header, *rows])
    print(
        f"{patch.name}: places: {len(rows)}; lines: {sum(h[1] for h in hunks)} -> "
        f"{sum(len(h[2]) for h in hunks)}; body: {len(lines)} -> {len(result)}",
        file=sys.stderr,
    )
    return hunks, result


def main() -> None:
    if sources.verify(sources.SINGLE) != "ok":
        sys.exit("#29765 is missing or changed; see `verify`")
    lines = load_text(sources.SINGLE)
    edits, rows = collect(lines)
    hunks, first = write(lines, edits, rows, PATCH, EVIDENCE)
    repaired = {r[0]: r[2] for r in read_table("repaired")}
    filled = fill.apply(repaired)
    places = etymology_places(lines, rows, hunks)
    edits, rows, places = collect_filled(first, places, repaired, filled, fill.evidence())
    hunks, second = write(first, edits, rows, SCAN_PATCH, SCAN_EVIDENCE, SCAN_TITLE, SCAN_HEADER)
    places = [((moved(start[0], hunks), start[1]), i, text) for start, i, text in places]
    corrected = fill.correct(filled)
    words = fill.evidence_of_corrections()
    edits, rows, _ = collect_filled(second, places, filled, corrected, words)
    write(second, edits, rows, PRINT_PATCH, PRINT_EVIDENCE, PRINT_TITLE, SCAN_HEADER)


def patched_source(path: Path, patches: int = 3) -> bytes:
    """Return a source file with the first patches applied, or raise OSError or ValueError."""
    data = path.read_bytes()
    for patch in (PATCH, SCAN_PATCH, PRINT_PATCH, PRON_PATCH)[:patches]:
        data = patched(data, patch.read_text(encoding="utf-8"))
    return data


def apply(source: str, target: str, patches: int = 3) -> None:
    """Write a patched copy of a source file. An existing file is never overwritten."""
    if Path(target).exists():
        sys.exit(f"{target} exists already")
    try:
        result = patched_source(Path(source), patches)
    except (OSError, ValueError) as e:
        sys.exit(f"{source}: {e}")
    Path(target).write_bytes(result)
    print(f"{target}: written; the body has the expected hash", file=sys.stderr)
