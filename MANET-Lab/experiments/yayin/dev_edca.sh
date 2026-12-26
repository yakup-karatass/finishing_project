#!/usr/bin/env bash
# 802.11e priority for recovered packets, development layouts 611-620, QoS build. Resumable.
# Reference without QoS: kurt:rl@3 rows in ~/yayin/dg.jsonl (original binary).
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
export KURT_EXE=$HOME/tools/manetkurtarma4/ns3.47-manet-ipc-default
for i in 1 2; do bash "$Y/kos.sh" 6200 tavan.py --models ~/yayin/hepsi --out ~/yayin/edca.jsonl --first 611 --layouts 10 --workers ${WORKERS:-6} \
  --policies kurt:rl@3+p5,kurt:rl@3+p7,kurt:ai@1+p5,kurt:fz+p5 \
  --cases sabit_bh,sabit_gh25,hareketli3_bh,hareketli3_gh25,sabit_yok,hareketli3_yok 2>&1 | grep -v "IPC ERROR" | tail -3; done
echo BITTI; wc -l ~/yayin/edca.jsonl
