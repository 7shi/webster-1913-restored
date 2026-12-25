"""Download #29765 of Project Gutenberg, the text that all is made from. placeholder.py checks it."""

import urllib.request
from pathlib import Path

URL = "https://www.gutenberg.org/cache/epub/29765/pg29765.txt"
TARGET = Path(__file__).resolve().parents[1] / "work" / "pg29765.txt"

if __name__ == "__main__":
    request = urllib.request.Request(URL, headers={"User-Agent": "webster-1913-restored"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(data)
