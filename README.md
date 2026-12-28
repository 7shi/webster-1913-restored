# webster-1913-restored

This unofficial project restores what the plain text of *Webster's Unabridged Dictionary* (1913) had lost: the Greek and other words
in its etymologies, and nearly all of its pronunciations. It is based on [#29765](https://www.gutenberg.org/ebooks/29765) from Project
Gutenberg.

> [!IMPORTANT]
> **The repair is not complete.** Large language models read what was missing, above all the Greek and the pronunciations, in a scan
> of the printed book, and only a part of what they read was checked. Where the sources lack a word, or it could not be made out,
> the text still has a gap, often written `&?;`. The definitions were not repaired. See [What is still wrong](#what-is-still-wrong).
>
> **The aim is to transcribe the etymologies and pronunciations as they are printed in the scan.** Misprints of the book are kept, and so is
> what is now known to be wrong. See [Rules for corrections](#rules-for-corrections).

## Download

The files are in the [releases](../../releases).

| File | Content | Size |
| :--- | :--- | :--- |
| `webster-1913-txt.zip` | The whole dictionary as plain text (UTF-8), for reading and searching | 11 MB, unpacked 30 MB |
| `webster-1913-tsv.zip` | Only the pronunciations and the etymologies, as two tables for programs. See [their columns](docs/RELEASE.txt) | 2 MB, unpacked 6 MB |

Version 0.1.0 has a JSONL in place of the tables.

## What was repaired

Along with the Greek, #29765 often lost the English around it, and many marks on the letters. 16,024 etymologies were repaired, and
104,365 pronunciations put back. In these examples the changes are in bold.

In the headwords and pronunciations, `"` is the mark of the heavy accent, not a misprint: `Ath"lete` is printed *Ath′lete* in the book.
See [the signs](#the-signs-of-the-pronunciations).

**Greek, and the English that was lost with it** ([page in the scan](https://archive.org/details/webstersinternat00port/page/n213))

Before:

> Ath"lete, n. Etym: [L. athleta, Gr. wed: cf. F. athlète.]

After:

> Ath"lete **(ăth"lēt)**, n. Etym: [L. athleta, Gr. **ἀθλητής prizefighter, fr. ἀθλεῖν to contend for a prize, ἆθλος, Hom. ἄεθλος,
> contest, ἆθλον prize; fr. the same root as E.** wed: cf. F. athlète.]

**A pronunciation with only its consonants left, and wrong or missing words** ([page in the scan](https://archive.org/details/webstersinternat00port/page/n456))

Before:

> Crane (krn), n. Etym: [AS. cran; akin to D. & LG. craan, G. kranich, krahn (this in sense 2), Gr. grus, W. & Armor. garan,
> OSlav. zerav, Lith. gerve, Icel. trani, Sw. trana, Dan. trane. Geranium.]

After:

> Crane **(krān)**, n. Etym: [AS. cran; akin to D. & LG. **kraan**, G. kranich, krahn (this in sense 2), Gr. **γέρανος, L.** grus, W. &
> Armor. garan, OSlav. **zeravĭ**, Lith. gerve, Icel. trani, Sw. trana, Dan. trane. **√24. Cf.** Geranium.]

**Marks on the letters** ([page in the scan](https://archive.org/details/webstersinternat00port/page/n1059))

Before:

> Moon, n. Etym: [OE. mone, AS. mona; akin to D. maan, OS. & OHG. mano, G. mond, Icel. mani, Dan. maane, Sw. måne, Goth. mena, Lith.
> men, L. mensis month, Gr. mas moon, month; prob. from a root meaning to measure (cf. Skr. ma to measure), from its serving to
> measure the time. \*271. Cf. Mete to measure, Menses, Monday, Month.]

After:

> Moon **(mo͞on)**, n. Etym: [OE. mone, AS. **mōna**; akin to D. maan, OS. & OHG. **māno**, G. mond, Icel. **māni**, Dan. maane, Sw. måne,
> Goth. **mēna**, Lith. **menů**, L. mensis month, Gr. **μήνη moon, μήν month, Skr. mās** moon, month; prob. from a root meaning to measure
> (cf. Skr. **mā** to measure), from its serving to measure the time. **√271.** Cf. Mete to measure, Menses, Monday, Month.]

## What is still wrong

- Words and pronunciations may be wrong with nothing in the text to show it, since only a part was checked. In samples of the
  pronunciations about 0.5% were wrong, before the last corrections.
- The scan does not have the supplement of 1913. So the supplement has no pronunciations, and most of the 245 etymologies (of 55,310)
  that still have an unknown word, `&?;`, are there.
- 100 pronunciations of the main part can not be read, since the pages are stained or torn there. 87 of them are `?` in the tables; the other
  13 still have the damaged bracket of #29765, as `(r*spl")`. 15 more `?` belong to words that the scan does not have, as *thru*.
- Some brackets of #29765 that have lost their pronunciation are still in the text, nearly all as `(#)`: 308 in all, most of them probably
  in the supplement. 186 other brackets are as they were in #29765, many in its old notation, as `(baf"y)`.
- Where the printing of 1898 differs from that of 1913, what was filled in is that of 1898. See [Sources](#sources).
- The definitions are as they were, with their mistakes.

## Make it yourself, and correct it

Requires `make`, `zip` and Python 3.10 or later. The scripts need only its standard library.

```sh
make text     # download #29765, and make work/webster-1913.txt
make tsv      # after a correction in this file: write the tables of pronunciation/ and etymology/
make dist     # make the files of a release in work/dist/
make test
```

The text is made in steps, each with a file in `work/`:

| File | Made from the one before with |
| :--- | :--- |
| `pg29765.txt` | (downloaded) |
| `placeholder.txt` | [placeholder.py](scripts/placeholder.py), which puts placeholders for the pronunciations and etymologies by rule, `Crane ##P##, n. Etym: [##E##]`, and [places.tsv](data/places.tsv), which has what the rule does not get right. Lines that were broken only for their length are joined, so they are long here |
| `pronunciation.txt` | [the pronunciations](pronunciation/), one for each `##P##`. It is empty if there is none, and `?` if it could not be read |
| `webster-1913.txt` | [the etymologies](etymology/), one for each `##E##`. At the end the lines are broken at 69 characters, as in #29765 |

It also works in the other direction: `make tsv` makes the tables from the text. This can be the `webster-1913.txt` of a release, put into
`work/`, even if there are no tables; `touch` it if there are. The rest of the repository must be of the same version, since the places can
differ. Only the `?` are not in the text; they are kept from the tables that are there.

> [!WARNING]
> You can edit either the tables or `work/webster-1913.txt`, and make the other from it. But mind the direction: **the wrong one loses what you
> have edited.**
>
> | Edited | Run | The wrong one |
> | :--- | :--- | :--- |
> | `work/webster-1913.txt` | `make tsv` | `make text` stops, or does nothing, as long as the text has corrections that are not in the tables |
> | `pronunciation/`, `etymology/` | `make text` | `make tsv` stops if a table is newer than the text |
>
> **Do not edit both at the same time:** if the text is saved last, `make tsv` overwrites the tables without a warning. So do the scripts if they
> are run without `make`.

### Correct a value

This is the way with the text, where a value is seen in its entry:

1. `make text`
2. Correct `work/webster-1913.txt`. A pronunciation that is missing is written after its word: `Crane (krān), n.`
3. `make tsv`, and look at `git diff`

Or correct the tables, and run `make text`. This is easier if the same mistake is in many values.

- [pages.tsv](data/pages.tsv) helps to find a word in the scan. It has the first entry with a pronunciation on each page; `image` is the number in
  the address of the page (`n118`).
- Line breaks within a paragraph do not matter. The tables have none, and `make text` breaks the lines anew.
- A `?` goes away when the pronunciation is written into the text. If the print has none, empty the `?` in the table, since the text does not
  show it.

### Correct a place

If something else than a value was changed, `make tsv` says `changed outside of the places`, or `the headwords differ`, and writes nothing.
If the text is right, the place is wrong or missing. Then correct [places.tsv](data/places.tsv) as well, and run `make tsv` again. Its rows
change what the rule has made of #29765:

| Column | Meaning |
| :--- | :--- |
| `head`, `n` | The headword, and which of the entries with this headword it is, counted from 1 |
| `old` | What the rule gives |
| `new` | What it should be, with `##P##` for a pronunciation and `##E##` for an etymology without its brackets |

`old` and `new` are written with the lines joined, as in `work/placeholder.txt`: with a space where #29765 breaks a line only for its length.
`\n` is a line break that is meant, and `\n\n` an empty line between paragraphs. The rows of an entry are in the order of the text, and each is
for the first place of `old` after the row before. `work/placeholder.txt` shows the result.

For example, #29765 has `(Crope (kr, Obs.)` in *creep*, where the rule sees no pronunciation. This row puts a place there, and takes away
what is left of the old one. With the value `(krōp)` the text has `(Crope (krōp), Obs.)`:

| head | n | old | new |
| :--- | :--- | :--- | :--- |
| CREEP | 1 | `(Crope (kr,` | `(Crope ##P##,` |

After a change of the rule in `placeholder.py`, run `make tsv` with a text that was finished before the change. It makes the rows for the new
places.

If the number of pronunciations in an entry has changed, by `places.tsv` or by the rule, its `?` are lost, and `make tsv` says where. Write them
into the table again, and run `make text`.

### Before a release

Run these before `make dist`:

1. `make text`, which breaks the lines anew. After corrections in the text they are still as they were edited
2. `make tsv`, and look at `git diff`. If only spaces or line breaks differ, commit them on their own, before the release
3. `make test`

### Rules for corrections

- This is not proofreading: restore what the printed book says, even if modern scholarship disagrees with it.
- What is filled in must be what the page image shows. Without the image, nothing composed by Claude or a closed model is adopted; they may
  only judge and select. What an open model composes may be adopted if its license allows it.
- The definitions are not corrected.
- Counts are reported exactly, with what was checked and what was only sampled.
- Everything in the repository is in English, without host names, IP addresses or personal data.

## The signs of the pronunciations

They are as printed, and so is what they leave out: a bracket often has only the part that differs from the entry before, as `(-grȧf)`.

| Sign | Meaning |
| :--- | :--- |
| `a+ e+ i+ o+ u+` | A vowel with an up tack above (`⊥`, U+1DF5), as in *senate*, *event* |
| `_a_ _e_` | A vowel in italics, as in *final*, *recent* |
| `"` and `` ` `` | The heavy and the light accent, after the syllable |
| `'` | A vowel that is hardly heard, as in *evil* `(ē"v'l)` |
| `o͞o o͝o`, `a̤ ṳ ụ` | As in *food*, *foot*; *all*, *rude*, *full* |
| `ṉ`, `ŧh`, `ɴ` | *n* as in *ink*, *th* as in *then*, a nasal vowel as in French |
| `*` | In headwords: the end of a syllable |

## Sources

**The text that was repaired.** The files here are this text with changes:

- [#29765 *Webster's Unabridged Dictionary*](https://www.gutenberg.org/ebooks/29765)

**The printed book that was read.** The pronunciations, and the words that no text at Project Gutenberg has, come from this scan. Known words
were corrected from it as well:

- [*Webster's International Dictionary*](https://archive.org/details/webstersinternat00port), printed in 1898, scanned by the Internet Archive

This is an earlier printing than that of the text, which is of 1913. Apart from the supplement, which was added later, the two should be
essentially the same: both have the main part of the revision of 1890, and comparisons of samples agree with that. Small corrections
between the printings are possible.

**For reference only.** These texts were compared with #29765 to find what it has lost. They are not the base of the files here:

- The same dictionary at Project Gutenberg in eleven parts, [#660](https://www.gutenberg.org/ebooks/660) to
  [#670](https://www.gutenberg.org/ebooks/670)
- [#673 *Webster's Unabridged Dictionary*](https://www.gutenberg.org/ebooks/673), an earlier state of these parts. Only its text was used, without its tags

## How it was made

These are the steps of v0.1.0. Their scripts and tables are not here any more, but in the tag [v0.1.0](../../tree/v0.1.0).
GLM-OCR read the whole pages, but nothing was filled in from its text: it served to find places and mistakes. The text is in a
[release of its own](../../releases/tag/glm-ocr-pages), as the model wrote it; see [what it has](docs/GLM-OCR.txt).

1. **Compare the editions.** Project Gutenberg has the dictionary as a single file, #29765, which is the base here, and in parts,
   #660 to #670. The first has lost the Greek, often with the English around it. The second has the English, and
   marks where the Greek is missing. An earlier state of it, #673, still has many accented vowels; only its text was used,
   without its tags. The etymologies were extracted and paired, compared word by word and combined by rules. What no rule
   decides was decided one by one. Greek words that were left in transliteration were written in Greek letters.
2. **Fill in what no edition has.** The places were found on the pages of a scan and cut out. In a trial with 120 etymologies,
   GLM-OCR, an open OCR model, had only half of the missing Greek words right with all their marks, and Claude Sonnet 5.6 had 99%. So
   Claude Sonnet 5.6 read them all, and Claude Opus 5.6 the difficult ones.
3. **Compare the known words with the print.** Where the reader saw something else than the text has, Claude Opus 5.6 looked at the
   picture again. The etymologies without a missing word were not read. They were compared with two OCR texts of the pages, that of the
   Internet Archive and one made with GLM-OCR; where both agreed against our text, Claude Opus 5.6 looked at the picture.
4. **Read the pronunciations.** Their places were found with the OCR text of the Internet Archive, and 3,286 that it did not give with
   that of GLM-OCR. They were put on sheets, and nearly all were read by Claude Sonnet 5.6.
5. **Check them.** By rules, by measuring the ink of the accents, and against the text of GLM-OCR. There only the letters were compared,
   since it is unreliable in the marks. What looked wrong was read again by Claude Opus 5.6, which gave 3,561 of the readings.
   Result: 94,027 of headwords, 706 of them unknown, and 10,560 of other forms, 134 unknown.
6. **Put it together.** The etymologies were repaired and cut up, and the files of the release were written.

## License

The dictionary is in the public domain in the United States. What was added here, code and data, is under [CC0 1.0](LICENSE). This is
an independent project, not affiliated with or endorsed by Project Gutenberg.
