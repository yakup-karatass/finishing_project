#!/usr/bin/env bash
# gece.sh UNTIL(HH:MM) : the whole stability night. Every step resumes, so after any shutdown just run it again.
D="$(dirname "$(readlink -f "$0")")"; U="$1"; M=~/stab/models; O=~/stab/out; W="$D/../../results/stabilite_20261217"
mkdir -p "$M" "$O" "$W"; echo "start $(date +%H:%M)"
sync_out() { cp "$O"/*.jsonl "$O"/*.log "$W/" 2>/dev/null; for m in "$M"/*/; do n=$(basename "$m"); mkdir -p "$W/models/$n"; cp "$m"best.npz "$m"train.jsonl "$W/models/$n/" 2>/dev/null; done; }
bash "$D/train_all.sh" "$M"
[ "$(ls "$M"/*/DONE 2>/dev/null | wc -l)" -ge 6 ] || { echo "training incomplete, stopping"; sync_out; exit 1; }
sync_out
suite() { bash "$D/run.sh" suites.py "$1" --models "$M" --out "$O/$1.jsonl" --until "$U" --topos "${TOPOS:-12}" --workers 11 2> "$O/$1.err" | tee -a "$O/$1.log" | tail -1; sync_out; }
for s in stab gecikme uzun; do suite $s; done
BLIND=1 bash "$D/train_all.sh" "$M"; suite bulanik
suite olcek
echo "night done $(date +%H:%M)"
