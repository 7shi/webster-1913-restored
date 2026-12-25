# webster-1913-restored

Repairs the etymologies in the single-file Project Gutenberg edition of
*Webster's Revised Unabridged Dictionary* (1913), and extracts them as TSV.

Project Gutenberg has two editions of this dictionary:

| Edition | Ebooks | Etymologies |
| :--- | :--- | :--- |
| Single file | #29765 | Most Greek words are missing, often together with the English around them |
| Split | #660 to #670 | Greek is transliterated or marked as missing (`&?;`), and the English is intact, but some accented vowels are missing |

For example, *polygraph*:

```text
#29765  Gr. polygraphe.
#666    Gr. &?; writing much; poly`s much, many + &?; to write: cf. F. polygraphe.
```

An earlier state of the split edition, #673, still has many of the accented vowels; only its text is used,
without its tags. This project combines the editions, fills in what is missing from both, and will publish

1. patches for the single-file edition, and
2. TSV files of the etymologies, extracted from the patched text.

**Status:** both patches are written. The first repairs what the editions support. The second fills in what is missing
from all of them, as read in a scan of the printing of 1898. Nothing has been released. See [PLAN.md](PLAN.md).

## Usage

Requires [uv](https://docs.astral.sh/uv/). There are no other dependencies.

```sh
uv run webster-1913 fetch    # download the source texts into sources/ and verify them
uv run webster-1913 verify   # verify only
```

The extraction runs in steps, in this order. Each step reads the output of the previous ones, and
writes TSV files into `work/tables/`:

```sh
uv run webster-1913 merge    # base.tsv, etym.tsv, heads.tsv
uv run webster-1913 segment  # segments.tsv
uv run webster-1913 links    # links.tsv
uv run webster-1913 langs    # langs.tsv
uv run webster-1913 align    # diffs.tsv
uv run webster-1913 combine  # changes.tsv, review.tsv, combined.tsv
uv run webster-1913 greek    # greek.tsv, converted.tsv
uv run webster-1913 stripped # stripped.tsv, repaired.tsv
uv run webster-1913 ranges   # ranges.tsv
uv run webster-1913 patch    # patches/: editions.patch, scan.patch, print.patch, and a table of evidence for each
uv run webster-1913 queue    # queue.tsv
uv run webster-1913 tsv      # work/tsv/: the tables of the patched text
```

| File | Content |
| :--- | :--- |
| `base.tsv` | Etymologies, mainly from the split edition, beside their counterparts in #29765 |
| `etym.tsv` | ID and etymology only |
| `heads.tsv` | All headwords, with the IDs of their etymologies |
| `segments.tsv` | Etymologies cut by role: origin, composition, cognate, comparison, reference, note |
| `links.tsv` | Headwords that references, derivations and compositions point to, with all candidates |
| `langs.tsv` | Latin, Greek and German words, each marked as explicit, inherited, missing, and so on |
| `diffs.tsv` | Differences between the two editions, word by word, with their kind |
| `changes.tsv` | The decision for each difference: the rule, and the edition it was taken from |
| `review.tsv` | The differences that are still open, with their context |
| `combined.tsv` | The combined etymologies; undecided places keep the text of #29765 |
| `greek.tsv` | The transliterated Greek words, in Greek letters, with what looks wrong |
| `converted.tsv` | All etymologies after combining, with Greek letters |
| `stripped.tsv` | Words that differ in #673, an earlier state of the split edition, read without its tags |
| `repaired.tsv` | All etymologies, completed with #673: the text of the patch |
| `ranges.tsv` | The place of each etymology in the body of #29765 |
| `queue.tsv` | The places that still have to be read: `&?;`, doubtful Greek, and the like |

Differences that no rule decides are decided by reading, in `work/analysis/decisions.tsv`.
Readings of #673 that two models chose are in `work/analysis/readings.tsv`.
The words read in the scan are in `work/analysis/fills.tsv` and `work/analysis/hand-fills.tsv`, with the reader and the image.
Known words that were read differently are in `work/analysis/print-differences.tsv`. Each was compared with the picture: the
confirmed ones are in `work/analysis/print-corrections.tsv`, the others in `work/analysis/print-kept.tsv`, with the reason.
The corrections also have words on which two OCR texts of the scan agree against ours, each compared with the picture;
`work/analysis/ocr-kept.tsv` has those where the printings may differ.

## The patches

`patches/editions.patch` repairs the etymologies of #29765 with the text of the split edition, and
`patches/editions.tsv` has the evidence for each place. `patches/scan.patch` comes on top of it. It fills in
the words that no edition has, mostly Greek, as they are printed in *Webster's International Dictionary*
(1898). Language models read them on the page images; `patches/scan.tsv` gives the reader and the
image for each place. Only samples of these were checked.

`patches/print.patch` comes on top of the second. It corrects words that are not marked as unknown, but are printed
otherwise in that scan (`skanus`, printed `skauns`). Each was compared with the picture by a language model;
`patches/print.tsv` has the evidence. To write a copy with all three patches:

```sh
uv run webster-1913 apply sources/pg29765.txt pg29765-patched.txt
```

The command refuses a file whose body is not the one that the patch was made for, or that has been
patched already. `--editions-only` applies only the first patch, and `--no-corrections` the
first two. What is still unknown is written `&?;`; most
of it is in the supplement of 1913, which the scan does not have.

A position such as `66635952` is the ebook (`666`) followed by the line (`35952`), counted from the
line after the `*** START` marker. The columns and values are described at the top of each module in
`src/webster_1913/`.

## Pronunciations

The editions have lost most of the pronunciations. They were read from the same scan by language models and are in
`work/analysis/pronunciations.tsv`: 94,027 headwords with their line in #29765, the image and the reader. 706 are unknown (`?`).
`work/analysis/pronunciations-forms.tsv` has 10,560 more of inflected forms and other words inside the entries (`pl. Apses (-sĕz)`);
134 are unknown. The supplement is not included yet. Only a part was checked; an error rate of about 0.5% was
measured in samples of the headwords. The notation is described in `src/webster_1913/pron.py`: `(ăk-sĕs"sa+-ry̆)`.

The patch is not in the repository, as it is large. It is written from the two tables, and comes on top of the three others:

```sh
uv run webster-1913 pron-patch    # patches/pronunciations.patch
uv run webster-1913 apply --pronunciations sources/pg29765.txt pg29765-patched.txt
```

`pron-places` finds the pronunciations on the pages, `pron-sheets` puts them on pictures for a reader, `pron-check` checks
what was read, and `pron-table` and `pron-form-table` write the tables.
`pron-accents` measures the heavy and light accents in the pictures, to find those that are wrong.

## Tests

```sh
uv run python -m unittest discover -s tests
```

The checks in `tests/test_tables.py` are skipped until the source texts and the tables exist.
