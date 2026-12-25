"""Command line entry point."""

import argparse
import random
import sys
from pathlib import Path

from webster_1913 import (
    adopt,
    align,
    ask,
    combine,
    fill,
    greek,
    langs,
    links,
    merge,
    patch,
    pron,
    pron_accents,
    pron_check,
    pron_form_table,
    pron_forms,
    pron_more,
    pron_rest,
    pron_table,
    queue,
    ranges,
    reading,
    scan,
    segment,
    sources,
    stripped,
    tsv,
)

# The steps of the extraction. Each reads the output of the ones before it.
STEPS = {
    "merge": (merge.main, "combine the editions: base.tsv, etym.tsv and heads.tsv"),
    "segment": (segment.main, "cut the etymologies into segments by role: segments.tsv"),
    "links": (links.main, "look up the headwords that etymologies refer to: links.tsv"),
    "align": (align.main, "list the differences between the editions word by word: diffs.tsv"),
    "combine": (combine.main, "combine the editions word by word: combined.tsv and review.tsv"),
    "greek": (
        greek.main,
        "turn the transliterated Greek into Greek letters: greek.tsv and converted.tsv",
    ),
    "stripped": (
        stripped.main,
        "complete them with #673 without its tags: stripped.tsv and repaired.tsv",
    ),
    "ranges": (ranges.main, "find the place of every etymology in #29765: ranges.tsv"),
    "patch": (patch.main, "write the patches for #29765 and their evidence: patches/"),
    "queue": (queue.main, "list the places that still have to be read: queue.tsv"),
    "scan": (scan.main, "find the etymologies on the pages of the scan: regions.tsv"),
    "crops": (ask.crops, "cut them out of the page images: work/scan/crops/ and work/scan/trial/"),
    "tsv": (tsv.main, "extract the tables from the patched #29765: work/tsv/"),
    "pron-places": (pron.places, "find the pronunciations on the pages: pron-places.tsv"),
    "pron-table": (
        pron_table.table,
        "join what was read with the headwords of #29765: work/analysis/pronunciations.tsv",
    ),
    "pron-accents": (
        pron_accents.table,
        "measure the heavy and light accents in the pictures: pron-accents.tsv",
    ),
    "pron-form-table": (
        pron_form_table.table,
        "the same for the inflected forms: work/analysis/pronunciations-forms.tsv",
    ),
    "pron-patch": (
        pron_table.write_patch,
        "write the patch with the pronunciations: patches/pronunciations.patch",
    ),
    "langs": (langs.main, "take out the Latin, Greek and German words: langs.tsv"),
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="webster-1913", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download the missing source texts, then verify them all")
    commands.add_parser("verify", help="check the source texts against the pinned hashes")
    for name, (_, text) in STEPS.items():
        commands.add_parser(name, help=text)
    command = commands.add_parser("apply", help="write a patched copy of #29765")
    command.add_argument("source", help="the text as downloaded, such as sources/pg29765.txt")
    command.add_argument("target", help="the file to write; it must not exist")
    which = command.add_mutually_exclusive_group()
    which.add_argument(
        "--editions-only", action="store_true", help="leave out what was read in the scan"
    )
    which.add_argument(
        "--no-corrections", action="store_true", help="fill in open words from the scan, no more"
    )
    which.add_argument(
        "--pronunciations", action="store_true", help="put in the pronunciations as well"
    )
    command = commands.add_parser("ask", help="ask an open model about the places of queue.tsv")
    ask.add_arguments(command)
    command = commands.add_parser(
        "adopt", help="adopt answers of `ask judge`: work/analysis/readings.tsv"
    )
    adopt.add_arguments(command)
    command = commands.add_parser(
        "fill", help="fill the open words from the scan: work/analysis/fills.tsv"
    )
    fill.add_arguments(command)
    command = commands.add_parser("pron-sheets", help="put pronunciations on sheets for a reader")
    pron.add_arguments(command)
    command = commands.add_parser(
        "pron-rest", help="find more of them with the text of GLM-OCR: pron-rest.tsv"
    )
    pron_rest.add_arguments(command)
    command = commands.add_parser(
        "pron-more", help="find those of the entries that pron-places leaves out: pron-more.tsv"
    )
    pron_more.add_arguments(command)
    command = commands.add_parser(
        "pron-forms", help="find those of inflected forms and run-on words: pron-forms.tsv"
    )
    pron_forms.add_arguments(command)
    command = commands.add_parser("pron-check", help="check what the reader wrote: checked.tsv")
    pron_check.add_arguments(command)
    command = commands.add_parser(
        "pages", help="cut the whole pages into pieces for an OCR model: work/scan/pages/"
    )
    command.add_argument(
        "--trial", type=int, default=0, help="this many pages: work/scan/pages-trial/"
    )
    command = commands.add_parser(
        "ocr-check", help="compare the output of `llm7shi ocr` with our text"
    )
    command.add_argument("folder", type=Path, help="the text files, named as the pictures")
    args = parser.parse_args()

    if args.command == "ask":
        ask.work(args)
        return
    if args.command == "pron-sheets":
        pron.work(args)
        return
    if args.command == "pron-rest":
        pron_rest.work(args)
        return
    if args.command == "pron-more":
        pron_more.work(args)
        return
    if args.command == "pron-forms":
        pron_forms.work(args)
        return
    if args.command == "pron-check":
        pron_check.work(args)
        return
    if args.command == "pages":
        numbers = list(range(scan.FIRST, scan.LAST))
        if args.trial:
            numbers = sorted(random.Random(1913).sample(numbers, args.trial))
        scan.cut_pages(numbers, scan.CROPS.parent / ("pages-trial" if args.trial else "pages"))
        return
    if args.command == "ocr-check":
        reading.check(args.folder)
        return
    if args.command == "adopt":
        adopt.work(args)
        return
    if args.command == "fill":
        fill.work(args)
        return
    if args.command == "apply":
        patches = 1 if args.editions_only else 2 if args.no_corrections else 3 + args.pronunciations
        patch.apply(args.source, args.target, patches)
        return

    if args.command in STEPS:
        STEPS[args.command][0]()
        return

    ebooks = [*sources.SPLIT, sources.SINGLE, sources.TAGGED]
    if args.command == "fetch":
        for ebook in ebooks:
            sources.fetch(ebook)
    results = {ebook: sources.verify(ebook) for ebook in ebooks}
    for ebook, result in results.items():
        print(f"#{ebook}: {result}")
    if any(result != "ok" for result in results.values()):
        sys.exit(1)
