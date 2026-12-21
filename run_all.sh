#!/usr/bin/env bash
# Full pipeline: data -> experiments -> TikZ figures -> standalone PDFs -> paper.
# Usage: bash run_all.sh            (from the repository root)
set -euo pipefail

echo "[1/5] Downloading dataset"
bash scripts/get_data.sh

echo "[2/5] Running experiments (about 1 minute)"
python scripts/run_experiments.py data/raw/5G-production-dataset

echo "[3/5] Generating TikZ figures (journal style) into paper/figures/tikz"
python scripts/make_tikz.py paper/figures/tikz

if command -v pdflatex >/dev/null 2>&1; then
  echo "[4/5] Compiling standalone figure PDFs into figures/"
  python scripts/make_standalone.py figures journal paper
  (cd paper && pdflatex -interaction=nonstopmode -output-directory=../figures fig_concept.tex >/dev/null \
     && rm -f ../figures/fig_concept.aux ../figures/fig_concept.log)

  if kpsewhich IEEEtran.cls >/dev/null 2>&1; then
    echo "[5/5] Compiling the paper (paper/main.pdf)"
    (cd paper && pdflatex -interaction=nonstopmode main.tex >/dev/null \
       && bibtex main >/dev/null && pdflatex -interaction=nonstopmode main.tex >/dev/null \
       && pdflatex -interaction=nonstopmode main.tex >/dev/null)
  else
    echo "[5/5] Skipped: IEEEtran.cls not found (compile paper/ on Overleaf or install IEEEtran)"
  fi
else
  echo "[4-5/5] Skipped: pdflatex not found (figures are in paper/figures/tikz as TikZ code)"
fi
echo "Done. Results in results/, figures in figures/."
