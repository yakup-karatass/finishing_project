#!/usr/bin/env bash
# train_fx.sh MODELS_DIR : Fuzzy-MAPPO v3 (fx), seeds 1-3, same 80 rounds and training scenarios as rl.
# Works on macOS and Linux. Resumable: rerun it and each seed continues from its checkpoint.
D="$(cd "$(dirname "$0")" && pwd)"; M="$1"; IT="${ITERS:-80}"; PY="${PY:-$HOME/tools/manet-venv/bin/python}"; mkdir -p "$M"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
for s in ${SEEDS:-1 2 3}; do
  o="$M/fx_$s"; [ -f "$o/DONE" ] && continue
  (cd "$D" && "$PY" train.py fx --seed "$s" --until 23:59 --max-iters "$IT" --workers "${WORKERS:-7}" --out "$o") >> "$M/fx_$s.log" 2>&1
  grep -q "^DONE fx iters $IT" "$M/fx_$s.log" && touch "$o/DONE"; echo "$(date +%H:%M) fx_$s $(tail -n1 "$M/fx_$s.log")"
done
echo "fx training ended $(date +%H:%M)"
