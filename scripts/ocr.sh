#!/bin/sh
# Read pictures from the scan with GLM-OCR on Ollama.
# usage: sh scripts/ocr.sh [trial|crops]
#        sh scripts/ocr.sh pages|pages-trial [FIRST [LAST]]
# trial, crops: the etymologies, compared with our text at the end; pages: whole pages in pieces.
# FIRST and LAST are image numbers of the scan, such as 0118 0200; both are included.
# Pictures that have been read are skipped, so an interrupted run goes on where it stopped, and runs
# with different numbers can go on side by side.
set -e
cd "$(dirname "$0")/.."
name=${1:-trial}
first=${2:-0000}
last=${3:-9999}
for n in "$first" "$last"; do
    case $n in
    [0-9][0-9][0-9][0-9]) ;;
    *) echo "$n: not an image number of 4 digits" >&2; exit 2 ;;
    esac
done
case $name in
pages*) ;;
*) [ $# -le 1 ] || { echo "$name: numbers are only for pages" >&2; exit 2; } ;;
esac
if [ "$first $last" = "0000 9999" ]; then
    set -- "work/scan/$name"/*.png
else
    # the names of the pages have no spaces
    set -- $(printf '%s\n' "work/scan/$name"/*.png |
        awk -F/ -v a="$first" -v b="$last" '{ n = substr($NF, 1, 4) } n >= a && n <= b')
    [ $# -gt 0 ] || { echo "no pictures from $first to $last" >&2; exit 1; }
fi
uv run llm7shi ocr -o "work/answers/glm-ocr-$name" "$@"
case $name in
trial | crops) uv run webster-1913 ocr-check "work/answers/glm-ocr-$name" ;;
esac
