"""Figures and summary tables of the final project.

  python3 analysis.py all          # or one of: sat loadcurve ablation search crosseval
                                   #            step sine mmpp day ratecurve rateday
Inputs: results/*.csv and *.json written by experiments.py and search.py, time series in
$MMEDCA_TS_HOST. Figures go to assets/img/final/, numbers to results/summary_*.csv/json.
"""
import glob
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from qos import ACS, DEFAULT, feasible, from_str, objective, qos_capacity, to_str

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
IMG = os.path.join(HERE, "..", "..", "assets", "img", "final")
TS = os.path.expanduser(os.environ.get("MMEDCA_TS_HOST", "~/ns3-work/final/ts"))
os.makedirs(IMG, exist_ok=True)

INK, MUTED, HAIR = "#141a24", "#586274", "#cdd4de"
AC_COL = {"VO": "#2f63e6", "VI": "#d97a2b", "BE": "#2a9d6f", "BK": "#8a5cc2"}
TR_COL = {"sat": "#586274", "poisson": "#2f63e6", "mmpp": "#d97a2b", "real": "#2a9d6f"}
TR_NAME = {"sat": "saturated", "poisson": "Poisson", "mmpp": "MMPP", "real": "application models"}
POL_COL = {"default": "#141a24", "opt_sat": "#586274", "opt_poisson": "#2f63e6",
           "opt_mmpp": "#d97a2b", "opt_real": "#2a9d6f", "controller": "#c23b5a",
           "controller_p": "#8a4fc7"}
POL_NAME = {"default": "802.11e default", "opt_sat": "saturation-optimal",
            "opt_poisson": "Poisson-optimal", "opt_mmpp": "MMPP-optimal",
            "opt_real": "application-optimal",
            "controller": "controller: default ↔ application-opt.",
            "controller_p": "controller: default ↔ Poisson-opt."}

plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
                     "grid.color": "#e6eaf0", "grid.linewidth": 0.7, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 160})


def load(name):
    return pd.read_csv(os.path.join(RES, name))


def ci95(x):
    x = np.asarray(x, float)
    return 1.96 * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0


def agg(df, by, cols):
    g = df.groupby(by)
    m = g[cols].mean()
    c = g[cols].agg(ci95)
    return m, c


def savefig(fig, name):
    fig.savefig(os.path.join(IMG, name), bbox_inches="tight")
    plt.close(fig)
    print("wrote assets/img/final/" + name)


def dump(obj, name):
    with open(os.path.join(RES, name), "w") as fh:
        json.dump(obj, fh, indent=1, default=float)
    print("wrote results/" + name)


# ------------------------------------------------------------------ saturation (Kong bridge)
def sat():
    d = load("loadcurve.csv")
    d = d[d.traffic == "sat"]
    cols = [f"{a}_gp" for a in ACS] + [f"{a}_acc_ms" for a in ACS] + ["total_gp"]
    m, c = agg(d, "n", cols)
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for a in ACS:
        ax[0].errorbar(m.index, m[f"{a}_gp"], c[f"{a}_gp"], color=AC_COL[a], marker="o", ms=3.5,
                       label=f"AC_{a}", capsize=2)
        # BK gets a handful of frames per run (starved), so its CI is not meaningful: no bars
        ax[1].plot(m.index, m[f"{a}_acc_ms"], color=AC_COL[a], marker="o", ms=3.5,
                   ls=":" if a == "BK" else "-", label=f"AC_{a}")
    ax[0].plot(m.index, m["total_gp"], color=INK, ls="--", lw=1.2, label="total")
    ax[0].set(xlabel="stations n (saturated: every queue always has packets waiting)",
              ylabel="throughput [Mb/s]", title="(a) throughput per AC")
    ax[1].set(xlabel="stations n", ylabel="mean access delay [ms]", yscale="log",
              title="(b) head-of-line → ACK delay")
    ax[0].legend(ncol=3, fontsize=8)
    savefig(fig, "fin_saturation.png")
    dump(m.round(4).reset_index().to_dict("records"), "summary_saturation.json")


# ------------------------------------------------------------------ load curves
PANELS = [("VO_p95_ms", "VO 95th-pct delay [ms]", "log", 20.0),
          ("VI_frame_ontime", "VI frames within 10 ms", None, 0.99),
          ("BE_p95_ms", "BE 95th-pct delay [ms]", "log", None),
          ("BK_loss", "BK loss", None, 0.05),
          ("total_gp", "total goodput [Mb/s]", None, None),
          ("busy_frac", "channel busy fraction", None, None)]


def curves(ax_list, d, key, colors, names, ls="-", marker="o"):
    ax_list = list(ax_list)
    for k, sub in d.groupby(key, sort=False):
        m, c = agg(sub, "n", [p[0] for p in PANELS])
        for ax, (col, *_r) in zip(ax_list, PANELS):
            ax.errorbar(m.index, m[col], c[col], color=colors[k], marker=marker, ms=3, lw=1.3,
                        ls=ls, capsize=1.5, label=names[k])


def style(ax_list):
    ax_list = list(ax_list)
    for ax, (col, lab, scale, target) in zip(ax_list, PANELS):
        ax.set_ylabel(lab)
        ax.set_xlabel("stations n")
        if scale:
            ax.set_yscale(scale)
        if target is not None:
            ax.axhline(target, color="#c23b5a", lw=0.9, ls=":")


