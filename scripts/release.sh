#!/bin/sh
# Pack the two files of a release in work/release/. Run scripts/build.sh first.
set -eu
cd "$(dirname "$0")/.."
out=work/release
for kind in txt jsonl; do
    zip=$out/webster-1913-$kind.zip
    rm -f "$zip"
    zip -9 -X -j -q "$zip" "$out/webster-1913.$kind" scripts/release/README.txt LICENSE
done
cd "$out"
sha256sum webster-1913-txt.zip webster-1913-jsonl.zip webster-1913.txt webster-1913.jsonl > SHA256SUMS
cat SHA256SUMS
