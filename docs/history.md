# How it was made

The numbers, the rules and what was checked are in [PLAN.md](../PLAN.md). The scripts of all steps are here to show how it was
done. They are not needed to make the text, and part of what they read, such as the pictures, is not in the repository.

1. **Compare the editions.** Project Gutenberg has the dictionary as a single file, #29765, which is the base here, and in parts,
   #660 to #670. The first has lost the Greek, often with the English around it. The second has the English, and
   marks where the Greek is missing. An earlier state of it, #673, still has many accented vowels; only its text is used,
   without its tags. The etymologies were extracted and paired ([split.py](../src/webster_1913/split.py),
   [single.py](../src/webster_1913/single.py), [merge.py](../src/webster_1913/merge.py)), compared word by word
   ([align.py](../src/webster_1913/align.py)) and combined by rules ([combine.py](../src/webster_1913/combine.py),
   [stripped.py](../src/webster_1913/stripped.py)). What no rule decides was decided one by one. Greek words that were
   left in transliteration were written in Greek letters ([greek.py](../src/webster_1913/greek.py)).
   Result: [editions](../data/editions/).
2. **Fill in what no edition has.** The places were found on the pages of a scan and cut out
   ([scan.py](../src/webster_1913/scan.py)). Several models and an OCR program were tried on a sample; Claude Sonnet 5.6 then
   read them all, and Claude Opus 5.6 the difficult ones ([reading.py](../src/webster_1913/reading.py),
   [fill.py](../src/webster_1913/fill.py)). Result: [fills.tsv](../data/fills.tsv), [hand-fills.tsv](../data/hand-fills.tsv).
3. **Compare the known words with the print.** Where the reader saw something else than the text has, Claude Opus 5.6 looked at the
   picture again. Result: [print-corrections.tsv](../data/print-corrections.tsv); what was not corrected, and why, is in
   [print-kept.tsv](../data/print-kept.tsv) and [ocr-kept.tsv](../data/ocr-kept.tsv).
4. **Read the pronunciations.** Their places were found ([pron.py](../src/webster_1913/pron.py),
   [pron_more.py](../src/webster_1913/pron_more.py), [pron_forms.py](../src/webster_1913/pron_forms.py),
   [pron_rest.py](../src/webster_1913/pron_rest.py)), put on sheets, and read by Claude Sonnet 5.6 with
   [these instructions](../prompts/pronunciations.md).
5. **Check them.** By rules ([pron_check.py](../src/webster_1913/pron_check.py)), by measuring the ink of the accents
   ([pron_accents.py](../src/webster_1913/pron_accents.py)), and against the text of the OCR program. What looked wrong was
   read again by Claude Opus 5.6, which gave 3,561 of the readings. Result: [94,027 of headwords](../data/pronunciations/), 706 of them
   unknown, and [10,560 of other forms](../data/pronunciations-forms.tsv), 134 unknown.
6. **Put it together.** The etymologies are repaired ([repair.py](../src/webster_1913/repair.py)) and cut up
   ([tsv.py](../src/webster_1913/tsv.py)), and the files of the release are written ([jsonl.py](../src/webster_1913/jsonl.py)).

## The tables

The tables of `data/` name an entry by `head` and `n`, as the JSONL does; `etym` counts the etymologies of the entry, and `item` the
unknown words in the etymology. The columns are described in [repair.py](../src/webster_1913/repair.py),
[tsv.py](../src/webster_1913/tsv.py) and [jsonl.py](../src/webster_1913/jsonl.py).

To look something up in the scan: [pages.tsv](../data/pages.tsv) has the first entry with a pronunciation on each page. `image` is the number in
the name of the picture at the Internet Archive (`n118`). The page found in this way was right for more
than 98% of what was read, and for nearly all others it was the one before or after.

## Make it yourself

Requires [uv](https://docs.astral.sh/uv/). The other editions, the scan and the models are not needed.

```sh
sh scripts/build.sh    # download #29765, and make the text and the JSONL; about 2 minutes
sh scripts/release.sh  # pack them
```

The results are in `work/release/`. #29765 is pinned by its hash: if Project Gutenberg changes the text, `fetch` says so.

The text can also be made from #29765 and the JSONL alone, for example after a correction in the JSONL:

```sh
uv run webster-1913 restore webster-1913.jsonl pg29765.txt result.txt
```

Tests, some of which need the results of the build:

```sh
uv run python -m unittest discover -s tests
```