def loadcurve():
    d = load("loadcurve.csv")
    d = d[d.traffic != "sat"]
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.2))
    curves(axs.flat, d, "traffic", TR_COL, TR_NAME)
    style(axs.flat)
    rows = []
    for t, sub in d.groupby("traffic"):
        m = sub.groupby("n").mean(numeric_only=True).reset_index()
        rows.append({"traffic": t, "capacity": qos_capacity(m)})
    # dashed vertical line at each model's QoS capacity n*, in the model's colour
    for r in rows:
        if r["capacity"] and r["capacity"] == r["capacity"]:
            for a in axs.flat:
                a.axvline(r["capacity"], color=TR_COL[r["traffic"]], ls="--", lw=1.3, alpha=0.9, zorder=1.8)
            axs[0, 0].plot([], [], color=TR_COL[r["traffic"]], ls="--", lw=1.2,
                           label=f"capacity {TR_NAME[r['traffic']]}: n* = {int(r['capacity'])}")
    axs[0, 0].legend(fontsize=7.5)
    fig.suptitle("802.11e default EDCA under three non-saturated traffic models "
                 "(dotted: QoS target; dashed: QoS capacity n* per model)", fontsize=10.5, color=INK)
    fig.tight_layout()
    savefig(fig, "fin_loadcurve.png")
    pd.DataFrame(rows).to_csv(os.path.join(RES, "summary_capacity_default.csv"), index=False)
    print(pd.DataFrame(rows))


def ablation():
    d = load("ablation.csv")
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.2))
    for t, ls in [("real", "-"), ("poisson", "--")]:
        sub = d[d.traffic == t].copy()
        sub["kind"] = np.where(sub.fixed == 1, "fixed", "variable")
        cols = {"variable": TR_COL[t], "fixed": "#9aa3b2"}
        names = {"variable": f"{TR_NAME[t]}, variable length",
                 "fixed": f"{TR_NAME[t]}, fixed (mean) length"}
        curves(axs.flat, sub, "kind", cols, names, ls=ls)
    style(axs.flat)
    axs[0, 0].legend(fontsize=7.5)
    fig.tight_layout()
    savefig(fig, "fin_ablation.png")
    rows = []
    for (t, f), sub in d.groupby(["traffic", "fixed"]):
        m = sub.groupby("n").mean(numeric_only=True).reset_index()
        r = {"traffic": t, "fixed": f, "capacity": qos_capacity(m)}
        for n in (8, 9, 10):
            mm = m[m.n == n].iloc[0]
            r[f"VI_ontime_n{n}"] = round(mm.VI_frame_ontime, 4)
            r[f"BE_p95_n{n}"] = round(mm.BE_p95_ms, 1)
            r[f"VO_p95_n{n}"] = round(mm.VO_p95_ms, 2)
            r[f"pkt_VI_n{n}"] = round(mm.VI_pkt_B, 0)
            r[f"pkt_BE_n{n}"] = round(mm.BE_pkt_B, 0)
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "summary_ablation.csv"), index=False)
    print(out.T)


# ------------------------------------------------------------------ search
def search():
    runs = {t: json.load(open(f)) for t in ["sat", "poisson", "mmpp", "real"]
            for f in [os.path.join(RES, f"search_{t}.json")] if os.path.exists(f)}
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 1.6]})
    for t, r in runs.items():
        js = [p["J"] for p in r["path"]]
        ax[0].plot(range(len(js)), js, marker="o", color=TR_COL[t], label=f"{TR_NAME[t]} (n={r['n']})")
    ax[0].set(xlabel="iteration", ylabel="objective J", title="(a) coordinate ascent")
    ax[0].legend(fontsize=8)
    knobs = sorted({k for r in runs.values() for k in r["static_gain"]},
                   key=lambda k: (ACS.index(k.split()[0]), k))
    x = np.arange(len(knobs))
    w = 0.8 / max(1, len(runs))
    for i, (t, r) in enumerate(runs.items()):
        g = np.array([r["static_gain"].get(k, np.nan) for k in knobs])
        scale = np.nanmax(np.abs(g)) or 1
        ax[1].bar(x + i * w - 0.4 + w / 2, g / scale, w, color=TR_COL[t], label=TR_NAME[t])
    ax[1].set_xticks(x, knobs, rotation=70, fontsize=7.5)
    ax[1].axhline(0, color=MUTED, lw=0.8)
    ax[1].set(ylabel="ΔJ per step / max |ΔJ|", title="(b) static gain of each knob at the default")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    savefig(fig, "fin_search.png")
    dump({t: {"n": r["n"], "final": r["final"], "iterations": len(r["path"]),
              "J_start": r["path"][0]["J"], "J_end": r["path"][-1]["J"]} for t, r in runs.items()},
         "summary_search.json")


