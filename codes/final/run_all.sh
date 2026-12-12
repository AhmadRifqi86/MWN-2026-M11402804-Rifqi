#!/usr/bin/env bash
# Final project — build mm-edca in the ns3lab container and run every experiment.
#
# Host layout (as in A4): ~/ns3-work is mounted at /work in the container `ns3`:
#   docker run -d --name ns3 -v ~/ns3-work:/work ns3lab sleep infinity
#   (ns3lab is built from codes/a2/Dockerfile; ns-3.48 at commit d2add90b4 in ~/ns3-work/ns-3-dev)
#
# Usage, from the repository root:  bash codes/final/run_all.sh [jobs]
# About 32,800 runs (100 seeds per evaluation point); roughly 45 hours with 18 parallel runs.
set -euo pipefail
JOBS=${1:-16}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HOME/ns3-work}

# 1. build (no ns-3 patch is needed: everything is configured through public attributes)
cp "$HERE/mm-edca.cc" "$WORK/ns-3-dev/scratch/mm-edca.cc"
docker exec ns3 bash -c "cd /work/ns-3-dev && ./ns3 configure --build-profile=optimized \
  --disable-examples --disable-tests >/dev/null && ./ns3 build mm-edca"
# run a stable copy, so a later rebuild cannot replace the binary under running jobs
docker exec ns3 bash -c "mkdir -p /work/final/bin /work/final/ts && \
  cp /work/ns-3-dev/build/scratch/ns3.48-mm-edca-optimized /work/final/bin/mm-edca"

export MMEDCA_CMD="docker exec ns3 /work/final/bin/mm-edca"
export MMEDCA_CACHE="$WORK/final/cache" MMEDCA_TS_HOST="$WORK/final/ts" MMEDCA_TS_CONTAINER=/work/final/ts
export MMEDCA_JOBS=$JOBS
mkdir -p "$MMEDCA_CACHE"
cd "$HERE"

# 2. default policy under every traffic model, and the packet-length ablation
python3 experiments.py loadcurve
python3 experiments.py ablation

# 3. policy search, one per traffic model (design load = first n where the default fails)
python3 search.py --traffic sat --n 10
python3 search.py --traffic poisson --n 10
python3 search.py --traffic mmpp --n 6
python3 search.py --traffic real --n 10

# 4. every policy under every traffic model
python3 experiments.py crosseval

# 5. control theory: step, sine, compressed day with the controller
python3 experiments.py step
python3 experiments.py sine
python3 experiments.py day

# 6. lambda(t): the same load through the per-station rate (n fixed)
python3 experiments.py ratecurve
python3 experiments.py rateday

# 7. figures and summaries
python3 analysis.py all
python3 draw_flowchart.py
