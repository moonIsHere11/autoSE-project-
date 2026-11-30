#!/bin/sh
# Build report/REPORT.pdf from report/REPORT.md (two-column, ACM-style). Needs pandoc and pdflatex.
#   report/build.sh            -> report/REPORT.pdf
# Figures are redrawn with: python3 report/figures/make_figures.py
set -e
cd "$(dirname "$0")"
mkdir -p build
pandoc REPORT.md -f markdown+raw_tex+pipe_tables+tex_math_dollars -t latex \
  --template=template.tex --lua-filter=filter.lua -o build/REPORT.tex
cd build
ln -sf ../figures figures
for i in 1 2; do
  pdflatex -interaction=nonstopmode -halt-on-error REPORT.tex >pdflatex.log 2>&1 || { tail -40 pdflatex.log; exit 1; }
done
cp REPORT.pdf ../REPORT.pdf
echo "wrote report/REPORT.pdf ($(pdfinfo REPORT.pdf | awk '/^Pages/{print $2}') pages)"
