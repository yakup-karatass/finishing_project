D=/mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab/results/ns3_metrics_20261210
for s in energy size trust mask cost; do echo "== $s"; bash $D/scripts/run.sh $s --out $D/data/$s.jsonl 2>/dev/null; done; echo ALLDONE
