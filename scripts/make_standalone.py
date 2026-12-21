"""Write one self-contained, compilable .tex per figure (journal theme inlined)
and compile each to a vector PDF (+ 300-dpi PNG preview).
Usage (from the repository root):
    python scripts/make_standalone.py [out_dir] [theme] [paper_dir]
"""
import os
import re
import shutil
import subprocess
import sys

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "figures")
THEME = sys.argv[2] if len(sys.argv) > 2 else "journal"
PAPER = sys.argv[3] if len(sys.argv) > 3 else "paper"
os.chdir(PAPER)
FIGS = ["fig_system", "fig_budget", "fig_channel", "fig_calibration", "fig_link_adaptation"]
os.makedirs(OUT, exist_ok=True)

styles = open("figures/tikz/styles.tex").read()
styles = re.sub(r"\\input\{figures/tikz/themes/theme_\w+\}\s*", "", styles)
theme = open(f"figures/tikz/themes/theme_{THEME}.tex").read()

TEMPLATE = r"""%% Standalone figure -- compiles on its own: pdflatex {name}.tex
%% To use in an IEEE paper, copy the tikzpicture into a figure environment
%% and load the packages, colours and styles below in the preamble.
\documentclass[border=5pt]{{standalone}}
\usepackage{{amsmath,amssymb}}
\usepackage{{tikz}}
\usetikzlibrary{{positioning,arrows.meta,calc}}
\usepackage{{pgfplots}}
\pgfplotsset{{compat=1.18}}
\usepgfplotslibrary{{groupplots}}

%% ---- base style ----
{styles}
%% ---- colour theme: {theme_name} ----
{theme}
\begin{{document}}
\setlength{{\textwidth}}{{516pt}}%   IEEE two-column text width
\setlength{{\columnwidth}}{{252pt}}% IEEE column width
{body}
\end{{document}}
"""

for f in FIGS:
    body = open(f"figures/tikz/{f}.tex").read()
    tex = TEMPLATE.format(name=f, styles=styles.strip(), theme=theme.strip(),
                          theme_name=THEME, body=body.strip())
    path = f"{OUT}/{f}.tex"
    open(path, "w").write(tex)
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{f}.tex"],
                       cwd=OUT, capture_output=True, text=True)
    log = open(f"{OUT}/{f}.log").read()
    over = re.findall(r"Overfull \\hbox \(([\d.]+)pt", log)
    print(f, "OK" if r.returncode == 0 else "FAILED", "overfull:", over or "none")
    if shutil.which("pdftoppm") and r.returncode == 0:
        subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", f"{f}.pdf", f], cwd=OUT)
    for ext in ("aux", "log"):
        p = f"{OUT}/{f}.{ext}"
        if os.path.exists(p):
            os.remove(p)
