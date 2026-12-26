#!/usr/bin/env bash
# makale2024.sh UNTIL(HH:MM) : PLAN.md "Değişiklik 5". Resumes; after a shutdown run it again (inside Ubuntu, user manet).
D="$(dirname "$(readlink -f "$0")")"; O=~/stab/out/makale2024; W="$D/../../results/stabilite_20261217"
exec 8> ~/stab/makale.lock; flock -n 8 || { echo "already running"; exit 1; }
( while sleep 120; do cp $O.jsonl $O.log "$W/"; done ) 8>&- & COPY=$!
for pass in 1 2; do  # the second pass repeats failed jobs only
  bash "$D/run.sh" makale2024.py run --models ~/stab/models --out $O.jsonl --until "$1" 8>&- 2>&1 | tee -a $O.log
done
kill $COPY; cp $O.jsonl $O.log "$W/"
