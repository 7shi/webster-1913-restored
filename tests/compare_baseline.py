"""Compare work/tables/ with the output of the reference scripts in work/reference/baseline/.

The baseline is not in the repository (see PLAN.md, section 4). Its Japanese column names and values
are mapped to the English ones before comparing, and its line numbers, which count from the start of
the file, are converted to lines of the body. The etymologies that are now read from a second
bracket (CHANGED) differ on purpose and are left out, except from heads.tsv.

The rows are compared by their content, without their order and the numbers of segments and items. Later
changes of the rules make rows differ on purpose: EXPECTED has their number, and has to be changed
together with the rules, after reading the differences (--all lists them). Run:

  uv run python tests/compare_baseline.py
"""

import collections
import re
import sys

from webster_1913.sources import ROOT
from webster_1913.tables import HEADERS, table_path

BASELINE = ROOT / "work" / "reference" / "baseline"

COLUMNS = {
    "base": "ID 位置 出典 突き合わせ 語源 #29765_の_ID #29765_の語源",
    "etym": "ID 語源",
    "heads": "位置 見出し 綴り 品詞 語源ID 定義",
    "segments": "ID 番号 役割 原文",
    "links": "ID 番号 順 役割 指し方 綴り 指定 状態 候補",
    "langs": "ID 番号 順 役割 言語 印 文字列",
}
ROLE = {
    "出所": "origin",
    "構成": "composition",
    "同源": "cognate",
    "比較": "comparison",
    "参照": "reference",
    "注": "note",
}
MARK = {
    "明示": "explicit",
    "継続": "inherited",
    "語形なし": "no-form",
    "欠落": "missing",
    "一部欠落": "partly-missing",
    "方言": "dialect",
}
COMPARISON = {
    "同じ": "same",
    "記号・空白だけ違う": "symbols",
    "ほぼ同じ": "near",
    "違いが大きい": "different",
    "分割版にギリシア語": "greek",
    "分割版だけ": "split-only",
    "分割版だけ (綴りはある)": "split-only+spelling",
    "#29765 だけ": "single-only",
    "#29765 だけ (綴りはある)": "single-only+spelling",
}
STATE = {
    "1つ": "unique",
    "品詞で1つ": "unique-by-pos",
    "序数で1つ": "unique-by-ordinal",
    "語義で1つ": "unique-by-gloss",
    "複数・語源欄は1つ": "multiple-one-etymology",
    "複数": "multiple",
    "見出しなし": "no-headword",
    "語なし": "no-word",
}


def qualifier(value: str) -> str:
    """Map 2番目・n. to `ordinal 2; n.`"""
    return re.sub(r"^([\dl])番目", r"ordinal \1", value).replace("・", "; ")


# Line of the START marker in the files that the baseline was made from
MARKER = {"29765": 27} | {
    str(n): 26 if n in (663, 665, 666, 667, 668) else 30 for n in range(660, 671)
}


def position(value: str) -> str:
    """Convert a position from a line of the file to a line of the body."""
    ebook = value[:5] if len(value) == 11 else value[:3]
    line = value[len(ebook) :]
    return ebook + str(int(line) - MARKER[ebook]).zfill(len(line))


def candidates(value: str) -> str:
    return re.sub(r"(?:(?<=^)|(?<= \| ))(?:\d{11}|\d{8})(?=:)", lambda m: position(m[0]), value)


VALUES = {
    ("base", "position"): position,
    ("heads", "position"): position,
    ("links", "candidates"): candidates,
    ("base", "edition"): {"分割版": "split", "#29765": "single"}.__getitem__,
    ("base", "comparison"): COMPARISON.__getitem__,
    ("segments", "role"): ROLE.__getitem__,
    ("links", "role"): ROLE.__getitem__,
    ("links", "qualifier"): qualifier,
    ("links", "state"): STATE.__getitem__,
    ("langs", "role"): ROLE.__getitem__,
    ("langs", "mark"): MARK.__getitem__,
}

# The baseline has a note on inflection or usage here
CHANGED = set(
    "able#1 far#2 farther#1 he#1 i#1 ill#1 little#1 many#2 mastiff#1 more#3 mot#1 orgies#1 "
    "shackle#1 sinister#1 steep#2 thou#1 vile#1 we#1 who#1 wit#1 you#1".split()
)


# Rows only in the baseline and only in the output, by table
EXPECTED = {
    "base": (36, 28),
    "etym": (16, 8),
    "heads": (57, 36),
    "segments": (177, 159),
    "links": (28, 1621),
    "langs": (689, 572),
}


def compare(name: str) -> bool:
    """Print the number of rows that differ, and tell whether it is the expected one."""
    old = (BASELINE / f"{name}.tsv").read_bytes().decode("utf-8").split("\n")
    new = table_path(name).read_bytes().decode("utf-8").split("\n")
    if old[0].split("\t") != [c.replace("_", " ") for c in COLUMNS[name].split(" ")]:
        sys.exit(f"{name}: unexpected columns in the baseline: {old[0]}")
    maps = [VALUES.get((name, column), str) for column in HEADERS[name]]
    expected = ["\t".join(HEADERS[name])]
    for line in old[1:]:
        # the file ends with a newline, so the last item is empty
        values = line.split("\t") if line else []
        expected.append("\t".join(f(v) for f, v in zip(maps, values, strict=bool(values))))
    if name != "heads":
        expected, new = ([r for r in t if r.split("\t")[0] not in CHANGED] for t in (expected, new))
    numbers = {n for n, c in enumerate(HEADERS[name]) if c in ("segment", "item")}

    def rows(lines: list[str]) -> collections.Counter:
        cells = (r.split("\t") for r in lines if r)
        return collections.Counter(
            "\t".join(c for n, c in enumerate(r) if n not in numbers) for r in cells
        )

    old_rows, new_rows = rows(expected), rows(new)
    gone, added = old_rows - new_rows, new_rows - old_rows
    found = gone.total(), added.total()
    good = found == EXPECTED.get(name, (0, 0))
    limit = None if "--all" in sys.argv else 0 if good else 5
    for mark, some in ("-", gone), ("+", added):
        for r in sorted(some.elements())[:limit]:
            print(f"  {mark} {r}")
    print(
        f"{name}.tsv: {new_rows.total() - 1} rows, {found[0]} only in the baseline, "
        f"{found[1]} only in the output: {'as expected' if good else 'NOT EXPECTED'}"
    )
    return good


def main() -> None:
    if not all([compare(name) for name in COLUMNS]):
        sys.exit(1)


if __name__ == "__main__":
    main()