# ------------------------------------------------------------------ cross-evaluation
def crosseval():
    d = load("crosseval.csv")
    pols = list(dict.fromkeys(d.tag))
    trs = ["poisson", "mmpp", "real"]
    cap = pd.DataFrame(index=pols, columns=trs, dtype=float)
    for (p, t), sub in d[d.traffic.isin(trs)].groupby(["tag", "traffic"]):
        cap.loc[p, t] = qos_capacity(sub.groupby("n").mean(numeric_only=True).reset_index())
    cap.to_csv(os.path.join(RES, "summary_capacity.csv"))
    print(cap)
    # objective at each model's design load, per policy
    design = {t: json.load(open(os.path.join(RES, f"search_{t}.json")))["n"] for t in trs}
    rows = []
    for p in pols:
        r = {"policy": p}
        for t in trs:
            sub = d[(d.tag == p) & (d.traffic == t) & (d.n == design[t])]
            m = sub.mean(numeric_only=True)
            r[f"J_{t}"] = round(objective(m), 3)
            r[f"VI_ontime_{t}"] = round(m.VI_frame_ontime, 4)
            r[f"VO_p95_{t}"] = round(m.VO_p95_ms, 2)
            r[f"BE_p95_{t}"] = round(m.BE_p95_ms, 1)
            r[f"BK_loss_{t}"] = round(m.BK_loss, 4)
            r[f"gp_{t}"] = round(m.total_gp, 2)
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(RES, "summary_crosseval.csv"), index=False)

    fig = plt.figure(figsize=(12.5, 7.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.05])
    for j, t in enumerate(trs):
        ax = fig.add_subplot(gs[0, j])
        for p in pols:
            sub = d[(d.tag == p) & (d.traffic == t)]
            m, c = agg(sub, "n", ["VI_frame_ontime"])
            ax.errorbar(m.index, m.VI_frame_ontime, c.VI_frame_ontime, color=POL_COL[p], marker="o",
                        ms=3, capsize=1.5, lw=1.3, label=POL_NAME[p])
        ax.axhline(0.99, color="#c23b5a", ls=":", lw=0.9)
        ax.set(title=f"{TR_NAME[t]}: VI frames within 10 ms", xlabel="stations n", ylim=(0.5, 1.01))
        if j == 0:
            ax.legend(fontsize=7.5, loc="lower left")
    for j, t in enumerate(trs):
        ax = fig.add_subplot(gs[1, j])
        for p in pols:
            sub = d[(d.tag == p) & (d.traffic == t)]
            m, c = agg(sub, "n", ["BE_p95_ms"])
            ax.errorbar(m.index, m.BE_p95_ms, c.BE_p95_ms, color=POL_COL[p], marker="o", ms=3,
                        capsize=1.5, lw=1.3)
        ax.set(title=f"{TR_NAME[t]}: BE 95th-pct delay", xlabel="stations n", ylabel="ms",
               yscale="log")
    fig.tight_layout()
    savefig(fig, "fin_crosseval.png")


# ------------------------------------------------------------------ control theory: step
def _ensemble(pattern, cols):
    """Ensemble over seeds per time bin: counts are summed, per-bin mean delays are weighted by
    the packets received in that bin (bins without packets carry no weight), busy and n are
    averaged."""
    files = sorted(glob.glob(os.path.join(TS, pattern)))
    if not files:
        return None, 0
    dfs = [pd.read_csv(f) for f in files]
    n = min(len(x) for x in dfs)
    out = {"t": dfs[0]["t"].values[:n]}
    for c in cols:
        arr = np.array([x[c].values[:n] for x in dfs], float)
        if c.endswith("_mean_ms"):
            rx = np.array([x[c.replace("_mean_ms", "_rx")].values[:n] for x in dfs], float)
            tot = rx.sum(axis=0)
            out[c] = np.where(tot > 0, (arr * rx).sum(axis=0) / np.where(tot > 0, tot, 1), np.nan)
        elif c in ("busy", "n", "r"):
            out[c] = arr.mean(axis=0)
        else:
            out[c] = arr.sum(axis=0)
    return pd.DataFrame(out), len(files)


def _delay_all(df):
    rx = sum(df[f"{a}_rx"] for a in ACS)
    s = sum(df[f"{a}_rx"] * df[f"{a}_mean_ms"] for a in ACS)
    return s / rx.replace(0, np.nan)


def _ac_delay(df, ac):
    if ac == "all":
        return _delay_all(df)
    return df[f"{ac}_mean_ms"]


def _t63(t, y, t0, y0, y1, up):
    """Time after t0 at which y has covered 63 % of the way from y0 to y1."""
    sel = t >= t0
    r = (y[sel] - y0) / (y1 - y0)
    idx = np.where(r >= 1 - np.exp(-1))[0]
    return float(t[sel][idx[0]] - t0) if len(idx) else np.nan


STEP_ACS = ["VO", "VI", "BE", "BK", "all"]


