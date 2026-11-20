"""All final-project experiments except the policy search (search.py).

  python3 experiments.py loadcurve    # default EDCA, n = 2..14, all traffic models
  python3 experiments.py ablation     # fixed vs variable packet length
  python3 experiments.py crosseval    # every searched policy under every traffic model
  python3 experiments.py step         # step in n(t): settling time (pole)
  python3 experiments.py sine         # sinusoidal n(t): frequency response (Bode)
  python3 experiments.py day          # compressed day n(t): open loop vs controller
  python3 experiments.py ratecurve    # lambda: n = 12 fixed, per-station rate r = 2/12 .. 1
  python3 experiments.py rateday      # compressed day lambda(t) = r(t) * lambda, n fixed

Run results are cached in $MMEDCA_CACHE (default ~/ns3-work/final/cache); summaries are
written to results/. Time-series files are written by ns-3 under $MMEDCA_TS_CONTAINER and
read back from $MMEDCA_TS_HOST (the same folder seen from the host).
"""
import json
import os
import sys

import pandas as pd

from qos import DEFAULT, to_str
from runner import run_many

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
CACHE = os.path.expanduser(os.environ.get("MMEDCA_CACHE", "~/ns3-work/final/cache"))
TS_C = os.environ.get("MMEDCA_TS_CONTAINER", "/work/final/ts")
TS_H = os.path.expanduser(os.environ.get("MMEDCA_TS_HOST", "~/ns3-work/final/ts"))
TRAFFIC = ["sat", "poisson", "mmpp", "real"]
NS = list(range(2, 15))
SEEDS5 = [1, 2, 3, 4, 5]
SIM = 23  # 20 s statistics window


def save(df, name):
    os.makedirs(RES, exist_ok=True)
    df.to_csv(os.path.join(RES, name), index=False)
    print(f"wrote results/{name} ({len(df)} rows)")


def policies():
    """Default plus the result of every finished search."""
    pol = {"default": to_str(DEFAULT)}
    for t in TRAFFIC:
        f = os.path.join(RES, f"search_{t}.json")
        if os.path.exists(f):
            pol[f"opt_{t}"] = json.load(open(f))["final"]
    return pol


def loadcurve():
    args = [dict(traffic=t, nSta=n, seed=s, simTime=SIM) for t in TRAFFIC for n in NS
            for s in SEEDS5]
    save(run_many(args, os.path.join(CACHE, "loadcurve.csv")), "loadcurve.csv")


def ablation():
    args = [dict(traffic=t, nSta=n, seed=s, simTime=SIM, fixedSize=f) for t in ["poisson", "real"]
            for n in NS for s in SEEDS5 for f in (0, 1)]
    save(run_many(args, os.path.join(CACHE, "ablation.csv")), "ablation.csv")


def crosseval():
    pol = policies()
    args = []
    for name, p in pol.items():
        for t in ["poisson", "mmpp", "real", "sat"]:
            for n in ([4, 8, 12] if t == "sat" else [4, 6, 7, 8, 9, 10, 11, 12]):
                for s in SEEDS5:
                    args.append(dict(traffic=t, nSta=n, seed=s, simTime=SIM, edca=p, tag=name))
    save(run_many(args, os.path.join(CACHE, "crosseval.csv")), "crosseval.csv")


def _ts_runs(args, cache, label):
    os.makedirs(TS_H, exist_ok=True)
    for a in args:
        a["tsCsv"] = f"{TS_C}/{label}_{a['tag']}_s{a['seed']}.csv"
    df = run_many(args, os.path.join(CACHE, cache))
    return df


def step():
    # up-steps from 4 stations to several operating points, and the matching down-steps
    args = []
    for lo, hi in [(4, 6), (4, 8), (4, 9), (4, 10), (8, 4), (10, 4)]:
        for s in range(1, 31):
            args.append(dict(traffic="poisson", nSta=max(lo, hi), nProfile="step", nLow=lo,
                             nHigh=hi, stepAt=8, warmup=3, simTime=12, binMs=5, seed=s,
                             tag=f"step{lo}-{hi}"))
    _ts_runs(args, "step.csv", "step")


