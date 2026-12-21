"""Write pgfplots/TikZ figures (and colour themes) from results/*.csv.
Usage (from the repository root): python scripts/make_tikz.py [output_dir]

Creates, in <output_dir>:
  styles.tex                 base axis style; loads the default theme
  themes/theme_<name>.tex    colour themes (policy colours, markers, diagram colours)
  fig_system.tex             system-model diagram
  fig_<name>.tex             result plots, style A (markers + error bars)
  fig_<name>_bands.tex       result plots, style B (clean lines + shaded bands)
"""
import os
import sys

import pandas as pd

OUT = sys.argv[1] if len(sys.argv) > 1 else "paper/figures/tikz"
os.makedirs(f"{OUT}/themes", exist_ok=True)

# policy key -> (style name, legend label)
POL = [
    ("Periodic", "pPer", "Periodic"),
    ("Random", "pRnd", "Random"),
    ("Uncertainty-pull (fixed Q)", "pUfx", "Unc.-pull (fixed)"),
    ("Uncertainty-pull (adaptive Q)", "pUad", "Unc.-pull (adaptive)"),
    ("Event-push (VoI)", "pEvt", "Event-push"),
    ("Hybrid VoI+AoI", "pHyb", "Hybrid VoI+AoI"),
    ("Uncertainty-pull (adaptive Q, naive)", "pNai", "Unc.-pull (naive)"),
]
KEYS = ["Per", "Rnd", "Ufx", "Uad", "Evt", "Hyb", "Nai"]
MARKS = {"Per": "*", "Rnd": "triangle*", "Ufx": "square*", "Uad": "diamond*",
         "Evt": "pentagon*", "Hyb": "star", "Nai": "x"}

# ---------------------------------------------------------------- themes
THEMES = {
    # colour-blind safe (Okabe & Ito, 2008)
    "okabeito": dict(Per="0072B2", Rnd="E69F00", Ufx="56B4E9", Uad="009E73",
                     Evt="CC79A7", Hyb="D55E00", Nai="999999"),
    # Tableau 10
    "tableau": dict(Per="4E79A7", Rnd="F28E2B", Ufx="76B7B2", Uad="59A14F",
                    Evt="B07AA1", Hyb="E15759", Nai="BAB0AC"),
    # ColorBrewer Dark2
    "dark2": dict(Per="7570B3", Rnd="E6AB02", Ufx="66A61E", Uad="1B9E77",
                  Evt="E7298A", Hyb="D95F02", Nai="808080"),
    # deep "journal" palette
    "journal": dict(Per="1F3A93", Rnd="B9770E", Ufx="2E86C1", Uad="138D75",
                    Evt="7D3C98", Hyb="C0392B", Nai="7F8C8D"),
    # print-friendly greyscale: identity carried by dash pattern and marker
    "grayscale": dict(Per="000000", Rnd="7A7A7A", Ufx="4D4D4D", Uad="262626",
                      Evt="5E5E5E", Hyb="000000", Nai="A6A6A6"),
}
DASH = {"grayscale": {"Per": "solid", "Rnd": "dotted", "Ufx": "dashdotted",
                      "Uad": "densely dashed", "Evt": "loosely dashed",
                      "Hyb": "densely dashdotted, line width=1.3pt", "Nai": "densely dotted"}}

for name, col in THEMES.items():
    lines = [f"% Colour theme '{name}' for the dtsync figures"]
    lines += [f"\\definecolor{{c{k}}}{{HTML}}{{{col[k]}}}" for k in KEYS]
    lines.append(r"\pgfplotsset{")
    for k in KEYS:
        dash = DASH.get(name, {}).get(k, "dashed" if k == "Nai" else "solid")
        lines.append(f"  p{k}/.style={{color=c{k}, mark={MARKS[k]}, mark options={{solid, fill=c{k}}}, {dash}}},")
    lines.append("}")
    # diagram colours
    if name == "grayscale":
        lines += [r"\colorlet{cBoxPNE}{black!12}", r"\colorlet{cBoxDT}{black!6}",
                  r"\colorlet{cBoxApp}{black!3}", r"\colorlet{cEdge}{black!80}"]
    else:
        lines += [r"\colorlet{cBoxPNE}{cPer!14}", r"\colorlet{cBoxDT}{cHyb!14}",
                  r"\colorlet{cBoxApp}{cUad!14}", r"\colorlet{cEdge}{black!75}"]
    open(f"{OUT}/themes/theme_{name}.tex", "w").write("\n".join(lines) + "\n")

