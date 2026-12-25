"""Write the dictionary for a release, and put its data into #29765.

`export` writes two files into work/release/:

- webster-1913.jsonl: the headwords with their pronunciations and etymologies, one entry in each line
- webster-1913.txt: the whole text, repaired, without the header and footer of Project Gutenberg

The etymologies come from the text that repair.py makes, and the pronunciations from two tables:

- data/pronunciations/: head, n, word, pron. `word` is the headword as #29765 writes it, with `*` between syllables and `"` and ` for the
  accents. `pron` is `?` if it was not read
- data/pronunciations-forms.tsv: head, n, word, pron, skip. The same for the words inside the entries

In both, `n` is `-` if #29765 lacks the entry or the word. These rows and the unknown ones are not used.

`restore` makes the text from the JSONL and #29765, and from nothing else. `export` itself makes it in this way, and stops
if its etymologies are not those of the text of repair.py.

An entry of the JSONL has these keys. All but `head` and `n` are left out if there is nothing to say:

- head: the headword in capitals, as in the text. An entry may have several: `ABACK; ABAFT`
- n: 1 for the first entry with this `head`, 2 for the second, and so on. `head` and `n` together name an entry
- pos: the part of speech, as printed
- pron: [{word, pron}], the headword with its syllables and accents, and its pronunciation in the notation of pron.py
- forms: the same for inflected forms and other words inside the entry
  - skip: how many times the word stands before that (after the one before it in the list) without a pronunciation, if it does
- etym: the etymologies in the order of the text

An etymology has:

- kind: `entry`, `sense`, `phrase` or `note`, see tsv.py
- text: the etymology without its brackets. `&?;` stands for what is still unknown
- was: what #29765 has instead, with the brackets that it has, if it was changed
- now: what comes in its place, only if this is not `text` with the brackets of `was`, and closed
- segments: [{role, text, words, refs}], see segment.py. Notes have none
  - words: [{language, mark, text}], see langs.py
  - refs: [{role, ref, qualifier, sense, state, to}], see links.py. `sense` is the number of a sense (See Great, 10), and `to`
    the entries it may point to, as {head, n}. If there are several, none is picked

The entries stand in the order of the text, and `restore` looks for everything in this order. It needs no line numbers,
and `n` only serves to check that it is in the right place.
"""

import bisect
import collections
import difflib
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

from webster_1913 import patch, pron_table, repair, sources, tsv
from webster_1913.sources import ROOT
from webster_1913.tables import read_data, read_table, use
from webster_1913.text import paragraphs

OUTPUT = ROOT / "work" / "release"
NAME = "webster-1913"
LABEL = "Etym: "
Entry = dict  # as in the JSONL


def plain(text: str) -> str:
    return " ".join(text.split())


def closed(was: str, text: str) -> str:
    """Return an etymology with the brackets of the old one, and closed."""
    m = re.match(r"(?:Etym: ?)?\[?", was)
    return f"{m[0] if m else ''}{text}]"


def regions(
    entry: repair.Text, places: Iterable[tuple[repair.Point, str]]
) -> list[tuple[int, int]]:
    """Return where the etymologies stand, with their label and brackets."""
    out = []
    for start, text in places:
        a = entry.offset(start)
        m = repair.pattern(text).search(entry.text, a)
        if not m or entry.text[a : m.start()].strip():
            raise ValueError(f"line {start[0]}: not found: {text}")
        a, b = m.span()
        if m2 := re.search(r"(?:Etym:\s)?\[\s*$", entry.text[:a]):
            a = m2.start()
        if entry.text[b : b + 1] == "]":
            b += 1
        out.append((a, b))
    return out


def before(old: str, new: str, found: list[tuple[int, int]]) -> list[str]:
    """Return what stands in the old text in place of each region of the new one.

    All else must be the same. If that leaves a choice, take what is most like the new text.
    """
    old, a = plain(old), 0
    between, texts = [], []
    for start, end in found:
        between.append(plain(new[a:start]))
        texts.append(plain(new[start:end]))
        a = end
    between.append(plain(new[a:]))

    def split(k: int, at: int) -> tuple[float, list[str]] | None:
        """Look for the rest of the pieces from a position on; `between[k]` stands right there."""
        rest = old[at:].lstrip()
        at = len(old) - len(rest)
        if not rest.startswith(between[k]):
            return None
        at += len(between[k])
        if k == len(texts):
            return (0.0, []) if at == len(old) else None
        best = None
        follow = between[k + 1]
        if k + 1 == len(texts):
            stops = [len(old) - len(follow)] if old.endswith(follow) else []
        elif follow:
            stops = [m.start() for m in re.finditer(re.escape(follow), old[at:])]
            stops = [at + x for x in stops]
        else:
            stops = [at + m.start() for m in re.finditer(r"\s", old[at:])]
        for stop in stops:
            if stop < at or not (tail := split(k + 1, stop)):
                continue
            piece = old[at:stop].strip()
            score = tail[0]
            if len(texts) > 1 or len(stops) > 1:  # there may be a choice
                score += difflib.SequenceMatcher(None, piece, texts[k], False).ratio()
            if best is None or score > best[0]:
                best = score, [piece, *tail[1]]
        return best

    result = split(0, 0)
    if not result:
        raise ValueError("the text differs outside the etymologies")
    return result[1]


