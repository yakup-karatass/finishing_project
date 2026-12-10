#!/usr/bin/env bash
source ~/manet-venv/bin/activate; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
D=/mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab/results/ns3_metrics_20261210
python $D/scripts/lab.py "$@"
