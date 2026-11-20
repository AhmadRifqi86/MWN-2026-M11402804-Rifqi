"""QoS constraints, objective functions and EDCA policy encoding for the final project.

Metrics are the ones fixed in A3 (§3.2): per-AC throughput, mean and 95th-percentile delay,
frame-dropping probability, delay-budget violations, and starvation of the lowest AC.
"""
import numpy as np
import pandas as pd

ACS = ["VO", "VI", "BE", "BK"]

# QoS targets
VO_P95_MS = 20.0      # voice: 95 % of packets within 20 ms over the WLAN hop
VO_VIOL = 0.01        # voice: at most 1 % late or lost
VI_ONTIME = 0.99      # XR video: 99 % of frames complete within 10 ms (A2 PDB)
BK_LOSS = 0.05        # background must not starve: at least 95 % delivered
# saturated designer (the papers' view: throughput and access delay only)
SAT_VO_ACC_P95_MS = 20.0
SAT_VI_ACC_P95_MS = 10.0
SAT_BK_SHARE = 0.05   # BK at least 5 % of the total throughput

# ---------------------------------------------------------------- policy encoding
CW_GRID = [1, 3, 7, 15, 31, 63, 127, 255, 511, 1023]
AIFSN_GRID = list(range(2, 10))
DEFAULT = ((3, 7, 2), (7, 15, 2), (15, 1023, 3), (15, 1023, 7))


def to_str(p):
    return "/".join(f"{a},{b},{c}" for a, b, c in p)


def from_str(s):
    return tuple(tuple(int(x) for x in g.split(",")) for g in s.split("/"))


def neighbours(p):
    """All policies one grid step away in one knob (CWmin, CWmax or AIFSN of one AC)."""
    out = []
    for ac in range(4):
        cmin, cmax, aifsn = p[ac]
        i, j = CW_GRID.index(cmin), CW_GRID.index(cmax)
        for d in (-1, 1):
            cand = []
            if 0 <= i + d < len(CW_GRID) and CW_GRID[i + d] <= cmax:
                cand.append(("CWmin", (CW_GRID[i + d], cmax, aifsn)))
            if 0 <= j + d < len(CW_GRID) and CW_GRID[j + d] >= cmin:
                cand.append(("CWmax", (cmin, CW_GRID[j + d], aifsn)))
            if aifsn + d in AIFSN_GRID:
                cand.append(("AIFSN", (cmin, cmax, aifsn + d)))
            for knob, new in cand:
                q = list(p)
                q[ac] = new
                out.append((f"{ACS[ac]} {knob} {'+' if d > 0 else '-'}", tuple(q)))
    return out


def repeat_move(p, name):
    """Apply the move called `name` (e.g. "BE AIFSN +") once more to policy p, or None."""
    ac_name, knob, sign = name.split()
    for n, q in neighbours(p):
        if n == name:
            return q
    return None


# ---------------------------------------------------------------- constraints
def violations(r):
    """Normalized constraint violations (0 = met) of one result row or seed-mean row."""
    return {
        "VO_p95": max(0.0, r["VO_p95_ms"] / VO_P95_MS - 1),
        "VO_viol": max(0.0, r["VO_viol"] / VO_VIOL - 1),
        "VI_frames": max(0.0, (1 - r["VI_frame_ontime"]) / (1 - VI_ONTIME) - 1),
        "BK_loss": max(0.0, r["BK_loss"] / BK_LOSS - 1),
    }


def feasible(r):
    return sum(violations(r).values()) == 0


def objective(r):
    """Non-saturated designer: meet all targets first, then carry the most traffic, then keep
    best-effort delay low. Larger is better."""
    v = sum(violations(r).values())
    return -100.0 * v + r["total_gp"] - 0.01 * r["BE_p95_ms"]


def sat_violations(r):
    tot = r["total_gp"]
    return {
        "VO_acc": max(0.0, r["VO_acc_p95_ms"] / SAT_VO_ACC_P95_MS - 1),
        "VI_acc": max(0.0, r["VI_acc_p95_ms"] / SAT_VI_ACC_P95_MS - 1),
        "BK_share": max(0.0, 1 - (r["BK_gp"] / tot if tot > 0 else 0) / SAT_BK_SHARE),
    }


def sat_objective(r):
    """Saturated designer (Kong / Xiao view): access-delay targets and no starvation, then the
    largest total throughput."""
    return -100.0 * sum(sat_violations(r).values()) + r["total_gp"]


def seed_mean(df, by):
    num = df.select_dtypes("number").columns.difference(by)
    return df.groupby(by, sort=False)[list(num)].mean().reset_index()


def qos_capacity(df_n):
    """Largest n with all targets met on the seed mean, from a frame with columns n + metrics,
    requiring every smaller n to be feasible as well."""
    best = 0
    for n, r in df_n.sort_values("n").iterrows():
        if feasible(r):
            best = r["n"]
        else:
            break
    return best
