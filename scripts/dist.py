"""Write the files of a release into work/dist/: the text, and one table for each kind of values."""

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "work" / "webster-1913.txt"
SEEN = ROOT / "work" / "webster-1913.sha256"  # see fill.py
DIST = ROOT / "work" / "dist"


def main() -> None:
    data = TEXT.read_bytes()
    if not SEEN.exists() or SEEN.read_text().strip() != hashlib.sha256(data).hexdigest():
        sys.exit(f"{TEXT} has corrections; run `make tsv` first")
    DIST.mkdir(exist_ok=True)
    (DIST / TEXT.name).write_bytes(data)
    for kind in "pronunciation", "etymology":
        out = [f"head\t{kind}\n"]
        for path in sorted((ROOT / kind).glob("?.tsv")):
            for line in path.read_text(encoding="utf-8").split("\n")[1:-1]:
                head, value = line.split("\t")
                # without the pronunciations that are not there, or not readable, as `?` and `(#)`
                if kind == "etymology" or any(c.isalnum() for c in value):
                    out.append(head + "\t" + " ".join(value.replace("\\n", " ").split()) + "\n")
        (DIST / f"{kind}.tsv").write_text("".join(out), encoding="utf-8", newline="\n")
        print(f"{kind}: {len(out) - 1}")


if __name__ == "__main__":
    main()
