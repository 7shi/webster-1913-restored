"""Ask an open model to read the places of queue.tsv. The maintainer runs this, not Claude.

`ask measure` hides letters that are known and reports how many come back right. `ask run` asks about
the open places, and `ask judge` lets the model choose between the readings of the editions and of #673 where
the rules of stripped.py leave it open. All send one request for each etymology (judge: for each place) with llm7shi, and append the answers to
measure.jsonl, run.jsonl or judge.jsonl in work/answers/MODEL/ (MODEL_nothink/ with --no-think), or in the
directory given with -o, to compare several outputs. One directory has the answers of one model with
one setting of the thinking. A command that was interrupted goes on where it stopped; etymologies
without a usable answer are asked again.

--max-tokens stops before an etymology that would bring the tokens of this run over the limit. What
an etymology takes is estimated from its length, and from the average of this run once there is one.

The model is named as in llm7shi, with a vendor prefix: ollama:NAME, llama.cpp:NAME, or
openai:NAME@URL for another server. The temperature is not sent, so that the server default applies.
Nothing in the tables is changed: the answers are only checked for their form (see `fits`), and go
into a patch in a later step.

The usage of all requests is shown at the end. For the models of OpenAI, or with --save-usage, it is
also recorded in the usage file of llm7shi.

`ask read` sends the picture of each etymology in regions.tsv (see scan.py) and asks for a transcription,
in read.jsonl. The text that is here is not shown, so that it cannot influence the reading. --trial N
takes N intact and N open etymologies only, and the intact ones show how good the model is.

Each line of the answers has the ID, the model, whether it was thinking, the answers by item, what was
sent for each item, the items whose answer does not fit, the raw answer, the time, the seconds taken
and the tokens used. `?` means that the model does not know.
"""

import argparse
import collections
import difflib
import json
import random
import re
import shutil
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from webster_1913 import reading, scan
from webster_1913.greek import LABEL
from webster_1913.sources import ROOT
from webster_1913.tables import read_table
from webster_1913.text import HOLE_MARK

if TYPE_CHECKING:
    from llm7shi import Client

ANSWERS = ROOT / "work" / "answers"
# Longest answer in characters. Thoughts do not count
MAX_LENGTH = 4000
# For the estimate of the tokens, without thoughts
CHARS_PER_TOKEN = 2.7
TOKENS_PER_ANSWER = 20
PICTURE_TOKENS = 600
TRIAL = 60  # intact and open etymologies each, for `crops`
KINDS = ("hole", "weak", "greek", "vowel", "scan")
GREEK_WORD = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff'’ ,-]+")
SPECIAL = re.compile(r"[^\W\d_]*[āēīōūǣæþðäöüåéèêóáíúý][^\W\d_]*")
Item = tuple[str, str, str, str]  # kind, word, text of the split edition, text of #29765

SYSTEM = """\
You restore damaged etymologies of Webster's Revised Unabridged Dictionary (1913).
Letters and words were lost when the book was typed. Say what the printed book has at the numbered \
places. This is not proofreading: keep the spellings and the views of 1913, and change nothing else.

- The gloss after a place, the headword and the related words tell which word it is. Webster gives \
verbs in the infinitive (to write: γράφειν) and nouns in the nominative.
- Give only what stands at the place itself: no genitive, ending, hyphen or second form added to it. \
A genitive that is lost has a place of its own.
- Write Greek in Greek letters with breathings and accents. Write other languages as Webster does, \
with macrons and accents (AS. hūs, Icel. hūs, OHG. hūs, Goth. þiuda). The AS. diphthongs have an \
acute on the second letter, never a macron: eá, eó (AS. dreám, deóp).
- German nouns begin with a small letter (G. haus).
- If you cannot tell, answer "?". A wrong word is worse than "?".

Answer with one JSON object and nothing else: the number of each place as key, the text for it as \
value.

Example:
Headword: polygraph
Etymology: Gr. ⟦1⟧ writing much; πολύς much, many + ⟦2⟧ to write: cf. F. polygraphe.
1: a missing word (Gr.)
2: a missing word (Gr.)
{"1": "πολυγράφος", "2": "γράφειν"}"""