STYLES = r"""% Base style for the dtsync figures. In the preamble:
%   \usepackage{pgfplots}\pgfplotsset{compat=1.18}
%   \usepgfplotslibrary{groupplots}\usetikzlibrary{calc,positioning,arrows.meta}
%   \input{figures/tikz/styles}
% To change colours, replace the theme below by any file in themes/.
\pgfplotsset{
  dtbase/.style={
    font=\small, grid=major, grid style={gray!22, line width=0.5pt},
    axis line style={black!70, line width=0.6pt}, tick style={black!70},
    tick label style={font=\footnotesize}, label style={font=\small},
    title style={font=\small\bfseries},
    legend style={font=\footnotesize, draw=black!25, fill=white, fill opacity=0.9,
                  text opacity=1, rounded corners=1pt, inner sep=2pt},
    legend cell align=left,
    every axis plot/.append style={line width=1.4pt, mark size=2.0pt}},
  bandstyle/.style={every axis plot/.append style={mark=none, line width=1.7pt}},
}
\input{figures/tikz/themes/theme_journal}
"""
open(f"{OUT}/styles.tex", "w").write(STYLES)

# ---------------------------------------------------------------- system diagram
SYSTEM = r"""\begin{tikzpicture}[
  font=\small, >={Stealth[length=2.6mm]},
  box/.style={draw=cEdge, rounded corners=3pt, line width=1pt, align=center,
              minimum width=2.6cm, minimum height=1.7cm, fill=#1},
  box/.default=white]
\node[box=cBoxPNE] (pne) {\textbf{PNE}\\[2pt] state $\mathbf{x}_t$\\ mirror $\tilde{\mathbf{x}}_t$};
\node[box=cBoxDT, right=2.3cm of pne] (dt) {\textbf{Digital twin}\\[2pt] estimate $\hat{\mathbf{x}}_t$\\ uncertainty $P_t$};
\node[box=cBoxApp, minimum height=1.0cm, below=0.8cm of dt] (app) {\textbf{Applications}\\ link adapt., coverage};
\draw[->, line width=0.9pt, cEdge] ([yshift=4pt]pne.east) -- node[above, align=center, text=black, font=\footnotesize] {measurement $z_t$\\ (push: $\delta$)} ([yshift=4pt]dt.west);
\draw[<-, line width=0.9pt, dashed, cEdge] ([yshift=-8pt]pne.east) -- node[below, align=center, text=black, font=\footnotesize] {request\\ (pull: $\gamma$)} ([yshift=-8pt]dt.west);
\draw[->, line width=0.9pt, cEdge] (dt) -- (app);
\node[below=0.3cm of pne, align=center, text=black!75, font=\footnotesize] {channel: latency $d$,\\ loss $p$, budget $\rho$};
\end{tikzpicture}
"""
open(f"{OUT}/fig_system.tex", "w").write(SYSTEM)


def coords(x, y, err=None):
    if err is None:
        return " ".join(f"({a:.4g},{b:.4g})" for a, b in zip(x, y))
    return " ".join(f"({a:.4g},{b:.4g}) +- (0,{e:.3g})" for a, b, e in zip(x, y, err))


def band(x, y, e, sty):
    """Closed polygon for a +-1 s.d. band (style B)."""
    up = [(a, b + c) for a, b, c in zip(x, y, e)]
    lo = [(a, max(b - c, 1e-9)) for a, b, c in zip(x, y, e)][::-1]
    pts = " ".join(f"({a:.4g},{b:.4g})" for a, b in up + lo)
    col = sty.replace("p", "c", 1)
    return f"\\addplot[fill={col}, fill opacity=0.15, draw=none, forget plot] coordinates {{{pts}}} --cycle;"