def step():
    lc = load("loadcurve.csv")
    lc = lc[(lc.traffic == "poisson") & (lc.edca == to_str(DEFAULT))]
    cols = ["n", "busy"] + [f"{a}_{k}" for a in ACS for k in ("rx", "mean_ms", "sent")]
    fig, ax = plt.subplots(1, 3, figsize=(13.5, 3.9))
    rows = []
    for lo, hi in [(4, 6), (4, 8), (4, 9), (4, 10), (8, 4), (10, 4)]:
        e, k = _ensemble(f"step_step{lo}-{hi}_s*.csv", cols)
        if e is None:
            continue
        t = e.t.values
        ss = lc[lc.n == max(lo, hi)].mean(numeric_only=True)
        frames = sum(ss[f"{a}_gp"] * 1e6 / 8 / ss[f"{a}_pkt_B"] for a in ACS)
        es = ss.busy_frac / frames
        rho = ss.busy_frac
        r = {"step": f"{lo}->{hi}", "seeds": k, "rho_high": round(rho, 3),
             "Es_us": round(es * 1e6, 1), "tau_morse_ms": round(es / (1 - np.sqrt(rho)) ** 2 * 1e3, 2)}
        for ac in STEP_ACS:
            # 25 ms moving average of the 30-seed ensemble
            y = _ac_delay(e, ac).rolling(5, center=True, min_periods=1).mean().values
            pre = (t >= 6.0) & (t < 8.0)
            post = (t >= 10.0) & (t < 12.0)
            y0, y1 = np.nanmean(y[pre]), np.nanmean(y[post])
            r[f"{ac}_before_ms"] = round(y0, 3)
            r[f"{ac}_after_ms"] = round(y1, 3)
            r[f"{ac}_t63_ms"] = round(_t63(t, y, 8.0, y0, y1, hi > lo) * 1e3, 1)
            sel = (t >= 8.0) & (t < 12.0)
            rr = (y[sel] - y0) / (y1 - y0)
            # overshoot on a 100 ms average, so seed noise is not counted as overshoot
            y100 = _ac_delay(e, ac).rolling(20, center=True, min_periods=1).mean().values
            r100 = (y100[sel] - y0) / (y1 - y0)
            r[f"{ac}_overshoot"] = round(max(0.0, np.nanmax(r100) - 1), 3)
            # noise floor: the same statistic on a flat window (2 s of the steady final level)
            flat = (t >= 10.0) & (t < 12.0)
            r[f"{ac}_noise"] = round(max(0.0, np.nanmax((y100[flat] - y0) / (y1 - y0)) - 1), 3)
            if ac == "all":
                ax[1].plot(t - 8.0, y, lw=1, label=f"n {lo}→{hi}")
            if hi > lo and (lo, hi) == (4, 9):
                ax[0].plot((t[sel] - 8.0) * 1e3, r100, lw=1.1,
                           color={**AC_COL, "all": INK}[ac],
                           label=f"{ac}: t63 = {r[f'{ac}_t63_ms']:.0f} ms")
        rows.append(r)
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_step.csv"), index=False)
    print(s.to_string())
    ax[0].axhline(1 - np.exp(-1), color=MUTED, ls=":", lw=0.8)
    ax[0].set(xlim=(-5, 1500), ylim=(-0.2, 1.6), xlabel="time after the step [ms]",
              ylabel="(y − y_before) / (y_after − y_before)",
              title="(a) step n 4→9: normalized delay per AC (100 ms avg)")
    ax[0].legend(fontsize=8)
    ax[1].set(xlim=(-1, 3.5), xlabel="time after the step [s]", ylabel="mean delay, all ACs [ms]",
              yscale="log", title=f"(b) up- and down-steps ({k} seeds)")
    ax[1].legend(fontsize=7.5, ncol=2)
    up = s[s.step.str.split("->").map(lambda x: int(x[1]) > int(x[0]))]
    dn = s[~s.index.isin(up.index)]
    for ac, mk in [("VI", "o"), ("BE", "D"), ("BK", "v")]:
        ax[2].plot(up.rho_high, up[f"{ac}_t63_ms"], mk, color=AC_COL[ac], label=f"{ac}, up-step")
        ax[2].plot(dn.rho_high, dn[f"{ac}_t63_ms"], mk, mfc="none", color=AC_COL[ac],
                   label=f"{ac}, down-step")
    ax[2].plot(up.rho_high, up.tau_morse_ms, "s-", color=MUTED, lw=0.8, ms=4,
               label="Morse: E[S] / (1 − √ρ)²")
    ax[2].set(xlabel="channel busy fraction ρ at the high load", ylabel="63 % time [ms]",
              yscale="log", title="(c) settling time vs operating point")
    ax[2].legend(fontsize=7.2)
    fig.tight_layout()
    savefig(fig, "fin_step.png")


# ------------------------------------------------------------------ control theory: Bode
def _fund(t, y, w):
    ok = ~np.isnan(y)
    A = np.c_[np.ones(ok.sum()), np.cos(w * t[ok]), np.sin(w * t[ok])]
    c, *_ = np.linalg.lstsq(A, y[ok], rcond=None)
    return c[1] - 1j * c[2]  # phasor of y ≈ Re(P e^{jwt})


