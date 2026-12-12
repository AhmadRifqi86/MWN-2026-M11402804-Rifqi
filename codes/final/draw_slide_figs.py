"""Final project: figures used only in the slides (assets/img/final/slides/).

Run from anywhere:  python3 codes/final/draw_slide_figs.py
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(REPO, "assets", "img", "final", "slides")
os.makedirs(OUT, exist_ok=True)
INK, MUTED, FAINT, ACC, PEAK, HAIR = "#141a24", "#586274", "#8a94a4", "#2f63e6", "#d97a2b", "#cdd4de"
GOOD = "#1f8a52"
CARD, CARD2, WARM = "#ecf1fc", "#f6f8fb", "#fbeee3"
AC_COL = {"VO": "#2f63e6", "VI": "#d97a2b", "BE": "#1f8a52", "BK": "#8a5cc7"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("wrote", name)


def arrow(ax, p0, p1, color=MUTED, lw=1.6, ms=14, style="-|>", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=ms, color=color, lw=lw,
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}"))


def station(ax, x, y, s=1.0, fill=1.0, alpha=1.0):
    """A station: a rounded box with four queue bars (VO, VI, BE, BK); bar height ~ rate."""
    w, h = 0.9 * s, 0.62 * s
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc="white", ec=MUTED, lw=1.2, alpha=alpha, zorder=3))
    for k, ac in enumerate(["VO", "VI", "BE", "BK"]):
        bx = x - w / 2 + 0.1 * s + k * 0.19 * s
        hh = (0.42 * s) * fill
        ax.add_patch(Rectangle((bx, y - h / 2 + 0.09 * s), 0.13 * s, hh, fc=AC_COL[ac], ec="none",
                               alpha=alpha, zorder=4))


def ap(ax, x, y, r=0.55):
    ax.add_patch(Circle((x, y), r, fc=ACC, ec="none", zorder=3))
    ax.text(x, y, "AP", color="white", ha="center", va="center", fontsize=15, weight="bold", zorder=4)


# ------------------------------------------------------------------ topology
def topology():
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    ax.set_xlim(-4.6, 4.6)
    ax.set_ylim(-4.4, 4.0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Circle((0, -0.2), 2.9, fc="none", ec=HAIR, lw=1.2, ls="--"))
    ap(ax, 0, -0.2)
    n = 8
    for i in range(n):
        a = np.pi / 2 + 2 * np.pi * i / n
        x, y = 2.9 * np.cos(a), 2.9 * np.sin(a) - 0.2
        station(ax, x, y)
        arrow(ax, (x * 0.83, -0.2 + (y + 0.2) * 0.83), (x * 0.25, -0.2 + (y + 0.2) * 0.25), color=FAINT, lw=1.3)
    ax.text(0, 3.55, "1 AP + n stations on a 5 m circle", ha="center", fontsize=15, weight="bold", color=INK)
    ax.text(0.15, 1.15, "5 m", fontsize=11, color=MUTED)
    ax.plot([0, 0], [-0.2 + 0.55, 2.2], color=HAIR, lw=1)
    # legend
    for k, (ac, lab) in enumerate([("VO", "VO voice"), ("VI", "VI XR video"), ("BE", "BE web"), ("BK", "BK backup")]):
        ax.add_patch(Rectangle((-4.4 + k * 2.25, -4.25), 0.25, 0.3, fc=AC_COL[ac]))
        ax.text(-4.07 + k * 2.25, -4.1, lab, va="center", fontsize=11.5, color=INK)
    ax.text(0, -3.65, "each station: 4 EDCA queues · uplink only (stations → AP) · ideal channel",
            ha="center", fontsize=11.5, color=MUTED)
    save(fig, "topology.png")


# ------------------------------------------------------------------ n(t) vs lambda(t)
def load_forms():
    t = np.linspace(0, 120, 1201)
    n_t = np.clip(np.round(7 + 5 * np.sin(2 * np.pi * t / 120)), 2, 12)
    smooth = 7 + 5 * np.sin(2 * np.pi * t / 120)
    r_t = smooth / 12
    fig = plt.figure(figsize=(11.5, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1], hspace=0.38, wspace=0.32)
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    a1.step(t, n_t, where="post", color=ACC, lw=2.2, label="active stations n(t)")
    a1.axhline(1, color=PEAK, lw=1.8, ls="--")
    a1.text(3, 1.5, "rate per station = 1 (nominal)", color=PEAK, ha="left", fontsize=11.5)
    a1.set(ylim=(0, 13.5), xlim=(0, 120), xlabel="time [s] (one compressed day)", ylabel="stations")
    a1.set_title("n(t): MORE USERS at the peak", loc="left", color=ACC, fontsize=14, weight="bold")
    a1.text(64, 11.6, "n: 7 → 12 → 2 → 7", color=ACC, fontsize=12)
    a2.axhline(12, color=ACC, lw=2.2)
    a2.text(3, 12.5, "n = 12 always", color=ACC, fontsize=12)
    a2b = a2.twinx()
    a2b.plot(t, r_t, color=PEAK, lw=2.2)
    a2b.set_ylim(0, 1.125)
    a2b.set_ylabel("rate per station r(t)", color=PEAK)
    a2b.tick_params(colors=PEAK)
    a2b.spines["right"].set_visible(True)
    a2b.spines["top"].set_visible(False)
    a2.set(ylim=(0, 13.5), xlim=(0, 120), xlabel="time [s] (one compressed day)", ylabel="stations")
    a2.set_title("λ(t): BUSIER USERS at the peak", loc="left", color=PEAK, fontsize=14, weight="bold")
    a2b.text(117, 0.04, "r: 7/12 → 1 → 1/6 → 7/12", color=PEAK, ha="right", fontsize=12)
    # cartoons
    for col, kind in ((0, "n"), (1, "l")):
        ax = fig.add_subplot(gs[1, col])
        ax.set_xlim(0, 13)
        ax.set_ylim(0, 4.2)
        ax.axis("off")
        ax.text(0.1, 3.85, "night (low load)", fontsize=12, color=MUTED)
        ax.text(6.8, 3.85, "rush hour (peak load)", fontsize=12, color=MUTED)
        ax.plot([6.5, 6.5], [0.2, 3.9], color=HAIR, lw=1)
        # night
        if kind == "n":
            for k in range(2):
                station(ax, 1.0 + k * 1.1, 2.6, s=0.95, fill=1.0)
            for k in range(12):
                station(ax, 0.9 + (k % 6) * 0.95 + 6.5, 2.75 - (k // 6) * 1.15, s=0.85, fill=1.0)
            ax.text(0.1, 0.3, "2 STAs, full rate", fontsize=11.5, color=INK)
            ax.text(6.8, 0.3, "12 STAs, full rate", fontsize=11.5, color=INK)
        else:
            for k in range(12):
                station(ax, 0.6 + (k % 6) * 0.95, 2.75 - (k // 6) * 1.15, s=0.85, fill=1 / 6, alpha=0.9)
            for k in range(12):
                station(ax, 0.9 + (k % 6) * 0.95 + 6.5, 2.75 - (k // 6) * 1.15, s=0.85, fill=1.0)
            ax.text(0.1, 0.3, "12 STAs, 1/6 rate", fontsize=11.5, color=INK)
            ax.text(6.8, 0.3, "12 STAs, full rate", fontsize=11.5, color=INK)
    fig.text(0.5, 0.005, "Same total offered load at every moment: n(t) × 1 = 12 × r(t).  "
             "Bar height = rate.\nA third case: 7 stations with r(t) from 2/7 to 12/7.",
             ha="center", fontsize=11.5, color=MUTED)
    save(fig, "load_forms.png")


# ------------------------------------------------------------------ greedy search
def greedy():
    fig = plt.figure(figsize=(12, 5.0))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.1, 1.25], wspace=0.5)
    # (a) the 12 knobs
    ax = fig.add_subplot(gs[0])
    ax.axis("off")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 6.2)
    ax.text(0, 5.95, "(a) the 12 knobs  θ", fontsize=14, weight="bold", color=INK)
    cols = ["CWmin", "CWmax", "AIFSN"]
    vals = {"VO": (3, 7, 2), "VI": (7, 15, 2), "BE": (15, 1023, 3), "BK": (15, 1023, 7)}
    for j, c in enumerate(cols):
        ax.text(1.35 + j * 0.9, 5.25, c, ha="center", fontsize=10, color=MUTED, family="monospace")
    for i, ac in enumerate(["VO", "VI", "BE", "BK"]):
        y = 4.55 - i * 0.78
        ax.text(0.35, y, ac, fontsize=13, weight="bold", color=AC_COL[ac], va="center")
        for j in range(3):
            ax.add_patch(FancyBboxPatch((1.0 + j * 0.9, y - 0.28), 0.7, 0.56, boxstyle="round,pad=0.02",
                                        fc=CARD, ec=HAIR))
            ax.text(1.35 + j * 0.9, y, str(vals[ac][j]), ha="center", va="center", fontsize=12.5, color=INK)
    ax.text(0, 1.05, "start: 802.11e default (shown)", fontsize=11.5, color=MUTED)
    ax.text(0, 0.55, "CW ∈ {1, 3, 7, 15, …, 1023}", fontsize=11.5, color=INK)
    ax.text(0, 0.1, "AIFSN ∈ {2, 3, …, 9}", fontsize=11.5, color=INK)
    # (b) one iteration
    ax = fig.add_subplot(gs[1])
    ax.axis("off")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 6.2)
    ax.text(0, 5.95, "(b) one step of the search", fontsize=14, weight="bold", color=INK)
    steps = [("current set θ", CARD),
             ("try every knob one grid step\nup and down (≤ 24 neighbours)", CARD2),
             ("simulate each: 3 seeds, 13 s,\nat the design load n", WARM),
             ("score each with J;\nkeep the best neighbour", CARD2),
             ("better by > 0.05?  move there,\nkeep pushing the same knob", CARD)]
    for k, (txt, fc) in enumerate(steps):
        y = 4.95 - k * 1.08
        ax.add_patch(FancyBboxPatch((0.1, y - 0.4), 3.6, 0.8, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc=fc, ec=HAIR))
        ax.text(1.9, y, txt, ha="center", va="center", fontsize=10.5, color=INK, linespacing=1.25)
        if k < len(steps) - 1:
            arrow(ax, (1.9, y - 0.42), (1.9, y - 0.66), color=MUTED)
    arrow(ax, (3.72, 4.95 - 4 * 1.08), (3.72, 4.95), color=ACC, rad=0.35, lw=1.8)
    ax.text(3.95, 2.75, "repeat", rotation=90, color=ACC, fontsize=11.5, va="center")
    ax.text(0.1, 0.0, "no neighbour better → stop", fontsize=11.5, color=PEAK)
    # (c) real example
    ax = fig.add_subplot(gs[2])
    d = json.load(open(f"{REPO}/codes/final/results/search_real.json"))
    path = d["path"]
    labels = ["default"] + [p["best_move"] for p in path[:-1]]
    J = [p["J"] for p in path]
    x = np.arange(len(J))
    ax.plot(x, J, color=GOOD, marker="o", lw=2.2, ms=7)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=35, ha="right", fontsize=10.5)
    ax.set_ylabel("objective J (higher = better)")
    ax.set_title("(c) real run: application traffic, n = 10", loc="left", fontsize=14, weight="bold")
    ax.annotate("BE AIFSN 3 → 8\n(one move + line search)\nfixes almost everything", xy=(1, J[1]),
                xytext=(1.6, -420), fontsize=11, color=INK, arrowprops=dict(arrowstyle="->", color=MUTED))
    ax.axhline(0, color=HAIR, lw=1)
    save(fig, "greedy.png")


# ------------------------------------------------------------------ objective (LaTeX via mathtext)
def objective():
    fig = plt.figure(figsize=(10.5, 1.35))
    fig.text(0.5, 0.5, r"$J(\theta) \;=\; -100\,\sum_{k}\,\frac{v_k(\theta)}{v_k^{\max}}"
             r"\;+\;G(\theta)\;-\;0.01\;D^{95}_{BE}(\theta)$", ha="center", va="center", fontsize=25,
             color=INK)
    save(fig, "objective.png")


# ------------------------------------------------------------------ Bode sketch (how to read)
def bode_sketch():
    w = np.logspace(-5, 3.5, 400)
    wc = 25.0
    g = 1 / np.sqrt(1 + (w / wc) ** 2)
    fig, ax = plt.subplots(figsize=(8.8, 4.2))
    ax.semilogx(w, g, color=ACC, lw=2.6)
    ax.set(xlabel="how fast the load changes  ω [rad/s]  (log scale)", ylabel="gain = delay swing /\nsteady-state swing",
           ylim=(0, 1.25), xlim=(1e-5, 10 ** 3.5))
    ax.axvline(wc, color=HAIR, lw=1.2, ls="--")
    ax.text(wc * 1.15, 1.13, "corner ≈ 1/τ", fontsize=11.5, color=MUTED)
    ax.text(3e-5, 1.07, "slow change: delay FOLLOWS the load (gain ≈ 1)", fontsize=11.5, color=GOOD)
    ax.text(45, 0.55, "fast change:\nAVERAGED out\n(gain → 0)", fontsize=11.5, color=PEAK)
    for x, lab, c in ((7e-5, "one real day\n7·10⁻⁵ rad/s", INK), (0.05, "compressed day\n(120 s)", INK),
                      (30, "MMPP bursts", PEAK)):
        ax.plot([x], [1 / np.sqrt(1 + (x / wc) ** 2)], "o", color=c, ms=8)
        ax.annotate(lab, xy=(x, 1 / np.sqrt(1 + (x / wc) ** 2)), xytext=(x, 0.35 if c == INK else 0.15),
                    ha="center", fontsize=10.5, color=c, arrowprops=dict(arrowstyle="->", color=FAINT))
    ax.set_title("Illustration: how to read a Bode (gain) plot", loc="left", fontsize=13, weight="bold")
    fig.tight_layout()
    save(fig, "bode_sketch.png")


# ------------------------------------------------------------------ Jensen sketch
def jensen():
    x = np.linspace(0, 1, 200)
    f = 0.02 + 0.9 * x ** 3
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.plot(x, f, color=ACC, lw=2.6)
    lo, hi, pon = 0.2, 0.8, 0.25
    mean = (1 - pon) * lo + pon * hi
    flo, fhi, fm = 0.02 + 0.9 * lo ** 3, 0.02 + 0.9 * hi ** 3, 0.02 + 0.9 * mean ** 3
    avg = (1 - pon) * flo + pon * fhi
    ax.plot([lo, hi], [flo, fhi], color=FAINT, ls=":", lw=1.5)
    ax.plot([lo, hi], [flo, fhi], "o", color=MUTED, ms=8)
    ax.plot([mean], [fm], "o", color=GOOD, ms=10)
    ax.plot([mean], [avg], "o", color=PEAK, ms=10)
    ax.annotate("smooth traffic\n(always at the mean)", xy=(mean, fm), xytext=(0.03, 0.33), fontsize=11,
                color=GOOD, arrowprops=dict(arrowstyle="->", color=GOOD))
    ax.annotate("bursty traffic\n(75 % quiet, 25 % at 3×)", xy=(mean, avg), xytext=(0.05, 0.6), fontsize=11,
                color=PEAK, arrowprops=dict(arrowstyle="->", color=PEAK))
    ax.text(lo, flo - 0.07, "OFF", ha="center", fontsize=11, color=MUTED)
    ax.text(hi + 0.02, fhi, "ON", fontsize=11, color=MUTED)
    ax.set(xlabel="instantaneous load", ylabel="share of late video frames", ylim=(0, 0.75), xlim=(0, 1),
           xticks=[], yticks=[])
    ax.set_title("Illustration: same mean load, bending curve", loc="left", fontsize=13, weight="bold")
    fig.tight_layout()
    save(fig, "jensen.png")


# ------------------------------------------------------------------ flowchart for slides (large fonts)
def flow():
    fig = plt.figure(figsize=(13, 6.6))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.6)
    ax.axis("off")

    def card(x, y, w, h, title, body, fc=CARD2, tc=ACC):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1", fc=fc, ec=HAIR, lw=1.2))
        ax.text(x + 0.15, y + h - 0.14, title, fontsize=12.5, weight="bold", color=tc, va="top", family="monospace")
        ax.text(x + 0.15, y + h - 0.5, body, fontsize=12, color=INK, va="top", linespacing=1.35)

    ax.text(0.2, 6.3, "One ns-3 run  (mm-edca.cc)", fontsize=15, weight="bold", color=INK)
    left = [("1 · INPUTS", "traffic model, n or n(t), λ(t), seed,\nEDCA set (12 knobs), controller on/off", CARD, ACC),
            ("2 · NETWORK  (from A4)", "1 AP + n STAs · 802.11a 54 Mb/s · uplink\nTXOP 0 · retry 7 · 4 queues per STA", CARD2, ACC),
            ("3 · TRAFFIC", "4 flows per STA, variable sizes,\nsplit into ≤ 1400 B packets", WARM, PEAK),
            ("4 · MEASURE", "delay send → AP · on-time VI frames\nlosses · channel busy fraction", CARD2, ACC)]
    y = 4.95
    for k, (t, b, fc, tc) in enumerate(left):
        card(0.2, y, 5.6, 1.15, t, b, fc, tc)
        if k < 3:
            arrow(ax, (3.0, y), (3.0, y - 0.3))
        y -= 1.45
    ax.text(7.0, 6.3, "Experiment pipeline  (Python)", fontsize=15, weight="bold", color=INK)
    right = [("LOAD CURVES", "default EDCA, n = 2…14, 4 traffic models", CARD2, ACC),
             ("POLICY SEARCH", "12-knob greedy search per traffic model", WARM, PEAK),
             ("CROSS-EVALUATION", "every searched set × every traffic model", CARD2, ACC),
             ("CONTROL EXPERIMENTS", "step · sine (Bode) · compressed day · λ(t)", WARM, PEAK),
             ("FIGURES + REPORT", "analysis.py → the plots in these slides", CARD, ACC)]
    y = 5.25
    for k, (t, b, fc, tc) in enumerate(right):
        card(7.0, y, 5.8, 0.85, t, b, fc, tc)
        if k < 4:
            arrow(ax, (9.9, y), (9.9, y - 0.25))
        y -= 1.1
    arrow(ax, (5.85, 3.3), (6.95, 3.3), color=ACC, lw=2.2, ms=18)
    ax.text(6.4, 3.45, "×3,500", fontsize=12, color=ACC, ha="center", weight="bold")
    ax.text(0.2, 0.25, "ns-3.48 (d2add90b4) in Docker · runs cached, 16 in parallel · "
            "bash codes/final/run_all.sh reproduces everything (≈ 5–6 h)", fontsize=12, color=MUTED)
    save(fig, "flow.png")




# ------------------------------------------------------------------ backoff flowchart (Markov chain explained)
def backoff_flow():
    fig, ax = plt.subplots(figsize=(9.2, 6.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.4, 7.3)
    ax.axis("off")

    def rbox(x, y, w, h, txt, fc=CARD2, ec=HAIR, tc=INK, fs=11.5):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=fc, ec=ec, lw=1.3))
        ax.text(x, y, txt, ha="center", va="center", fontsize=fs, color=tc, linespacing=1.3)

    def diamond(x, y, w, h, txt, ec=PEAK):
        ax.add_patch(plt.Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)],
                                 closed=True, fc=WARM, ec=ec, lw=1.3))
        ax.text(x, y, txt, ha="center", va="center", fontsize=11, color=INK, linespacing=1.2)

    X = 5.0
    rbox(X, 6.7, 4.4, 0.6, "new frame:  stage j = 0", fc=CARD, ec=ACC)
    rbox(X, 5.75, 4.4, 0.75, r"draw counter k uniformly from 0 … $W_j$ − 1" + "\n(W₀ = CWmin)")
    rbox(X, 4.7, 4.4, 0.75, "count down k by 1 per idle slot\n(freeze while the channel is busy)")
    rbox(X, 3.75, 4.4, 0.55, "k = 0  →  transmit", fc=WARM, ec=PEAK)
    diamond(X, 2.6, 2.8, 1.2, "collision?")
    rbox(1.35, 2.6, 2.3, 0.85, "success\n→ next frame", fc=GOOD + "22", ec=GOOD)
    rbox(X, 1.35, 4.0, 0.75, "j = j + 1:  window grows\n" + r"$W_j = \sigma \cdot W_{j-1}$  (≤ CWmax)")
    diamond(8.75, 1.35, 2.0, 1.0, "j > L ?")
    rbox(8.75, 0.05, 2.4, 0.75, "drop the frame\n" + r"prob. $p^{L+1}$", fc=WARM, ec=PEAK, tc=PEAK)
    for y0, y1 in ((6.4, 6.13), (5.37, 5.08), (4.32, 4.03), (3.47, 3.2)):
        arrow(ax, (X, y0), (X, y1))
    arrow(ax, (X - 1.4, 2.6), (2.5, 2.6), color=GOOD)
    ax.text(3.05, 2.72, "no (1 − p)", fontsize=10.5, color=GOOD, ha="center")
    ax.plot([1.35, 1.35, 0.25, 0.25], [3.03, 3.3, 3.3, 6.7], color=GOOD, lw=1.5)
    arrow(ax, (0.25, 6.7), (2.78, 6.7), color=GOOD)
    ax.text(0.12, 5.0, "back to stage 0", fontsize=10.5, color=GOOD, rotation=90, va="center", ha="center")
    arrow(ax, (X, 2.0), (X, 1.73), color=PEAK)
    ax.text(X + 0.15, 1.85, "yes (p)", fontsize=10.5, color=PEAK)
    arrow(ax, (X + 2.0, 1.35), (7.75, 1.35), color=MUTED)
    arrow(ax, (8.75, 0.85), (8.75, 0.45), color=PEAK)
    ax.text(8.9, 0.64, "yes", fontsize=10.5, color=PEAK)
    ax.plot([8.75, 8.75], [1.85, 5.75], color=ACC, lw=1.5)
    arrow(ax, (8.75, 5.75), (7.22, 5.75), color=ACC)
    ax.text(8.95, 3.6, "no: retry", fontsize=10.5, color=ACC, rotation=90, va="center", ha="center")
    ax.text(X, 7.12, "Markov chain state = (stage j, counter k)", fontsize=11, color=MUTED, ha="center")
    save(fig, "backoff_flow.png")



def metrics():
    fig = plt.figure(figsize=(6.4, 1.9))
    fig.text(0.02, 0.72, r"$G = \dfrac{8 \cdot \mathrm{payload\ bytes\ received\ at\ the\ AP}}{T}$  [Mb/s]",
             fontsize=17, color=INK, va="center")
    fig.text(0.02, 0.2, r"$\rho = \dfrac{\mathrm{time\ the\ AP\ senses\ the\ channel\ busy}}{T}$",
             fontsize=17, color=INK, va="center")
    save(fig, "metrics.png")


# ------------------------------------------------------------------ Poisson vs MMPP arrivals
def arrivals():
    """One flow, same mean rate, 4 s: arrival instants and the instantaneous rate."""
    lam, T = 25.0, 4.0                       # mean messages/s (illustrative)
    on_m, off_m, kappa = 0.1, 0.3, 0.1       # as in mm-edca.cc
    p_on = on_m / (on_m + off_m)
    lam_on = lam / (p_on + kappa * (1 - p_on))

    def draw(seed):
        rng = np.random.default_rng(seed)
        pois = np.cumsum(rng.exponential(1 / lam, 400))
        pois = pois[pois < T]
        t, on, segs, mm = 0.0, False, [], []
        while t < T:
            d = rng.exponential(on_m if on else off_m)
            segs.append((t, min(t + d, T), on))
            r = lam_on if on else kappa * lam_on
            k = t + rng.exponential(1 / r)
            while k < t + d and k < T:
                mm.append(k)
                k += rng.exponential(1 / r)
            t += d
            on = not on
        return pois, segs, mm
    # a typical draw: both close to the mean count, MMPP with several clear ON bursts
    for seed in range(500):
        pois, segs, mm = draw(seed)
        n_on = sum(1 for x0, x1, o in segs if o and x1 - x0 > 0.06)
        if abs(len(pois) - lam * T) <= 4 and abs(len(mm) - lam * T) <= 4 and 6 <= n_on <= 9:
            break
    fig = plt.figure(figsize=(12.5, 4.6))
    gs = fig.add_gridspec(3, 2, width_ratios=[3.1, 1], height_ratios=[1, 1, 1.25], hspace=0.55, wspace=0.12)
    a1, a2, a3 = (fig.add_subplot(gs[i, 0]) for i in range(3))
    for a in (a1, a2):
        a.set_xlim(0, T); a.set_ylim(0, 1); a.set_yticks([])
        for sp in ("left", "right", "top"):
            a.spines[sp].set_visible(False)
        a.tick_params(labelbottom=False)
    a1.vlines(pois, 0.1, 0.9, color=ACC, lw=1.4)
    a1.set_title(f"Poisson: {len(pois)} messages, gaps random but the rate never changes",
                 loc="left", fontsize=10.5, color=INK)
    for x0, x1, o in segs:
        if o:
            a2.axvspan(x0, x1, color=WARM, lw=0)
    a2.vlines(mm, 0.1, 0.9, color=PEAK, lw=1.4)
    a2.set_title(f"MMPP: {len(mm)} messages, packed into ON periods (shaded), sparse in OFF",
                 loc="left", fontsize=10.5, color=INK)
    a3.hlines(1, 0, T, color=ACC, lw=2, label="Poisson rate")
    xs, ys = [], []
    for x0, x1, o in segs:
        v = (lam_on if o else kappa * lam_on) / lam
        xs += [x0, x1]; ys += [v, v]
    a3.plot(xs, ys, color=PEAK, lw=1.6, label="MMPP rate")
    a3.axhline(1, color=MUTED, ls=":", lw=0.9)
    a3.set(xlim=(0, T), ylim=(0, 3.9), xlabel="time [s]", ylabel="rate / mean")
    a3.set_yticks([0.31, 1, 3.08], ["0.31×", "1× (mean)", "3.08×"])
    a3.text(0.03, 1.22, "Poisson: always 1×", color=ACC, fontsize=9, fontweight="bold")
    first_on = next(x0 for x0, x1, o in segs if o and x1 - x0 > 0.06)
    a3.text(first_on, 3.3, "MMPP", color=PEAK, fontsize=9, fontweight="bold")
    a3.set_title("Instantaneous rate: same long-run mean (dotted), very different short-term load",
                 loc="left", fontsize=10.5, color=INK)
    for a in (a1, a2, a3):
        a.spines["top"].set_visible(False); a.spines["right"].set_visible(False)
    # MMPP state diagram
    ad = fig.add_subplot(gs[:, 1]); ad.set_xlim(0, 10); ad.set_ylim(0, 10); ad.axis("off")
    ad.set_aspect("equal", adjustable="datalim")
    ad.text(5, 9.6, "MMPP = a 2-state Markov chain\nthat switches the Poisson rate",
            ha="center", va="top", fontsize=10, color=INK, fontweight="bold")
    for (x, lab, sub, fc, ec) in [(5, "ON", "rate 3.08 × mean\nstays ~0.1 s\n25 % of the time", WARM, PEAK),
                                  (5, "OFF", "rate 0.31 × mean\nstays ~0.3 s\n75 % of the time", CARD, ACC)]:
        y = 6.2 if lab == "ON" else 2.2
        ad.add_patch(Circle((x - 1.7, y), 1.05, fc=fc, ec=ec, lw=1.8))
        ad.text(x - 1.7, y, lab, ha="center", va="center", fontsize=11, fontweight="bold", color=ec)
        ad.text(x - 0.4, y, sub, ha="left", va="center", fontsize=8.6, color=INK)
    ad.add_patch(FancyArrowPatch((2.8, 5.1), (2.8, 3.3), arrowstyle="-|>", mutation_scale=13,
                                 color=MUTED, lw=1.3, connectionstyle="arc3,rad=0.45"))
    ad.add_patch(FancyArrowPatch((3.8, 3.3), (3.8, 5.1), arrowstyle="-|>", mutation_scale=13,
                                 color=MUTED, lw=1.3, connectionstyle="arc3,rad=0.45"))
    ad.text(5, 0.25, "Poisson = only one state:\nthe rate is always the mean", ha="center", va="bottom",
            fontsize=9, color=ACC)
    fig.savefig(os.path.join(OUT, "arrivals.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("wrote arrivals.png")


# ------------------------------------------------------------------ application (realistic) traffic per AC
def app_traffic():
    """One station's four application flows as in mm-edca.cc --traffic=real: message size vs time."""
    rng = np.random.default_rng(7)

    def tnorm(mu, sd, lo, hi):
        while True:
            x = rng.normal(mu, sd)
            if lo <= x <= hi:
                return x

    def pareto_period(alpha, mean):
        xm = mean * (alpha - 1) / alpha
        return xm / (1 - rng.random()) ** (1 / alpha)

    def pareto_trunc(alpha, xm, cap):
        r = (xm / cap) ** alpha
        return xm / (1 - rng.random() * (1 - r)) ** (1 / alpha)

    fig, axs = plt.subplots(4, 1, figsize=(11.2, 5.5), gridspec_kw={"hspace": 0.75})
    # VO: Brady talkspurts, 172 B every 20 ms while talking, 22 B SID every 160 ms in silence
    T = 6.0
    t, on, segs = 0.0, True, []
    while t < T:
        d = rng.exponential(1.0 if on else 1.35)
        segs.append((t, min(t + d, T), on)); t += d; on = not on
    xs, ys = [], []
    for x0, x1, o in segs:
        step, size = (0.020, 172) if o else (0.160, 22)
        k = x0
        while k < x1:
            xs.append(k); ys.append(size); k += step
        if o:
            axs[0].axvspan(x0, x1, color=CARD, lw=0)
    axs[0].vlines(xs, 0, ys, color=AC_COL["VO"], lw=0.9)
    axs[0].set(xlim=(0, T), ylim=(0, 220))
    axs[0].set_yticks([22, 172], ["22 B", "172 B"])
    axs[0].set_title("VO · voice: 172 B every 20 ms while talking (shaded), 22 B every 160 ms in silence", loc="left", fontsize=13.5, color=INK)
    # VI: 60 fps frames, +-4 ms jitter, size N(3125, 10.5 %) truncated to 50-150 %
    T = 0.25
    k, xs, ys = 0, [], []
    while True:
        tk = k / 60 + tnorm(0, 0.002, -0.004, 0.004)
        if tk > T:
            break
        if tk >= 0:
            xs.append(tk); ys.append(tnorm(3125, 0.105 * 3125, 1562, 4688))
        k += 1
    for g in np.arange(0, T, 1 / 60):
        axs[1].axvline(g, color=HAIR, lw=0.8, ls=":")
    axs[1].vlines(xs, 0, ys, color=AC_COL["VI"], lw=2.2)
    for lvl in (1400, 2800, 4200):
        axs[1].axhline(lvl, color=FAINT, lw=0.7, ls="--")
    axs[1].set(xlim=(0, T), ylim=(0, 4900))
    axs[1].set_yticks([1400, 2800, 4200], ["1400 B", "2800 B", "4200 B"])
    axs[1].set_title("VI · video: one frame per 16.7 ms (dotted), cut into 1400 B packets (dashed)", loc="left", fontsize=13.5,
                     color=INK)
    # BE: Pareto ON/OFF periods, Poisson objects during ON, object size Pareto 4-200 kB
    T = 12.0
    t, on, xs, ys = 0.0, False, [], []
    lam_on = (0.5e6 / 8 / 10300) / 0.25
    while t < T:
        d = pareto_period(1.4, 0.2 if on else 0.6)
        if on:
            axs[2].axvspan(t, min(t + d, T), color=WARM, lw=0)
            k = t + rng.exponential(1 / lam_on)
            while k < t + d and k < T:
                xs.append(k); ys.append(pareto_trunc(1.5, 4000, 200000) / 1000); k += rng.exponential(1 / lam_on)
        t += d; on = not on
    axs[2].vlines(xs, 1, ys, color=AC_COL["BE"], lw=1.3)
    axs[2].set_yscale("log")
    axs[2].set(xlim=(0, T), ylim=(1, 300))
    axs[2].set_yticks([4, 20, 200], ["4 kB", "20 kB", "200 kB"])
    axs[2].minorticks_off()
    axs[2].set_title("BE · web: objects of 4–200 kB in browsing periods (shaded); long reading gaps", loc="left", fontsize=13.5, color=INK)
    # BK: CBR, one packet of U(200, 1400) B every 12.8 ms (0.5 Mb/s)
    T = 0.25
    xs = np.arange(0, T, 800 * 8 / 0.5e6)
    axs[3].vlines(xs, 0, rng.uniform(200, 1400, len(xs)), color=AC_COL["BK"], lw=2.2)
    axs[3].set(xlim=(0, T), ylim=(0, 1500))
    axs[3].set_yticks([200, 800, 1400], ["200 B", "800 B", "1400 B"])
    axs[3].set_title("BK · backup: constant rate, one packet every 12.8 ms", loc="left", fontsize=13.5, color=INK)
    for a in axs:
        a.tick_params(labelsize=11.5)
    fig.text(0.995, -0.035, "x axis: time [s], note the different spans", ha="right", fontsize=11.5, color=MUTED)
    save(fig, "app_traffic.png")


if __name__ == "__main__":
    for f in (topology, load_forms, greedy, objective, backoff_flow, metrics, bode_sketch, jensen, flow,
              arrivals, app_traffic):
        f()
