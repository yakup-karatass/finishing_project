#!/usr/bin/env bash
# Delay-penalised models vs kurt:rl@3 on development layouts 611-620 (original recovery binary).
# Waits for the trainings to end, reuses kurt:rl@3 rows from rlk.jsonl (simulator is deterministic). Resumable.
Y="$(dirname "$(readlink -f "$0")")"
while pgrep -f egit_rl.py >/dev/null; do sleep 60; done
ln -sfn ~/yayin/model/dg2_1 ~/yayin/hepsi/rl_31; ln -sfn ~/yayin/model/dg1_1 ~/yayin/hepsi/rl_32
[ -s ~/yayin/dg.jsonl ] || grep '"kurt:rl@3"' ~/yayin/rlk.jsonl > ~/yayin/dg.jsonl
for i in 1 2; do WORKERS=${WORKERS:-6} bash "$Y/kos.sh" 6200 tavan.py --models ~/yayin/hepsi --out ~/yayin/dg.jsonl --first 611 --layouts 10 --workers ${WORKERS:-6} \
  --policies kurt:rl@31,kurt:rl@32,kurt:rl@3 --cases sabit_bh,sabit_gh25,hareketli3_bh,hareketli3_gh25,sabit_yok,hareketli3_yok 2>&1 | grep -v "IPC ERROR" | tail -5; done
echo BITTI
