# webster-1913-restored

This unofficial project restores what the plain text of *Webster's Unabridged Dictionary* (1913) had lost: the Greek and other words
in its etymologies, and nearly all of its pronunciations. It is based on [#29765](https://www.gutenberg.org/ebooks/29765) from Project
Gutenberg.

> [!IMPORTANT]
> **The repair is not complete.** Large language models read what was missing, above all the Greek and the pronunciations, in a scan
> of the printed book, and only a part of what they read was checked. Where the sources lack a word, or it could not be made out,
> the text still has a gap, often written `&?;`. The definitions were not repaired. See [What is still wrong](#what-is-still-wrong).

## Download

The files are in the [releases](../../releases).

| File | Content | Size |
| :--- | :--- | :--- |
| `webster-1913-txt.zip` | The whole dictionary as plain text (UTF-8), for reading and searching | 11 MB, unpacked 30 MB |
| `webster-1913-jsonl.zip` | Only headwords, parts of speech, pronunciations and etymologies, for programs. See [its description](docs/jsonl.md) | 5 MB, unpacked 34 MB |

## What was repaired

Along with the Greek, #29765 often lost the English around it, and many marks on the letters. 15,895 etymologies were repaired, and
103,578 pronunciations put back. In these examples the changes are in bold.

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
- The scan does not have the supplement of 1913. So the supplement has no pronunciations, and most of the 246 etymologies (of 55,230)
  that still have an unknown word, `&?;`, are there.
- In the main part, 706 headwords and 134 inflected forms should have a pronunciation that could not be found or read.
- Where the printing of 1898 differs from that of 1913, what was filled in is that of 1898. See [Sources](#sources).
- The definitions are as they were, with their mistakes.

## The signs of the pronunciations

They are as printed, and so is what they leave out: a bracket often has only the part that differs from the entry before, as `(-grȧf)`.

| Sign | Meaning |
| :--- | :--- |
| `a+ e+ i+ o+ u+` | A macron with a short upright on it, as in *senate*, *event* |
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

- The same dictionary at Project Gutenberg in eleven parts:
  - [#660 *The Gutenberg Webster's Unabridged Dictionary: Section A and B*](https://www.gutenberg.org/ebooks/660)
  - [#661 *The Gutenberg Webster's Unabridged Dictionary: Section C*](https://www.gutenberg.org/ebooks/661)
  - [#662 *The Gutenberg Webster's Unabridged Dictionary: Section D and E*](https://www.gutenberg.org/ebooks/662)
  - [#663 *The Gutenberg Webster's Unabridged Dictionary: Section F, G and H*](https://www.gutenberg.org/ebooks/663)
  - [#664 *The Gutenberg Webster's Unabridged Dictionary: Section I, J, K, and L*](https://www.gutenberg.org/ebooks/664)
  - [#665 *The Gutenberg Webster's Unabridged Dictionary: Section M, N, and O*](https://www.gutenberg.org/ebooks/665)
  - [#666 *The Gutenberg Webster's Unabridged Dictionary: Section P and Q*](https://www.gutenberg.org/ebooks/666)
  - [#667 *The Gutenberg Webster's Unabridged Dictionary: Section R*](https://www.gutenberg.org/ebooks/667)
  - [#668 *The Gutenberg Webster's Unabridged Dictionary: Section S*](https://www.gutenberg.org/ebooks/668)
  - [#669 *The Gutenberg Webster's Unabridged Dictionary: Section T, U, V, and W*](https://www.gutenberg.org/ebooks/669)
  - [#670 *The Gutenberg Webster's Unabridged Dictionary: Section X, Y, and Z*](https://www.gutenberg.org/ebooks/670)
- [#673 *Webster's Unabridged Dictionary*](https://www.gutenberg.org/ebooks/673), an earlier state of these parts. Only its text was used, without its tags

## More

- [How it was made](docs/history.md): the steps, the scripts and the tables, and how to make the files yourself
- [The JSONL](docs/jsonl.md): its keys
- [PLAN.md](PLAN.md): the rules of the work, the numbers, and what was checked

## License

The dictionary is in the public domain in the United States. What was added here, code and data, is under [CC0 1.0](LICENSE). This is
an independent project, not affiliated with or endorsed by Project Gutenberg.