JUDGE = """\
You compare copies of the etymologies in Webster's Revised Unabridged Dictionary (1913). They were \
typed by hand, and at one word, marked ⟦1⟧, they differ. Say which reading the printed book has.

- One of the readings is usually a typing mistake, or has lost letters or accents. The gloss after the \
word, its language and the related words tell which one.
- This is not proofreading: Webster's spellings, views and abbreviations of 1913 may differ from \
those of today. Do not prefer a reading only because it is the modern spelling.
- _ stands for a letter that was lost. A reading with _ is better than one that hides the loss.
- Copy the reading exactly as it is listed. Never give anything else.
- If you cannot tell, answer "?". A wrong choice is worse than "?".

Answer with one JSON object and nothing else.

Example:
Headword: token
Etymology: OE. token, AS. ⟦1⟧; akin to D. teeken.
Readings of ⟦1⟧: "tacem" or "tacen"
{"1": "tacen"}"""


READ = """\
You transcribe etymologies from the printed Webster's International Dictionary. The picture shows a few \
lines of a column. Find the entry that you are asked for, and copy its etymology: the text in square \
brackets after the part of speech. Brackets with [imp. & p. p. ...], [Written also ...], [Obs.] and \
the like are not the etymology.

- Copy what is printed, letter by letter. Do not correct, translate, complete or shorten anything, and do \
not write what you know but what you see: the book has old and unusual spellings.
- Look closely at the small marks: macron (ā ē ī ō ū ǣ ȳ), breve (ĕ ŭ), acute (á eá eó), circumflex, dots below \
(ṭ ḍ ṛ), æ, ð, þ, ȝ, and in Greek the breathings (ἀ ἁ), the accents (ά ὰ ᾶ) and the iota below (ῳ).
- Join a word that is divided at the end of a line. Keep hyphens that belong to the word (-graph).
- Write small capitals as Titlecase (See Polygraph), and do not mark italics.
- Write _ for a letter that cannot be read. If the etymology of this entry is not in the picture, answer "?".

Answer with one JSON object and nothing else, without the outer brackets:
{"1": "Gr. πολυγράφος writing much; πολύς much, many + γράφειν to write: cf. F. polygraphe."}"""


def bare(s: str) -> str:
    """Remove the accents and the difference between capitals and small letters."""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return s.lower().replace("ς", "σ")


def question(item: Item, language: str) -> str:
    kind, word, split, single = item
    at = f" ({language})" if language != "-" else ""
    if kind == "hole":
        holes = word.count(HOLE_MARK)
        if word == HOLE_MARK:
            return f"a missing word{at}"
        if word == HOLE_MARK * holes:
            return f"a missing word of {holes} letters{at}"
        shown = word.replace(HOLE_MARK, "_")
        return f"the word {shown}{at}: each _ is a missing letter; give the whole word"
    if kind == "vowel":
        return f"the word {word}{at} has lost a vowel, or more; give the whole word"
    if kind == "greek":
        return (
            f"the Greek word {word}, typed as {split}, seems to be misprinted; give the right one"
        )
    sources = " and ".join(f'"{x}"' if x != "-" else "nothing" for x in (split, single))
    now = f', now "{word.replace(HOLE_MARK, "_")}"' if word != "-" else ""
    return f"two copies have {sources} here{now}; give the right text of this place"


