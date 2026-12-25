"""Reading and writing the TSV files.

`read_data` reads the tables of data/. The steps work in work/tables/. `use` sends them to another directory, for the tables of the patched text.
"""

import sys
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from webster_1913.sources import ROOT

TABLES = ROOT / "work" / "tables"
_directory = TABLES

HEADERS = {
    "pron-places": ("line", "head", "old", "image", "boxes", "ocr"),
    "pron-rest": ("line", "head", "old", "image", "boxes", "ocr"),
    "pron-more": ("line", "head", "old", "image", "boxes", "ocr"),
    "pron-forms": ("line", "head", "old", "image", "boxes", "ocr"),
    "pron-accents": ("line", "head", "image", "boxes", "pron", "measured", "ink"),
    "base": (
        "id",
        "position",
        "edition",
        "comparison",
        "etymology",
        "single_id",
        "single_etymology",
    ),
    "etym": ("id", "etymology"),
    "etymologies": ("id", "line", "kind", "etymology"),
    "diffs": ("id", "item", "kind", "split_span", "single_span", "split_text", "single_text"),
    "changes": ("id", "item", "kind", "source", "rule", "split_text", "single_text", "result"),
    "review": (
        "id",
        "item",
        "kind",
        "split_text",
        "single_text",
        "split_count",
        "single_count",
        "context",
        "reason",
    ),
    "combined": ("id", "undecided", "etymology"),
    "greek": ("word", "count", "greek", "problems", "language", "example"),
    "repaired": ("id", "doubtful", "etymology"),
    "converted": ("id", "doubtful", "etymology"),
    "stripped": ("id", "item", "rule", "text", "stripped_text", "result", "options", "etymology"),
    "ranges": ("id", "single_id", "start", "end", "bracket"),
    "regions": ("id", "image", "score", "parts", "state"),
    "queue": ("id", "item", "kind", "word", "split_text", "single_text", "etymology"),
    "heads": ("position", "headword", "spelling", "pos", "etymology_ids", "definition"),
    "segments": ("id", "segment", "role", "text"),
    "links": (
        "id",
        "segment",
        "item",
        "role",
        "reference",
        "spelling",
        "qualifier",
        "state",
        "candidates",
    ),
    "langs": ("id", "segment", "item", "role", "language", "mark", "text"),
}


@contextmanager
def use(directory: Path) -> Iterator[None]:
    """Read and write the tables in another directory."""
    global _directory
    before, _directory = _directory, directory
    try:
        yield
    finally:
        _directory = before


def table_path(name: str) -> Path:
    return _directory / f"{name}.tsv"


def read_table(name: str) -> list[list[str]]:
    """Return the rows as lists of columns, without the header."""
    path = table_path(name)
    if not path.exists():
        sys.exit(f"{path} is missing; run the commands in order: merge, segment, links, langs")
    with path.open(encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f][1:]


def write_table(name: str, rows: Iterable[Sequence[str]]) -> None:
    path = table_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in [HEADERS[name], *rows]:
            if any(c in v for v in r for c in "\t\n"):
                sys.exit(f"{path}: a value contains a tab or a newline: {r}")
            f.write("\t".join(r) + "\n")


def read_data(name: str) -> list[list[str]]:
    """Return the rows of a table of data/, without the header. A large one is a directory with a file for some letters."""
    path = ROOT / "data" / name
    out = []
    for file in sorted(path.glob("*.tsv")) if path.is_dir() else [path.with_suffix(".tsv")]:
        with file.open(encoding="utf-8", newline="\n") as f:
            out += [line.rstrip("\n").split("\t") for line in f][1:]
    return out