def analysis(names: dict[int, tuple[str, int]]) -> dict[str, list[dict]]:
    """Return the segments of each etymology of work/tsv/, by ID. `names` are the entries by position."""
    out: dict[str, list[dict]] = collections.defaultdict(list)
    for i, _, role, text in read_table("segments"):
        out[i].append({"role": role, "text": text.strip()})
    for i, n, _, _, language, mark, text in read_table("langs"):
        word = {"language": language, "mark": mark, "text": text}
        out[i][int(n) - 1].setdefault("words", []).append(
            {k: v for k, v in word.items() if v != "-"}
        )
    for i, n, _, role, ref, _, qualifier, state, candidates in read_table("links"):
        segment = out[i][int(n) - 1]
        item = {"role": role, "ref": ref, "qualifier": qualifier}
        sense = re.search(
            rf"{re.escape(ref)},? (\d+)(?![\d\w])(?! ?[A-Z])", segment["text"]
        ) or re.search(r", ?(\d+)\.?$", ref)
        item |= {"sense": sense[1] if sense else "-", "state": state}
        item = {k: v for k, v in item.items() if v != "-"}
        if candidates != "-":
            to = (names[int(x.split(":")[0])] for x in candidates.split(" | "))
            item["to"] = [{"head": head, "n": n} for head, n in to]
        segment.setdefault("refs", []).append(item)
    return out


def build(old: list[str], new: list[str]) -> list[Entry]:
    """Return the entries of the JSONL from #29765 before and after the repair of the etymologies."""
    entries, before_ = repair.spans(new), repair.spans(old)
    if [x[0] for x in entries] != [x[0] for x in before_]:
        sys.exit("the headwords differ before and after the repair")
    names = dict(zip((x[1] for x in entries), tsv.numbered(x[0] for x in entries), strict=True))
    starts = [x[1] for x in entries]
    places = collections.defaultdict(list)
    collected = tsv.collect(new)
    for place in collected:
        places[bisect.bisect_right(starts, place[0][0]) - 1].append(place)
    tsv.write(new, collected)
    with use(tsv.OUTPUT):
        parts = {r[0]: r[3] for r in read_table("heads")}
        ids = {(r[0].rsplit("#", 1)[0], r[3], r[2]): r[0] for r in read_table("etymologies")}
        segments = analysis(names)
    pos = {int(k): v for k, v in parts.items()}
    words = pronunciations()
    if lost := words.keys() - set(names.values()):
        sys.exit(f"pronunciations of entries that are not there: {sorted(lost)[:10]}")
    out = []
    for k, (head, first, last) in enumerate(entries):
        entry: Entry = {"head": head, "n": names[first][1]}
        if pos[first] != "-":
            entry["pos"] = pos[first]
        entry |= words.get(names[first], {})
        after, prior = repair.Text(new, first, last), repair.Text(old, *before_[k][1:])
        try:
            found = regions(after, [(p[0], p[3]) for p in places[k]])
            was = before(prior.text, after.text, found)
        except ValueError as e:
            sys.exit(f"{head} {names[first][1]}: {e}")
        etym = []
        for (_, form, kind, text), (a, b), x in zip(places[k], found, was, strict=True):
            now = plain(after.text[a:b])
            item = {"kind": kind, "text": text}
            if x != now:
                item["was"] = x
                if closed(x, text) != now:
                    item["now"] = now
            if parts_ := segments.get(ids[form, text, kind]):
                item["segments"] = parts_
            etym.append(item)
        if etym:
            entry["etym"] = etym
        out.append(entry)
    return out


def pronunciations() -> dict[tuple[str, int], Entry]:
    """Return the keys `pron` and `forms` of the entries."""
    out: dict[tuple[str, int], Entry] = collections.defaultdict(dict)
    for key, name in ("pron", "pronunciations"), ("forms", "pronunciations-forms"):
        for head, n, word, found, *skip in read_data(name):
            if n != "-" and found != pron_table.UNKNOWN:
                item = {"word": word, "pron": found}
                if skip and skip[0] != "-":
                    item["skip"] = int(skip[0])
                out[head, int(n)].setdefault(key, []).append(item)
    return dict(out)


def stands(line: str, word: str) -> list[int]:
    """Return where a word stands in a line, also right after a broken bracket: `(-nCoronas`."""
    return [m.start() for m in pron_table.anywhere(word).finditer(line)]


