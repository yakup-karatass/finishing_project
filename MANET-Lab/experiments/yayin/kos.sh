#!/usr/bin/env bash
# Runs a script of this folder beside the main test: lowest CPU priority, own memory cap, first victim when memory is short.
# kos.sh MEMORY_MB script.py args...
source ~/manet-venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 XDG_RUNTIME_DIR=/run/user/$(id -u)
cd "$(dirname "$(readlink -f "$0")")"; mkdir -p ~/yayin
echo 1000 > /proc/self/oom_score_adj; M=$1; shift
exec systemd-run --user --scope -q -p MemoryMax=${M}M -p MemorySwapMax=0 nice -n 19 python "$@"
