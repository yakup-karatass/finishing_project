#!/usr/bin/env bash
# Held-out measurement of the delay variant (701-712, once). Build with delay histogram. Resumable.
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
B=${BUILD:-manetkurtarma10}
export KURT_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default
bash "$Y/kos.sh" ${MEM:-6800} tavan.py --models ~/yayin/hepsi --out ${OUT:-~/yayin/olc_gec.jsonl} --first ${FIRST:-701} --layouts ${N:-12} --workers ${WORKERS:-8} \
  --policies ${POL:?POL gerekli} --cases ${CASES:-sabit_bh,sabit_gh25,sabit_yok,hareketli3_bh,hareketli3_gh25,hareketli3_yok} 2>&1 | grep -v "IPC ERROR" | tail -3
