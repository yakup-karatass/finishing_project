#!/usr/bin/env bash
# Kurtarmalı Fuzzy-MAPPO eğitimleri (rlk_1, rlk_2, rlkyok_1). Kaldığı yerden devam eder.
Y=/mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab/experiments/yayin; M=~/yayin/model; date
one() { n=$1; shift; bash $Y/kos.sh 2400 egit_rl.py --out $M/$n --until 23:30 --max-iters 80 --batch 12 --workers 4 --val-every 10 "$@" 2>&1 | grep -v "IPC ERROR" | tail -3 | sed "s/^/$n: /"; }
one rlk_1 --seed 1 & one rlk_2 --seed 2 & one rlkyok_1 --seed 1 --no-recovery & wait; date
