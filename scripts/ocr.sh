#!/bin/sh
# Read the pictures of the etymologies with GLM-OCR on Ollama, and compare them with our text.
# usage: sh scripts/ocr.sh [trial|crops]    An interrupted run goes on where it stopped.
set -e
cd "$(dirname "$0")/.."
name=${1:-trial}
uv run llm7shi ocr -o "work/answers/glm-ocr-$name" "work/scan/$name"/*.png
uv run webster-1913 ocr-check "work/answers/glm-ocr-$name"