def sine():
    lc = load("loadcurve.csv")
    lc = lc[(lc.traffic == "poisson") & (lc.edca == to_str(DEFAULT))]
    m = lc.groupby("n").mean(numeric_only=True)
    w8 = sum(m[f"{a}_gp"] / m[f"{a}_pkt_B"] for a in ACS)
    static = {"all": sum(m[f"{a}_mean_ms"] * m[f"{a}_gp"] / m[f"{a}_pkt_B"] for a in ACS) / w8,
              **{a: m[f"{a}_mean_ms"] for a in ACS}, "busy": m.busy_frac}
    cols = ["n", "busy"] + [f"{a}_{k}" for a in ACS for k in ("rx", "mean_ms")]
    rows = []
    for per in [0.05, 0.1, 0.2, 0.5, 1, 2, 5]:
        e, k = _ensemble(f"sine_sine{per}_s*.csv", cols)
        if e is None:
            continue
        sel = e.t.values >= 3.0
        t = e.t.values[sel] - 2.0
        w = 2 * np.pi / per
        n = e.n.values[sel]
        r = {"period_s": per, "omega": w, "seeds": k}
        for out in ["all", "VO", "VI", "BE", "BK", "busy"]:
            y = (e.busy if out == "busy" else _ac_delay(e, out)).values[sel]
            q = np.interp(n, static[out].index, static[out].values)
            Y, Q = _fund(t, y, w), _fund(t, q, w)
            r[f"gain_{out}"] = abs(Y) / abs(Q)
            r[f"phase_{out}_deg"] = np.degrees(np.angle(Y / Q))
        rows.append(r)
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_sine.csv"), index=False)
    print(s.round(3).to_string())
    st = pd.read_csv(os.path.join(RES, "summary_step.csv")).set_index("step")
    wg = np.logspace(-0.5, 3, 200)
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 3.9))
    for out, mk, col in [("VI", "o", AC_COL["VI"]), ("BE", "D", AC_COL["BE"]),
                         ("BK", "v", AC_COL["BK"]), ("busy", "s", MUTED)]:
        lab = "busy fraction" if out == "busy" else f"{out} mean delay"
        ax[0].semilogx(s.omega, 20 * np.log10(s[f"gain_{out}"]), mk, color=col, mfc="none"
                       if out == "busy" else col, label=f"ns-3: {lab}")
        ax[1].semilogx(s.omega, s[f"phase_{out}_deg"], mk, color=col,
                       mfc="none" if out == "busy" else col)
    for ac in ["VI", "BK"]:
        tau = st.loc["4->9", f"{ac}_t63_ms"] / 1e3
        H = 1 / (1 + 1j * wg * tau)
        ax[0].semilogx(wg, 20 * np.log10(abs(H)), color=AC_COL[ac], lw=0.9, ls="--",
                       label=f"1st order, τ = {ac} t63 = {tau * 1e3:.0f} ms")
        ax[1].semilogx(wg, np.degrees(np.angle(H)), color=AC_COL[ac], lw=0.9, ls="--")
    ax[0].set(xlabel="ω [rad/s]", ylabel="delay swing ÷ steady-state swing [dB]", title="(a) gain",
              ylim=(-40, 13))
    ax[1].set(xlabel="ω [rad/s]", ylabel="phase [deg]", title="(b) phase", ylim=(-100, 40))

    def corner(out):
        """ω where the measured gain first falls below −3 dB (interpolated in log ω)."""
        d = s.sort_values("omega")
        db, lw_ = 20 * np.log10(d[f"gain_{out}"].values), np.log10(d.omega.values)
        for i in range(1, len(db)):
            if db[i] < -3 <= db[i - 1]:
                return 10 ** (lw_[i - 1] + (-3 - db[i - 1]) / (db[i] - db[i - 1]) * (lw_[i] - lw_[i - 1]))
        return np.nan
    wc = {ac: corner(ac) for ac in ["VI", "BE", "BK"]}
    xl = (3e-5, 2e3)
    for a in ax:
        a.set_xlim(*xl)
        a.axvspan(xl[0], wc["BK"], color="#e6f3ec", lw=0, zorder=0)   # slow: every AC follows
        a.axvspan(wc["VI"], xl[1], color="#eef0f4", lw=0, zorder=0)   # fast: every AC averages
        for ac in ["BK", "BE", "VI"]:
            a.axvline(wc[ac], color=AC_COL[ac], ls="-", lw=1.1, alpha=0.8)
        a.axvspan(2 * np.pi / 0.4, 2 * np.pi / 0.1, facecolor="none", edgecolor="#d97a2b",
                  hatch="///", lw=0, alpha=0.45)
        a.axvline(2 * np.pi / 86400, color="#c23b5a", ls=":", lw=0.9)
    ax[0].text(1.1e-4, -8, "1 day", color="#c23b5a", fontsize=8)
    ax[0].text(17, -37, "MMPP\ncycle", color="#d97a2b", fontsize=8)
    ax[0].text(np.sqrt(xl[0] * wc["BK"]), 9.5, "SLOW: every AC follows the load\n(quasi-static, 0 dB, no lag)",
               ha="center", va="center", fontsize=8, color="#1f8a52", fontweight="bold")
    ax[0].text(np.sqrt(wc["BK"] * wc["VI"]), 9.5, "BK, BE average;\nVI follows", ha="center", va="center",
               fontsize=7.5, color=MUTED)
    ax[0].text(np.sqrt(wc["VI"] * xl[1]), 9.5, "FAST: every\nAC averages", ha="center", va="center",
               fontsize=8, color=INK, fontweight="bold")
    ax[1].text(1.1e-4, -52, "corners (gain = −3 dB):", fontsize=8, color=INK, fontweight="bold")
    for i, ac in enumerate(["BK", "BE", "VI"]):
        ax[1].text(1.1e-4, -64 - 11 * i, f"{ac}: ω = {wc[ac]:.1f} rad/s  (period {2 * np.pi / wc[ac]:.2g} s)",
                   color=AC_COL[ac], fontsize=8)
    print("measured -3 dB corners [rad/s]:", {k: round(v, 2) for k, v in wc.items()})
    ax[0].legend(fontsize=7.5, loc="lower left", bbox_to_anchor=(0.12, 0.0))
    fig.suptitle("Frequency response to a sinusoidal number of stations, n(t) = 4…9, Poisson traffic, "
                 f"{k} seeds per period", fontsize=10, color=INK)
    fig.tight_layout()
    savefig(fig, "fin_bode.png")


# ------------------------------------------------------------------ Jensen / quasi-static MMPP
def mmpp():
    """Quasi-static (Hammerstein) prediction of the MMPP results from the Poisson load curve:
    every flow is ON with probability 1/4 at 3.08x its mean rate, OFF at 0.308x; the sojourns
    (0.1 s / 0.3 s) are much longer than the queue time constant, so each instant behaves like a
    Poisson network at the instantaneous offered load."""
    lc = load("loadcurve.csv")
    lc = lc[lc.edca == to_str(DEFAULT)]
    po = lc[lc.traffic == "poisson"].groupby("n").mean(numeric_only=True)
    mm = lc[lc.traffic == "mmpp"].groupby("n").mean(numeric_only=True)
    per_sta = po.total_gp.iloc[0] / po.index[0]
    p_on, kappa = 0.25, 0.1
    lam_on = 1 / (p_on + kappa * (1 - p_on))
    rate = np.array([po["VO_off"].iloc[0], po["VI_off"].iloc[0], po["BE_off"].iloc[0],
                     po["BK_off"].iloc[0]]) / po.index[0]
    rng = np.random.default_rng(1)
    metrics = ["VI_frame_ontime", "BE_p95_ms", "VO_p95_ms", "BK_loss"]
    rows = []
    for n in mm.index:
        on = rng.random((20000, int(n), 4)) < p_on
        load_ = (np.where(on, lam_on, kappa * lam_on) * rate).sum(axis=(1, 2))
        n_eq = load_ / per_sta
        r = {"n": n, "mean_n_eq": n_eq.mean(), "p_overload": float((n_eq > po.index.max()).mean())}
        for mt in metrics:
            f = po[mt]
            v = np.interp(n_eq, f.index, f.values, right=f.values[-1])
            r[f"{mt}_qs"] = float(v.mean())
            r[f"{mt}_at_mean"] = float(np.interp(n, f.index, f.values))
            r[f"{mt}_mmpp"] = float(mm.loc[n, mt])
        rows.append(r)
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_mmpp_qs.csv"), index=False)
    print(s.round(3).T)
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.7))
    for a, mt, lab in [(ax[0], "VI_frame_ontime", "VI frames within 10 ms"),
                       (ax[1], "BE_p95_ms", "BE 95th-pct delay [ms]")]:
        a.plot(s.n, s[f"{mt}_mmpp"], "o-", color=TR_COL["mmpp"], label="ns-3, MMPP")
        a.plot(s.n, s[f"{mt}_qs"], "s--", mfc="none", color=INK,
               label="quasi-static: E[f(load)] from Poisson curve")
        a.plot(s.n, s[f"{mt}_at_mean"], "^:", color=TR_COL["poisson"],
               label="f(mean load) = Poisson curve")
        a.set(xlabel="stations n", ylabel=lab)
    ax[1].set_yscale("log")
    ax[0].legend(fontsize=7.5)
    fig.tight_layout()
    savefig(fig, "fin_mmpp_qs.png")


