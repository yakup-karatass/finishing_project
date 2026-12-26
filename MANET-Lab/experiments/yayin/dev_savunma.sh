#!/usr/bin/env bash
# Defences on development layouts (KURT_SALDIRI=1 build with defences, ~/tools/manetkurtarma7). Resumable.
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
export KURT_EXE=$HOME/tools/manetkurtarma7/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/manetkurtarma7/ns3.47-manet-ipc-default
bash "$Y/kos.sh" ${MEM:-2600} tavan.py --models ~/yayin/hepsi --out ${OUT:-~/yayin/savunma.jsonl} --first ${FIRST:-611} --layouts ${N:-1} --workers ${WORKERS:-2} \
  --policies ${POL:-kurt:rl@3,kurt:rl@3+s3,kurt:rl@3+l10,kurt:rl@3+s3+l10,kurt:rl@3+s3+l5} \
  --cases ${CASES:-sabit_sh,sabit_tm,sabit_fl,sabit_jm,sabit_mx,sabit_bh,sabit_yok} 2>&1 | grep -v "IPC ERROR" | tail -3
python3 - ${OUT:-~/yayin/savunma.jsonl} <<'P'
import json, sys
for l in open(sys.argv[1]):
    r = json.loads(l)
    print(f'{r["case"]:16s} {r["policy"]:20s} {r.get("apdr", 0):6.1f} {r.get("pdr", 0):6.1f} {r.get("delay", 0):7.1f} {r.get("extra")} {r.get("error", "")[:120]}')
P
