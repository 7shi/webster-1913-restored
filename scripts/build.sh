#!/bin/sh
# Make the files of a release from #29765, which is downloaded if it is missing, and data/. Takes about 2 minutes.
set -eu
cd "$(dirname "$0")/.."
uv run webster-1913 fetch
uv run webster-1913 export