# ------------------------------------------------------------------ compressed day
def day():
    d = load("day.csv")
    pols = list(dict.fromkeys(d.tag))
    lc = load("loadcurve.csv")
    lc = lc[(lc.traffic == "real") & (lc.edca == to_str(DEFAULT))].groupby("n").mean(
        numeric_only=True)
    cols = ["n", "busy"] + [f"{a}_{k}" for a in ACS for k in ("rx", "mean_ms", "late", "sent")]
    fig, ax = plt.subplots(3, 1, figsize=(11, 7.6), sharex=True)
    rows = []
    for p in pols:
        e, k = _ensemble(f"day_{p}_s*.csv", cols)
        if e is None:
            continue
        t = e.t.values
        sel = (t >= 3) & (t < 123)
        vi_late = (e.VI_late + (e.VI_sent - e.VI_rx)).values / e.VI_sent.replace(0, np.nan).values
        ax[1].plot(t[sel], vi_late[sel], color=POL_COL[p], lw=1.1, label=POL_NAME[p])
        ax[2].plot(t[sel], e.BE_mean_ms.values[sel], color=POL_COL[p], lw=1.1)
        if p == pols[0]:
            ax[0].step(t[sel], e.n.values[sel], color=INK, where="post", label="active stations n(t)")
        m = d[d.tag == p].mean(numeric_only=True)
        # a run "collapses" if in any 3 s window more than half of its VI packets are late or
        # lost (per window the share is bimodal: thresholds 0.5 and 0.8 give the same count)
        coll = []
        for f in sorted(glob.glob(os.path.join(TS, f"day_{p}_s*.csv"))):
            w = pd.read_csv(f)
            w = w[(w.t >= 3) & (w.t < 123)]
            g = w.groupby(w.t // 3)[["VI_late", "VI_sent", "VI_rx"]].sum()
            share = (g.VI_late + g.VI_sent - g.VI_rx) / g.VI_sent.clip(lower=1)
            coll.append(bool((share > 0.5).any()))
        rows.append({"policy": p, "seeds": len(coll), "collapsed": int(sum(coll)),
                     "VI_frame_ontime": round(m.VI_frame_ontime, 4),
                     "VO_viol": round(m.VO_viol, 4), "VO_p95_ms": round(m.VO_p95_ms, 2),
                     "BE_p95_ms": round(m.BE_p95_ms, 1), "BK_loss": round(m.BK_loss, 4),
                     "total_gp": round(m.total_gp, 2), "switches": round(m.ctl_switches, 1),
                     "late_time_share": round(float(np.nanmean(vi_late[sel] > 0.01)), 3)})
    # Jensen: day average of the stationary curve vs the curve at the mean load
    nt = 7 + 5 * np.sin(2 * np.pi * (np.arange(3, 123, 0.5) - 2) / 120)
    nt = np.rint(nt)
    f = lc.VI_frame_ontime
    jensen = {"VI_ontime_day_avg_quasi_static": float(np.interp(nt, f.index, f.values).mean()),
              "VI_ontime_at_mean_n": float(np.interp(nt.mean(), f.index, f.values)),
              "mean_n": float(nt.mean())}
    ctl = sorted(glob.glob(os.path.join(TS, "day_ctl_s*.csv")))
    if ctl:
        c = pd.read_csv(ctl[0])
        a2 = ax[0].twinx()
        a2.plot(c.t, c.est, color=POL_COL["controller"], lw=0.9, label="busy EWMA (seed 1)")
        a2.step(c.t, 0.3 + 0.4 * c["mode"], color=POL_COL["controller"], lw=0.8, ls=":",
                where="post", label="controller mode")
        a2.set_ylabel("busy EWMA / mode", color=POL_COL["controller"])
        a2.grid(False)
        a2.legend(fontsize=7.5, loc="upper right")
    ax[0].set(ylabel="n(t)", title="Compressed day: n(t) = 7 + 5 sin(2πt / 120 s), application traffic")
    ax[0].legend(fontsize=7.5, loc="upper left")
    ax[1].set(ylabel="VI packets late or lost", ylim=(-0.02, 1.02))
    ax[1].legend(fontsize=7.5, ncol=3)
    ax[2].set(ylabel="BE mean delay [ms]", yscale="log", xlabel="time [s]")
    fig.tight_layout()
    savefig(fig, "fin_day.png")
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_day.csv"), index=False)
    print(s)
    dump(jensen, "summary_jensen.json")
    print(jensen)


# ------------------------------------------------------------------ lambda(t): rate vs stations
def _collapsed(f):
    """True if in any 3 s window of the run more than half of the VI packets are late or lost."""
    w = pd.read_csv(f)
    w = w[(w.t >= 3) & (w.t < 123)]
    g = w.groupby(w.t // 3)[["VI_late", "VI_sent", "VI_rx"]].sum()
    share = (g.VI_late + g.VI_sent - g.VI_rx) / g.VI_sent.clip(lower=1)
    return bool((share > 0.5).any())

def sinetime():
    """Time view of the sine runs: one slow (5 s) and one fast (0.05 s) period, folded over all
    periods and seeds, measured delay against the steady-state curve evaluated at n(t)."""
    lc = load("loadcurve.csv")
    lc = lc[(lc.traffic == "poisson") & (lc.edca == to_str(DEFAULT))]
    m = lc.groupby("n").mean(numeric_only=True)
    cols = ["n"] + [f"{a}_{k}" for a in ACS for k in ("rx", "mean_ms")]
    fig, ax = plt.subplots(3, 2, figsize=(12, 6.4), sharex="col")
    for j, (per, name) in enumerate([(5.0, "slow: one swing every 5 s"),
                                     (0.05, "fast: one swing every 0.05 s")]):
        files = sorted(glob.glob(os.path.join(TS, f"sine_sine{per:g}_s*.csv")))
        if not files:
            raise FileNotFoundError(f"sine_sine{per}")
        dt = np.diff(pd.read_csv(files[0], usecols=["t"]).t.values[:2])[0]
        nb = int(round(per / dt))  # one phase bin per time bin
        acc = {"n": np.zeros(nb), "w": np.zeros(nb)}
        for ac in ("VI", "BK"):
            acc[ac], acc[ac + "w"] = np.zeros(nb), np.zeros(nb)
        for f in files:
            d = pd.read_csv(f)
            d = d[d.t >= 3.0]
            ph = np.round(((d.t.values - 2.0) % per) / dt).astype(int) % nb
            np.add.at(acc["n"], ph, d.n.values)
            np.add.at(acc["w"], ph, 1)
            for ac in ("VI", "BK"):
                rx, md = d[f"{ac}_rx"].values, np.nan_to_num(d[f"{ac}_mean_ms"].values)
                np.add.at(acc[ac], ph, rx * md)
                np.add.at(acc[ac + "w"], ph, rx)
        phase = (np.arange(nb) + 0.5) / nb
        tt = np.r_[phase, phase + 1] * per
        nn = np.tile(acc["n"] / acc["w"], 2)
        ax[0, j].plot(tt, nn, color=INK, lw=1.6)
        ax[0, j].set_title(name, fontsize=11, color=INK, loc="left")
        for i, ac in enumerate(("VI", "BK"), start=1):
            y = np.tile(acc[ac] / np.where(acc[ac + "w"] > 0, acc[ac + "w"], np.nan), 2)
            q = np.interp(nn, m.index.values, m[f"{ac}_mean_ms"].values)
            ax[i, j].plot(tt, q, color=MUTED, ls="--", lw=1.3, label="steady state at the current n")
            ax[i, j].plot(tt, y, color=AC_COL[ac], lw=1.8, label=f"measured {ac} mean delay")
            ax[i, j].set_ylim(0, None)
        ax[2, j].set_xlabel("time [s]")
    ax[0, 0].set_ylabel("stations n(t)")
    ax[1, 0].set_ylabel("VI delay [ms]")
    ax[2, 0].set_ylabel("BK delay [ms]")
    fig.suptitle(f"Same 4 ↔ 9 swing at two speeds (Poisson, default EDCA, {len(files)} seeds, folded over all periods)",
                 fontsize=10.5, color=INK)
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], color=MUTED, ls="--", lw=1.3), Line2D([], [], color=AC_COL["VI"], lw=1.8),
                Line2D([], [], color=AC_COL["BK"], lw=1.8)],
               ["steady state at the current n (what a settled network would show)", "measured VI mean delay",
                "measured BK mean delay"], loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=3,
               fontsize=8.5, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    savefig(fig, "fin_bode_time.png")