def prompt(headword: str, text: str, items: dict[str, Item]) -> str:
    """Return the message for one etymology, with ⟦number⟧ at each place that can be found."""
    if "1" in items and items["1"][0] == "read":
        return f"Transcribe the etymology of the entry: {items['1'][1]}"
    if "1" in items and items["1"][0] == "choice":
        shown = re.sub("«.*?»", "⟦1⟧", text).replace(HOLE_MARK, "_")
        readings = " or ".join(f'"{x}"' for x in items["1"][2].split(" | "))
        return f"Headword: {headword}\nEtymology: {shown}\nReadings of ⟦1⟧: {readings}"
    marks, taken = [], []
    lines = {}
    for n, item in items.items():
        kind, word = item[:2]
        start = -1
        if word != "-":
            for m in re.finditer(rf"(?<![^\W_]){re.escape(word)}(?![^\W_])", text):
                if not any(a < m.end() and m.start() < b for a, b in taken):
                    start = m.start()
                    break
        language = "-"
        if start >= 0:
            taken.append((start, start + len(word)))
            whole = kind == "hole" and not word.replace(HOLE_MARK, "")
            shown = word.replace(HOLE_MARK, "_")
            marks.append((start, len(word), f"⟦{n}⟧" if whole else f"⟦{n}: {shown}⟧"))
            labels = [m[0] for m in LABEL.finditer(text) if m.start() < start]
            language = labels[-1] if labels else "-"
        lines[n] = f"{n}: {question(item, language)}"
    for start, length, shown in sorted(marks, reverse=True):
        text = text[:start] + shown + text[start + length :]
    text = text.replace(HOLE_MARK, "_")
    return "\n".join([f"Headword: {headword}", f"Etymology: {text}", *lines.values()])


def fits(item: Item, answer: str, greek: bool) -> bool:
    """Tell whether an answer has the right form. This does not mean that it is right."""
    kind, word, split, single = item
    if kind == "read":
        return bool(answer)
    if kind == "choice":
        return answer in split.split(" | ")
    if not answer or len(answer) > 60 or HOLE_MARK in answer or re.search(r"[⟦⟧_?]", answer):
        return False
    if kind == "hole":
        holes = word.count(HOLE_MARK)
        if word == HOLE_MARK * holes:
            letters = sum(c.isalpha() for c in answer)
            return (not greek or bool(GREEK.fullmatch(answer))) and holes in (1, letters)
        parts = (re.escape(p) for p in word.split(HOLE_MARK))
        return bool(re.fullmatch(r"(?:[^\W\d_]{1,3}|-)".join(parts), answer))
    if kind == "greek":
        same = difflib.SequenceMatcher(None, bare(word), bare(answer), False).ratio()
        return bool(GREEK.fullmatch(answer)) and same > 0.6
    if kind == "vowel":
        rest = iter(bare(answer))
        extra = len(bare(answer)) - len(bare(word))
        return 0 < extra <= 4 and all(c in rest for c in bare(word))
    near = (
        difflib.SequenceMatcher(None, bare(x), bare(answer)).ratio() for x in (split, single, word)
    )
    return max(near) > 0.5


def read_answer(content: str) -> dict[str, str]:
    """Return the last JSON object in an answer, whatever stands around it."""
    content = re.sub(r"(?s)^.*</think>", "", content)
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", content))):
        try:
            found = json.loads(m[0])
        except ValueError:
            continue
        return {
            str(k): unicodedata.normalize("NFC", v.strip())
            for k, v in found.items()
            if isinstance(v, str)
        }
    return {}


def open_places(kinds: set[str]) -> list[tuple[str, str, dict[str, Item]]]:
    """Return [(ID, etymology, {number: item})] from queue.tsv."""
    items = collections.defaultdict(dict)
    rows = read_table("queue")
    # a hole that a rule put there on suspicion (cut-hole) is asked about as `weak` only
    weak = {(r[0], r[3]) for r in rows if r[2] == "weak"} if "weak" in kinds else set()
    for i, _, kind, word, split, single, _ in rows:
        if kind in kinds and not (kind == "hole" and (i, word) in weak):
            items[i][str(len(items[i]) + 1)] = (kind, word, split, single)
    texts = {r[0]: r[2] for r in read_table("repaired")}
    return [(i, texts[i], found) for i, found in items.items()]


def choices() -> list[tuple[str, str, dict[str, Item]]]:
    """Return the open readings of stripped.tsv as [(ID/item, etymology, {"1": item})]."""
    return [
        (
            f"{i}/{n}",
            text,
            {"1": ("choice", *(x.replace(HOLE_MARK, "_") for x in (word, options)), "-")},
        )
        for i, n, rule, word, _, _, options, text in read_table("stripped")
        if rule == "choice"
    ]