def sine():
    args = []
    for per in [0.05, 0.1, 0.2, 0.5, 1, 2, 5]:
        dur = max(10.0, 6 * per)
        bin_ms = max(2.0, per * 1000 / 50)
        for s in range(1, 11):
            args.append(dict(traffic="poisson", nSta=9, nProfile="sine", nLow=4, nHigh=9,
                             period=per, warmup=3, simTime=3 + dur, binMs=bin_ms, seed=s,
                             tag=f"sine{per}"))
    _ts_runs(args, "sine.csv", "sine")


def day():
    """A compressed day: n(t) from 2 to 12 stations and back over 120 s (one sine period)."""
    pol = policies()
    runs = {k: dict(edca=v) for k, v in pol.items()}
    # gain scheduling: the default at low load, a searched set above a busy fraction of 0.6
    if "opt_real" in pol:
        runs["controller"] = dict(edca=pol["default"], edcaHigh=pol["opt_real"], ctl=1,
                                  ctlThreshold=0.6)
    if "opt_poisson" in pol:
        runs["controller_p"] = dict(edca=pol["default"], edcaHigh=pol["opt_poisson"], ctl=1,
                                    ctlThreshold=0.6)
    args = []
    for name, extra in runs.items():
        # 20 seeds for the policies that decide the peak (collapse is a rare, random event)
        seeds = range(1, 21) if name in ("opt_poisson", "opt_real", "controller",
                                         "controller_p") else SEEDS5
        for s in seeds:
            a = dict(traffic="real", nSta=12, nProfile="sine", nLow=2, nHigh=12, period=120,
                     warmup=3, simTime=123, binMs=500, seed=s, tag=name, **extra)
            if name.startswith("controller"):
                a["ctlCsv"] = f"{TS_C}/day_{'ctl' if name == 'controller' else 'ctlp'}_s{s}.csv"
            args.append(a)
    save(_ts_runs(args, "day.csv", "day"), "day.csv")


def ratecurve():
    """Steady state, same aggregate load as n_eq stations but reached through the per-station
    rate: n = 12 stations, each at r = n_eq / 12 of the nominal rate."""
    pol = policies()
    args = [dict(traffic=t, nSta=12, rate=round(k / 12, 6), seed=s, simTime=SIM, edca=pol[p],
                 tag=p)
            for p in ("default", "opt_poisson") for t in ("poisson", "real")
            for k in range(2, 13) for s in SEEDS5]
    save(run_many(args, os.path.join(CACHE, "ratecurve.csv")), "ratecurve.csv")


def rateday():
    """The compressed day of day(), with the load carried by the per-station rate instead of
    the number of stations: r(t) * n gives the same aggregate offered load at every t.
      n12: 12 stations, r(t) from 1/6 to 1   (aggregate 2 .. 12 station-equivalents)
      n7:   7 stations, r(t) from 2/7 to 12/7 (same aggregate, fewer and heavier stations)"""
    pol = policies()
    runs = {k: dict(edca=pol[k]) for k in ("default", "opt_sat", "opt_poisson", "opt_real")}
    runs["controller"] = dict(edca=pol["default"], edcaHigh=pol["opt_real"], ctl=1,
                              ctlThreshold=0.6)
    runs["controller_p"] = dict(edca=pol["default"], edcaHigh=pol["opt_poisson"], ctl=1,
                                ctlThreshold=0.6)
    variants = {"n12": dict(nSta=12, rLow=round(2 / 12, 6), rHigh=1.0),
                "n7": dict(nSta=7, rLow=round(2 / 7, 6), rHigh=round(12 / 7, 6))}
    args = []
    for v, va in variants.items():
        for name, extra in runs.items():
            if v == "n7" and name not in ("default", "opt_poisson"):
                continue
            for s in range(1, 11):
                a = dict(traffic="real", rateProfile="sine", period=120, warmup=3, simTime=123,
                         binMs=500, seed=s, tag=f"{v}_{name}", **va, **extra)
                if name.startswith("controller"):
                    a["ctlCsv"] = f"{TS_C}/rday_{v}_{name}_ctl_s{s}.csv"
                args.append(a)
    save(_ts_runs(args, "rateday.csv", "rday"), "rateday.csv")


if __name__ == "__main__":
    globals()[sys.argv[1]]()
