#!/usr/bin/env bash
# Usage (inside Ubuntu, user manet): run.sh <script.py> [args]
source ~/manet-venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
cd "$(dirname "$(readlink -f "$0")")" && exec python "$@"