def pictures(trial: int) -> list[tuple[str, str, dict[str, Item]]]:
    """Return the etymologies to read as [(ID, etymology, {"1": item})]; the item has the entry."""
    texts = {r[0]: r[2] for r in read_table("repaired")}
    kinds = {}
    for _, headword_, _, pos, ids, _ in read_table("heads"):
        for i in ids.split(" | "):
            shown = headword_ if pos == "-" else f"{headword_}, {pos}"
            kinds.setdefault(i, shown)
    rows = [r for r in read_table("regions") if r[4] == "open" or trial]
    if trial:
        draw = random.Random(1913)
        groups = ([r for r in rows if r[4] == state] for state in ("known", "open"))
        rows = [r for g in groups for r in draw.sample(g, min(trial, len(g)))]
    return [(r[0], texts[r[0]], {"1": ("read", kinds[r[0]], "-", "-")}) for r in rows]


def crops() -> None:
    """Make the pictures of all etymologies, and copy those of `read --trial 60` to a folder of their own."""
    trial = [i for i, *_ in pictures(TRIAL)]
    scan.cut([r[0] for r in read_table("regions")])
    scan.TRIAL.mkdir(parents=True, exist_ok=True)
    for i in trial:
        shutil.copy(scan.crop_path(i), scan.TRIAL)


def system(items: dict[str, Item]) -> str:
    if any(x[0] == "read" for x in items.values()):
        return READ
    return JUDGE if any(x[0] == "choice" for x in items.values()) else SYSTEM


def known_places(count: int, seed: int = 1913):
    """Return [(ID, etymology with holes, items, {number: what was hidden})].

    A third each: Greek words (as with &?; alone), special letters in words of other languages (as with
    h&?;tu), and words that lost such a vowel without a mark.
    """
    base = {r[0]: r for r in read_table("base")}
    pools: dict[str, list] = {"word": [], "letter": [], "vowel": []}
    for i, doubtful, text in read_table("repaired"):
        if HOLE_MARK in text or doubtful != "-" or not 20 < len(text) < 600:
            continue
        spans = [m.span() for m in GREEK_WORD.finditer(text) if len(m[0]) > 2]
        if spans and "Gr" in text:
            pools["word"].append((i, text, spans))
        elif base[i][3] == "same" and (spans := [m.span() for m in SPECIAL.finditer(text)]):
            pools["letter"].append((i, text, spans))
            pools["vowel"].append((i, text, spans))
    draw = random.Random(seed)
    out = []
    for pool, found in pools.items():
        for i, text, spans in draw.sample(found, min(count, len(found))):
            items, hidden = {}, {}
            for a, b in reversed(spans):
                word = text[a:b]
                if pool == "word":
                    shown, kind = HOLE_MARK, "hole"
                else:
                    special = [n for n, c in enumerate(word) if ord(c) > 127]
                    if pool == "vowel" and not any(word[n] not in "þðÞÐ" for n in special):
                        continue
                    at = next(n for n in special if pool == "letter" or word[n] not in "þðÞÐ")
                    shown = word[:at] + (HOLE_MARK if pool == "letter" else "") + word[at + 1 :]
                    kind = "hole" if pool == "letter" else "vowel"
                    if len(shown) < 2:
                        continue
                n = str(spans.index((a, b)) + 1)
                items[n], hidden[n] = (kind, shown, "-", "-"), word
                text = text[:a] + shown + text[b:]
            if items:
                order = sorted(items, key=int)
                out.append(
                    (
                        f"{pool}:{i}",
                        text,
                        {n: items[n] for n in order},
                        {n: hidden[n] for n in order},
                    )
                )
    return out


def headword(i: str) -> str:
    return i.removeprefix("word:").removeprefix("letter:").removeprefix("vowel:").rsplit("#", 1)[0]