def write(name, lines):
    open(f"{OUT}/{name}.tex", "w").write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- budget sweep (E1)
d = pd.read_csv("results/E1_budget_sweep.csv")
d = d[d.subset == "All"]
g = d.groupby(["policy", "target_rate"])[["rate", "bits_total", "fidelity", "mean_AoI"]]
m, s = g.mean().reset_index(), g.std().reset_index()
panels = [("bits_total", r"Information $I$ [bits/sample]", "", True),
          ("fidelity", r"Joint fidelity $\mathcal{F}$", "", True),
          ("mean_AoI", r"Mean AoI [s]", "ymode=log,", False)]
for variant in ("A", "B"):
    base = "dtbase" + (", bandstyle" if variant == "B" else "")
    L = [r"\begin{tikzpicture}",
         f"\\begin{{groupplot}}[{base}, group style={{group size=3 by 1, horizontal sep=1.55cm}},",
         r"  width=0.335\textwidth, height=5.6cm, xmode=log, xmin=0.015, xmax=0.65,",
         r"  xtick={0.02,0.05,0.1,0.2,0.5}, xticklabels={0.02,0.05,0.1,0.2,0.5},",
         r"  xlabel={Synchronization rate [updates/s]}]"]
    for i, (col, ylabel, extra, errs) in enumerate(panels):
        opts = f"ylabel={{{ylabel}}}, {extra}"
        if i == 0:
            opts += r" legend to name=budgetleg, legend columns=4,"
        L.append(f"\\nextgroupplot[{opts}]")
        for pol, sty, lab in POL:
            mm, ss = m[m.policy == pol], s[s.policy == pol]
            if variant == "A" and errs:
                L.append(f"\\addplot+[{sty}, error bars/.cd, y dir=both, y explicit] coordinates {{{coords(mm.rate, mm[col], ss[col])}}};")
            else:
                if variant == "B" and errs:
                    L.append(band(mm.rate, mm[col], ss[col], sty))
                L.append(f"\\addplot+[{sty}] coordinates {{{coords(mm.rate, mm[col])}}};")
            if i == 0:
                L.append(f"\\addlegendentry{{{lab}}}")
    L += [r"\end{groupplot}",
          r"\node[anchor=north] at ($(group c2r1.south)+(0,-1.15cm)$) {\pgfplotslegendfromname{budgetleg}};",
          r"\end{tikzpicture}"]
    write("fig_budget" + ("_bands" if variant == "B" else ""), L)

# ---------------------------------------------------------------- channel (E2)
e = pd.read_csv("results/E2_channel.csv")
sub = [p for p in POL if p[0] in ("Periodic", "Uncertainty-pull (adaptive Q)", "Event-push (VoI)", "Hybrid VoI+AoI")]
for variant in ("A", "B"):
    base = "dtbase" + (", bandstyle" if variant == "B" else "")
    L = [r"\begin{tikzpicture}",
         f"\\begin{{groupplot}}[{base}, group style={{group size=1 by 2, vertical sep=1.5cm}},",
         r"  width=\columnwidth, height=4.6cm, ymin=0, ymax=3.8, ytick={0,1,2,3},",
         r"  ylabel={Information $I$ [bits/sample]}]",
         r"\nextgroupplot[xlabel={Latency $d$ [s] (no loss)}, xtick={0,1,2,5,10},",
         r"  legend to name=chanleg, legend columns=2, legend style={draw=none, fill=none}]"]
    for pol, sty, lab in sub:
        q = e[(e.policy == pol) & (e.loss == 0)].sort_values("delay")
        L.append(f"\\addplot+[{sty}] coordinates {{{coords(q.delay, q.bits_total)}}};")
        L.append(f"\\addlegendentry{{{lab}}}")
    L.append(r"\nextgroupplot[xlabel={Packet loss $p$ [\%] (latency 2\,s)}, xtick={0,10,30,50}]")
    for pol, sty, lab in sub:
        q = e[(e.policy == pol) & (e.delay == 2)].sort_values("loss")
        L.append(f"\\addplot+[{sty}] coordinates {{{coords(q.loss * 100, q.bits_total)}}};")
    L += [r"\end{groupplot}",
          r"\node[anchor=south] at ($(group c1r1.north)+(0,0.15cm)$) {\pgfplotslegendfromname{chanleg}};",
          r"\end{tikzpicture}"]
    write("fig_channel" + ("_bands" if variant == "B" else ""), L)

