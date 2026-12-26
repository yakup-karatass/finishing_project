#!/usr/bin/env bash
# Delay work on development layouts: build with delay histogram (~/tools/manetkurtarma8, KURT_SALDIRI=1). Resumable.
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
B=${BUILD:-manetkurtarma8}
export KURT_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default
bash "$Y/kos.sh" ${MEM:-2600} tavan.py --models ~/yayin/hepsi --out ${OUT:-~/yayin/gec2.jsonl} --first ${FIRST:-611} --layouts ${N:-10} --workers ${WORKERS:-2} \
  --policies ${POL:-kurt:rl@3} --cases ${CASES:-sabit_bh,sabit_gh25,sabit_yok,hareketli3_bh,hareketli3_gh25,hareketli3_yok} 2>&1 | grep -v "IPC ERROR" | tail -3
python3 - ${OUT:-~/yayin/gec2.jsonl} <<'P'
import json, sys
for l in open(sys.argv[1]):
    r = json.loads(l)
    print(f'{r["case"]:16s} {r["topo"]} {r["policy"]:22s} apdr {r.get("apdr") or 0:6.2f} d {r.get("delay") or 0:6.1f} d50 {r.get("d50")} d95 {r.get("d95")} ot100 {r.get("ot100") or 0:6.2f} {r.get("error", "")[:100]}')
P
