#!/usr/bin/env bash
set -u
set -o pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
if ! command -v pandoc >/dev/null 2>&1; then
    printf '%s\n' 'NOT RUN: pandoc is missing' >&2
    exit 1
fi
engine=''
for candidate in xelatex pdflatex wkhtmltopdf; do
    if command -v "$candidate" >/dev/null 2>&1; then
        engine="$candidate"
        break
    fi
done
if [[ -z "$engine" ]]; then
    printf '%s\n' 'NOT RUN: no PDF engine found (tried xelatex, pdflatex, wkhtmltopdf)' >&2
    exit 1
fi
if [[ "$engine" == "wkhtmltopdf" ]]; then
    pandoc README.md -o report.pdf --pdf-engine="$engine"
else
    pandoc README.md -o report.pdf --pdf-engine="$engine" --metadata title="INT6 Quantization Effectiveness Validation Using Renode"
fi
printf '%s\n' 'PDF_PASS: report.pdf'
