#!/usr/bin/env bash
# gece_tam.sh UNTIL(HH:MM) : gece.sh plus the extra experiments of PLAN.md "Değişiklik 2". Every step resumes; after a shutdown run it again.
# Order = importance for the report: selection, AODV reference, reaction delay, confirmation, detection + hybrid, long routes, scale, ablation.
D="$(dirname "$(readlink -f "$0")")"; U="$1"; M=~/stab/models; O=~/stab/out; T=$O/tespit; W="$D/../../results/stabilite_20261217"
mkdir -p "$M" "$O" "$T" "$W"; echo "start $(date +%H:%M)"
END=$(date -d "$U" +%s); [ "$END" -gt "$(date +%s)" ] || END=$(date -d "tomorrow $U" +%s)  # one cutoff for the whole night
exec 8> ~/stab/gece.lock; flock -n 8 || { echo "another night run is active"; exit 1; }
sync_out() { cp "$O"/*.jsonl "$O"/*.log "$W/" 2>/dev/null; mkdir -p "$W/tespit"; cp -ru "$T/." "$W/tespit/" 2>/dev/null
  for m in "$M"/*/; do n=$(basename "$m"); mkdir -p "$W/models/$n"; cp "$m"best.npz "$m"train.jsonl "$W/models/$n/" 2>/dev/null; done; }
step() { local n="$1" rc; shift; echo "$(date +%H:%M) $n $2 $3"
  [ "$(date +%s)" -lt $((END - 120)) ] || { echo "time is up, stopping before $n"; sync_out; exit 2; }
  bash "$D/run.sh" "$@" 2>> "$O/$n.err" | tee -a "$O/$n.log" | tail -1; rc=${PIPESTATUS[0]}; sync_out; return "$rc"; }
suite() { step "$1" suites.py "$1" --models "$M" --out "$O/$1.jsonl" --until "$U" --topos "${TOPOS:-12}" --workers 11; }
tespit() { step tespit tespit.py "$@"; }
bash "$D/train_all.sh" "$M"
[ "$(ls -d "$M"/{rl,ai}_{1,2,3}/DONE 2>/dev/null | wc -l)" -ge 6 ] || { echo "training incomplete, stopping"; sync_out; exit 1; }
suite stab
[ -x ~/tools/manetaodv/ns3.47-manet-ipc-default ] || bash "$D/build_aodv.sh"
step aodv_saldiri aodv_attack.py run --out "$O/aodv_saldiri.jsonl" --until "$U"
suite gecikme
step dogrulama dogrulama.py run --models "$M" --out "$O/dogrulama.jsonl" --until "$U"  # PLAN.md "Değişiklik 4"
collect() { tespit collect --part "$1" --models "$M" --out "$T" --until "$U" --workers 11; }
# A failed detection step must not stop the other suites; its message is in tespit.err. The report step needs matplotlib and runs on Windows.
{ collect fit && collect thr && tespit tune --out "$T" &&
  tespit karma-tune --models "$M" --out "$T" --until "$U" --workers 11 && collect test &&
  tespit karma-test --models "$M" --out "$T" --until "$U" --workers 11 && echo "tespit complete"; } || echo "TESPIT INCOMPLETE: $(tail -n1 "$O/tespit.err")"
suite uzun
suite olcek
[ "$(date +%s)" -lt $((END - 4500)) ] && { BLIND=1 bash "$D/train_all.sh" "$M"; suite bulanik; }
echo "night done $(date +%H:%M)"
