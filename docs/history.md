# How it was made

These are the steps of v0.1.0. Their scripts and tables are not here any more.

1. **Compare the editions.** Project Gutenberg has the dictionary as a single file, #29765, which is the base here, and in parts,
   #660 to #670. The first has lost the Greek, often with the English around it. The second has the English, and
   marks where the Greek is missing. An earlier state of it, #673, still has many accented vowels; only its text was used,
   without its tags. The etymologies were extracted and paired, compared word by word and combined by rules. What no rule
   decides was decided one by one. Greek words that were left in transliteration were written in Greek letters.
2. **Fill in what no edition has.** The places were found on the pages of a scan and cut out. Several models and an OCR program were
   tried on a sample; Claude Sonnet 5.6 then read them all, and Claude Opus 5.6 the difficult ones.
3. **Compare the known words with the print.** Where the reader saw something else than the text has, Claude Opus 5.6 looked at the
   picture again.
4. **Read the pronunciations.** Their places were found, put on sheets, and read by Claude Sonnet 5.6.
5. **Check them.** By rules, by measuring the ink of the accents, and against the text of the OCR program. What looked wrong was
   read again by Claude Opus 5.6, which gave 3,561 of the readings. Result: 94,027 of headwords, 706 of them unknown, and 10,560 of
   other forms, 134 unknown.
6. **Put it together.** The etymologies were repaired and cut up, and the files of the release were written.
