# Plan

This file is meant to be enough to start work with no other context. Read it to the end before
changing anything. Keep it up to date: when a phase is finished or a decision is made, edit the
relevant section here.

## 1. Goal

1. Repair the etymologies of Gutenberg #29765 (the single-file edition of Webster 1913) by
   combining it with the split edition (#660 to #670), and publish the **repaired text**.
2. Extract **a JSONL file** from the repaired text: headwords, pronunciations, etymologies, their segments, their
   cross-references, and the Latin, Greek and German words in them.
3. The EJDict project (an English-Japanese dictionary, a separate repository) then imports a
   pinned version of the JSONL file. The import itself is **not** part of this project.

What EJDict needs in the end is the Latin (`L.`), Greek (`Gr.`) and German (`G.`) words that
Webster gives.

## 2. Status

| Phase | State |
| :--- | :--- |
| 0. Project skeleton, `fetch` and `verify` | done |
| 1. Port the extraction scripts | done |
| 2. Combine the two editions, first patch | done |
| 3. TSV from the patched text | done |
| 4. Fill in the Greek, second patch, and correct known words, third patch | done, except the supplement |
| Pronunciations from the scan | done, except the supplement |
| 5. Release | **next**: the files are made; the history is to be put in order, then published |

`git log` and `git status` show what has been committed.

## 3. Working rules

- Write everything in this repository in English: code, comments, documents, column names, and
  commit messages. Reply to the maintainer in Japanese.
- Commit only when the maintainer asks. Never push or publish without being asked.
- Run things with `uv run`.
- **Organize first, process later.** Keep Webster's text verbatim and make every derived row
  traceable to its source line. Do not rush to extract words.
- **This is not proofreading.** Restore what the printed book says. Do not drop or correct an
  etymology because modern scholarship disagrees with it.
- **Leave references as references.** Do not follow `See Bench` or an English component such as
  `Titanium + -ferous` in order to supply a language that the entry itself does not give.
- When candidates remain ambiguous, record all of them. Do not pick one silently.
- Do not restrict the data to words that are in EJDict.
- Where filled-in text may come from:
  - **Transcribed from a page image: anyone may do it**, Claude, a closed model or an open one. The printed
    book is in the public domain, and so is a faithful copy of it, like the text of #673 without its tags.
    It must be what the image shows; `data/pages.tsv` leads to the image.
  - Guessed without the image: do not adopt strings composed by Claude or a closed model, which may only
    judge and select. Those of an open model may be adopted if its license allows it.
- The maintainer runs all local LLM jobs. Do not call a local LLM; prepare the script, check it
  with a dry run, and hand over the command. Never set the temperature to 0 (it causes loops);
  use the server default together with a token limit.
- Do not put host names, IP addresses or personal data in the repository.
- Report counts exactly, and say which checks were run and which were only sampled.

## 4. Layout

There are two parts. The **build** makes the release from #29765 and `data/`. The **analysis** found out what is in `data/`. It is kept to show
the work. Its tables are in `work/analysis/` and `work/tables/`, only on the maintainer's machine; they name an etymology by an ID as `aam#1` and
have the reader and the image of each reading. `data/` was converted from them once (section 7, phase 5), and the steps of the
analysis do not write there.

| Path | In git | Content |
| :--- | :--- | :--- |
| `src/webster_1913/sources.py` | yes | Source texts: URLs, pinned hashes, fetch, verify |
| `src/webster_1913/cli.py` | yes | Command line entry point |
| `src/webster_1913/text.py`, `tables.py` | yes | Shared helpers: loading and paragraphs, TSV files |
| `src/webster_1913/split.py`, `single.py` | yes | Extraction from each edition |
| `src/webster_1913/merge.py`, `segment.py`, `links.py`, `langs.py` | yes | The steps, one subcommand each |
| `src/webster_1913/align.py`, `combine.py` | yes | Phase 2, steps 1 and 2: differences word by word, and the rules |
| `data/` | yes | The tables of the build, described in `repair.py`, `tsv.py` and `jsonl.py` |
| `src/webster_1913/repair.py` | yes | The build: puts the etymologies of `data/` into #29765 |
| `tests/` | yes | Unit tests, and `compare_baseline.py` for the regression check |
| `src/webster_1913/greek.py` | yes | The Greek transliteration: conversion and check (section 6) |
| `sources/pg*.txt` | no | The 13 source texts |
| `work/stripped/` | no | The text of #673 without tags, written by `stripped` |
| `work/analysis/decisions.tsv` | no | Decisions made by reading, applied by `combine` |
| `work/analysis/readings.tsv` | no | Readings chosen by two models, applied by `stripped` |
| `work/analysis/scan-readings.tsv` | no | Readings taken from page images of the scan, applied by `stripped` |
| `src/webster_1913/adopt.py` | yes | Phase 4: which answers of `ask judge` are adopted |
| `src/webster_1913/stripped.py` | yes | #673 without its tags, used to complete the etymologies (section 5) |
| `src/webster_1913/ranges.py` | yes | Phase 2, step 3: the place of each etymology in #29765 |
| `work/analysis/single-ranges.tsv` | no | The 42 corrected ranges of section 5, with lines of the body |
| `src/webster_1913/patch.py` | yes | Phase 2, steps 5 and 6: writing and applying the patch |
| `src/webster_1913/queue.py` | yes | The places that still have to be read, for phase 4 |
| `work/analysis/split-only.tsv` | no | Verdict on each etymology found only in the split edition (step 4) |
| `work/analysis/extra-places.tsv` | no | Places of #29765 that the extraction does not reach, with old and new text |
| `src/webster_1913/fill.py` | yes | Phase 4: filling the open words with what was read in the scan |
| `src/webster_1913/tsv.py` | yes | The build, from phase 3: extracts and analyses the etymologies of the repaired text |
| `src/webster_1913/ask.py` | yes | Phase 4: questions to an open model |
| `src/webster_1913/scan.py` | yes | Phase 4: finding the etymologies on the pages of the scan, and cutting them out |
| `src/webster_1913/reading.py` | yes | Phase 4: comparing the transcriptions with the etymologies |
| `scripts/ocr.sh` | yes | Phase 4: GLM-OCR on the pictures, and the comparison |
| `src/webster_1913/pron.py`, `pron_more.py`, `pron_forms.py`, `pron_rest.py`, `pron_check.py` | yes | Pronunciations: their places, the sheets for a reader, and the checks |
| `scripts/build.sh`, `scripts/release.sh`, `scripts/release/`, `CHANGELOG.md` | yes | Phase 5: make everything, and pack the files of the release |
| `README.md`, `docs/` | yes | The README is for those who want the files; `docs/history.md` tells how they were made, `docs/jsonl.md` describes the JSONL |
| `prompts/pronunciations.md` | yes | The instructions for the reader of the sheets |
| `work/pron/` | no | The sheets and what was read from them, one directory for each run |
| `work/analysis/trial-readings.tsv` | no | The open words of the trial, read from the pictures, to measure the readers |
| `sources/scan/` | no | PDF and `djvu.xml` of `webstersinternat00port`, from the Internet Archive |
| `work/scan/` | no | Word positions, and the pictures of the etymologies |
| `work/tsv/` | no | The tables of `tsv.py`, written by `export` |
| `work/answers/` | no | Answers of the models, one directory for each model and setting (`ask -o`) |
| `patches/` | no | The three patches for the etymologies and their evidence, written by `patch`; the one for the pronunciations, written by `pron-patch` |
| `src/webster_1913/jsonl.py` | yes | Phase 5: the JSONL, and the text made from it |
| `work/release/` | no | The files of the release |
| `src/webster_1913/pron_table.py` | yes | The table of the pronunciations, and the patch from it |
| `work/analysis/greek-suspects.tsv` | no | Transliterated words that look misprinted, found by reading |
| `work/tables/` | no | Output of the steps |
| `work/reference/scripts/` | no | Working scripts from EJDict, ported in phase 1 |
| `work/reference/baseline/` | no | Output of those scripts, for regression checks |
| `work/reference/webster-ranges.tsv` | no | 42 etymology ranges of #29765 decided by reading (section 5) |

`work/reference/` exists only on the maintainer's machine. Its origin is the EJDict repository,
branch `feat/etymology`, commit `9563b8b`, directory `tools/text-fixes/`; `webster-ranges.tsv`
is from commit `e2f65cc`. The branch is local, so if the directory is missing, ask the maintainer.

The reference scripts are commented in Japanese. They form a pipeline, run in this order (the
subcommands have the same names without `webster_`):

| Script | Reads | Writes |
| :--- | :--- | :--- |
| `webster_merge.py` | both editions | `base.tsv`, `etym.tsv`, `heads.tsv` |
| `webster_segment.py` | `etym.tsv` | `segments.tsv` |
| `webster_links.py` | `heads.tsv`, `segments.tsv`, split edition | `links.tsv` |
| `webster_langs.py` | `heads.tsv`, `segments.tsv` | `langs.tsv` |

`webster_extract.py` (split edition, now `split.py`), `webster_29765.py` (single file, now
`single.py`) and `webster_common.py` (now `text.py` and `tables.py`) are modules. `common.py` is from EJDict; only its `WORK` path is used.

## 5. The source texts

### Pinning

Gutenberg regenerates headers, so files differ between downloads while the text does not: two
copies of #29765 were found with different sizes and identical bodies. Hash and patch only the
**body**, the lines between the `*** START` and `*** END` markers. `sources.py` does this.

The baseline and `webster-ranges.tsv` use line numbers of the whole file; the package uses lines of
the body, where the line after the `*** START` marker is 1. To convert to a line of the body, subtract the
line number of the `*** START` marker: 26 for #663 and #665 to #668, 27 for #29765, and 30 for
the others.

### Single file, #29765

- An etymology is normally `Etym: [...]` after the headword. Lines are wrapped, with CRLF endings.
- Exceptions:
  - 4,849 have no closing bracket, usually where Greek was lost: `[NL., fr. Gr. (Bot.)`
  - 1,900 have no `Etym:`, only `[...]`, which looks the same as notes such as `[Obs.]`
  - 340 follow a sense number: `2. Etym: [...]`
  - some run over a paragraph break, with a spurious `Defn:` in the middle (*grove*, *ipomoea*)
  - some have two brackets, the first being a note on spelling or inflection (*mere*, *divine*)
- The end of an unclosed etymology is guessed from field labels such as `(Bot.)` and from the
  start of the definition. All such cases were read; the guess was wrong in the 42 cases listed in
  `webster-ranges.tsv` (columns: first line of the paragraph, spelling, etymology, or `-` if there
  is none). The reference scripts no longer use this table, because it does not affect their
  output, but **the patch needs it** to know which text to replace.
- **The word after `Gr.` is often not Greek.** The Greek and the text around it are gone, and what
  follows closes up: `Gr. polygraphe.` (French), `Gr. loving + truth.` (glosses), `Gr. laghu
  light` in *light* (Sanskrit).

### Split edition, #660 to #670

- Typed by MICRA, Inc. The header says that MICRA makes no proprietary claims on it, and that it
  may be considered public domain if the printed 1913 edition is.
- One paragraph per entry; the etymology is in `[...]` after the headword, pronunciation and part
  of speech. Brackets are almost always closed. New words of the supplement are in #670.
- `&?;` marks characters that were not typed: mostly Greek, sometimes others. It stands for a
  whole word or for a single letter (`&?;&?;&?;`). It contains a semicolon, so replace it with a
  placeholder before splitting on `;`.
- Greek that was typed is transliterated: see section 6.
- Vowels with a macron or breve are often **missing without a mark**: `ms` for *mūs*, `gelc` for
  *gelīc*. #29765 usually has the plain vowel (`mus`, `gelic`), or lacks it too.
- Three files are garbled throughout, as Windows-1252 bytes read in another encoding: cp852 in
  #661, Mac Roman in #663 and #666. `fix()` in `split.py` reverses this.
- Other noise: `||` at the start of wrapped lines, page marks such as `<! p. 2 !>` inside a
  paragraph, and `+ - oid` for `+ -oid` at line breaks.

### Tagged edition, #673

- An earlier state of the split edition (version 0.4 of 1996), in one file with tags and with codes such as
  `\'be` for ā. `fetch` downloads it; it has no `*** START` marker, so the whole file is hashed.
- Its header does not name the printing. It seems to be the same typing as the split edition, before the
  supplement was added, so its lack of a supplement does not make it the edition of 1898.
- It is the same dictionary: of 111,288 headword paragraphs in the main part of the split edition, 2,691
  have a headword that #673 lacks, and more than half of these are phrases. The 1913 supplement is missing.
- **Terms.** Its header says that the field marks `<...>` are copyrighted, that the entries are in the public
  domain, and "You are welcome to strip all the markup information". So `stripped` removes the tags
  and compares only the text. Do not copy the tags, or the divisions that they make, into the data. If they show
  a gap in the extraction, improve our own rules.
- It has the vowels with a macron that the split edition lost without a mark. It has no Greek beyond
  that of the split edition, and mostly less: `<?/` stands where that one has `&?;` or a transliteration.
- `stripped` finds 52,280 of the 55,164 etymologies and completes them word by word. It writes
  `repaired.tsv`, and a row in `stripped.tsv` for each word that a rule touched:

| Rule | Words | |
| :--- | ---: | :--- |
| macron | 2,339 | taken over: `tacen` is *tācen* |
| letter | 103 | taken over where a letter was lost without a mark: `dg` is *dāg* |
| hole | 85 | `&?;` put where #673 marks a loss that nothing showed: `bh` is `bh&?;` |
| filled | 22 | the letter for a `&?;` |
| confirmed | 452 | words of the weak rules (section 7, phase 2) that #673 has too |
| known | 356 | misprints of #673; nothing changes |
| reading | 84 | the reading that two models chose (69, `work/analysis/readings.tsv`) or that the scan has (15, `work/analysis/scan-readings.tsv`) |
| choice | 497 | nothing changes: both models kept the word, or their other reading was rejected |

  In 2,338 of the 2,339 words with a macron, the split edition had lost the letter, and the plain one
  came from #29765. Samples of each rule were read, not all words.

### Known results

Numbers of the baseline, for regression checks:

| File | Rows |
| :--- | ---: |
| `base.tsv`, `etym.tsv` | 55,172 (55,008 from the split edition, 164 only in #29765) |
| `heads.tsv` | 116,423 |
| `segments.tsv` | 90,567 |
| `links.tsv` | 41,692 |
| `langs.tsv` | 51,464 |

Comparison of the two editions, by etymology:

| Comparison | Rows |
| :--- | ---: |
| identical | 39,686 |
| only symbols or spaces differ | 3,071 |
| nearly identical | 3,002 |
| Greek, or its mark, in the split edition | 8,195 |
| very different | 573 |
| only in the split edition | 481 |
| only in #29765 | 164 |

Greek in the origin and composition segments: 1,890 entries are complete, 1,253 are partly
missing, and 5,409 are entirely missing.

## 6. Greek transliteration

Examples from the split edition: ``poly`s`` is πολύς, ``xanqo`s`` is ξανθός, ``sklhro`s`` is
σκληρός, `a"i^ma` is αἷμα, `"rei^n` is ῥεῖν, ``'odoy`s`` is ὀδούς, ``lagw`s`` is λαγώς.

- The accent follows its vowel: `` ` `` is acute, `^` is circumflex.
- The breathing precedes the vowel, and in a diphthong stands before the second one: `'` is
  smooth, `"` is rough.
- `q` is θ, `x` is ξ, `h` is η, `w` is ω, `y` is υ, `f` is φ, `ch` is χ. Final `s` is ς.

- A comma after a vowel is iota subscript (``'w,o`n`` is ᾠόν), and a colon is diaeresis
  (``'archai:ko`s`` is ἀρχαϊκός). A grave accent does not occur. Capitals are `CH` and `PS`.
- `th` before a vowel is a slip for `q` (``thermo`s`` is θερμός). 16 words have it.

The notation was inferred from examples and then checked: `greek` lists the 2,103 distinct words (5,261
occurrences) in `greek.tsv`, with what cannot be right in a Greek word. Of these, 1,990 have no problem,
16 only have `th`, and 97 are in doubt: 52 by the check, and 45 that Claude noticed when reading all
the words that had passed (`work/analysis/greek-suspects.tsv`). The latter are only those that were noticed.
Many of the 52 are not misprints, but words without an accent of their own, or remains of a quotation.
Doubtful words are not corrected without the page image.

## 7. Phases

### Phase 1: port the scripts (done)

The reference scripts are now the subcommands `merge`, `segment`, `links` and `langs`, which write to
`work/tables/`. The port was first run with the line numbers of the whole file, and all six files were
identical to the baseline after mapping the names. Only then were the positions switched to lines of
the body; with the baseline positions converted, there are still no differences. Since then, one
difference is intended: 21 etymologies that follow a note on inflection or usage in a second bracket
(`who`, `little`) are now read from there. `compare_baseline.py` names and leaves them out.

After any change to these modules, run the four commands in order (about one minute), and then:

- `uv run python tests/compare_baseline.py`: compares with the baseline. The mapping from the
  Japanese names to the English ones is in this script. The output is now meant to differ (see below);
  the script knows how many rows do. When that changes, read the differences (`--all`), explain them, and
  correct the numbers.
- `uv run python -m unittest discover -s tests`: the awkward cases of section 5, and checks of the
  generated tables.

Changes of the rules since the port, after a comparison with the tags of #673 had shown the gaps:

- `links`: references in parentheses (`tri- (see Tri-)`), with ordinals (`cf. 3d Bend`), in small letters, and
  after misprints (`Srr`, `Sf.`); a new role *derivation* for the English source (`From Compose.`, `A
  contraction of Belive.`). All 1,000 or so derivations were looked through while the rule was written; names of
  languages, persons and places were taken out, but some may be left.
- `langs`: `pref.`, `the root of` and the like are no longer part of the form, and remarks (`the same source
  as`) are not taken for forms.
- `split`: `Scot. hommelin.` and `Prov. E. scare scraggy.` are etymologies, `Canada` and `A child's word.` are
  not. 23 etymologies were found and 10 notes dropped; the patch and `queue.tsv` did not change.

Names: the columns are in `HEADERS` in `tables.py`, and the values are described in the docstring of
the module that writes them. In `links.tsv`, the ordinal of a reference is written `ordinal 2`, and
the parts of the qualifier are joined by `; `.

`match()` in `merge.py` breaks ties between equally similar etymologies by comparing line numbers as
text, as the reference script did. Switching to body lines did not change any pairing, but keep this
in mind if positions change again.

Meaning of the segments, agreed with the maintainer:

- An etymology is cut into segments, never inside parentheses or quotes; joined together they give
  back the original text exactly.
- *composition* is a clause with `+`. If the origin and the `+` are in one clause, the whole clause
  is *composition*.
- An etymology that begins with `Cf.` is *comparison*, even if an origin is mentioned inside it.
- Remarks in the middle of *cognate* and *comparison* segments are not split off.
- Latin and Greek words are taken only from *origin* and *composition*; German ones from any role.
- *inherited* means that there is no language label and the previous one was assumed to continue
  (`L. contemnere; con- + temnere`). It is a guess, so keep it distinct from *explicit*.

### Phase 2: combine the editions, first patch

Take what the editions agree on as it is, and combine the rest **word by word**, not entry by
entry: in one etymology the Greek may be better in one edition and the Old English in the other.

| Difference | Take |
| :--- | :--- |
| Greek and the text around it missing from #29765 | the split edition |
| Vowel missing from the split edition (`ms` against `mus`) | #29765 |
| Special letters (`edh` or `th\'d6` against `ð`, `Þ`) | the edition with the real letter |
| Misprints (`beaf` against `beef`) | a rule if one is safe, otherwise a list for review |
| Missing or doubtful in both | keep the mark; check against the scan |

Steps:

1. Align the words of each pair in `base.tsv`, and count the kinds of difference before writing
   any rule. Review samples of each kind with the maintainer.
2. Record for every changed word which edition, or which rule, it came from.
3. Find the exact range of each etymology in the body of #29765. The baseline gives no line for
   matched entries; `extract()` in `single.py` returns the IDs found at each paragraph.
   Identical etymologies of one spelling share an ID, so one ID can mean several places.
4. Decide with the maintainer what to do with etymologies that only the split edition has.
5. Write the patch, and a small `apply` command that verifies the body hash first. The patch must
   keep the header, CRLF endings and unrelated lines intact, and must touch etymologies only.
6. Check that applying it gives the expected body, and that applying it twice is refused.

Step 1 is done: `align` writes `work/tables/diffs.tsv`, with 19,108 differences in 14,498 of the 54,527
pairs. The kinds are defined in the docstring of `align.py`.

Step 2 is done as far as rules go: `combine` writes `changes.tsv` (the decision for each difference,
with its source and rule), `review.tsv` and `combined.tsv`. The maintainer agreed to these rules:

- the split edition: Greek, `&?;`, words broken off in #29765, ð and þ, unconverted codes
- #29765: words in which the split edition lacks only vowels
- root numbers are written `√269`, as printed
- where a letter must be missing from both editions without a mark, put `&?;` there (`lj&?;ga`), with
  the source `inferred`

What the rules left open was decided in `work/analysis/decisions.tsv` (1,963 rows: 5 stand for a whole
etymology). Claude read the differences in context and decided them with a default for each kind of
difference and exceptions where the context showed otherwise. Each row has a reason, often only that of
its kind. There was no second reading. Only texts of the two editions were chosen, or `&?;`
inserted. For 145 of them neither edition was right as it stands, or a letter had to be decoded; the
maintainer approved Claude's proposals (`mrsta` is written `mṛta`).

| Source | Differences |
| :--- | ---: |
| split | 15,321 |
| single | 2,779 |
| inferred | 657 |
| both (letters of both editions in one word) | 322 |
| **open** | **29** in 27 pairs |

The open ones keep the text of #29765 until the page images have been read (`review.tsv`, source `scan`
in the decisions).

The Greek is converted: `greek` writes `converted.tsv`, all 55,164 etymologies with Greek letters.
Doubtful words (section 6) are converted as they are written, and named in a column of that file (101
etymologies). A word stays transliterated if a character or the place of a mark is not in the
notation (``bak`tron``, ``mo^ros``). The untypical entities `&ocit;`, `&amc;` and `&onac;` stay too.

Step 3 is done: `ranges` writes `ranges.tsv`, with 54,734 places of 54,694 etymologies. Each place was
checked to give the text that the comparison used, except where `work/analysis/single-ranges.tsv` corrects it,
and no two places overlap. 4,844 places have no closing bracket, so the patch has to add one. In
*dumpy* the place covers only the first of two numbered parts, but `repaired.tsv` has both.

Step 4 is done. 470 etymologies seem to be only in the split edition. Claude looked up each of them in
#29765, and nearly all that belong to an entry there turned out to be there, unmarked, in the middle of
an entry, or at a headword spelled otherwise. `work/analysis/split-only.tsv` has a verdict for each:

| Verdict | Count | Meaning |
| :--- | ---: | :--- |
| absent | 222 | #29765 lacks the entry (206 are from the supplement, #670); nothing is inserted |
| present | 139 | stands in #29765, nothing to repair |
| note | 77 | not an etymology: a note on usage, or part of the definition |
| placed | 20 | stands in #29765 with damage, or is lost there; repaired through `extra-places.tsv` |
| paired | 12 | belongs to a headword spelled otherwise (`EPICARICAN` for *epicaridan*) |

Only *line* (v. t.) had no trace of its etymology. In six others the bracket was opened with nothing in
it, or only a few words were left.

#29765 also has 352 `Etym:` labels that the extraction does not reach (a second bracket, a sense, a
phrase). 307 have the same text in the split edition. The others were read, and those that can be
repaired are in `extra-places.tsv`. That file also protects places that the general rule would spoil:
in *foe* and *pyroxyle* the bracket was closed too early, and in *frampel* and *shackle* the etymology is
the second bracket.

Steps 5 and 6 are done. `patch` writes `patches/editions.patch` and `patches/editions.tsv`: 14,473 places
are changed, and the body grows from 973,878 to 978,720 lines, because lines are broken at 71
characters as before. `apply` writes a patched copy. Checked:

- the result has the expected hash, and GNU `patch` gives the same body
- a patched file and a changed body are refused
- header, footer and CRLF are the same; so are the words outside the etymologies, compared after a
  new extraction, except in the places of the data files
- all changed etymologies were found again by the extraction, except *chide* (a second bracket)

The rows of the evidence name the sources and rules of an etymology, not of each word; those are in
`changes.tsv`.

Weak points:

The first two were 857 words; #673 confirms or completes 792 of them, and the others are in `queue.tsv`.

- `vowel-lost-weak` (405): #29765 has a further vowel, but the word of the split edition looks complete.
- `cut-hole` (452): a hole is assumed if the consonants around the break occur in fewer than three
  other words. A sample of 120 was read and showed nothing implausible; the others were not read.
- Vowels missing from both editions, or in text that only the split edition has, are not marked
  (`Goth. blþ`). At least 79 words right after a language label have no vowel at all; the others have
  not been counted. They need the scan.
- In 3 etymologies the split edition was paired by another headword or a note, so that #29765 is kept
  with its gaps (`banister`, `stet`, `kin#2`; item `*` in the decisions). For `shackle` it
  is the other way round.

Found on the way:

- #29765 writes `edh` for ð (`veedhja` is *veðja*), and `th` or `p` for ð and þ. Some character
  codes were left unconverted (`\'eb`).
- #29765 writes letters with a dot below as the letter and `s` (`mrsta` is *mṛta*), and ȝ as `ý`. The
  split edition lacks both without a mark, or has an entity (`&rsdot;`).
- The split edition also marks a few untyped letters with `?` (`gr?n`).
- #29765 often breaks off a word at a special letter. In 408 of the single-cut words, the split
  edition has that letter (`kräfva` against `kr`). In 674 the next letter is a plain one. Many of
  these lack a vowel in the split edition as well, **without a mark** (`ljga` against `lj`: *ljūga*), so
  that neither edition is complete; others are only cut in #29765 (`limp` against `lim`).

Unresolved places keep `&?;`, so that the first patch contains only what the two editions support.

### Phase 3: TSV from the patched text (done)

This is how it was until phase 5. Now `tsv.py` is a part of `export`, and reads `data/unlabelled.tsv` in place of `split-only.tsv`.

`tsv` applies the patch in memory and extracts everything from the result, so that the patch and the
tables cannot disagree: `heads`, `etymologies`, `segments`, `links` and `langs` in `work/tsv/`. Two data
files only point at places: `work/analysis/split-only.tsv` names notes that are not etymologies, and etymologies
that stand in #29765 without `Etym:`. The kinds of `etymologies.tsv` are entry, sense, phrase and note
(see `tsv.py`). The IDs are numbered anew and do not match those of `work/tables/`.

`tests/compare_patched.py` looks up each of the 55,164 etymologies of phase 1, as repaired:

| Result | Count |
| :--- | ---: |
| found with the same text, or with other spaces | 54,836 |
| not in #29765 (absent in `split-only.tsv`) | 221 |
| notes that are not extracted | 75 |
| the entry has another ID, or the text of its counterpart (paired) | 23 |
| listed by the script | 9 |

The 9: in 4 of them the text differs between the editions (*guicowar*, *sear*); 4 stand in a phrase
or headword paragraph without `Etym:` (*congé d'élire*, *tabes dorsalis*, *jet d'eau*, *very's*); one is
only a root number (*skayles*).

113,521 headwords are extracted, against 116,402 in phase 1, which added those of the split edition.
In `langs.tsv` the numbers of etymologies hardly change: L 18,493 to 18,544, Gr 8,546 to 8,519, G 2,646 to
2,644. The Greek form is still missing in 10,550 rows; that is phase 4.

### Phase 4: fill in the Greek, second patch

**Changed:** the holes are to be read from the scan, not guessed. Cut each etymology out of the page image and let
a model transcribe the places that are open; do not start `ask run`, which sees only the text. Only the
places that are not in the scan, such as those of the supplement of 1913 (389 in 263 etymologies), are left
for guessing. The rest of this section, after the steps for the scan, was written before that.

1. `scan` finds the place of each etymology with the word positions of the OCR, and writes `regions.tsv`. Of
   8,649 (8,449 open, 200 intact as a test) it has a page for 8,643; 7,951 have a score of 1.1 or more. In
   60 open ones drawn at random and looked at, 56 pictures were right, 3 showed another entry
   (scores 0.36, 0.74, 1.19) and 1 was cut off; the cause of the last is corrected.
2. `ask read` shows the picture to a model, which transcribes the whole bracket. It is not shown our text. So
   the known words measure the model, and reveal a picture of the wrong entry. `--trial N` takes N intact and
   N open etymologies. It needs `pdftoppm`, and makes missing pictures first (about 2 pages a second).
3. The trial: 120 etymologies, 60 intact and 60 open. The open words (116 in 57 etymologies) were read from the
   pictures by Claude Opus 5.6 before Sonnet read them (`work/analysis/trial-readings.tsv`). Words right with all their marks:

   | Words | Number | GLM-OCR | Sonnet 5.6 | Sonnet 5.6, smaller |
   | :--- | ---: | ---: | ---: | ---: |
   | known, plain | 1,599 | 98.6% | 99.3% | 99.3% |
   | known, accented | 64 | 71.9% | 100% | 100% |
   | known, Greek | 87 | 49.4% | 96.6% | 97.7% |
   | open, Greek | 96 | 50.0% | 99.0% | 99.0% |
   | open, other | 20 | 55.0% | 100% | 100% |

   Several of the differences in the known words are mistakes of our text (`roht`, `Skt`). Sonnet ran as a subagent
   that saw only sheets of pictures and the headwords; "smaller" is 1.4 times the size of the scan instead
   of 2, and needs 40% fewer new tokens (84,000 for the 120). Both runs missed the same word, `ἐποποιΐα`, and
   reported it as unsure. All three wrong pictures (*trilogy*, *hydria*, *panchway*) were answered with `?`.
   The reference is by a Claude model too, so a mistake that both make would not show.
   GLM-OCR is not good enough to fill words. It serves to find wrong pictures.
4. The full run, **done**: subagents (Sonnet 5.6, five at a time) transcribed all pictures of open etymologies in 85
   batches of up to 100. They saw only the pictures and the headwords. In the last three runs (the batches 026 to
   085, 5,914 etymologies), 61 were answered with `?` and 34 were partial. Those, and the ones that the batches had
   left out by mistake (45), were read on the page by Claude Opus 5.6: `work/analysis/page-readings.tsv`.
5. `fill` aligns each transcription with our text, and only the words with a `&?;` take what is printed at their place:
   `work/analysis/fills.tsv`. Where the open word is mistyped as well (`sl&?;kra slouching` for `slōkr a slouching`),
   `work/analysis/hand-fills.tsv` says what stands there. The results:

   | Open words | Number |
   | :--- | ---: |
   | all | 15,041 |
   | filled from the transcription of Sonnet 5.6 | 14,242 |
   | filled from the reading of Opus 5.6 on the page | 289 |
   | filled or removed by hand | 125 |
   | left: in the supplement of 1913, which the scan does not have | 374 |
   | left: illegible in the scan, or printed otherwise | 11 |

6. `patch` writes the second patch, `patches/scan.patch`, on top of the first. 8,313 places change. The body has 361
   `&?;` left, of 17,044.

What was checked against the pictures, by Claude Opus 5.6:

- 52 etymologies drawn at random from the batches 006 to 055 (87 open words): one mistake, a Greek `Υ` for the letter `Y`
- 60 drawn at random from the batches 056 to 085 (108 open words): the letters were all right. `fill` had
  lost the hyphens at the end of a word (`ἀν-`); this is corrected
- all 176 etymologies whose open words the reader had marked as unsure: 8 corrections, in `work/analysis/page-readings.tsv`
- 26 with a spelling or an accent that differs from the usual form of the word: all are printed so (`χροά`, `φάγειν`)

The rest was not looked at. Reader and checker are both Claude models, so a mistake that both make would not show.
Odd forms are kept as they are printed (`χαρακτηφισμός`).

**The known words, done:** 1,079 known words were read otherwise than they stand in our text (`skanus`, printed
`skauns`): `work/analysis/print-differences.tsv`. Claude Opus 5.6 compared all of them with the pictures.

- 1,050 are printed as they were read. With 14 broken words that the comparison had not shown (`w,ὄν` for `ᾠόν`), they
  are in `work/analysis/print-corrections.tsv` (1,056 rows, 845 etymologies)
- 29 stay as they are, with the reason in `work/analysis/print-kept.tsv`: 13 are divided at the hyphen at the end of a line, 10
  were misread or are of another entry, 5 have another wording in our text, which may be a change between the
  printings (`Probably`, printed `Perhaps`), and 1 is a mistake of the print
- `patch` writes them as a third patch, `patches/print.patch`: 843 places. Two etymologies have none: `fluke` is not in
  #29765, and `foe` has a place only for its second half
- one word of the second patch was wrong and is open again: `nototherium` comes from `the south` in our text, but
  from `νῶτον the back` in the scan

Only the etymologies that had an open word were read. Lost letters without a mark remained in the others (`foeman`: `AS.
fhman`).

**The other etymologies, compared with two OCR texts, done:** 38,570 etymologies of the main part that no reader had seen
were compared with the OCR text of the scan and with the GLM-OCR text of the page; 37,243 were found there with at
least 60% of their words. The two programs are independent, so a word is a candidate where both have the same letters and
ours has others. Marks are ignored, since both lose them. Of the 1,150 candidates that the OCR text of the scan alone had given,
GLM-OCR confirms 660 and has our word in 452.

2,100 words were cut out and compared with the picture by Claude Opus 5.6 (`deprecate`: `to avert by player`, printed
`prayer`). 1,871 are corrected, the marks taken from the picture. The other 229 stay: line breaks, damaged print,
words of another entry, and 20 with another wording. 16 of these are in `work/analysis/ocr-kept.tsv`, as they may be a change
between the printings (`impugn`: `in on, against`, printed `pref. im- not`). Also corrected from the picture:

- 21 words that were passed over at first, most of them a second mistake in the same etymology
- `lst` for `1st`: all 16 that are left in the main part. Three in the supplement stay (`brilliantine`,
  `cassette`, `dégagé`), since the scan does not have it
- three words with unknown codes: `côté` (`cottise`), `kawānch` (`cowhage`), `krōkr` (`crook`)

These are 1,895 more rows in `work/analysis/print-corrections.tsv`, now 2,951 in 2,581 etymologies, and the third patch has 2,574
places. Seven etymologies have no place for a correction, or only for a part: `fluke`, `foe`, `frampel`, `oat`, `sear`, `sirup`, `toss`.
A second run of the comparison finds only words that were judged before, and 11 others that are right as they stand.

Not found this way: a word that only one of the programs read right, lost marks (`e` for `ē`), Greek, 1,327 etymologies that
were not found well enough, and short references such as `See lst Gob`.

The maintainer has run GLM-OCR on the whole pages (`sh scripts/ocr.sh pages`), each column cut into 4 pieces: all
20,172 pieces have a text, in `work/answers/glm-ocr-pages/`. In a trial of 20 pages the definitions were good, but only 74% of the Greek words, and the marks of the
pronunciation were unreliable. All editions have lost most of the pronunciations; in #673, 86,309 of 109,850 are only
`(?)` or `(#)`. See *Pronunciations* below.

```sh
uv run webster-1913 scan
uv run webster-1913 ask read --trial 60 -m MODEL
```

An OCR model such as GLM-OCR takes no instructions. It reads the whole picture, and `ocr-check` takes the
bracket that fits our text best:

```sh
uv run webster-1913 crops    # all the pictures, once
sh scripts/ocr.sh trial           # the 120 of the trial
sh scripts/ocr.sh crops           # all
```

**The pictures are not published.** Anyone can cut them out of the PDF again. The evidence for a reading is
the number of the image, counted from 0 as in `page/nNNN.jpg` of the Internet Archive; it is page NNN + 1 of
the PDF. The README has to say where the PDF and `djvu.xml` come from, with their hashes, before the release.

The pictures are PNG, cut without loss from the PDF. The PDF itself is compressed: the letters are a 1-bit mask
of 350 ppi (JBIG2). Three places looked the same as in the JPEG of the page from the Internet Archive. For
a mark that stays doubtful, look at the page image of the Internet Archive.

Agreed with the maintainer: reading the data and correcting it is left to an **open model**, which the
maintainer runs. Claude prepares the input and the script, and checks the answers mechanically. This
includes the weak rules of phase 2. The input is `work/tables/queue.tsv`, written by `queue`:

| Kind | Places | Meaning |
| :--- | ---: | :--- |
| hole | 15,041 | a word with `&?;` in it, or a missing word |
| weak | 65 | decided by `vowel-lost-weak` or `cut-hole`, and not confirmed by #673 |
| greek | 110 | Greek that is probably misprinted |
| vowel | 29 | no vowel in the word after a language label |
| scan | 29 | neither edition could be chosen |

The first patch contains the weak ones as the rules decided them.

Keep this as a separate patch, with the evidence recorded for each word (model, or scan), because
it is less certain than the first.

The script is `ask`; it uses `llm7shi`, and the model is named with a vendor prefix (`ollama:NAME`,
`llama.cpp:NAME`, `openai:NAME@URL`). First `ask measure` for each model, then `ask judge`, then
`ask run` with the best one, or with two to compare them:

```sh
uv run webster-1913 ask measure -m MODEL
uv run webster-1913 ask judge -m MODEL
uv run webster-1913 ask run -m MODEL
```

`measure` hides Greek words, special letters and vowels in 300 etymologies that are intact, and reports
how many come back. An interrupted run goes on where it stopped, `--max-tokens` limits the tokens of a
run, `-o` sets the directory of the answers, and `--dry-run` shows the questions. The answers are only
checked for their form there.

The answers of the models stay in `work/` and are not committed. Only the final result is: the outputs
compared and put in order, one row for each adopted answer with its model, in a file under `data/`.

`judge` is done. It showed 589 open words of `stripped.tsv` one by one, with the readings to choose from.
deepseek-v4.1-flash-1214 and mistral-5-flash agreed on another reading in 82 places. `adopt` takes 66 of them
(69 words), those that only add a lost letter, a mark or a `&?;`. The others contradict the letters that
stand here. Seven of those were looked up in the text of the scan, and in **all seven the models were
wrong together** (`canfora`, `hadok`, `hongien`, `augmented`, `slick`, `fimfzuc`, `kauf` are printed). So
the agreement of two models is no proof; compare with the scan where its text can be read.

The models disagreed in 40 places. These were looked up in the scan, in its text or on the page images:

| Printed | Places |
| :--- | ---: |
| the word that stood here | 23 |
| the other reading, chosen by deepseek | 9 |
| the other reading, chosen by mistral | 3 |
| neither (`hājjī`, `khshatrapāvan`) | 2 |
| not found, or not in the main part (*lieutenant*, *reave*, *wigwag*) | 3 |

The 14 words that change, and `yĕhōvih` in the same entry, which both models had left as `yêhovih`, are in
`work/analysis/scan-readings.tsv` as they are printed, with the image. The images are sharp enough to read macrons, dots
below and ȝ. The page index of the OCR text is one ahead of the image number (entry 938 is `n937`).

Measured with 300 etymologies before #673 was used (exact words, letters, vowels):
deepseek-v4.1-flash-1214 89%, 92%, 92%; mistral-5-flash 83%, 78%, 79%; where both give the same answer, 96%,
96%, 98% of these are right. The text now has more macrons, so `measure` draws other etymologies than then.

`run` was never started; the scan replaced it.

Rules agreed for this:

- Ask a local model to fill only the `&?;` holes. Give it the headword, the etymology verbatim, and
  the gloss after each hole. It must not rewrite anything else.
- Check mechanically: one answer per hole, Greek letters only, and the letter count where one mark
  stands for one letter.
- Measure first. Hide the Greek in entries where it survives, and compare the answers with it.
  Report the accuracy per model before running the full set.
- Send disagreements and doubtful answers to the scan.

Scans on archive.org:

- `webstersinternat00port` is the International edition dated 1898: public, 350 ppi, 2,210 images,
  sharp enough to read breathings and accents. Single pages are at
  `https://archive.org/download/webstersinternat00port/page/n1227.jpg` (about 2.4 MB; this one has
  *polygraph*). It is **not** the 1913 printing, but both have the main part of the revision of 1890. Of
  1,500 passages from the main part of the split edition, 74.2% are in its OCR text letter by letter (40
  letters each, so misread letters count as absent), and 0.8% of 1,500 from the supplement of 1913. Of
  3,105 definitions of #673 found there, 2,988 stand on the page that #673 gives. So the main part seems to
  be printed from the same setting; small corrections before 1913 are possible. Words of the supplement
  cannot be checked in it.
- To find the page of a word, use `webstersinternat00port_hocr_searchtext.txt.gz` with
  `webstersinternat00port_hocr_pageindex.json.gz` from the same item (14 MB together).
- The actual 1913 edition, `rbanms.webstersrevisedu0000noah`, is restricted to lending and returns
  403. Do not try to get around that.
- Tesseract with `-l eng+grc --psm 1` read πολυγράφος, πολύς and γράφειν correctly, accents
  included, but also misread γραμμή as Ὑραμμή. Confirm against a cropped image.

### Pronunciations

All editions have lost most of the pronunciations. #673 still has the brackets, nearly all as `(?)` or `(#)`: 85,405
at headwords, and 8,622 that `pron-more` finds (*Entries with several headwords* below). The result is
`work/analysis/pronunciations.tsv`, and a patch separate from those of the etymologies. Those of inflected forms
(`[pl. Apses (-sĕz)]`) are in `work/analysis/pronunciations-forms.tsv` (*Pronunciations inside the entries* below). Not included
yet are those of the supplement.

1. `pron-places` finds the brackets in the OCR text of the scan by the order of the headwords, and refuses one that
   fits another headword nearby better, or that is plainly a remark (`(Horse Racing)`, `(277)`, the name of a species):
   81,559 have a place.
2. `pron-sheets NAME [FIRST [LAST]]` puts them on pictures, 50 on each, without the headwords.
3. A reader (Sonnet 5.6 as a subagent) transcribes them by `prompts/pronunciations.md`, 8 to 10 sheets each, to
   `out-N.tsv` in the same directory.
4. `pron-check NAME` writes them all in the same way, takes the weight of the accents from the headword, and flags
   what has to be looked at again.

Trial with 2,000 brackets from 100 images drawn at random (40 sheets, five readers): of 200 read again without
seeing the answers, one was wrong, an italic e taken for an upright one. 15 strips were not read, mostly because they do
not show a pronunciation. The checks flagged 74; among them were 19 pronunciations of another word. Three
more of these had no flag. With the places as they are found now, 3 of the 22 are left. These numbers do not say how many
other wrong places there are.

The full run went in parts of about 10,000, `run-01` to `run-08` (images 118 to 1798), and is complete: 81,558 strips,
of which 2,138 have a flag; 412 of these were not read, mostly because the bracket is a remark or the print is faded.
1,923 strips had been read from the same place (the same box, not only the same image) in the trial. The pictures of those
that were read differently show ten errors of the full run without a flag, about 0.5%, not counting what both readings have
wrong. Two of the ten are a crossed th taken for a plain one; the instructions now say how to tell them apart, but `run-01`
to `run-04` and the first 50 sheets of `run-05` were read before. All 963 strips there with a plain th were looked at again,
enlarged: 20 have a crossed th. A wrong place can also go without a flag: Ubiquarian had the pronunciation of Ubication, two
entries that begin alike.

The places of 41 strips of `run-01` changed with the later choice of the brackets. Two have no place any more; the other 39
were read again: 36 show a pronunciation, three the name of a species.

All flagged strips were then compared with the pictures. Of the 2,138, 1,144 stay as they were read and 994 are
corrected; so are 207 without a flag. All 1,201 corrections are in `work/pron/fixes.tsv` with the old reading, the new
one and the reason; the files of the readers stay as they are. A `?` as the new reading means that the pronunciation is
not known: 450 entries, of which 34 have a faded or damaged print, and nearly all others a wrong place: a remark, or the
pronunciation of a word nearby or of an inflected form.

- The most frequent error, 537 corrections, is the weight of the accents. `pron-check` takes it from the headword, which
  does not help in a second pronunciation (`or ...`), in a French one, or where the headword of #29765 has the wrong
  weight; there light accents had become heavy. The print shows the difference clearly. For this reason 270 strips
  without a flag, with two or more heavy accents in one pronunciation, were looked at too: 174 were wrong. The others are
  mostly compounds, which are printed with two heavy accents.
- What looks like a mistake but is printed so was kept (`-ĭc` for `-ĭk`, `ẽ` and `ê`, a plain vowel without its mark).
- A strip without a flag and with a single accent was not looked at again, so the 0.5% above still applies to the rest.

The brackets without a place and the entries with `?` that are not faded, together 4,260, were then looked for with
the GLM-OCR text. `pron-rest NAME` pairs its headwords and brackets with the entries in the order of the headwords,
between two places that are known, and takes the place on the image from the words around that both texts have. The
marks in the GLM-OCR text are unreliable, so only the place is used. 3,286 got a place (`run-09`, 66 sheets) and were
read by Sonnet 5.6, five readers. The check flagged 390, of which 175 were not read, mostly remarks or pieces of text.
All flagged ones were compared with the pictures, most of the wrong places with the lines around. 42 without a flag
are unlike the GLM-OCR text; nearly all are plain errors of GLM-OCR, and only the three doubtful ones were looked at.
139 are corrected or were read from the lines around, 105 stay unknown (92 a wrong place, 9 faded, 4 with only a
reference such as `(277)` in print). They are in `work/pron/run-09/fixes.tsv`, which comes after `work/pron/fixes.tsv`
where both have an entry. A `new` of `?` means unknown here too.

Of the strips of `run-09` without a flag, 100 drawn at random were compared with the lines of the print, headword included:
all are right. So 3,181 more pronunciations are known. 1,116 of the 85,405 were still unknown then: 974 without a place, the 105
above, the 34 faded ones of the runs before, and 3 with a place that no run has read (`Berry`, `Bryony`, `Bryophyta`).

The OCR text of the scan has traces of most of these: for 582 a bracket that belongs to no entry yet stands after the
headword (306) or after one spelled much like it (276, some of them other words). The Gutenberg texts have only fragments:
10 of the headwords have a pronunciation with codes and without a `?` in the split edition.

These 582 were cut with the whole printed line (`run-10`, 15 sheets) and read by Claude Opus 5.6. A reading was only taken
where the headword and the definition of the line are those of the entry: 391 are read, 191 stay unknown (167 a wrong
place, mostly a homonym, an inflected form or a remark, 23 faded or damaged, 1 with only a reference). 105 are the ending
`-man` alone, which the print has both as `(-m_a_n)` (92) and as `(-măn)` (13); these (two of them by the plural beside
it) and the brackets with doubtful accents were read again enlarged. Without the marks 344 of the 391 have the letters of the GLM-OCR text. In the other 47
that text is wrong or has another word, and the reading was kept. The readings are in `work/pron/run-10/fixes.tsv`, which
comes after that of `run-09`. **725 of the 85,405 were still unknown then.**

- `Portman` is printed `(-mău)`, for `(-măn)`; it was kept as printed.

- Several headwords of #29765 are misprints, which look like a wrong place: `Dential` is Dentinal in print, `Exogium`
  Exodium, `Snatch` (the handle of a scythe) Snath, `Loyally` (n.) Loyalty. The definition tells; the reading was kept.
- The reader of these sheets writes the heavy and the light accents apart, and `pron-check --weights` keeps them so. It
  flags a weight that is not that of the headword.
- `pron-check` took away the hyphen at the end of a part, as in `(kount"-)`. This is corrected; it changed 187 of the
  pronunciations of `run-01` to `run-08`, in nothing but that hyphen and, in two, the weight of an accent.

**The table and the patch:** `pron-table` joins the readings with the headwords of #29765, by their order, the part
of speech and the beginning of the text, and writes `work/analysis/pronunciations.tsv`. The numbers here are those of the first
table, without the entries with several headwords. 85,342 of the 85,405 have a line there;
84,680 have a pronunciation, 84,622 both. 699 of the headwords are spelled otherwise in the two editions, mostly by a misprint of
#673 (`Dri"mays`, `Drimys`). Of these the 45 with the least likeness of the text and 40 others drawn at random were looked at: all
are right. `pron-patch` writes `patches/pronunciations.patch` (19 MB) from that table; it comes on top of the three others. It is not in
git, since the table gives it at any time.

Two checks of the readings came out of this:

- #29765 still has letters of about 4,000 brackets (`Crypt"al (-al)`). They were compared with the consonants of our
  readings. All real differences were looked at: seven had the pronunciation of a word nearby (`Cryptal` that of
  Cryptic), without a flag. This is about 0.2%; elsewhere nothing shows such errors.
- 15 pronunciations had the same thing twice (`ĭn"dōrz` or ĭn"dōrz``, printed `ĭn"dōrz` or ĭn`dōrz"`). The accents of `run-01` to `run-08`
  were taken from the headword, which is wrong for many second pronunciations. All 608 where this can
  happen were compared with the picture: 281 are corrected.

These 288 corrections are in `work/pron/run-11/fixes.tsv`. Most rows of the table say
Claude Sonnet 5.6 as the reader, the corrected ones Claude Opus 5.6.

**Entries with several headwords, or without a part of speech:** `pron-more` finds 8,622 brackets of 5,845 entries:
3,276 with several headwords (`Au*ric"u*late (?), Au*ric"u*la`ted (?), a.`) and 2,569 with one that no part of speech
follows (`Sea" law"yer (?).`). If only the last headword has a bracket, it holds for all of them. 8,361 had a place on
the scan (`run-12`, 168 sheets, read by Sonnet 5.6, ten readers).

- The 724 with a flag or with a box that overlaps another were compared with the pictures. The 261 without a place
  were read from the lines of the print. The other 7,637 were not looked at one by one.
  The corrections are in `work/pron/run-12/fixes.tsv`. 8 of the 8,622 are unknown; most of them have no pronunciation in print.
- An entry goes to one line of #29765 as a whole. If the lines between the neighbours have none, certain headwords a little
  further away are taken, also in another order (`Con"go, Con"gou`).

**Brackets given to a neighbour:** this work showed that some brackets belong to another entry without a flag: those of equal
headwords were interchanged, or an entry had the bracket of a neighbour or of an inflected form. The first table had this too. Four
checks over all 94,027 looked for it: the order of the places on the page, equal readings at neighbours, the last sound
against the last letter with the number of syllables, and whether a reading fits a neighbour's headword better than its own.
The checks were scripts for this one time and are not in git. What looked suspicious was compared with the pictures. 392 are corrected (285 of the first table, 107 of the new ones): 160
interchanged between equal headwords, 232 read again from the picture. They are in `work/pron/run-13/fixes.tsv`. The checks cannot see a wrong bracket that fits the headword, such as that of a homograph in the right order.

**Pronunciations inside the entries, done:** `pron-forms` finds 10,579 more brackets of #673 that stand
after those of the headwords: 9,974 of inflected forms (`[imp. & p. p. Abased (#)]`, `pl. -ties (#)`), 390 of run-on words
(`-- Fun`gi*ci"dal (#), n.`) and 215 others, such as terms (`Genius loci (&?;)`). They are looked for only between the
headword of the entry and the next headword that is spelled otherwise. 10,360 were on the 208 sheets of
`run-15`, read by ten subagents (Claude Sonnet 5.6). 34 brackets were found only afterwards (the second plural in
`pl. L. Auriculæ (#), E. Auriculas (#)`) and were read by Claude Opus 5.6.

- The readings were compared with the pronunciation of the headword and with the last letters of the form. All that did not
  fit, the 75 unread, and the 116 with a place from GLM-OCR were compared with the pictures.
- The readers mixed up the heavy and the light accent, mostly in `-ā`tĕd`. So the thickness of the accents was measured in the
  pictures: there are two groups, about 2.3 and 4.0 pixels. 2,783 of 3,082 forms with accents could be measured. Close to
  the border (3.0 to 3.3), or where the result did not fit the headword but the reading did, the picture was looked at.
- 446 rows are not as the first reader had them: 233 accents, 90 had no place, 46 a wrong place, 32 were not on a
  sheet, 22 misread, 17 unread, 6 damaged. They are in `work/pron/run-15/fixes.tsv`.
- 120 of the others were drawn at random and compared with the pictures: none of the 118 that were large enough to
  read was wrong. The weight of the accents was not judged there.

`pron-form-table` writes `work/analysis/pronunciations-forms.tsv`: 10,560 rows (19 remarks such as `To break (one) all up` are left
out), 10,426 with a pronunciation, 134 unknown. 10,465 have a line in #29765, 10,345 both. Of the unknown ones many have no
pronunciation in print. `pron-patch` puts them into the text as well. After a form less is removed than after a headword:
`Sat (Sate, archaic)` keeps its bracket. For all words of the patch the letters before them were compared, and are alike before and after the
three patches for the etymologies.

This found more errors in the table: headwords that had the bracket of an inflected form (`Hang` that of Hung, `Forgive` that of
Forgiven). 107 were found by the abbreviation before the word (`p. p.`, `pl.`), and few more by the word before the bracket.
Many have the right pronunciation all the same. Verbs in -ate with the vowel of the adjective, or the reverse, were looked
at too (28). 51 are corrected in `work/pron/run-14/fixes.tsv`: 40 a wrong place, 10 misread (`-āt` for
`-a+t`), 1 faded. 7 more were found when the forms were read (`Eat` had the `(ĕt)` of the past tense) and are in
`work/pron/run-16/fixes.tsv`. 42 headwords have the place of a verb form of the same spelling, but their
pronunciation is right.

**Heavy and light accents of the headwords:** `pron-check` took the weights of `run-01` to `run-08` from the headword of the
text, so where the headword has them wrong the table had them wrong too, and no comparison with the headword could show
it. A trial with 1,000 headwords found 6 errors in 841 that could be measured (0.7%). So `pron-accents` measures the ink of
the accents in the pictures (about 2.5 light, 4 heavy), without a model:

- 67,343 headwords with accents, read by the first readers. 56,330 agree with the table, 1,306 differ, 2,500 are between the
  two, 7,207 could not be measured.
- The measures were then adjusted to the page and to the thickness of the letters. In 786 words, not counting those with a
  single accent and the whole pronunciation in the bracket, an accent was more likely of the other weight. All 786 were looked
  at by Claude Opus 5.6, enlarged and next to a heavy and a light accent of the same page.
- 350 are corrected in `work/pron/run-17/fixes.tsv`: only those where the picture shows it clearly. In
  the others the table is right, or the accent is faded, broken or touches a letter, and the table was left as it was.
- As printed also where it looks odd: `Keystone` and `Salal-berry` have two light accents.
- Not checked: the 7,207 that could not be measured, and those between the two that were not among the 786. Some errors
  will be left there.

**Comparison with the GLM-OCR text:** the readings of Sonnet 5.6 that were not corrected before (90,442 headwords and 9,993
forms) were compared with the bracket at the same word in the GLM-OCR text of the page. Only the letters were compared,
since the marks there are unreliable. The scripts were for this one time and are not in git.

- 96,422 have the same letters. In 822 more GLM-OCR differs, but the other OCR text of the scan agrees with the table;
  these were not looked at.
- 1,124 differ without such support, and 2,067 have no bracket that fits in the GLM-OCR text. These 3,191 were compared with the
  pictures by Claude Opus 5.6, small first, the doubtful ones enlarged.
- 10 were wrong: 6 of the 1,124 and 4 of the 2,067. 9 headwords are corrected in `work/pron/run-18/fixes.tsv`, which
  comes last, and 1 form in `work/pron/run-15/fixes.tsv`. 5 have a wrong or an added letter, 5 only a wrong mark (`-lĭn` for `-līn`).
- As printed: some have `u` for `n`, a letter upside down: `Slang (slăug)`, `Tangental (tău-…)`, `Reunition (-uĭsh…)`.
  In `Pot-valiant` the closing bracket is effaced and left out.
- Not checked: the marks of the 97,244 others. The 4 wrong marks in 2,067 would make about 200 (50 to 500) in them, if the
  rate is the same; most of the 2,067 are short, so it may be higher.

**State of the table:** 94,027 brackets (85,405 and 8,622). 93,321 have a pronunciation, 706 are unknown. 93,934 have a
line in #29765, 93,233 both. The patch has 20 MB. Without a line are single letters and headwords that
are damaged or misprinted in one of the editions, many of them with œ.

### Phase 5: release

The release has two files, each in a zip: the whole text for readers, and a JSONL with the headwords, pronunciations and
etymologies for programs. Diffs are of no use to most people, so the patches are not published.

- **The tables of `data/`** have one way to name an entry, that of the JSONL: `head` and `n`, the number among the entries with the same
  headword; then `etym`, the number of the etymology in the entry, and in `fills.tsv` `item`, the number of the unknown word. The analysis had
  two sorts of IDs (`work/tables/` and `work/tsv/`), which looked alike and were not the same.
- They were converted by a script for this one time, which is not in git. The release made from them was the same as before, byte by byte.
- `editions/` has only the pieces that the comparison of the editions changed: 18,365 rows. `fills.tsv` has 14,531 rows: one of an entry that
  #29765 lacks (*pack*) is left out, and one is there twice, since *kinesipathy* has two entries. `print-corrections.tsv` had 2,947: four of 2,951 are left out
  (*fluke*, twice, and *oat*, which #29765 lacks, and one for a second form of *sirup*).
- **Left out:** the reader (the numbers are in `docs/history.md`), the image, the line, and all tables that only served the comparison. `pages.tsv` replaces the
  image: derived from it, the image was right for 93,257 of 93,458 headwords, 10,319 of 10,370 other forms, and about 98% of the fills.
- 93 headwords and 95 forms with a pronunciation in #673 have no place in #29765. Their `n` is `-`.
- `unlabelled.tsv` has the 24 etymologies without a label that the rules do not find, among them *sear* and *skayles*, and one note.
- `jsonl.py` writes both files (`export`). The same etymology at two places is given twice, so there are 55,230 against 55,152 in `etymologies.tsv`.
- The text of the release is made from the JSONL and #29765 alone (`restore`), and its etymologies are compared with those of
  the text of `repair.py`: all words are the same. So nothing is missing in the JSONL.
- 15,895 etymologies have the old text (`was`), 87 of them also `now`, where the brackets are not as usual. In 10
  entries a pronunciation belongs to a later occurrence of the word (`skip`).
- 126 references name a sense (`See Great, 10`); the number is kept as `sense`.

The conversion showed that six readings had never reached the text, because the etymology there was not the one that the analysis
had in mind: *orgies* (`ὄργια`, `ἔργον`), *foe* (`fāh`), *frampel* (`ffromfol`), *sear* (`sorēn`) and *toss* (`tos a`, printed so,
where the table had `tos`). They were put in afterwards, and nothing else in the release changed.

Three more corrections had lost an `a` that was run together with the word before: `filum a thread` (*filigrain*), `fiche a peg`
(*fish*, n.) and `huck a hook` (*huckle*). They were found by looking for corrections that only drop a short word, compared with
the scan, and put right.

**Marks of lost letters that a rule had dropped, done:** where #673 has a mark of a lost letter (`men&?;`), the rule `known` of `stripped.py` kept our word if
it is known elsewhere, and the place was never read (*moon*: `Lith. men`, printed `menů`). 34 of the 55 such places were still
as before in the etymologies, or looked so. Claude Opus 5.6 compared all 34 with the pictures: 11 etymologies are corrected, 12 rows, which makes 2,959 in
`print-corrections.tsv`. In three of them only the punctuation or a capital was wrong (*aglet*, *fragrant*, *path*). The others are as printed.

No file in git is larger than 600 KB. So the pronunciations of the headwords are split by the first letter, and `editions/` in
two. To prepare a release, run `scripts/build.sh`, the tests, and `scripts/release.sh`.
**Next:** the maintainer wants to put the history in order before the first push. The repository, the tag and the release are up to them.

The supplement of 1913 stays as it is: the scan does not have it, and the maintainer has dropped it.

The Project Gutenberg terms were read on 2026-12-25 (the pages on the license and on permissions):

- The trademark rules allow only verbatim copies under the name, so a changed text must lose all references to
  Project Gutenberg before it is passed on. The files of the release have none: header and footer are cut off, and
  the only Gutenberg in the text is the printer.
- Naming the source needs no permission, not even for commercial use.

After the release, EJDict pins the version, imports the JSONL, and drops its own `webster_*.py`.

## 8. Decisions

Made:

- The project is separate from EJDict, and EJDict consumes only the JSONL file.
- The target of the patch is the single-file edition, #29765.
- Where the editions agree, take the text; where they do not, combine them.
- The patches cover etymologies only. Definitions can follow later as a separate patch.
- The patch has Greek letters, not the transliteration. The table of evidence keeps the original
  transliteration of each word. The transliterated words that survive in #29765 (about 550
  etymologies) are converted too, so that the notation is uniform.
- ȝ is written `&?;` until the page image has been read: #29765 has `ý`, and neither edition has the
  letter.
- License: CC0 for the code and the data. The source texts and the pictures are not redistributed.
- The format is a unified diff on the body, plus a table with the evidence for each change. Both are
  generated from the same data.

## 9. Starting a session

1. `git log --oneline` and `git status`, to see how far the work has come.
2. `uv run webster-1913 verify`; every line must say `ok`. If a file is missing, use `fetch`.
   If a hash does not match, Gutenberg has changed the text: stop and tell the maintainer.
3. Check that `work/reference/` is there.
4. Continue with the phase marked **next** in section 2.
