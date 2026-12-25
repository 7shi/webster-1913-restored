"""The Project Gutenberg source texts: where they are, how to fetch them, and how to verify them.

Gutenberg regenerates the header and footer from time to time, so two downloads of the same
ebook can differ as files. Only the body, the lines between the START and END markers, is
hashed and used.
"""

import hashlib
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "sources"
# The tables of the steps that found out what is in data/. Their IDs are not those of data/
ANALYSIS = ROOT / "work" / "analysis"
URL = "https://www.gutenberg.org/cache/epub/{0}/pg{0}.txt"

# The single-file edition: the target of the patch
SINGLE = "29765"
# The split edition typed by MICRA, Inc.: the main evidence for the repairs
SPLIT = [str(n) for n in range(660, 671)]
# An earlier state of the split edition, with tags and with codes for the special letters. Its header
# says that the tags are copyrighted, that the entries are in the public domain, and that anyone may
# strip the tags. Only the text without tags is used, see stripped.py
TAGGED = "673"
TAGGED_URL = "https://www.gutenberg.org/files/673/673.txt"
# This file has no such markers, and is no longer changed: hashed as a whole
TAGGED_SHA256 = "53ec783570fb88f7cd10cf2a08d1fb1e44e399e162ee2b6c8318be5246664455"

# SHA-256 of the body, normalized by body()
BODY_SHA256 = {
    "660": "9069f148755798090a94536d512f165e2c749e969eac71b36f290a012a53be0c",
    "661": "c65f9d4ee50656a61721c16cc3cc8f17a76266d0b71e10abae0c493ca53fb7b5",
    "662": "c8a47b232feaeb4c8935eefa8fcbce5c097d4e2bb3ff66aabfe973ad1aed484c",
    "663": "923775b5fbe096581d03957e751ca0d3188dedb3e17895cef2686034fc6b794c",
    "664": "af7e3923a81ea4e12371628dbb15720eb7d93c60299d08d333c7bf046f60b436",
    "665": "f3955cf56dce0e42b278e10f714b5b1e29b87a3b9b33b943e6f130706eb16f88",
    "666": "f535329ace397896e618023b418418ac745d3b855e01af18b90e18692bf07987",
    "667": "5a23df12992050579c193faa431086dd4f8f149e83b53416f3fc1d0cb664d86e",
    "668": "124ddee2f76c1d7135ecf38c2be02d0502f0c176ffe6f85e1e511b498c21b6a5",
    "669": "44ce934e1208f044d32cb0390bd79ee22968edf8e7eebfa31719cb4e52c35e84",
    "670": "0cf340088d66271ef31780a569863dcb73f89dae8b4fd002f437a5028780e8a6",
    "29765": "3dbd4850052697805412b9c4a4dd0194eb591e7cc0539a86879ba0923d27afbb",
}


def path(ebook: str) -> Path:
    return SOURCES / f"pg{ebook}.txt"


def body(data: bytes) -> list[str]:
    """Return the lines between the START and END markers, without trailing whitespace."""
    lines = [line.rstrip() for line in data.decode("utf-8-sig").split("\n")]
    start = next(i for i, line in enumerate(lines) if line.startswith("*** START"))
    end = next(i for i, line in enumerate(lines) if line.startswith("*** END"))
    return lines[start + 1 : end]


def digest(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def verify(ebook: str) -> str:
    """Return "ok", "missing" or "mismatch"."""
    if not path(ebook).exists():
        return "missing"
    if ebook == TAGGED:
        found = hashlib.sha256(path(ebook).read_bytes()).hexdigest()
        return "ok" if found == TAGGED_SHA256 else "mismatch"
    try:
        found = digest(body(path(ebook).read_bytes()))
    except (StopIteration, UnicodeDecodeError):
        return "mismatch"
    return "ok" if found == BODY_SHA256[ebook] else "mismatch"


def fetch(ebook: str) -> None:
    """Download one text. An existing file is never overwritten."""
    target = path(ebook)
    if target.exists():
        return
    SOURCES.mkdir(exist_ok=True)
    url = TAGGED_URL if ebook == TAGGED else URL.format(ebook)
    request = urllib.request.Request(url, headers={"User-Agent": "webster-1913-restored"})
    partial = target.with_suffix(".part")
    with urllib.request.urlopen(request, timeout=120) as response:
        partial.write_bytes(response.read())
    os.replace(partial, target)
