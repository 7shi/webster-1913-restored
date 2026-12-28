# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- In the repository `RELEASE.txt` is in `docs/` again. In the zip files its place is the same.
- `RELEASE.txt` and the README call the sign of `a+ e+ i+ o+ u+` an up tack (`⊥`, U+1DF5), not a macron.

## [0.3.0] - 2026-12-28

### Changed

- The lines are broken anew where something was put in, so words that did not fit no longer stand alone in a line. The words are the
  same. The tables have no line breaks any more.
- `release.txt` in the zip files is now `RELEASE.txt`. In the repository it was moved from `docs/` to the root.
- `places.tsv` and `pages.tsv` were moved to `data/`.
- `docs/history.md` is now a part of the README, and `docs/` is gone.

### Fixed

- The 821 pronunciations that were not read, and the old brackets of #29765 that were still in the main part, were looked for again in the
  page images. 787 more pronunciations are from the print now, 104,365 in all. Others have none in the print. 100 can not be read,
  since the pages are stained or torn.
- What was left of old brackets in about 50 entries, such as *fiber*, *form*, *half-penny* and *progress*.
- The etymology of *chastise*, which had `+` for `=`, and a space in `-izare`.
- 154 etymologies that were not as in the print: misspelled Latin and German words, words that were missing, and `=` for `+`.
- The etymology of *supernatant*, which had `supernatanus` for `supernatans`.
- The etymologies of *holocaust*, where `ὅλος` was still a transliteration, and *enchain*, where the `+` was missing.
- The adjective *anticlinal* was run together with the end of *anticlimax*, and is an entry of its own again.

## [0.2.0] - 2026-12-26

### Changed

- `webster-1913-tsv.zip`, two tables with the pronunciations and the etymologies, replaces the JSONL. The parts of speech, the segments
  of the etymologies, their words by language, and their references are no longer there; they were worked out from the text by rules.
- The text is made with `make text` from #29765, `places.tsv`, `pronunciation/` and `etymology/`. The scripts and tables of the analysis are only in v0.1.0.

### Fixed

- What was left of the old pronunciation after the new one, in *cordillera*, *corral*, *corregidor* and *creep*.
- The pronunciation of *Fresnel lantern*, which stood in its etymology.
- 121 etymologies that were not as in the print, nearly all in their Greek: wrong letters and accents, words that were still in Latin letters, and
  words that were missing.
- Apart from these entries the text is that of v0.1.0.

## [0.1.0] - 2026-12-25

First release.

- `webster-1913-txt.zip`: the whole dictionary as plain text, with 15,895 etymologies repaired and 103,578 pronunciations put back.
- `webster-1913-jsonl.zip`: 113,521 entries with their pronunciations and 55,230 etymologies, the latter cut into segments
  with their Latin, Greek and German words and their references.
- 246 etymologies still have an unknown word. The supplement of 1913 has no pronunciations. The definitions are not repaired.
