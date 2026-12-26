#!/usr/bin/env bash
# macOS counterpart of kos.sh/dev_gec2.sh (no systemd): runs tavan.py on the measurement build. Resumable (same OUT).
# OUT=... POL=a,b CASES=x,y FIRST=611 N=6 WORKERS=6 [BUILD=manetkurtarma14] bash mac_kos.sh
Y="$(cd "$(dirname "$0")" && pwd)"; cd "$Y"
B=${BUILD:-manetkurtarma14}
export KURT_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default BASE_EXE=$HOME/tools/$B/ns3.47-manet-ipc-default
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
mkdir -p "$(dirname "$OUT")"
nice -n 10 "${PY:-$HOME/tools/manet-venv/bin/python}" tavan.py --models ${MODELS:-$HOME/yayin/hepsi} --out "$OUT" --first ${FIRST:-611} --layouts ${N:-6} \
  --workers ${WORKERS:-6} --policies "$POL" --cases "${CASES:-sabit_bh,sabit_gh25,sabit_yok,hareketli3_bh,hareketli3_gh25,hareketli3_yok}" 2>&1 | grep -v "IPC ERROR" | tail -3
