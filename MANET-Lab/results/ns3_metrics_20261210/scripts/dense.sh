D=/mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab/results/ns3_metrics_20261210
bash $D/scripts/build_lab.sh > /dev/null 2>&1; echo build $?
bash $D/scripts/run.sh cost --only yogun_30 --out $D/data/dense30.jsonl 2>/dev/null
bash $D/scripts/run.sh cost --only yogun_50 --out $D/data/dense50.jsonl 2>/dev/null
echo DONE
