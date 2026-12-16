#!/usr/bin/env bash
# Whole night in one command: train rl and ai in parallel, evaluate paired, analyse.
# night.sh OUT TRAIN_UNTIL EVAL_UNTIL [extra train args] -- [extra evaluate args]
D="$(dirname "$(readlink -f "$0")")"; OUT="$1"; TU="$2"; EU="$3"; shift 3
TR=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do TR+=("$1"); shift; done; shift
mkdir -p "$OUT"; echo "start $(date +%H:%M)"
for k in rl ai; do
  bash "$D/run.sh" train.py $k --until "$TU" --workers 6 --out "$OUT/$k" "${TR[@]}" > "$OUT/train_$k.log" 2>&1 &
done
wait; echo "training ended $(date +%H:%M)"; tail -qn1 "$OUT"/train_*.log
bash "$D/run.sh" evaluate.py --weights "$OUT" --out "$OUT/runs.jsonl" --until "$EU" "$@" 2> "$OUT/evaluate.err" | tee "$OUT/evaluate.log" | tail -2

echo "night done $(date +%H:%M)"