def edits(lines: list[str], first: int, last: int, etym: list[dict]) -> list[patch.Edit]:
    """Return the edits that put the etymologies of an entry into the text."""
    entry, at, out = repair.Text(lines, first, last), 0, []
    for item in etym:
        was = item.get("was")
        if was == "":  # goes to the end of the paragraph of the headword
            m = re.search(r"\n\n|\s*$", entry.text[entry.text.index("\n") + 1 :])
            b = entry.text.index("\n") + 1 + m.start()
            a = max(entry.text.rfind(" ", 0, b), entry.text.rfind("\n", 0, b)) + 1
            new = f"{entry.text[a:b]} {item['now']}"
        else:
            m = repair.pattern(was or item["text"]).search(entry.text, at)
            if not m:
                raise ValueError(f"not found: {was or item['text']}")
            (a, b), at = m.span(), m.end()
            if was is None:
                continue
            new = item.get("now") or closed(was, item["text"])
        out.append((entry.place(a), entry.place(b), new))
    return out


def find_words(lines: list[str], first: int, last: int, entry: Entry) -> list[pron_table.Word]:
    """Return the places where the pronunciations of an entry go."""
    out = []
    for key, form in ("pron", False), ("forms", True):
        n, at = first + 1, 0
        for item in entry.get(key, ()):
            word, skip = item["word"], item.get("skip", 0)
            while n <= last:
                found = [x for x in stands(lines[n - 1], word) if x >= at]
                if len(found) > skip:
                    break
                skip -= len(found)
                n, at = n + 1, 0
            else:
                raise ValueError(f"not found: {word}")
            all_ = [m.start() for m in pron_table.whole(word).finditer(lines[n - 1])]
            nth = all_.index(found[skip]) if found[skip] in all_ else 0
            at = found[skip] + len(word)
            out.append(pron_table.Word(n, word, item["pron"], nth, form))
    return out


def each(entries: list[Entry], body: list[str], work) -> list:
    """Return what `work` gives for all entries: work(body, first line, last line, entry)."""
    found, out = repair.spans(body), []
    if [(x["head"], x["n"]) for x in entries] != list(tsv.numbered(x[0] for x in found)):
        raise ValueError("the headwords are not those of the text")
    for x, (_, first, last) in zip(entries, found, strict=True):
        try:
            out += work(body, first, last, x)
        except ValueError as e:
            raise ValueError(f"{x['head']} {x['n']}: {e}") from None
    return out


def with_etymologies(entries: list[Entry], lines: list[str]) -> list[str]:
    changes = each(entries, lines, lambda body, a, b, x: edits(body, a, b, x.get("etym", [])))
    return patch.replaced(lines, patch.rewrite(lines, changes))


def with_pronunciations(entries: list[Entry], body: list[str]) -> list[str]:
    rows = sorted(each(entries, body, find_words), key=lambda r: r.line)
    changed, size = pron_table.put(body, [r.line for r in rows], rows)
    return patch.replaced(body, [(n, size[n], patch.wrap(x)) for n, x in sorted(changed.items())])


def restore(entries: Iterable[Entry], lines: list[str]) -> list[str]:
    """Return the body of #29765 with the etymologies and pronunciations of the entries."""
    entries = list(entries)
    return with_pronunciations(entries, with_etymologies(entries, lines))


def words_of(lines: list[str]) -> list[list[str]]:
    """Return the words of each paragraph, to compare texts whatever their line breaks."""
    return [" ".join(b).split() for _, b in paragraphs(lines)]


def trimmed(lines: list[str]) -> str:
    return "\n".join(lines).strip("\n") + "\n"


def load(path: Path) -> list[Entry]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def export() -> None:
    """Write the two files of a release."""
    if sources.verify(sources.SINGLE) != "ok":
        sys.exit("#29765 is missing or changed; see `fetch`")
    old = sources.body(sources.path(sources.SINGLE).read_bytes())
    new = repair.repaired(old)
    entries = build(old, new)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / f"{NAME}.jsonl"
    with target.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in entries)
    entries = load(target)
    body = with_etymologies(entries, old)
    different = [(a, b) for a, b in zip(words_of(body), words_of(new), strict=False) if a != b]
    if different or len(words_of(body)) != len(words_of(new)):
        for a, b in different[:10]:
            print(" ".join(a)[:300], " ".join(b)[:300], "", sep="\n", file=sys.stderr)
        sys.exit(f"{len(different)} paragraphs differ from the repaired text")
    result = with_pronunciations(entries, body)
    text = trimmed(result)
    (OUTPUT / f"{NAME}.txt").write_text(text, encoding="utf-8", newline="\n")
    count = collections.Counter(k for x in entries for k in x)
    count["etymologies"] = sum(len(x.get("etym", ())) for x in entries)
    count["changed"] = sum("was" in e for x in entries for e in x.get("etym", ()))
    print(*(f"{k}: {n}" for k, n in count.items()), sep="; ", file=sys.stderr)


def restore_file(data: str, source: str, target: str) -> None:
    """Write the text from a JSONL file and #29765. An existing file is never overwritten."""
    if Path(target).exists():
        sys.exit(f"{target} exists already")
    try:
        lines = sources.body(Path(source).read_bytes())
        text = trimmed(restore(load(Path(data)), lines))
    except StopIteration:
        sys.exit(f"{source}: this is not a Gutenberg text with START and END markers")
    except (OSError, ValueError) as e:
        sys.exit(str(e))
    Path(target).write_text(text, encoding="utf-8", newline="\n")
    print(f"{target}: written", file=sys.stderr)
