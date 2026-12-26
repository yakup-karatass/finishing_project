#!/usr/bin/env bash
# Extended attacks on held-out layouts 701-706, current method and baselines (KURT_SALDIRI=1 build). Resumable.
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
export KURT_EXE=$HOME/tools/manetkurtarma6/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/manetkurtarma6/ns3.47-manet-ipc-default
C=""; for m in sabit hareketli3; do for k in sh oo tm fl jm mx; do C="$C,${m}_$k"; done; done
for i in 1 2; do bash "$Y/kos.sh" ${MEM:-4200} tavan.py --models ~/yayin/hepsi --out ${OUT:-~/yayin/saldiri.jsonl} --first 701 --layouts 6 --workers ${WORKERS:-4} \
  --policies ${POL:-kurt:rl@3,kurt:ai@1,kurt:fz,rl@3,ai@1,fz} --cases ${C#,} 2>&1 | grep -v "IPC ERROR" | tail -3; done
echo BITTI; wc -l ${OUT:-~/yayin/saldiri.jsonl}