# ---------------------------------------------------------------- calibration (E3)
c = pd.read_csv("results/E3_calibration.csv")
for variant in ("A", "B"):
    base = "dtbase" + (", bandstyle" if variant == "B" else "")
    L = [r"\begin{tikzpicture}",
         f"\\begin{{groupplot}}[{base}, group style={{group size=1 by 2, vertical sep=2.2cm}},",
         r"  width=\columnwidth, height=4.6cm, xmin=0.48, xmax=1.0, ymin=0.48, ymax=1.0,",
         r"  xtick={0.5,0.6,0.7,0.8,0.9,1}, ytick={0.5,0.6,0.7,0.8,0.9,1},",
         r"  xlabel={Nominal coverage $1-\alpha$}, ylabel={Empirical coverage}]"]
    for j, subset in enumerate(["Static sessions", "Driving sessions"]):
        key = subset.split()[0]
        opts = f"title={{{subset}}}"
        if j == 0:
            opts += r", legend to name=calleg, legend columns=3, legend style={draw=none, fill=none}"
        L.append(f"\\nextgroupplot[{opts}]")
        L.append(r"\addplot[black!55, densely dotted, line width=1pt, mark=none" + (", forget plot" if j else "") + r"] coordinates {(0.48,0.48) (1,1)};")
        if j == 0:
            L.append(r"\addlegendentry{Ideal}")
        for mdl, sty, lab in [("Periodic (fixed Q)", "pPer", r"Fixed $\hat{q}$"), ("Periodic", "pHyb", r"Adaptive $\hat{q}$")]:
            q = c[(c.subset == key) & (c.model == mdl)].groupby("nominal").empirical.mean()
            L.append(f"\\addplot+[{sty}] coordinates {{{coords(q.index, q.values)}}};")
            if j == 0:
                L.append(f"\\addlegendentry{{{lab}}}")
    L += [r"\end{groupplot}",
          r"\node[anchor=south] at ($(group c1r1.north)+(0,0.6cm)$) {\pgfplotslegendfromname{calleg}};",
          r"\end{tikzpicture}"]
    write("fig_calibration" + ("_bands" if variant == "B" else ""), L)

# ---------------------------------------------------------------- link adaptation (E4)
l4 = pd.read_csv("results/E4_link_adaptation.csv")
for variant in ("A", "B"):
    base = "dtbase" + (", bandstyle" if variant == "B" else "")
    L = [r"\begin{tikzpicture}",
         f"\\begin{{axis}}[{base}, width=\\columnwidth, height=6cm, xmin=0, xmax=30, ymin=0.25, ymax=0.75,",
         r"  xtick={0,5,10,15,20,25,30}, xlabel={Block error rate [\%]}, ylabel={Normalized goodput $G$},",
         r"  legend pos=south east]"]
    curves = []
    for (mdl, rule), sty, lab in [(("Periodic", "constant back-off"), "pNai", "Constant back-off"),
                                  (("Periodic (fixed Q)", "sigma-scaled back-off"), "pPer", r"$z\sigma$ back-off, fixed $\hat{q}$"),
                                  (("Periodic", "sigma-scaled back-off"), "pHyb", r"$z\sigma$ back-off, adaptive $\hat{q}$")]:
        q = l4[(l4.model == mdl) & (l4.rule == rule)].sort_values("BLER")
        q = q[q.BLER <= 0.30]
        L.append(f"\\addplot+[{sty}, mark size=1.8pt] coordinates {{{coords(q.BLER * 100, q.goodput)}}};")
        L.append(f"\\addlegendentry{{{lab}}}")
    L += [r"\draw[black!50, dashed, line width=0.8pt] (axis cs:10,0.25) -- (axis cs:10,0.75);",
          r"\end{axis}", r"\end{tikzpicture}"]
    write("fig_link_adaptation" + ("_bands" if variant == "B" else ""), L)
print("written to", OUT)
