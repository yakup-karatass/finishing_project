#!/usr/bin/env bash
# Gecikme cezalı kurtarmalı Fuzzy-MAPPO ince ayarı. egit_gecikme.sh AD LAMBDA SEED [ISCI]. Kaldığı yerden devam eder.
Y=/mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab/experiments/yayin; M=~/yayin/model; date
bash $Y/kos.sh 2400 egit_rl.py --out $M/$1 --until 23:30 --max-iters 40 --batch 12 --workers ${4:-3} --val-every 10 --delay $2 --seed $3 2>&1 | grep -v "IPC ERROR" | tail -3 | sed "s/^/$1: /"
date
