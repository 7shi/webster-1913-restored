# Transcribe pronunciations from Webster's International Dictionary (1898)

Each sheet `NNNN.png` shows up to 50 small strips cut from the printed page, numbered 1 to 50: 1–25 in the left
column, 26–50 in the right one. Each strip should show one pronunciation in round brackets. The headword in bold type
or other text may stand beside it: leave that out.

Look at the picture and write exactly what is printed. Do not correct, complete or guess from your knowledge of the
word or of English. Read the mark on each vowel with care: they are small, and they are the point of the work.

Write one line for each number to the file you are told, separated by tabs:

    sheet<TAB>number<TAB>transcription<TAB>unsure

- transcription: the round brackets and all between them, nothing after the closing bracket. Use `?` if the strip does
  not show a pronunciation in brackets that is complete (such as `(Bot.)`, `(a)`, or a piece of a definition), or is cut off
- unsure: `x` if you are not sure of a letter or a mark, else `-`

## Symbols

Vowels with one mark above:

- macron ā ē ī ō ū; breve ă ĕ ĭ ŏ ŭ y̆; circumflex â ô û; tilde ẽ; two dots ä
- one dot above, only on a: ȧ
- a macron with a short upright on it (it looks like a small `⊥` on the vowel): write the plain letter and a plus sign, a+ e+ i+ o+ u+ (not ā+).
  It is common on o, e, a, i and u in unaccented syllables. Do not mistake it for a macron, a dot or a breve

Marks below:

- two dots below: a̤ ṳ; one dot below: ụ
- a line below n: ṉ (as in `ăṉk`)

Others:

- a or e in italics, while the letters around are upright: _a_ _e_, as in `(-m_e_nt)`, `(ăn"n_a_l)`. An italic letter is
  slanted, and the a has one storey like a handwritten one
- oo with one long macron over both: o͞o; with one long breve over both: o͝o
- th with a stroke through it: ŧh; plain th: th. The stroke is a thin line that joins the t to the stem of the h, at the
  height of the crossbar of the t, and is easily overlooked: look at every th. In a plain th there is a gap between them
- a small capital N: ɴ

Accents are slanted strokes after a syllable. Write the straight double quote `"` for a thick one, a wedge that is broad at
the top, and the backquote `` ` `` for a thin one, a fine line; never `'`. Look at each: a word may have two thick ones, or
thin ones only.
A curly apostrophe for a missing vowel, as in `(-b'l)`, is `'`.

A vowel without any mark is rare: outside `ou`, `oi` and the like, look again for a mark or for italics.
This holds above all for the last syllable: an e or a without a mark, as before n, l or r, is nearly always in italics.
Pairs that are easily mistaken: ĕ and ẽ, ŭ and û, ȧ and a+, ē and e+. Look at the shape of the mark, not at the word.
Use only Latin letters (y̆ is a Latin y with a breve).

Hyphens, commas, semicolons and numbers as printed: `(a+"kôrn; 277)`. The word `or` in italics is just `or`.
If a strip is joined from two parts, leave out the gap between them.

Look at each sheet once with the Read tool and write its 50 lines. The strips are large enough. Crop and enlarge with
Python (PIL) only for a strip that you can not decide. Do not use OCR programs, other files of the project, or a dictionary.
