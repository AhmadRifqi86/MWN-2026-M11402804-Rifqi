#!/usr/bin/env python3
"""Final project — flowchart of one mm-edca run and of the experiment pipeline.

Output: assets/img/final/fin_flowchart.png
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "img", "final")
INK, MUTED, ACC, PEAK, HAIR = "#141a24", "#586274", "#2f63e6", "#d97a2b", "#cdd4de"
CARD, CARD2, WARM = "#ecf1fc", "#f6f8fb", "#fbeee3"


def box(ax, x, y, w, h, title, body, fc=CARD2, ec=HAIR, tc=ACC):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.012",
                                fc=fc, ec=ec, lw=1.1))
    ax.text(x + 0.012, y + h - 0.02, title, fontsize=8.6, weight="bold", color=tc, va="top",
            family="monospace")
    ax.text(x + 0.012, y + h - 0.052, body, fontsize=8.1, color=INK, va="top", linespacing=1.36)


def arrow(ax, x0, y0, x1, y1, color=MUTED):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12,
                                 color=color, lw=1.4))


fig = plt.figure(figsize=(14, 8.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1)
ax.set_ylim(0.0, 1)
ax.axis("off")

ax.text(0.02, 0.97, "One simulation run — mm-edca.cc", fontsize=12, weight="bold", color=INK)
W, H, X = 0.44, 0.098, 0.02
steps = [
    ("1 · PARAMETERS", "traffic model (sat | poisson | mmpp | real), n or n(t), rate or λ(t), seed,\n"
                       "EDCA policy: CWmin, CWmax, AIFSN per AC; optional controller", CARD, ACC),
    ("2 · BUILD THE BSS  (kept from A4)", "1 AP + n STAs on a 5 m circle, ideal channel, uplink\n"
                                          "802.11a 54 Mb/s data, 24 Mb/s control · TXOP 0 · retry 7", CARD2, ACC),
    ("3 · FOUR FLOWS PER STATION", "VO (UP 6) · VI (UP 5) · BE (UP 0) · BK (UP 1)\n"
                                   "message sizes per class; > 1400 B split into packets", WARM, PEAK),
    ("4 · ARRIVAL PROCESS", "sat: refill 5 packets · poisson · mmpp (0.1 s ON / 0.3 s OFF)\n"
                            "real: talkspurts + SID · XR 60 fps · Pareto web · CBR backup", WARM, PEAK),
    ("5 · RUN  (traffic 2 s, window 3 s … end, 0.6 s drain)", "n(t) switches stations on/off · λ(t) scales rates · controller: busy EWMA\n"
                                                              "every 100 ms → switch EDCA set (threshold ± hysteresis)", CARD2, ACC),
    ("6 · MEASURE", "byte tag at send → delay at the AP · AckedMpdu → access delay\n"
                    "DroppedMpdu → retry / queue drops · AP PHY state → busy", CARD2, ACC),
    ("7 · OUTPUT", "one CSV row per run (+ optional time series per bin)", CARD, ACC),
]
y = 0.855
for i, (t, b, fc, tc) in enumerate(steps):
    box(ax, X, y, W, H, t, b, fc=fc, tc=tc)
    if i < len(steps) - 1:
        arrow(ax, X + W / 2, y, X + W / 2, y - 0.022)
    y -= H + 0.022

ax.text(0.52, 0.97, "Experiments and analysis", fontsize=12, weight="bold", color=INK)
X2, W2 = 0.52, 0.46
right = [
    ("RUNNER.PY", "parallel runs, result cache keyed by the argument string", CARD, ACC, 0.07),
    ("EXPERIMENTS.PY  loadcurve · ablation", "default EDCA, n = 2…14, 4 traffic models, 5 seeds\n"
                                             "variable vs fixed packet length", CARD2, ACC, 0.085),
    ("SEARCH.PY  policy search", "coordinate ascent over 12 knobs at the design load\n"
                                 "sat: papers' objective · others: QoS targets + goodput", WARM, PEAK, 0.085),
    ("EXPERIMENTS.PY  crosseval", "every searched policy × every traffic model × n", CARD2, ACC, 0.07),
    ("CONTROL THEORY", "step in n(t) → pole τ vs Morse · sine n(t) → Bode\n"
                       "quasi-static (Hammerstein) MMPP prediction · Jensen\n"
                       "compressed day: open loop vs gain-scheduled controller\n"
                       "λ(t): same load via rate (n fixed) vs via n(t)", WARM, PEAK, 0.115),
    ("ANALYSIS.PY", "figures → assets/img/final · summaries → results/", CARD, ACC, 0.07),
]
y = 0.855 + H
for i, (t, b, fc, tc, h) in enumerate(right):
    y -= h
    box(ax, X2, y, W2, h, t, b, fc=fc, tc=tc)
    if i < len(right) - 1:
        arrow(ax, X2 + W2 / 2, y, X2 + W2 / 2, y - 0.022)
    y -= 0.022
arrow(ax, X + W, 0.855 - 6 * (H + 0.022) + H / 2, X2, 0.855 + H - 0.035, color=ACC)
ax.text(X2, 0.04, "QoS targets: VO 95th pct ≤ 20 ms and ≤ 1 % late/lost · VI ≥ 99 % frames within 10 ms\n"
        "· BK ≥ 95 % delivered. QoS capacity = largest n meeting all targets.",
        fontsize=8.5, color=MUTED, linespacing=1.4)
os.makedirs(OUT, exist_ok=True)
fig.savefig(os.path.join(OUT, "fin_flowchart.png"), dpi=130)
print("wrote fin_flowchart.png")
