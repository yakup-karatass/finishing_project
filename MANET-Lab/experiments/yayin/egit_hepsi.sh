#!/usr/bin/env bash
# egit_hepsi.sh SEED [ITERS]: the method and its two comparison estimators side by side; continues after an interruption.
Y="$(dirname "$(readlink -f "$0")")"; S=$1; N=${2:-40}; mkdir -p ~/yayin/model
for k in fuzzy mlp beta etiket; do
  a=$k; [ $k = etiket ] && a="fuzzy --no-rl"; bash "$Y/kos.sh" 1700 egit.py $a --seed $S --out ~/yayin/model/${k}_$S --iters $N --workers 3 > ~/yayin/model/${k}_$S.log 2>&1 & done
wait; for k in fuzzy mlp beta etiket; do grep -v "IPC ERR" ~/yayin/model/${k}_$S.log | tail -2; done