def ratecurve():
    """Same aggregate load reached two ways: n stations at the nominal rate (load curves and
    cross-evaluation) or 12 stations at r = n_eq / 12 of the rate."""
    r = load("ratecurve.csv")
    r["rate"] = r.key.str.extract(r"--rate=([0-9.]+)")[0].astype(float)
    r["n_eq"] = (r["n"] * r["rate"]).round().astype(int)
    lc = load("loadcurve.csv")
    ce = load("crosseval.csv")
    pol = {"default": to_str(DEFAULT), "opt_poisson": json.load(open(os.path.join(RES, "search_poisson.json")))["final"]}
    rows = []
    fig, axs = plt.subplots(2, 4, figsize=(14, 6.2))
    panels = [("VI_frame_ontime", "VI frames within 10 ms", None, 0.99),
              ("BE_p95_ms", "BE 95th-pct delay [ms]", "log", None),
              ("BK_loss", "BK loss", None, 0.05),
              ("busy_frac", "channel busy fraction", None, None)]
    for i, t in enumerate(["poisson", "real"]):
        for p in ["default", "opt_poisson"]:
            nsw = lc[(lc.traffic == t)] if p == "default" else ce[(ce.traffic == t) & (ce.tag == p)]
            nsw = nsw[nsw.n <= 12].copy()
            nsw["n_eq"] = nsw["n"]
            rsw = r[(r.traffic == t) & (r.tag == p)].copy()
            for lab, d, ls in [("n stations, full rate", nsw, "-"), ("12 stations, rate × n/12", rsw, "--")]:
                m, c = agg(d, "n_eq", [x[0] for x in panels])
                for j, (col, ylab, sc, tg) in enumerate(panels):
                    ax = axs[i, j]
                    ax.errorbar(m.index, m[col], c[col], color=POL_COL[p], ls=ls, marker="o", ms=3,
                                lw=1.3, capsize=1.5, label=f"{POL_NAME[p]}: {lab}")
                cap = qos_capacity(d.groupby("n_eq").mean(numeric_only=True).reset_index()
                                   .drop(columns=["n"]).rename(columns={"n_eq": "n"}))
                rows.append({"traffic": t, "policy": p, "load_via": "stations" if ls == "-" else "rate",
                             "capacity_station_eq": cap})
        for j, (col, ylab, sc, tg) in enumerate(panels):
            ax = axs[i, j]
            ax.set(ylabel=ylab, xlabel="offered load [station-equivalents]",
                   title=f"{TR_NAME[t]}" if j == 0 else None)
            if sc:
                ax.set_yscale(sc)
            if tg is not None:
                ax.axhline(tg, color="#c23b5a", lw=0.9, ls=":")
    axs[0, 0].legend(fontsize=7)
    fig.suptitle("Same aggregate load, carried by more stations (solid) or by a higher rate per station (dashed)",
                 fontsize=10.5)
    fig.tight_layout()
    savefig(fig, "fin_ratecurve.png")
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_ratecurve.csv"), index=False)
    print(s)


