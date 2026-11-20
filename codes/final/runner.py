"""Parallel runner for mm-edca with a result cache.

Every run is keyed by its full argument string; finished rows are appended to a CSV cache,
so an interrupted sweep resumes where it stopped and a repeated configuration is never
simulated twice.

Environment:
  MMEDCA_CMD   command prefix that runs the binary
               (default: docker exec ns3 /work/ns-3-dev/build/scratch/ns3.48-mm-edca-optimized)
  MMEDCA_JOBS  parallel runs (default 16)
"""
import csv
import io
import os
import shlex
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

CMD = shlex.split(os.environ.get(
    "MMEDCA_CMD",
    "docker exec ns3 /work/ns-3-dev/build/scratch/ns3.48-mm-edca-optimized"))
JOBS = int(os.environ.get("MMEDCA_JOBS", "16"))
_lock = threading.Lock()

DEFAULT_EDCA = "3,7,2/7,15,2/15,1023,3/15,1023,7"


def key_of(args: dict) -> str:
    return " ".join(f"--{k}={args[k]}" for k in sorted(args))


def _load(cache):
    if not os.path.exists(cache):
        return {}
    df = pd.read_csv(cache)
    return {k: r for k, r in zip(df["key"], df.to_dict("records"))}


def _run_one(args, cache):
    cmd = CMD + [f"--{k}={v}" for k, v in args.items()]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    lines = [l for l in out.splitlines() if l.strip()]
    row = next(csv.DictReader(io.StringIO("\n".join(lines[-2:]))))
    row = {"key": key_of(args), **row}
    with _lock:
        new = not os.path.exists(cache)
        with open(cache, "a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(row.keys()))
            if new:
                w.writeheader()
            w.writerow(row)
    return row


def run_many(arg_list, cache, jobs=JOBS, verbose=True):
    """Run every argument dict not already in the cache; return a DataFrame of all of them."""
    done = _load(cache)
    todo = [a for a in arg_list if key_of(a) not in done]
    # de-duplicate while keeping order
    seen = set()
    todo = [a for a in todo if not (key_of(a) in seen or seen.add(key_of(a)))]
    if verbose and todo:
        print(f"[runner] {len(todo)} new runs ({len(arg_list) - len(todo)} cached) -> {cache}",
              flush=True)
    if todo:
        with ThreadPoolExecutor(jobs) as ex:
            for i, _ in enumerate(ex.map(lambda a: _run_one(a, cache), todo), 1):
                if verbose and (i % 50 == 0 or i == len(todo)):
                    print(f"[runner]   {i}/{len(todo)}", flush=True)
    done = _load(cache)
    rows = [done[key_of(a)] for a in arg_list]
    df = pd.DataFrame(rows)
    num = df.columns.difference(["key", "tag", "traffic", "profile", "edca"])
    df[num] = df[num].apply(pd.to_numeric)
    return df
