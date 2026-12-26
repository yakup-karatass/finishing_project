#!/usr/bin/env bash
# Defended variant (s3+l20, chosen on 611-612) on held-out 701-706: new attacks, old attacks and no attack. Waits for olc_saldiri.sh. Resumable.
Y="$(dirname "$(readlink -f "$0")")"; cd "$Y/../.."
[ "${WAIT:-1}" = 1 ] && while pgrep -f "olc_saldiri[.]sh" >/dev/null; do sleep 60; done
export KURT_EXE=$HOME/tools/manetkurtarma7/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/manetkurtarma7/ns3.47-manet-ipc-default
C=""; for m in sabit hareketli3; do for k in sh oo tm fl jm mx bh gh25 yok; do C="$C,${m}_$k"; done; done
for i in 1 2; do bash "$Y/kos.sh" ${MEM:-7000} tavan.py --models ~/yayin/hepsi --out ${OUT:-~/yayin/savunmali.jsonl} --first 701 --layouts 6 --workers ${WORKERS:-8} \
  --policies ${POL:-kurt:rl@3+s3+l20,kurt:ai@1+s3+l20,kurt:fz+s3+l20} --cases ${C#,} 2>&1 | grep -v "IPC ERROR" | tail -3; done
echo BITTI; wc -l ${OUT:-~/yayin/savunmali.jsonl}
