# The JSONL

The file `webster-1913.jsonl` of a release. One entry in each line, in the order of the book:

```json
{"head": "POLYGRAPH", "n": 1, "pos": "n.",
 "pron": [{"word": "Pol\"y*graph", "pron": "(-grȧf)"}],
 "etym": [{"kind": "entry",
           "text": "Gr. πολυγράφος writing much; πολύς much, many + γράφειν to write: cf. F. polygraphe.",
           "was": "Etym: [Gr. polygraphe.]",
           "segments": [{"role": "origin", "text": "Gr. πολυγράφος writing much;",
                         "words": [{"language": "Gr", "mark": "explicit", "text": "πολυγράφος writing much"}]}, …]}]}
```

- `head` and `n` together name an entry: `n` counts the entries with the same `head`, which are often several (`COCK` has 11).
- `forms` has the pronunciations of inflected forms.
- `kind` is `entry`, `sense` (the etymology of one sense), `phrase` (of a phrase inside the entry) or `note` (no etymology,
  but a note on spelling or usage).
- `was` is what the text had before, where it was changed.
- `segments` cuts the etymology by role. `words` are its Latin, Greek and German words; `refs` are the entries that it refers to
  (`See Back`). If a reference fits several entries, all are in `to`, and none is picked.

All keys are described at the top of [jsonl.py](../src/webster_1913/jsonl.py), the values in
[segment.py](../src/webster_1913/segment.py), [langs.py](../src/webster_1913/langs.py) and
[links.py](../src/webster_1913/links.py).

The signs of the pronunciations are explained in the [README](../README.md#the-signs-of-the-pronunciations).
