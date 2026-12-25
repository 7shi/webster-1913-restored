"""Adopt answers of the models: work/analysis/readings.tsv.

`adopt` compares the judge.jsonl of two or more directories and writes the readings that count. A
reading is adopted if all models choose it, and if it only adds to the word that stands in the
etymologies: a lost letter, a mark, or the `&?;` for a loss.

A reading that contradicts the letters of that word is not adopted, even if the models agree. Seven of
those were looked up in the text of the scan (webstersinternat00port), and all seven were wrong:
canfora, hadok, hongien, augmented, slick, fimfzuc and kauf are printed as they stand here. #673 is an
earlier state of the same typing, and its other letters are mistakes that were corrected later.

Where the models disagreed, the page images of the scan were read. What is printed there is in
work/analysis/scan-readings.tsv, with the number of the image (page/nNNN.jpg) in the last column. That file is
written by hand, and wins over the other one.

The step `stripped` applies both files. Columns:

- id, text, options: the etymology, the word in it, and the readings that the models could choose from
- result: the reading that is adopted
- models: who chose it

A step of the analysis. Its IDs, as `aam#1`, and its line numbers are not in data/, see repair.py.
"""

import argparse
import collections
import sys
from pathlib import Path

from webster_1913.align import fold, lacking
from webster_1913.sources import ANALYSIS
from webster_1913.tables import read_table
from webster_1913.text import HOLE_MARK

READINGS = ANALYSIS / "readings.tsv"
SCAN_READINGS = ANALYSIS / "scan-readings.tsv"
HEADER = ("id", "text", "options", "result", "models")


def adds(text: str, result: str) -> bool:
    """Tell whether a reading has all letters of the text, and more than another capital."""
    if text.lower() == result.lower():
        return False
    return fold(text) == fold(result) or lacking(fold(text), fold(result)) is not None


def adopted(answers: list[dict[str, dict]]) -> list[tuple[str, ...]]:
    """Return the rows of readings.tsv from the answers of each model by ID."""
    results = collections.defaultdict(set)
    models = sorted({row["model"] for done in answers for row in done.values()})
    for key in answers[0]:
        rows = [done.get(key) for done in answers]
        _, text, options, _ = answers[0][key]["items"]["1"]
        same = all(r and r["items"] == answers[0][key]["items"] and not r["unfit"] for r in rows)
        chosen = {r["answers"]["1"] for r in rows} if same else set()
        result = chosen.pop() if len(chosen) == 1 else "?"
        # the same word may stand twice in an etymology
        results[key.rsplit("/", 1)[0], text, options].add(result)
    out = []
    for (i, text, options), found in results.items():
        result = found.pop() if len(found) == 1 else "?"
        if result != "?" and adds(text, result):
            shown = (x.replace("_", HOLE_MARK) for x in (text, options, result))
            out.append((i, *shown, " ".join(models)))
    return out


def read_readings() -> dict[tuple[str, str, str], str]:
    """Return {(ID, word, options): reading}."""
    out = {}
    for path in (READINGS, SCAN_READINGS):
        if path.exists():
            with path.open(encoding="utf-8") as f:
                rows = [line.rstrip("\n").split("\t") for line in f][1:]
            out |= {(r[0], r[1], r[2]): r[3] for r in rows}
    return out


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folders", nargs="+", type=Path, help="directories with a judge.jsonl")


def work(args) -> None:
    """Run the command line of `adopt`."""
    from webster_1913.ask import read_done  # ask needs the steps, and those need this module

    if len(args.folders) < 2:
        sys.exit("give the answers of two models or more")
    answers = [read_done(folder / "judge.jsonl") for folder in args.folders]
    if not all(answers):
        sys.exit("one of the directories has no answers in judge.jsonl")
    # places may have been dropped since the models were asked
    known = {(r[0], r[3]) for r in read_table("stripped") if r[2] in ("choice", "reading")}
    rows = [r for r in adopted(answers) if r[:2] in known]
    with READINGS.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in [HEADER, *rows])
    print(f"written: {READINGS}; readings: {len(rows)}", file=sys.stderr)