def model_name(model: str) -> str:
    """Return the name to record, without the address of the server."""
    return model.split("@")[0]


def token_count(value: str) -> int:
    """Read a number of tokens such as 10000, 10K or 8.5M."""
    scale = {"K": 1_000, "M": 1_000_000}.get(value[-1:].upper(), 1)
    try:
        return round(float((value[:-1] if scale > 1 else value).replace(",", "")) * scale)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a token count: {value!r} (e.g. 10000, 10K, 8.5M)")


def estimate(i: str, text: str, items: dict[str, Item]) -> int:
    """Estimate the tokens of a question and its answer, without thoughts."""
    chars = len(system(items)) + len(prompt(headword(i), text, items))
    if system(items) is READ:
        chars += len(text) * 2 + PICTURE_TOKENS * CHARS_PER_TOKEN
    return round(chars / CHARS_PER_TOKEN) + TOKENS_PER_ANSWER * len(items)


def make_client(args) -> "Client":
    # imported here, because it is slow and the other commands do not need it
    from llm7shi import Client
    from llm7shi.compat import LOCAL_SERVER_VENDORS, OPENAI_COMPATIBLE_VENDORS

    # Only servers with Chat Completions take the limit in tokens. For the others there are MAX_LENGTH
    # and the check for repetition in llm7shi
    vendor = args.model.split(":")[0]
    limited = "@" in args.model or vendor in {*LOCAL_SERVER_VENDORS, *OPENAI_COMPATIBLE_VENDORS}
    client = Client(
        model=args.model,
        include_thoughts=not args.no_think,
        show_params=False,
        max_length=MAX_LENGTH,
        keep_history=False,
        show_usage=True,
        extra_body={"max_tokens": args.answer_tokens} if limited else None,
    )
    client.set_system_prompt({"judge": JUDGE, "read": READ}.get(args.what, SYSTEM))
    return client


def ask(client: "Client", i: str, text: str, items: dict[str, Item]) -> dict:
    """Ask about one etymology, a second time if an answer is missing.

    An empty content is not asked about again: the client has already tried it several times.
    """
    message = prompt(headword(i), text, items)
    images = [scan.crop_path(i)] if items.get("1", ("",))[0] == "read" else None
    answers, content = {}, ""
    for _ in range(2):
        content = client(message, images=images).text.strip()
        answers = {n: a for n, a in read_answer(content).items() if n in items}
        if answers.keys() == items.keys() or not content:
            break
    greek = {n: "(Gr" in x for n, x in ((x.split(":")[0], x) for x in message.split("\n")[2:])}
    unfit = [
        n for n, a in answers.items() if a != "?" and not fits(items[n], a, greek.get(n, False))
    ]
    return {
        "id": i,
        "model": model_name(client.model),
        "think": client.include_thoughts,
        "answers": answers,
        "items": items,
        "unfit": unfit,
        "raw": content,
    }