def rateday():
    """Compressed day with the load in the per-station rate (n fixed), against the n(t) day."""
    d = load("rateday.csv")
    nd = load("day.csv")
    cols = ["n", "busy", "r"] + [f"{a}_{k}" for a in ACS for k in ("rx", "mean_ms", "late", "sent")]
    tags = list(dict.fromkeys(d.tag))
    fig, ax = plt.subplots(3, 1, figsize=(11, 7.6), sharex=True)
    rows = []
    for tag in tags:
        v, p = tag.split("_", 1)
        e, k = _ensemble(f"rday_{tag}_s*.csv", cols)
        if e is None:
            continue
        t = e.t.values
        sel = (t >= 3) & (t < 123)
        vi_late = (e.VI_late + (e.VI_sent - e.VI_rx)).values / e.VI_sent.replace(0, np.nan).values
        ls = "-" if v == "n12" else "--"
        ax[1].plot(t[sel], vi_late[sel], color=POL_COL[p], ls=ls, lw=1.1,
                   label=f"{POL_NAME[p]} ({'12 STAs' if v == 'n12' else '7 STAs'})")
        ax[2].plot(t[sel], e.BE_mean_ms.values[sel], color=POL_COL[p], ls=ls, lw=1.0)
        if tag == "n12_default":
            ax[0].plot(t[sel], 12 * e.r.values[sel], color=INK, lw=1.3,
                       label="λ(t) day: 12 · r(t)  (and 7 · r(t) for the 7-station variant)")
            nday, _ = _ensemble("day_default_s*.csv", ["n"])
            ts_ = nday.t.values
            s_ = (ts_ >= 3) & (ts_ < 123)
            ax[0].step(ts_[s_], nday.n.values[s_], color=MUTED, where="post", lw=1.0, ls=":",
                       label="n(t) day: active stations (rounded)")
        m = d[d.tag == tag].mean(numeric_only=True)
        coll = [_collapsed(f) for f in sorted(glob.glob(os.path.join(TS, f"rday_{tag}_s*.csv")))]
        rows.append({"variant": v, "policy": p, "seeds": len(coll), "collapsed": int(sum(coll)),
                     "VI_frame_ontime": round(m.VI_frame_ontime, 4), "VO_p95_ms": round(m.VO_p95_ms, 2),
                     "BE_p95_ms": round(m.BE_p95_ms, 1), "BK_loss": round(m.BK_loss, 4),
                     "total_gp": round(m.total_gp, 2), "switches": round(m.ctl_switches, 1)})
    # the n(t) day for reference
    for p in nd.tag.unique():
        m = nd[nd.tag == p].mean(numeric_only=True)
        coll = [_collapsed(f) for f in sorted(glob.glob(os.path.join(TS, f"day_{p}_s*.csv")))]
        rows.append({"variant": "n(t)", "policy": p, "seeds": len(coll), "collapsed": int(sum(coll)),
                     "VI_frame_ontime": round(m.VI_frame_ontime, 4), "VO_p95_ms": round(m.VO_p95_ms, 2),
                     "BE_p95_ms": round(m.BE_p95_ms, 1), "BK_loss": round(m.BK_loss, 4),
                     "total_gp": round(m.total_gp, 2), "switches": round(m.ctl_switches, 1)})
    ax[0].set(ylabel="offered load\n[station-equivalents]", title="Compressed day through λ(t): n fixed, per-station rate r(t); same aggregate load as the n(t) day")
    ax[0].legend(fontsize=7.5, loc="upper right")
    ax[1].set(ylabel="VI packets late or lost", ylim=(-0.02, 1.02))
    ax[1].legend(fontsize=7, ncol=2)
    ax[2].set(ylabel="BE mean delay [ms]", yscale="log", xlabel="time [s]")
    fig.tight_layout()
    savefig(fig, "fin_rateday.png")
    s = pd.DataFrame(rows)
    s.to_csv(os.path.join(RES, "summary_rateday.csv"), index=False)
    print(s.to_string())


if __name__ == "__main__":
    what = sys.argv[1]
    order = ["sat", "loadcurve", "ablation", "search", "crosseval", "step", "sine", "sinetime", "mmpp", "day",
             "ratecurve", "rateday"]
    for w in (order if what == "all" else [what]):
        try:
            globals()[w]()
        except FileNotFoundError as e:
            print(f"skip {w}: {e}")
