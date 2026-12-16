#!/usr/bin/env bash
# train_all.sh MODELS_DIR : two trainings at a time. Safe to kill: rerun it and every training continues from its checkpoint.
D="$(dirname "$(readlink -f "$0")")"; M="$1"; IT="${ITERS:-80}"; mkdir -p "$M"
exec 9> "$M/.lock"; flock -n 9 || { echo "training already running"; exit 1; }
one() {
  local name="$1" kind="$2" seed="$3"; shift 3; local o="$M/$name"
  [ -f "$o/DONE" ] && return
  nice -n 5 bash "$D/run.sh" train.py "$kind" --seed "$seed" --until "$(date -d '-1 minute' +%H:%M)" --max-iters "$IT" --workers 6 --out "$o" "$@" >> "$M/$name.log" 2>&1
  grep -q "^DONE $kind iters $IT" "$M/$name.log" && touch "$o/DONE"; echo "$(date +%H:%M) $name $(tail -n1 "$M/$name.log")"
}
for s in ${SEEDS:-1 2 3}; do one rl_$s rl $s & one ai_$s ai $s & wait; done
[ -n "$BLIND" ] && one ainf_1 ai 1 --blind
echo "training pass ended $(date +%H:%M)"