def read_done(path: Path) -> dict[str, dict]:
    """Return the usable answers of a file by ID. The last one counts."""
    done = {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue  # the last line of an interrupted run
                if row["answers"].keys() == row["items"].keys():
                    done[row["id"]] = row
    return done


def is_done(done: dict[str, dict], i: str, items: dict[str, Item]) -> bool:
    """Tell whether there is an answer to the same question."""
    return i in done and read_items(done[i]) == items


def end_line(path: Path) -> None:
    """Close a last line that was cut off, so that the next one does not continue it."""
    if path.exists() and (data := path.read_bytes()) and not data.endswith(b"\n"):
        with path.open("ab") as f:
            f.write(b"\n")


def score(done: dict[str, dict], known) -> None:
    """Print how many hidden words came back."""
    count = collections.defaultdict(collections.Counter)
    for i, _, _, hidden in known:
        for n, word in hidden.items() if i in done else ():
            answer = done[i]["answers"][n]
            c = count[i.split(":")[0]]
            c["places"] += 1
            c["unknown"] += answer == "?"
            c["unfit"] += n in done[i]["unfit"]
            c["exact"] += answer == word
            c["letters"] += bare(answer) == bare(word)
            c["fitting but wrong"] += (
                answer != "?" and n not in done[i]["unfit"] and bare(answer) != bare(word)
            )
    names = ("places", "exact", "letters", "unknown", "unfit", "fitting but wrong")
    print("\t".join(["hidden", *names]))
    for pool, c in count.items():
        shares = (f"{c[x]} ({c[x] / c['places']:.0%})" for x in names[1:])
        print("\t".join([pool, str(c["places"]), *shares]))
    print("letters: right apart from accents and capitals")


def send(args, todo: list, path: Path) -> int:
    """Ask about todo, append the answers to path, and return how many requests failed."""
    from llm7shi.usage import append_usage, find_usage_file, print_today_totals

    usage_path = None  # set only when the usage is to be recorded
    if args.model.startswith(("openai:", "gpt-")) or args.save_usage:
        usage_path = find_usage_file()
    client = make_client(args)
    path.parent.mkdir(parents=True, exist_ok=True)
    end_line(path)
    started, asked, failed, used = time.time(), 0, 0, 0
    done, size = read_done(path), path.stat().st_size if path.exists() else 0
    try:
        with path.open("a", encoding="utf-8") as f:
            for n, (i, text, items) in enumerate(todo, 1):
                # todo has only what was open at the start, but another run may have written since
                if path.stat().st_size != size:
                    done, size = read_done(path), path.stat().st_size
                limit = f"/{args.max_tokens:,}" if args.max_tokens is not None else ""
                tokens = f"(used: {used:,}{limit})"
                if is_done(done, i, items):
                    print(f"\n--- ({n}/{len(todo)}) {i} {tokens}: skipped, already answered ---")
                    continue
                expected = max(estimate(i, text, items), round(used / asked) if asked else 0)
                if args.max_tokens is not None and used + expected > args.max_tokens:
                    print(
                        f"\nstopped before {i}, {n - 1}/{len(todo)}: {used:,} tokens used + "
                        f"{expected:,} expected > --max-tokens {args.max_tokens:,}",
                        file=sys.stderr,
                    )
                    break
                print(f"\n--- ({n}/{len(todo)}) {i} {tokens} ---")
                asked += 1
                calls, begun, row = len(client.usages), time.time(), None
                try:
                    row = ask(client, i, text, items)
                except Exception as e:  # each vendor has its own errors
                    failed += 1
                    print(f"{i}: {type(e).__name__}: {e}", file=sys.stderr)
                    if failed >= 5 and failed == asked:
                        sys.exit("the first requests all failed; check the server and --model")
                usages = client.usages[calls:]
                # a server that reports no usage must not switch the limit off
                used += (sum(usages).total_tokens if usages else None) or expected
                if row is None:
                    continue
                row["time"] = datetime.now().astimezone().isoformat(timespec="seconds")
                row["seconds"] = round(time.time() - begun, 1)
                row["usage"] = sum(usages).to_dict() if usages else {}
                line = json.dumps(row, ensure_ascii=False) + "\n"
                f.write(line)
                if row["answers"].keys() == items.keys():
                    done[i] = row
                f.flush()
                size += len(line.encode("utf-8"))
                if n % 20 == 0 or n == len(todo):
                    left = (time.time() - started) / asked * (len(todo) - n) / 60
                    print(
                        f"\n{n}/{len(todo)}; about {left:.0f} min left; {used:,} tokens",
                        file=sys.stderr,
                    )
    finally:
        # also after an interruption: what was used until then counts
        if client.usages:
            if usage_path is not None:
                append_usage(sum(client.usages), args.model, usage_path)
            print(f"\n--- Total Usage ---\n{sum(client.usages)}")
            if usage_path is not None:
                print()
                print_today_totals(usage_path, models=[args.model])
            print()
    return failed


def work(args) -> None:
    """Run the command line of `ask`."""
    if model_name(args.model).endswith(":"):
        sys.exit("--model: give the name too, also for llama.cpp:, to keep the answers apart")
    known = known_places(args.count) if args.what == "measure" else []
    kinds = set(args.kinds.split(","))
    if unknown := kinds - set(KINDS):
        sys.exit(f"unknown kinds: {', '.join(sorted(unknown))}")
    if args.what == "judge":
        todo = choices()
    elif args.what == "read":
        todo = pictures(args.trial)
        asked = {t[0]: t[1] for t in todo}
    else:
        todo = [k[:3] for k in known] if args.what == "measure" else open_places(kinds)
    name = re.sub(r"[^\w.-]+", "_", model_name(args.model))
    folder = args.output or ANSWERS / (name + ("_nothink" if args.no_think else ""))
    path = folder / f"{args.what}.jsonl"
    done = read_done(path)
    setting = model_name(args.model), not args.no_think
    if other := {(r["model"], r["think"]) for r in done.values()} - {setting}:
        found = ", ".join(f"{m} ({'thinking' if t else 'no thinking'})" for m, t in sorted(other))
        sys.exit(f"{path} has answers of {found}; give another directory with -o")
    todo = [t for t in todo if not is_done(done, t[0], t[2])]
    todo = todo[: args.limit] if args.limit else todo
    places = sum(len(t[2]) for t in todo)
    print(f"to ask: {places} places in {len(todo)} etymologies; done: {len(done)}", file=sys.stderr)
    if args.dry_run:
        print({"judge": JUDGE, "read": READ}.get(args.what, SYSTEM))
        for i, text, items in todo[:5]:
            print("-" * 20, i, prompt(headword(i), text, items), sep="\n")
        total = sum(estimate(*t) for t in todo)
        print(f"estimated tokens without thoughts: {total:,}", file=sys.stderr)
        return
    if args.what == "read":
        scan.cut([t[0] for t in todo])
    failed = send(args, todo, path) if todo else 0
    done = read_done(path)
    if args.what == "measure":
        score(done, known)
        return
    if args.what == "read":
        rows = [(i, asked[i], r["answers"]["1"]) for i, r in done.items() if i in asked]
        print(f"not in the picture: {sum(a == '?' for *_, a in rows)}")
        reading.report([r for r in rows if r[2] != "?"])
        print(f"written: {path}; failed: {failed}", file=sys.stderr)
        return
    count = collections.Counter()
    for row in done.values():
        for n, a in row["answers"].items():
            state = "unknown" if a == "?" else "unfit" if n in row["unfit"] else "fits"
            count[row["items"][n][0], state] += 1
    for (kind, state), n in sorted(count.items()):
        print(f"{kind}\t{state}\t{n}")
    print(f"written: {path}; failed: {failed}", file=sys.stderr)


def read_items(row: dict) -> dict[str, Item]:
    return {n: tuple(x) for n, x in row["items"].items()}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("what", choices=("measure", "run", "judge", "read"))
    parser.add_argument(
        "-m", "--model", required=True, help="model with vendor prefix, e.g. ollama:NAME"
    )
    parser.add_argument(
        "-o", "--output", type=Path, help="directory of the answers (default: work/answers/MODEL)"
    )
    parser.add_argument("--kinds", default=",".join(KINDS), help="kinds of queue.tsv, for run")
    parser.add_argument(
        "--count", type=int, default=100, help="etymologies of each sort, for measure"
    )
    parser.add_argument(
        "--trial", type=int, default=0, help="for read: this many intact and open ones only"
    )
    parser.add_argument("--limit", type=int, default=0, help="ask about the first ones only")
    parser.add_argument(
        "--max-tokens",
        type=token_count,
        help="stop before the tokens of this run exceed this (e.g. 500K, 10M)",
    )
    parser.add_argument(
        "--answer-tokens",
        type=int,
        default=8192,
        help="limit of one answer with its thoughts (not for ollama:)",
    )
    parser.add_argument("--no-think", action="store_true", help="turn the thinking off")
    parser.add_argument("--save-usage", action="store_true", help="record the usage of any model")
    parser.add_argument("--dry-run", action="store_true", help="show some requests, send nothing")
