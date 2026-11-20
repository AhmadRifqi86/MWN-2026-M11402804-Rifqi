"""EDCA policy search: greedy coordinate ascent over the 12 knobs (CWmin, CWmax, AIFSN per AC).

Each step evaluates every one-step neighbour of the current policy with the same seeds
(common random numbers), moves to the best one if it beats the current policy by more than
--tol, and stops when no neighbour does. The first step at the default policy is also the
static-gain (sensitivity) map used in the control-theory section.

  python3 search.py --traffic real --n 10           # writes results/search_real.json
  python3 search.py --traffic sat  --n 10
"""
import argparse
import json
import os

from qos import DEFAULT, neighbours, repeat_move, objective, sat_objective, sat_violations, to_str, violations
from runner import run_many

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.expanduser(os.environ.get("MMEDCA_CACHE", "~/ns3-work/final/cache"))


def evaluate(policies, traffic, n, seeds, sim_time):
    args = [dict(traffic=traffic, nSta=n, seed=s, simTime=sim_time, edca=to_str(p))
            for p in policies for s in seeds]
    df = run_many(args, os.path.join(CACHE, f"search_{traffic}.csv"))
    num = df.select_dtypes("number").columns
    return df.groupby("edca", sort=False)[list(num)].mean()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--traffic", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--simTime", type=float, default=13.0)
    ap.add_argument("--maxIter", type=int, default=15)
    ap.add_argument("--tol", type=float, default=0.05)
    a = ap.parse_args()

    obj = sat_objective if a.traffic == "sat" else objective
    viol = sat_violations if a.traffic == "sat" else violations
    seeds = list(range(1, a.seeds + 1))
    cur = DEFAULT
    path = []
    gains = None
    for it in range(a.maxIter):
        nb = neighbours(cur)
        res = evaluate([cur] + [p for _, p in nb], a.traffic, a.n, seeds, a.simTime)
        j_cur = obj(res.loc[to_str(cur)])
        scored = [(obj(res.loc[to_str(p)]), name, p) for name, p in nb]
        if it == 0:
            gains = {name: round(j - j_cur, 4) for j, name, _ in scored}
        best_j, best_name, best_p = max(scored)
        path.append({"iter": it, "policy": to_str(cur), "J": round(j_cur, 4),
                     "violations": {k: round(v, 4) for k, v in viol(res.loc[to_str(cur)]).items()},
                     "best_move": best_name, "best_J": round(best_j, 4)})
        print(f"[{a.traffic}] it {it}: J={j_cur:.3f} {to_str(cur)} | best {best_name} "
              f"J={best_j:.3f}", flush=True)
        if best_j <= j_cur + a.tol:
            break
        cur, j_cur = best_p, best_j
        # line search: keep making the same move while it still improves J
        while True:
            nxt = repeat_move(cur, best_name)
            if nxt is None:
                break
            j_nxt = obj(evaluate([nxt], a.traffic, a.n, seeds, a.simTime).loc[to_str(nxt)])
            print(f"[{a.traffic}]   line {best_name}: J={j_nxt:.3f} {to_str(nxt)}", flush=True)
            if j_nxt <= j_cur + a.tol:
                break
            cur, j_cur = nxt, j_nxt
    out = {"traffic": a.traffic, "n": a.n, "seeds": seeds, "simTime": a.simTime,
           "start": to_str(DEFAULT), "final": to_str(cur), "path": path, "static_gain": gains}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", f"search_{a.traffic}.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: out[k] for k in ("traffic", "start", "final")}))


if __name__ == "__main__":
    main()
